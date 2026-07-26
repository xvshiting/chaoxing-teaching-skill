#!/usr/bin/env python3
"""只读盘点学习通管理页中的官方导入模板链接和上传格式。"""

import argparse
import asyncio
import json
from pathlib import Path
from typing import Any, Dict, List
from urllib.parse import urljoin

from manage_authoring import load_cookies, open_course, open_menu


MENUS = ["题库", "课程图谱", "考试", "章节"]
ENTRY_TEXTS = ("批量导入", "导入", "从文件导入", "导入试卷", "导入题目")


async def extract(page) -> Dict[str, Any]:
    frames: List[Dict[str, Any]] = []
    for frame in page.frames:
        try:
            data = await frame.evaluate(
                """() => {
                    const clean = value => (value || "").replace(/\\s+/g, " ").trim();
                    return {
                        links: [...document.querySelectorAll("a[href]")]
                            .map(a => ({
                                text: clean(a.innerText || a.title),
                                href: a.href,
                                download: a.getAttribute("download") || ""
                            }))
                            .filter(x =>
                                /模板|样例|示例|下载/.test(x.text) ||
                                /template|download|\\.xlsx?|\\.docx?|\\.xmind|\\.zip/i.test(x.href)
                            ),
                        files: [...document.querySelectorAll('input[type="file"]')]
                            .map(x => ({
                                id: x.id || "",
                                name: x.name || "",
                                accept: x.accept || "",
                                visible: !!x.getClientRects().length
                            })),
                        actions: [...document.querySelectorAll("a, button, [role=button]")]
                            .map(x => ({
                                text: clean(x.innerText || x.title),
                                id: x.id || "",
                                class: typeof x.className === "string" ? x.className : "",
                                href: x.href || "",
                                visible: !!x.getClientRects().length,
                                onclick: x.getAttribute("onclick") || "",
                                html: x.outerHTML.slice(0, 600)
                            }))
                            .filter(x => /导入|模板/.test(x.text))
                            .slice(0, 80)
                    };
                }"""
            )
            data["url"] = frame.url
            frames.append(data)
        except Exception as exc:
            frames.append({"url": frame.url, "error": str(exc)})
    return {"page_url": page.url, "frames": frames}


async def inspect_menu(context, course, menu: str) -> Dict[str, Any]:
    page = await open_menu(course, context, menu)
    await page.wait_for_timeout(1200)
    states = [{"stage": "initial", **await extract(page)}]
    if menu == "题库":
        trigger = page.locator("a.insert.mapEdit")
        if await trigger.count() == 1:
            try:
                before = len(context.pages)
                await trigger.click()
                await page.wait_for_timeout(900)
                target = context.pages[-1] if len(context.pages) > before else page
                if target is not page:
                    await target.wait_for_load_state("domcontentloaded", timeout=30000)
                    await target.wait_for_timeout(500)
                states.append({"stage": "after:批量导入", **await extract(target)})
                page = target
                template_entry = page.locator("li.template-insert")
                if await template_entry.count() == 1:
                    before = len(context.pages)
                    await template_entry.click()
                    await page.wait_for_timeout(900)
                    target = context.pages[-1] if len(context.pages) > before else page
                    if target is not page:
                        await target.wait_for_load_state(
                            "domcontentloaded", timeout=30000
                        )
                        await target.wait_for_timeout(500)
                    states.append(
                        {"stage": "after:模板导入", **await extract(target)}
                    )
                    page = target
            except Exception as exc:
                states.append({"stage": "after:批量导入", "error": str(exc)})
    clicked = set()
    if menu == "题库":
        clicked.add("批量导入")
    for text in ENTRY_TEXTS:
        if text in clicked:
            continue
        before = len(context.pages)
        found = await page.evaluate(
            """text => {
                const clean = value => (value || "").replace(/\\s+/g, " ").trim();
                const el = [...document.querySelectorAll(
                    "a, button, input[type=button], input[type=submit], [role=button]"
                )].find(x => clean(x.innerText || x.value || x.title) === text);
                if (!el) return false;
                el.click();
                return true;
            }""",
            text,
        )
        if not found:
            continue
        clicked.add(text)
        try:
            await page.wait_for_timeout(700)
            target = context.pages[-1] if len(context.pages) > before else page
            if target is not page:
                await target.wait_for_load_state("domcontentloaded", timeout=30000)
                await target.wait_for_timeout(500)
            states.append({"stage": f"after:{text}", **await extract(target)})
        except Exception as exc:
            states.append({"stage": f"after:{text}", "error": str(exc)})
    return {"menu": menu, "states": states}


async def inspect(course_id: str, cookie_file: Path) -> Dict[str, Any]:
    from playwright.async_api import async_playwright

    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=True)
        try:
            context = await browser.new_context(viewport={"width": 1600, "height": 1000})
            await context.add_cookies(load_cookies(cookie_file))
            course = await open_course(context, course_id)
            menus = []
            for menu in MENUS:
                try:
                    menus.append(await inspect_menu(context, course, menu))
                except Exception as exc:
                    menus.append({"menu": menu, "error": str(exc)})
            return {"success": True, "course_id": course_id, "menus": menus}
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
