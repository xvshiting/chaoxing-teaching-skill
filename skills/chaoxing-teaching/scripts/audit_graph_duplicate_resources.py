#!/usr/bin/env python3
"""只读审计课程图谱所有重名节点的试题和学习资源关联数量。"""

import argparse
import asyncio
import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List

from manage_authoring import load_cookies, open_course, open_menu


async def audit(course_id: str, cookie_file: Path) -> Dict[str, Any]:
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
                """els => els.map(el => ({
                    id: el.getAttribute("data-id") || "",
                    name: (el.querySelector(
                        ".tree_text[id^=listtopicname_], .topicname"
                    )?.innerText || "").replace(/\\s+/g, " ").trim(),
                    parent_id: el.getAttribute("parentid") || "",
                    level: Number(el.getAttribute("level") || 0)
                })).filter(x => x.id && x.name)"""
            )
            by_name: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
            for row in rows:
                by_name[row["name"]].append(row)
            duplicates = {
                name: group for name, group in by_name.items() if len(group) > 1
            }

            for group in duplicates.values():
                for row in group:
                    node = page.locator(f'li.topicList[data-id="{row["id"]}"]')
                    detail = node.locator("a.topicdetails").first
                    if await detail.count() != 1:
                        row["detail_error"] = "无详情入口"
                        continue
                    await detail.evaluate("el => el.click()")
                    topic_id = page.locator(".topicDetailsStatisPop #statisTopicId")
                    for _ in range(30):
                        if (
                            await topic_id.count() == 1
                            and await topic_id.input_value() == row["id"]
                        ):
                            break
                        await page.wait_for_timeout(200)
                    else:
                        row["detail_error"] = "详情面板未切换到当前节点"
                        continue
                    text = " ".join(
                        (
                            await page.locator(
                                ".topicDetailsStatisPop .xdcDashboard__info"
                            ).inner_text()
                        ).split()
                    )
                    question_matches = re.findall(r"关联试题数[：:]\s*(\d+)", text)
                    resource_matches = re.findall(r"关联学习资源数[：:]\s*(\d+)", text)
                    if not question_matches or not resource_matches:
                        row["detail_error"] = "未解析到资源计数"
                    else:
                        row["question_count"] = int(question_matches[-1])
                        row["resource_count"] = int(resource_matches[-1])

            groups = [
                {"name": name, "count": len(group), "nodes": group}
                for name, group in duplicates.items()
            ]
            groups.sort(key=lambda item: (-item["count"], item["name"]))
            return {
                "success": True,
                "course_id": course_id,
                "node_count": len(rows),
                "duplicate_name_count": len(groups),
                "duplicate_node_count": sum(item["count"] for item in groups),
                "groups": groups,
            }
        finally:
            await browser.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("course_id")
    parser.add_argument(
        "--cookie-file", default=str(Path.home() / ".chaoxing" / "cookies.json")
    )
    args = parser.parse_args()
    try:
        output = asyncio.run(audit(args.course_id, Path(args.cookie_file)))
    except Exception as exc:
        output = {"success": False, "course_id": args.course_id, "error": str(exc)}
    print(json.dumps(output, ensure_ascii=False, indent=2))
    raise SystemExit(0 if output["success"] else 1)


if __name__ == "__main__":
    main()
