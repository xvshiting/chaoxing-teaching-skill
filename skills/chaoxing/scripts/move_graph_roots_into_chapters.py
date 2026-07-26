#!/usr/bin/env python3
"""将算法分析与设计课程遗留的根级知识点归入对应章节。"""

import argparse
import asyncio
import json
from pathlib import Path

from manage_authoring import (
    graph_manage,
    graph_node_snapshot,
    load_cookies,
    open_course,
    open_menu,
)


MOVES = [
    ("26998014", "220926041", "算法的目标 → 第一章/算法概述"),
    ("28606356", "220926052", "容器 → 第二章/STL标准模板库"),
    ("27707636", "220926052", "STL → 第二章/STL标准模板库"),
    ("28753715", "220926063", "递归算法适用的问题特征 → 第三章/递归算法的应用"),
    ("30386123", "220926091", "蛮力法的应用 → 第五章/蛮力法应用实例"),
    ("30386122", "220926091", "全排列 → 第五章/蛮力法应用实例"),
    ("30386121", "220926091", "背包问题 → 第五章/蛮力法应用实例"),
    ("30386120", "220926086", "增量蛮力法 → 第五章/蛮力法基础"),
    ("30386119", "220926091", "幂集 → 第五章/蛮力法应用实例"),
    ("29521293", "220926188", "归并排序 → 第十二章/高级排序算法"),
    ("29521292", "220926197", "稳定性 → 第十二章/排序算法比较"),
    ("29521291", "220926188", "快速排序 → 第十二章/高级排序算法"),
    ("30386124", "220926202", "NP完全问题 → 第十三章/NP理论"),
]


async def run(course_id: str, cookie_file: Path, execute: bool, token: str):
    from playwright.async_api import async_playwright

    if execute and token != f"WRITE:{course_id}:course-graph-manage":
        raise RuntimeError("CONFIRMATION_REQUIRED: 确认令牌不匹配")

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
            else:
                raise RuntimeError("PARSE_ERROR: 未读取到课程图谱节点")

            plan = []
            for node_id, target_id, reason in MOVES:
                source = await graph_node_snapshot(page, node_id)
                target = await graph_node_snapshot(page, target_id)
                plan.append(
                    {
                        "node": source,
                        "target": target,
                        "reason": reason,
                        "already_done": source["parent_id"] == target_id,
                    }
                )
            if not execute:
                return {"success": True, "executed": False, "plan": plan}

            results = []
            for node_id, target_id, reason in MOVES:
                before = await graph_node_snapshot(page, node_id)
                if before["parent_id"] == target_id:
                    results.append({"reason": reason, "skipped": True})
                    continue
                result = await graph_manage(
                    page,
                    {
                        "action": "move-node",
                        "node_id": node_id,
                        "target_id": target_id,
                        "mode": "child",
                    },
                    submit=True,
                )
                after = await graph_node_snapshot(page, node_id)
                if after["parent_id"] != target_id:
                    raise RuntimeError(
                        f"VERIFY_FAILED: {node_id} 父节点应为 {target_id}，"
                        f"实际为 {after['parent_id']}"
                    )
                results.append(
                    {
                        "reason": reason,
                        "before_parent": before["parent_id"],
                        "after_parent": after["parent_id"],
                        "result": result,
                    }
                )

            root_ids = await page.locator(
                'li.topicList[data-id][parentid="0"]'
            ).evaluate_all("els => els.map(el => el.getAttribute('data-id'))")
            remaining = [node_id for node_id, _, _ in MOVES if node_id in root_ids]
            if remaining:
                raise RuntimeError(
                    f"VERIFY_FAILED: 仍有计划节点位于根层级 {remaining}"
                )
            return {
                "success": True,
                "executed": True,
                "moved_count": sum(not item.get("skipped", False) for item in results),
                "remaining_planned_roots": remaining,
                "results": results,
            }
        finally:
            await browser.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("course_id")
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--confirm-token", default="")
    parser.add_argument(
        "--cookie-file", default=str(Path.home() / ".chaoxing" / "cookies.json")
    )
    args = parser.parse_args()
    try:
        output = asyncio.run(
            run(
                args.course_id,
                Path(args.cookie_file),
                args.execute,
                args.confirm_token,
            )
        )
    except Exception as exc:
        output = {"success": False, "course_id": args.course_id, "error": str(exc)}
    print(json.dumps(output, ensure_ascii=False, indent=2))
    raise SystemExit(0 if output["success"] else 1)


if __name__ == "__main__":
    main()
