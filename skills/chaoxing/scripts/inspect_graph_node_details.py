#!/usr/bin/env python3
"""只读打开指定课程图谱节点详情，检查其关联资源信息。"""

import argparse
import asyncio
import json
from pathlib import Path
from typing import Any, Dict, List

from manage_authoring import load_cookies, open_course, open_menu


async def inspect(course_id: str, node_ids: List[str], cookie_file: Path) -> Dict[str, Any]:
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

            results = []
            for node_id in node_ids:
                node = page.locator(f'li.topicList[data-id="{node_id}"]')
                if await node.count() != 1:
                    results.append({"node_id": node_id, "error": "节点数量不为 1"})
                    continue
                name = await node.locator(
                    ".tree_text[id^=listtopicname_], .topicname"
                ).first.inner_text()
                detail = node.locator("a.topicdetails").first
                if await detail.count() != 1:
                    results.append(
                        {"node_id": node_id, "name": name.strip(), "error": "无详情入口"}
                    )
                    continue
                pages_before = len(context.pages)
                await detail.evaluate("el => el.click()")
                await page.wait_for_timeout(800)
                opened = context.pages[-1] if len(context.pages) > pages_before else page
                if opened is not page:
                    await opened.wait_for_load_state("domcontentloaded")
                visible = await opened.evaluate(
                    """() => {
                        const clean = value => (value || "").replace(/\\s+/g, " ").trim();
                        const shown = el => {
                            const style = getComputedStyle(el);
                            return style.display !== "none" && style.visibility !== "hidden" &&
                                el.getClientRects().length > 0;
                        };
                        return [...document.querySelectorAll("body *")]
                            .filter(el => shown(el))
                            .filter(el => /resource|course|detail|dialog|pop|layer|topic/i.test(
                                `${el.id} ${typeof el.className === "string" ? el.className : ""}`
                            ))
                            .map(el => ({
                                tag: el.tagName,
                                id: el.id || "",
                                class: typeof el.className === "string" ? el.className : "",
                                text: clean(el.innerText).slice(0, 2000)
                            }))
                            .filter(x => x.text)
                            .slice(0, 80);
                    }"""
                )
                body_text = await opened.locator("body").inner_text()
                metric_context = await opened.evaluate(
                    """() => {
                        const clean = value => (value || "").replace(/\\s+/g, " ").trim();
                        const leaf = [...document.querySelectorAll("body *")].find(
                            el => el.children.length === 0 && /关联试题数/.test(el.textContent || "")
                        );
                        const result = [];
                        for (let el = leaf; el && result.length < 7; el = el.parentElement) {
                            result.push({
                                tag: el.tagName,
                                id: el.id || "",
                                class: typeof el.className === "string" ? el.className : "",
                                text: clean(el.innerText).slice(0, 1500)
                            });
                        }
                        return result;
                    }"""
                )
                detail_html = await opened.locator(
                    ".topicDetailsStatisPop"
                ).last.evaluate("el => el.outerHTML.slice(0, 5000)")
                results.append(
                    {
                        "node_id": node_id,
                        "name": name.strip(),
                        "url": opened.url,
                        "body_text": " ".join(body_text.split())[:6000],
                        "metric_context": metric_context,
                        "detail_html": detail_html,
                        "visible_detail_regions": visible,
                    }
                )
                if opened is not page:
                    await opened.close()
                else:
                    await page.keyboard.press("Escape")
                    await page.wait_for_timeout(200)
            return {"success": True, "course_id": course_id, "details": results}
        finally:
            await browser.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("course_id")
    parser.add_argument("node_ids", nargs="+")
    parser.add_argument(
        "--cookie-file", default=str(Path.home() / ".chaoxing" / "cookies.json")
    )
    args = parser.parse_args()
    try:
        output = asyncio.run(
            inspect(args.course_id, args.node_ids, Path(args.cookie_file))
        )
    except Exception as exc:
        output = {"success": False, "course_id": args.course_id, "error": str(exc)}
    print(json.dumps(output, ensure_ascii=False, indent=2))
    raise SystemExit(0 if output["success"] else 1)


if __name__ == "__main__":
    main()
