#!/usr/bin/env python3
"""只读盘点课程图谱重名知识点、层级、关系文本和资源入口。"""

import argparse
import asyncio
import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List

from manage_authoring import load_cookies, open_course, open_menu


async def inspect(course_id: str, cookie_file: Path) -> Dict[str, Any]:
    from playwright.async_api import async_playwright

    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=True)
        try:
            context = await browser.new_context(viewport={"width": 1600, "height": 1000})
            await context.add_cookies(load_cookies(cookie_file))
            course = await open_course(context, course_id)
            page = await open_menu(course, context, "课程图谱")
            nodes = page.locator("li.topicList[data-id]")
            for _ in range(40):
                if await nodes.count():
                    break
                await page.wait_for_timeout(500)
            rows: List[Dict[str, Any]] = await nodes.evaluate_all(
                """els => els.map(el => {
                    const clean = value => (value || "").replace(/\\s+/g, " ").trim();
                    const name = clean(
                        el.querySelector(".tree_text[id^=listtopicname_], .topicname")?.innerText
                    );
                    const controls = [...el.querySelectorAll("a, button")].map(x => ({
                        text: clean(x.innerText || x.title),
                        class: typeof x.className === "string" ? x.className : "",
                        href: x.getAttribute("href") || "",
                        onclick: x.getAttribute("onclick") || ""
                    })).filter(x => x.text || /resource|detail|topic/i.test(
                        `${x.class} ${x.href} ${x.onclick}`
                    ));
                    return {
                        id: el.getAttribute("data-id") || "",
                        name,
                        parent_id: el.getAttribute("parentid") || "",
                        level: Number(el.getAttribute("level") || 0),
                        text: clean(el.innerText).slice(0, 1200),
                        controls,
                        resource_hints: [...el.querySelectorAll(
                            "[class*=resource], [id*=resource], [data-resource], [onclick*=resource], " +
                            "[class*=detail], [onclick*=detail]"
                        )].map(x => ({
                            tag: x.tagName,
                            text: clean(x.innerText || x.title),
                            id: x.id || "",
                            class: typeof x.className === "string" ? x.className : "",
                            onclick: x.getAttribute("onclick") || ""
                        })).slice(0, 30)
                    };
                }).filter(x => x.id && x.name)"""
            )
        finally:
            await browser.close()

    by_name: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for row in rows:
        by_name[row["name"]].append(row)
    duplicates = [
        {"name": name, "count": len(group), "nodes": group}
        for name, group in by_name.items()
        if len(group) > 1
    ]
    duplicates.sort(key=lambda item: (-item["count"], item["name"]))
    chapters = [
        {
            "id": row["id"],
            "name": row["name"],
            "parent_id": row["parent_id"],
            "level": row["level"],
        }
        for row in rows
        if re.search(r"第[一二三四五六七八九十百0-9]+章|章节", row["name"])
    ]
    return {
        "success": True,
        "course_id": course_id,
        "node_count": len(rows),
        "duplicate_name_count": len(duplicates),
        "duplicate_node_count": sum(item["count"] for item in duplicates),
        "chapters": chapters,
        "duplicates": duplicates,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("course_id")
    parser.add_argument(
        "--cookie-file", default=str(Path.home() / ".chaoxing" / "cookies.json")
    )
    args = parser.parse_args()
    try:
        output = asyncio.run(inspect(args.course_id, Path(args.cookie_file)))
    except Exception as exc:
        output = {"success": False, "course_id": args.course_id, "error": str(exc)}
    print(json.dumps(output, ensure_ascii=False, indent=2))
    raise SystemExit(0 if output["success"] else 1)


if __name__ == "__main__":
    main()
