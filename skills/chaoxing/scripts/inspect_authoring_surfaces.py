#!/usr/bin/env python3
"""只读发现学习通教师端创作功能的页面入口和控件。"""

import argparse
import asyncio
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, List
from urllib.parse import urljoin


TARGET_TERMS = (
    "题库",
    "题目",
    "导入",
    "新建",
    "随堂",
    "测试",
    "班级活动",
    "Activity List",
    "试卷",
    "考试",
    "图谱",
    "知识",
)


def load_cookies(path: Path) -> List[Dict]:
    with path.open("r", encoding="utf-8") as handle:
        cookies = json.load(handle)
    return [
        {
            "name": item["name"],
            "value": item["value"],
            "domain": item.get("domain", ".chaoxing.com"),
            "path": item.get("path", "/"),
        }
        for item in cookies
        if item.get("name") and item.get("value")
    ]


async def summarize_page(page) -> Dict:
    return await page.evaluate(
        """terms => {
            const relevant = text => terms.some(term => (text || "").includes(term));
            const clean = text => (text || "").replace(/\\s+/g, " ").trim().slice(0, 300);
            const links = [...document.querySelectorAll("a[href]")]
                .map(a => ({
                    text: clean(a.innerText || a.title),
                    href: a.href,
                    title: a.title || "",
                    id: a.id || "",
                    class: a.className || "",
                    onclick: a.getAttribute("onclick") || ""
                }))
                .filter(x => relevant(x.text) || relevant(x.title) || relevant(x.href))
                .slice(0, 100);
            const buttons = [...document.querySelectorAll("button, input[type=button], input[type=submit], [role=button]")]
                .map(el => ({
                    text: clean(el.innerText || el.value || el.title),
                    id: el.id || "",
                    name: el.getAttribute("name") || "",
                    type: el.getAttribute("type") || el.tagName.toLowerCase()
                }))
                .filter(x => relevant(x.text))
                .slice(0, 100);
            const inputs = [...document.querySelectorAll("input, textarea, select")]
                .map(el => ({
                    tag: el.tagName.toLowerCase(),
                    type: el.getAttribute("type") || "",
                    id: el.id || "",
                    name: el.getAttribute("name") || "",
                    placeholder: el.getAttribute("placeholder") || "",
                    accept: el.getAttribute("accept") || ""
                }))
                .slice(0, 150);
            const forms = [...document.forms].map(form => ({
                action: form.action || "",
                method: form.method || "",
                id: form.id || "",
                name: form.getAttribute("name") || ""
            })).slice(0, 50);
            const iframes = [...document.querySelectorAll("iframe[src]")]
                .map(frame => ({src: frame.src, id: frame.id || "", name: frame.name || ""}))
                .slice(0, 50);
            return {title: document.title, url: location.href, links, buttons, inputs, forms, iframes};
        }""",
        list(TARGET_TERMS),
    )


async def probe_actions(page, context, source: Dict) -> List[Dict]:
    """打开白名单创作入口并读取编辑界面；不填写或提交。"""
    actions = []
    if "qbank/questionlist" in page.url:
        actions = ["创建题目", "批量导入", "添加知识点"]
    elif "/exam/test" in page.url:
        actions = ["新建考试"]
    elif "knowledgegraphframe" in page.url:
        actions = ["批量导入"]

    discovered = []
    origin = page.url
    for action in actions:
        locator = page.get_by_text(action, exact=True)
        if await locator.count() != 1:
            discovered.append(
                {"source": {**source, "action": action}, "error": "入口不唯一或不存在"}
            )
            continue
        page_count = len(context.pages)
        try:
            await locator.click()
            await page.wait_for_timeout(1000)
            target = context.pages[-1] if len(context.pages) > page_count else page
            summary = await summarize_page(target)
            summary["source"] = {**source, "action": action}
            discovered.append(summary)
            if target is not page:
                await target.close()
            else:
                await page.goto(origin, wait_until="domcontentloaded", timeout=30000)
                await page.wait_for_timeout(500)
        except Exception as exc:
            discovered.append({"source": {**source, "action": action}, "error": str(exc)})
            if page.url != origin:
                await page.goto(origin, wait_until="domcontentloaded", timeout=30000)
    return discovered


async def inspect(course_id: str, cookie_file: Path) -> Dict:
    result = {
        "success": False,
        "course_id": course_id,
        "course_page": {},
        "surfaces": [],
        "error": None,
        "timestamp": datetime.now().isoformat(),
    }
    try:
        from playwright.async_api import async_playwright
    except ImportError:
        result["error"] = "DEPENDENCY_MISSING: 请安装 playwright 和 Chromium"
        return result

    try:
        cookies = load_cookies(cookie_file)
    except (OSError, json.JSONDecodeError) as exc:
        result["error"] = f"AUTH_REQUIRED: {exc}"
        return result

    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=True)
        try:
            context = await browser.new_context(viewport={"width": 1600, "height": 1000})
            await context.add_cookies(cookies)
            page = await context.new_page()
            await page.goto(
                "https://mooc1-1.chaoxing.com/mooc-ans/visit/courselistdata",
                wait_until="networkidle",
                timeout=30000,
            )
            course_link = await page.query_selector(
                f'a[href*="coursecontroller/isNewCourse"][href*="{course_id}"]'
            )
            if not course_link:
                result["error"] = f"NOT_FOUND: 未找到课程 {course_id}"
                return result

            old_pages = len(context.pages)
            await course_link.click()
            await page.wait_for_timeout(2500)
            course_page = context.pages[-1] if len(context.pages) > old_pages else page
            await course_page.wait_for_load_state("domcontentloaded", timeout=30000)
            result["course_page"] = await summarize_page(course_page)
            clazz_id = await course_page.evaluate(
                '() => document.querySelector("#clazzid")?.value || ""'
            )

            candidates = await course_page.evaluate(
                """terms => [...document.querySelectorAll("a")]
                    .map(a => ({
                        text: (a.innerText || a.title || "").replace(/\\s+/g, " ").trim(),
                        title: a.title || "",
                        href: a.href || "",
                        onclick: a.getAttribute("onclick") || "",
                        data: Object.fromEntries([...a.attributes]
                            .filter(attr => attr.name.startsWith("data-"))
                            .map(attr => [attr.name, attr.value]))
                    }))
                    .filter(x => terms.some(term =>
                        x.text.includes(term) || x.title.includes(term) || x.href.includes(term)))
                    .slice(0, 30)""",
                list(TARGET_TERMS),
            )

            seen = set()
            # 菜单通常使用 javascript:void(0)，点击本身只切换 iframe。
            menu_titles = []
            for candidate in candidates:
                title = candidate.get("title") or candidate.get("text")
                if title and title not in menu_titles:
                    menu_titles.append(title)
            for title in menu_titles:
                menu = await course_page.query_selector(f'a[title="{title}"]')
                if not menu:
                    continue
                try:
                    page_count = len(context.pages)
                    await menu.click()
                    await course_page.wait_for_timeout(1200)
                    if len(context.pages) > page_count:
                        opened = context.pages[-1]
                        try:
                            await opened.wait_for_load_state("domcontentloaded", timeout=30000)
                            summary = await summarize_page(opened)
                            summary["source"] = {"menu": title, "href": opened.url}
                            result["surfaces"].append(summary)
                            result["surfaces"].extend(
                                await probe_actions(
                                    opened, context, {"menu": title, "href": opened.url}
                                )
                            )
                            seen.add(opened.url)
                        finally:
                            await opened.close()
                    frames = await course_page.query_selector_all('iframe[src]')
                    for frame in frames:
                        src = await frame.get_attribute("src")
                        if not src:
                            continue
                        href = urljoin(course_page.url, src)
                        if href in seen:
                            continue
                        seen.add(href)
                        surface = await context.new_page()
                        try:
                            await surface.goto(href, wait_until="domcontentloaded", timeout=30000)
                            await surface.wait_for_timeout(1200)
                            summary = await summarize_page(surface)
                            summary["source"] = {"menu": title, "href": href}
                            result["surfaces"].append(summary)
                            result["surfaces"].extend(
                                await probe_actions(
                                    surface, context, {"menu": title, "href": href}
                                )
                            )
                            if "classList" in surface.url and clazz_id:
                                cards = await surface.query_selector_all("li")
                                target = None
                                for card in cards:
                                    if clazz_id in await card.inner_text():
                                        target = card
                                        break
                                if target:
                                    activity_button = await target.query_selector('text="Activity List"')
                                    if activity_button:
                                        count_before = len(context.pages)
                                        await activity_button.click()
                                        await surface.wait_for_timeout(2000)
                                        detail = context.pages[-1] if len(context.pages) > count_before else surface
                                        detail_summary = await summarize_page(detail)
                                        detail_summary["source"] = {
                                            "menu": "班级活动详情",
                                            "href": detail.url,
                                        }
                                        result["surfaces"].append(detail_summary)
                                        if detail is not surface:
                                            await detail.close()
                        except Exception as exc:
                            result["surfaces"].append(
                                {"source": {"menu": title, "href": href}, "error": str(exc)}
                            )
                        finally:
                            await surface.close()
                except Exception as exc:
                    result["surfaces"].append({"source": {"menu": title}, "error": str(exc)})

            for candidate in candidates:
                href = candidate.get("href")
                if not href or href.startswith("javascript:") or href in seen:
                    continue
                seen.add(href)
                surface = await context.new_page()
                try:
                    await surface.goto(urljoin(course_page.url, href), wait_until="domcontentloaded", timeout=30000)
                    await surface.wait_for_timeout(1500)
                    summary = await summarize_page(surface)
                    summary["source"] = candidate
                    result["surfaces"].append(summary)
                except Exception as exc:
                    result["surfaces"].append({"source": candidate, "error": str(exc)})
                finally:
                    await surface.close()

            result["success"] = True
            return result
        except Exception as exc:
            result["error"] = f"DISCOVERY_ERROR: {exc}"
            return result
        finally:
            await browser.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="只读发现学习通教师创作功能页面")
    parser.add_argument("course_id")
    parser.add_argument("--cookie-file", default=str(Path.home() / ".chaoxing" / "cookies.json"))
    parser.add_argument("--save", help="将结果保存为 JSON")
    args = parser.parse_args()

    result = asyncio.run(inspect(args.course_id, Path(args.cookie_file)))
    output = json.dumps(result, ensure_ascii=False, indent=2)
    print(output)
    if args.save:
        Path(args.save).write_text(output, encoding="utf-8")
    raise SystemExit(0 if result["success"] else 1)


if __name__ == "__main__":
    main()
