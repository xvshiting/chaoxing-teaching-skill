#!/usr/bin/env python3
"""只读查询学习通班级活动。"""

import argparse
import asyncio
import json
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional


class ClassActivityManager:
    """通过教师课程页面读取班级活动，不执行活动状态修改。"""

    def __init__(self, cookie_file: Optional[str] = None):
        self.cookie_file = (
            Path(cookie_file)
            if cookie_file
            else Path.home() / ".chaoxing" / "cookies.json"
        )

    def load_cookies(self) -> Optional[List[Dict]]:
        if not self.cookie_file.exists():
            return None
        try:
            with self.cookie_file.open("r", encoding="utf-8") as handle:
                cookies = json.load(handle)
            return cookies if isinstance(cookies, list) else None
        except (OSError, json.JSONDecodeError):
            return None

    @staticmethod
    def _result(course_id: str, clazz_id: str) -> Dict:
        return {
            "success": False,
            "course_id": course_id,
            "clazz_id": clazz_id,
            "activities": [],
            "group_activities": [],
            "error": None,
            "timestamp": datetime.now().isoformat(),
        }

    @staticmethod
    def _parse_activity_text(text: str) -> Optional[Dict]:
        clean = text.strip()
        if not 10 < len(clean) < 1000:
            return None
        lines = [line.strip() for line in clean.splitlines() if line.strip()]
        if not lines or len(lines[0]) >= 100 or "结束时间" in lines[0]:
            return None

        title = lines[0]
        time_match = re.search(r"结束时间[：:]\s*(\d{1,2}-\d{1,2}\s+\d{1,2}:\d{2})", clean)
        end_time = time_match.group(1) if time_match else ""

        if "分组作业" in title:
            activity_type = "分组作业"
        elif "签到" in title:
            activity_type = "签到"
        elif "问卷" in title or "投票" in title:
            activity_type = "问卷/投票"
        else:
            activity_type = "其他"

        return {
            "title": title,
            "type": activity_type,
            "end_time": end_time,
            # 页面未提供可靠状态字段时不根据本地年份猜测。
            "status": "未知",
            "full_text": clean,
        }

    async def get_activity_list(
        self, course_id: str, clazz_id: str, headless: bool = True
    ) -> Dict:
        result = self._result(course_id, clazz_id)
        if not clazz_id:
            result["error"] = "INVALID_ARGUMENT: 缺少班级ID"
            return result

        cookies = self.load_cookies()
        if not cookies:
            result["error"] = "AUTH_REQUIRED: 未找到有效 Cookie，请先登录"
            return result

        try:
            from playwright.async_api import async_playwright, TimeoutError as PlaywrightTimeout
        except ImportError:
            result["error"] = "DEPENDENCY_MISSING: 请安装 playwright 和 Chromium"
            return result

        try:
            async with async_playwright() as playwright:
                browser = await playwright.chromium.launch(headless=headless)
                try:
                    context = await browser.new_context(viewport={"width": 1920, "height": 1080})
                    await context.add_cookies([
                        {
                            "name": cookie["name"],
                            "value": cookie["value"],
                            "domain": cookie.get("domain", ".chaoxing.com"),
                            "path": cookie.get("path", "/"),
                        }
                        for cookie in cookies
                        if cookie.get("name") and cookie.get("value")
                    ])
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

                    await course_link.click()
                    await page.wait_for_timeout(3000)
                    course_page = context.pages[-1]
                    activity_menu = await course_page.query_selector('a[title*="班级活动"]')
                    if not activity_menu:
                        result["error"] = "NOT_FOUND: 未找到班级活动菜单"
                        return result

                    await activity_menu.click()
                    await course_page.wait_for_timeout(3000)
                    iframe = await course_page.query_selector('iframe[id*="frame_content"]')
                    if not iframe:
                        result["error"] = "PARSE_ERROR: 未找到班级活动页面"
                        return result

                    iframe_src = await iframe.get_attribute("src")
                    if not iframe_src:
                        result["error"] = "PARSE_ERROR: 活动页面地址为空"
                        return result
                    if iframe_src.startswith("/"):
                        iframe_src = "https://mobilelearn.chaoxing.com" + iframe_src

                    activity_page = await context.new_page()
                    await activity_page.goto(iframe_src, wait_until="networkidle", timeout=30000)
                    target = None
                    for card in await activity_page.query_selector_all("li"):
                        if clazz_id in await card.inner_text():
                            target = card
                            break
                    if not target:
                        result["error"] = f"NOT_FOUND: 未找到班级 {clazz_id}"
                        return result

                    button = await target.query_selector('text="Activity List"')
                    if not button:
                        result["error"] = "PARSE_ERROR: 未找到活动列表入口"
                        return result
                    page_count = len(context.pages)
                    await button.click()
                    await activity_page.wait_for_timeout(3000)
                    if len(context.pages) <= page_count:
                        result["error"] = "PARSE_ERROR: 活动列表页面未打开"
                        return result

                    list_page = context.pages[-1]
                    await list_page.wait_for_load_state("networkidle", timeout=30000)
                    seen = set()
                    for item in await list_page.query_selector_all("li"):
                        activity = self._parse_activity_text(await item.inner_text())
                        if not activity:
                            continue
                        key = (activity["title"], activity["end_time"])
                        if key in seen:
                            continue
                        seen.add(key)
                        result["activities"].append(activity)
                        if activity["type"] == "分组作业":
                            result["group_activities"].append(activity)

                    result["success"] = True
                    return result
                finally:
                    await browser.close()
        except PlaywrightTimeout:
            result["error"] = "PARSE_ERROR: 页面加载超时"
        except Exception as exc:
            result["error"] = f"PARSE_ERROR: {exc}"
        return result


def main() -> None:
    parser = argparse.ArgumentParser(description="学习通班级活动只读查询工具")
    parser.add_argument("course_id", help="课程ID")
    parser.add_argument("--clazz-id", required=True, help="班级ID")
    parser.add_argument("--cookie-file", help="Cookie文件路径")
    parser.add_argument("--output", choices=["json", "table"], default="table")
    parser.add_argument("--save", help="保存 JSON 到指定文件")
    parser.add_argument("--no-headless", action="store_true", help="显示浏览器窗口")
    parser.add_argument("--group-only", action="store_true", help="只显示分组作业")
    args = parser.parse_args()

    result = asyncio.run(ClassActivityManager(args.cookie_file).get_activity_list(
        args.course_id, args.clazz_id, headless=not args.no_headless
    ))
    if args.output == "json":
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        activities = result["group_activities"] if args.group_only else result["activities"]
        for index, activity in enumerate(activities, 1):
            print(f"{index}. {activity['title']} [{activity['type']}] {activity['end_time']}")
        if result["error"]:
            print(f"错误: {result['error']}", file=sys.stderr)

    if args.save:
        with open(args.save, "w", encoding="utf-8") as handle:
            json.dump(result, handle, ensure_ascii=False, indent=2)
    raise SystemExit(0 if result["success"] else 1)


if __name__ == "__main__":
    main()
