#!/usr/bin/env python3
"""查看和管理学习通课程图谱、题库、考试、章节和讨论。"""

import argparse
import asyncio
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

from manage_authoring import load_cookies, open_course, open_menu


MODULES = {
    "course-graph": "课程图谱",
    "question-bank": "题库",
    "exam": "考试",
    "chapter": "章节",
    "discussion": "讨论",
}

SELECTORS = {
    "course-graph": (
        "li.topicList[data-id], [data-topicid], [topicid], "
        ".node[data-id], .knowledge-item[data-id], .ztree li[id], .tree-node[data-id]"
    ),
    "question-bank": (
        "tr[data-id], tr[questionid], [data-questionid], "
        ".question-item, .questionLi, .TiMu"
    ),
    "exam": (
        "tr[data-id], li[data], [data-examid], "
        ".exam-item, .list_li, .paper-item"
    ),
    "chapter": (
        "[data-id], [chapterid], [data-chapterid], "
        ".chapter_item, .chapter-item, .chapter, .units"
    ),
    "discussion": (
        "[data-id], [topicid], [data-topicid], "
        ".topic-item, .discussion-item, .oneTopic, .topicList li, .topicli_link"
    ),
}


def base_result(module: str, action: str, course_id: str) -> Dict[str, Any]:
    return {
        "success": False,
        "module": module,
        "action": action,
        "course_id": course_id,
        "data": {},
        "error": None,
        "timestamp": datetime.now().isoformat(),
    }


async def frame_items(frame, module: str) -> List[Dict[str, Any]]:
    selector = SELECTORS[module]
    return await frame.evaluate(
        """({selector, module}) => {
            const clean = value => (value || "").replace(/\\s+/g, " ").trim();
            const unique = new Map();
            for (const el of document.querySelectorAll(selector)) {
                const style = getComputedStyle(el);
                if (module !== "course-graph") {
                    if (style.display === "none" || style.visibility === "hidden") continue;
                    if (!el.getClientRects().length) continue;
                }
                const text = clean(el.innerText || el.textContent || el.title);
                if (!text || text.length > 1000) continue;
                if (/确认删除|取消删除|删除后不可恢复/.test(text)) continue;
                const id =
                    el.getAttribute("data-id") ||
                    el.getAttribute("data-topicid") ||
                    el.getAttribute("topicid") ||
                    el.getAttribute("data-questionid") ||
                    el.getAttribute("questionid") ||
                    el.getAttribute("data-examid") ||
                    el.getAttribute("data-chapterid") ||
                    el.getAttribute("chapterid") ||
                    el.id || "";
                const titleEl = el.querySelector(
                    ".title, .name, .chapterText, .catalog_name, .question-title, " +
                    ".paperTitle, h1, h2, h3, a"
                );
                let title = clean(titleEl?.innerText || titleEl?.title || text.split("\\n")[0]);
                if (module === "course-graph") {
                    const nameEl = el.querySelector(".tree_text[id^=listtopicname_], .topicname");
                    title = clean(nameEl?.innerText || text.replace(/显示/g, ""));
                }
                const statusEl = el.querySelector(".status, .state, [class*=status], [class*=state]");
                const status = clean(statusEl?.innerText || "");
                const hrefEl = el.matches("a[href]") ? el : el.querySelector("a[href]");
                const href = hrefEl?.href || "";
                const key = `${id}|${title}|${href}`;
                if (!unique.has(key)) {
                    unique.set(key, {
                        id,
                        title: title.slice(0, 300),
                        status: status.slice(0, 100),
                        text: text.slice(0, 1000),
                        href,
                        parent_id: module === "course-graph"
                            ? (el.getAttribute("parentid") || "") : "",
                        level: module === "course-graph"
                            ? Number(el.getAttribute("level") || 0) : 0,
                        module,
                        kind: module === "course-graph" ? "knowledge-point" : "item"
                    });
                }
            }
            return [...unique.values()].slice(0, 1000);
        }""",
        {"selector": selector, "module": module},
    )


async def frame_contract(frame) -> Dict[str, Any]:
    return await frame.evaluate(
        """() => {
            const clean = value => (value || "").replace(/\\s+/g, " ").trim();
            return {
                title: document.title,
                url: location.href,
                actions: [...document.querySelectorAll(
                    "a, button, input[type=button], input[type=submit], [role=button]"
                )].map(el => ({
                    text: clean(el.innerText || el.value || el.title),
                    id: el.id || "",
                    class: typeof el.className === "string" ? el.className : "",
                    href: el.href || "",
                    onclick: el.getAttribute("onclick") || ""
                })).filter(x => x.text).slice(0, 300),
                forms: [...document.forms].map(form => ({
                    id: form.id || "",
                    action: form.action || "",
                    method: form.method || ""
                })).slice(0, 50),
                inputs: [...document.querySelectorAll("input, textarea, select")].map(el => ({
                    tag: el.tagName.toLowerCase(),
                    type: el.type || "",
                    id: el.id || "",
                    name: el.name || "",
                    placeholder: el.placeholder || "",
                    accept: el.accept || ""
                })).slice(0, 300)
            };
        }"""
    )


async def read_module(page, module: str, inspect: bool) -> Dict[str, Any]:
    # Playwright 会为同源和跨源 iframe 分别提供 Frame，可逐层读取。
    frames = page.frames
    items: List[Dict[str, Any]] = []
    contracts: List[Dict[str, Any]] = []
    warnings: List[str] = []
    for frame in frames:
        try:
            frame_data = await frame_items(frame, module)
            for item in frame_data:
                item["frame_url"] = frame.url
            items.extend(frame_data)
            if inspect:
                contracts.append(await frame_contract(frame))
        except Exception as exc:
            warnings.append(f"{frame.url}: {exc}")

    unique = {}
    for item in items:
        key = (item.get("id"), item.get("title"), item.get("href"))
        unique.setdefault(key, item)
    return {
        "items": list(unique.values()),
        "total": len(unique),
        "frames": contracts if inspect else [{"url": frame.url} for frame in frames],
        "warnings": warnings,
    }


async def run_live(module: str, action: str, course_id: str, cookie_file: Path) -> Dict[str, Any]:
    try:
        from playwright.async_api import async_playwright
    except ImportError as exc:
        raise RuntimeError("DEPENDENCY_MISSING: 请安装 playwright 和 Chromium") from exc

    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=True)
        try:
            context = await browser.new_context(viewport={"width": 1600, "height": 1000})
            await context.add_cookies(load_cookies(cookie_file))
            course = await open_course(context, course_id)
            page = await open_menu(course, context, MODULES[module])
            await page.wait_for_timeout(1200)
            if module == "course-graph":
                # 图谱节点由页面脚本异步填充。固定等待会在网络稍慢时误报空图谱；
                # 最多轮询 20 秒，一旦任意 iframe 出现节点就继续。
                for _ in range(40):
                    snapshot = await read_module(page, module, inspect=False)
                    if snapshot["total"] > 0:
                        break
                    await page.wait_for_timeout(500)
            return await read_module(page, module, inspect=action == "inspect")
        finally:
            await browser.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="学习通课程五大模块管理工具")
    parser.add_argument("module", choices=sorted(MODULES))
    parser.add_argument("action", choices=["list", "inspect"])
    parser.add_argument("course_id")
    parser.add_argument(
        "--cookie-file", default=str(Path.home() / ".chaoxing" / "cookies.json")
    )
    parser.add_argument("--output", choices=["json", "table"], default="json")
    args = parser.parse_args()

    response = base_result(args.module, args.action, args.course_id)
    try:
        response["data"] = asyncio.run(
            run_live(args.module, args.action, args.course_id, Path(args.cookie_file))
        )
        response["success"] = True
    except Exception as exc:
        response["error"] = str(exc)

    if args.output == "json":
        print(json.dumps(response, ensure_ascii=False, indent=2))
    else:
        print(f"{MODULES[args.module]}: {response['data'].get('total', 0)} 项")
        for item in response["data"].get("items", []):
            print(f"- {item.get('title')} ({item.get('id') or '无ID'})")
        if response["error"]:
            print(response["error"], file=sys.stderr)
    raise SystemExit(0 if response["success"] else 1)


if __name__ == "__main__":
    main()
