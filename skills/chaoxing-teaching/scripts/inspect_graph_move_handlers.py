#!/usr/bin/env python3
"""只读定位课程图谱移动按钮的前端处理逻辑和接口参数。"""

import argparse
import asyncio
import json
from pathlib import Path
from urllib.parse import urljoin

from manage_authoring import load_cookies, open_course, open_menu


async def inspect(course_id: str, cookie_file: Path):
    from playwright.async_api import async_playwright

    needles = ("batchMoveSureBtn", "moveChildlevel", "moveSamelevel")
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=True)
        try:
            context = await browser.new_context()
            await context.add_cookies(load_cookies(cookie_file))
            course = await open_course(context, course_id)
            page = await open_menu(course, context, "课程图谱")
            await page.wait_for_timeout(1500)
            scripts = await page.locator("script").evaluate_all(
                "els => els.map(el => ({src: el.src, text: el.textContent || ''}))"
            )
            matches = []
            for script in scripts:
                text = script["text"]
                source = "inline"
                if script["src"]:
                    source = urljoin(page.url, script["src"])
                    response = await context.request.get(source)
                    if not response.ok:
                        continue
                    text = await response.text()
                for needle in needles:
                    start = 0
                    while True:
                        index = text.find(needle, start)
                        if index < 0:
                            break
                        matches.append(
                            {
                                "source": source,
                                "needle": needle,
                                "snippet": text[max(0, index - 1200) : index + 2200],
                            }
                        )
                        start = index + len(needle)
            return {"success": True, "course_id": course_id, "matches": matches}
        finally:
            await browser.close()


def main():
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
