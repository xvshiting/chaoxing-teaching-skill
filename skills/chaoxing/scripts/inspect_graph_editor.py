#!/usr/bin/env python3
"""只读探测课程图谱节点、层级移动和关系设置控件；不确认任何变更。"""

import argparse
import asyncio
import json
from pathlib import Path
from typing import Any, Dict

from manage_authoring import load_cookies, open_course, open_menu


async def inspect(
    course_id: str, cookie_file: Path, panel: str, node_id: str = ""
) -> Dict[str, Any]:
    from playwright.async_api import async_playwright

    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=True)
        try:
            context = await browser.new_context(viewport={"width": 1600, "height": 1000})
            await context.add_cookies(load_cookies(cookie_file))
            course = await open_course(context, course_id)
            page = await open_menu(course, context, "课程图谱")
            for _ in range(40):
                if await page.locator("li.topicList[data-id]").count():
                    break
                await page.wait_for_timeout(500)

            check = page.locator('input[name="check"]').first
            if await check.count() == 0:
                return {"success": True, "course_id": course_id, "nodes": [], "panel": None}

            nodes = await page.locator('input[name="check"]').evaluate_all(
                """els => els.map(el => {
                    const clean = value => (value || "").replace(/\\s+/g, " ").trim();
                    const ancestors = [];
                    let cursor = el;
                    for (let i = 0; cursor && i < 7; i++, cursor = cursor.parentElement) {
                        ancestors.push({
                            tag: cursor.tagName,
                            id: cursor.id || "",
                            class: typeof cursor.className === "string" ? cursor.className : "",
                            text: clean(cursor.innerText).slice(0, 300),
                            attrs: Object.fromEntries([...cursor.attributes]
                                .filter(a => /id|topic|parent|level|data|value|class/i.test(a.name))
                                .map(a => [a.name, a.value]))
                        });
                    }
                    const row = ancestors.length > 4 ? el.parentElement.parentElement.parentElement : el.parentElement;
                    const attrs = {};
                    for (const node of [el, row, row?.parentElement].filter(Boolean)) {
                        for (const attr of node.attributes) {
                            if (/id|topic|parent|level|data|value|class/i.test(attr.name)) {
                                attrs[`${node.tagName}.${attr.name}`] = attr.value;
                            }
                        }
                    }
                    return {
                        checkbox_value: el.value,
                        checkbox_attrs: Object.fromEntries(
                            [...el.attributes].map(a => [a.name, a.value])
                        ),
                        ancestors,
                        row_tag: row?.tagName || "",
                        row_attrs: attrs,
                        text: clean(row?.innerText).slice(0, 300),
                        html: (row?.outerHTML || "").slice(0, 2500)
                    };
                }).slice(0, 3)"""
            )

            if panel != "none":
                action_selector = {
                    "move": "a.tree_move",
                    "relation": 'a:has-text("关系设置")',
                    "delete": "a.tree_dele",
                }[panel]
                scope = (
                    page.locator(f'li.topicList[data-id="{node_id}"]')
                    if node_id
                    else page
                )
                action = scope.locator(action_selector).first
                if await action.count() != 1:
                    raise RuntimeError(f"PARSE_ERROR: 未找到 {panel} 入口")
                await action.evaluate("el => el.click()")
                await page.wait_for_timeout(700)

            panel_data = await page.evaluate(
                """() => {
                    const clean = value => (value || "").replace(/\\s+/g, " ").trim();
                    const visible = el => {
                        const style = getComputedStyle(el);
                        return style.display !== "none" && style.visibility !== "hidden" &&
                               el.getClientRects().length > 0;
                    };
                    return [...document.querySelectorAll("body *")]
                        .filter(el => visible(el) && /pop|dialog|mask|move|relation/i.test(el.className || ""))
                        .filter(el => el.querySelector("input, textarea, button, a"))
                        .map(el => ({
                            tag: el.tagName,
                            id: el.id || "",
                            class: typeof el.className === "string" ? el.className : "",
                            text: clean(el.innerText).slice(0, 800),
                            controls: [...el.querySelectorAll("input, textarea, select, button, a")]
                                .filter(visible)
                                .map(x => ({
                                    tag: x.tagName,
                                    type: x.type || "",
                                    id: x.id || "",
                                    name: x.name || "",
                                    value: x.value || "",
                                    class: typeof x.className === "string" ? x.className : "",
                                    text: clean(x.innerText || x.value || x.title).slice(0, 160),
                                    attrs: Object.fromEntries([...x.attributes]
                                        .filter(a => /topic|parent|level|data|value|type/i.test(a.name))
                                        .map(a => [a.name, a.value]))
                                })).slice(0, 150)
                        })).slice(0, 20);
                }"""
            )
            panel_items = await page.evaluate(
                """() => [...document.querySelectorAll(
                    "#topicBindRelationLeftScroll li, .batchMoveTopicList li, " +
                    ".moveTopicList li, .popMoveShowHide li, [class*=move] li"
                )].filter(el => el.getClientRects().length).map(el => ({
                    text: (el.innerText || "").replace(/\\s+/g, " ").trim(),
                    attrs: Object.fromEntries([...el.attributes].map(a => [a.name, a.value])),
                    controls: [...el.querySelectorAll("a, input, button")].map(x => ({
                        tag: x.tagName,
                        text: (x.innerText || x.value || "").replace(/\\s+/g, " ").trim(),
                        attrs: Object.fromEntries([...x.attributes].map(a => [a.name, a.value]))
                    })),
                    html: el.outerHTML.slice(0, 1800)
                })).slice(0, 80)"""
            )
            return {
                "success": True,
                "course_id": course_id,
                "nodes": nodes,
                "panel": panel,
                "panel_data": panel_data,
                "panel_items": panel_items,
            }
        finally:
            await browser.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("course_id")
    parser.add_argument(
        "--panel", choices=["none", "move", "relation", "delete"], default="none"
    )
    parser.add_argument("--node-id", default="")
    parser.add_argument(
        "--cookie-file", default=str(Path.home() / ".chaoxing" / "cookies.json")
    )
    args = parser.parse_args()
    try:
        output = asyncio.run(
            inspect(args.course_id, Path(args.cookie_file), args.panel, args.node_id)
        )
    except Exception as exc:
        output = {"success": False, "course_id": args.course_id, "error": str(exc)}
    print(json.dumps(output, ensure_ascii=False, indent=2))
    raise SystemExit(0 if output["success"] else 1)


if __name__ == "__main__":
    main()
