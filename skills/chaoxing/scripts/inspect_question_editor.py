#!/usr/bin/env python3
"""只读探测学习通“创建题目”编辑页的控件结构；不填写、不提交。"""

import argparse
import asyncio
import json
from pathlib import Path
from typing import Any, Dict, List

from manage_authoring import load_cookies, open_course, open_menu, selected_page, unique_text


async def describe_frame(frame) -> Dict[str, Any]:
    try:
        controls = await frame.evaluate(
            """() => {
                const clean = value => (value || "").replace(/\\s+/g, " ").trim();
                const visible = el => {
                    const s = getComputedStyle(el);
                    const r = el.getBoundingClientRect();
                    return s.display !== "none" && s.visibility !== "hidden" &&
                           r.width > 0 && r.height > 0;
                };
                const describe = el => ({
                    tag: el.tagName.toLowerCase(),
                    type: el.getAttribute("type") || "",
                    name: el.getAttribute("name") || "",
                    id: el.id || "",
                    class: clean(el.className),
                    placeholder: el.getAttribute("placeholder") || "",
                    title: el.getAttribute("title") || "",
                    value: el.tagName === "SELECT" ? el.value : "",
                    text: clean(el.innerText || el.textContent).slice(0, 120),
                    visible: visible(el)
                });
                return {
                    title: document.title,
                    body_text: clean(document.body?.innerText).slice(0, 1200),
                    controls: [...document.querySelectorAll(
                        "input, textarea, select, button, [contenteditable=true]"
                    )].map(describe).slice(0, 300),
                    iframes: [...document.querySelectorAll("iframe")].map(el => {
                        const container = el.closest("li, tr, .question-item, .form-item, .edui-editor");
                        return {
                            id: el.id || "",
                            name: el.name || "",
                            class: clean(el.className),
                            title: el.title || "",
                            src: el.getAttribute("src") || "",
                            context: clean(container?.innerText).slice(0, 180)
                        };
                    })
                };
            }"""
        )
        controls["url"] = frame.url
        controls["name"] = frame.name
        return controls
    except Exception as exc:
        return {"url": frame.url, "name": frame.name, "error": str(exc)}


async def inspect(course_id: str, cookie_file: Path) -> Dict[str, Any]:
    from playwright.async_api import async_playwright

    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=True)
        try:
            context = await browser.new_context(viewport={"width": 1600, "height": 1000})
            await context.add_cookies(load_cookies(cookie_file))
            course = await open_course(context, course_id)
            bank = await open_menu(course, context, "题库")
            before = len(context.pages)
            await (await unique_text(bank, "创建题目")).click()
            await bank.wait_for_timeout(300)
            manual = bank.get_by_text("手动创建", exact=True)
            if await manual.count() == 1 and await manual.is_visible():
                await manual.click(force=True)
            editor = await selected_page(context, before, bank)
            await editor.wait_for_timeout(1500)
            return {
                "success": True,
                "course_id": course_id,
                "page_url": editor.url,
                "pages": [page.url for page in context.pages],
                "frames": [await describe_frame(frame) for frame in editor.frames],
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
        output = asyncio.run(inspect(args.course_id, Path(args.cookie_file)))
    except Exception as exc:
        output = {"success": False, "course_id": args.course_id, "error": str(exc)}
    print(json.dumps(output, ensure_ascii=False, indent=2))
    raise SystemExit(0 if output["success"] else 1)


if __name__ == "__main__":
    main()
