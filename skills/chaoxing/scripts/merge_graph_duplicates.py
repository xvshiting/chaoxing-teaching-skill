#!/usr/bin/env python3
"""合并课程图谱重名节点：保留资源节点、迁入章节、删除空副本。"""

import argparse
import asyncio
import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List

from manage_authoring import (
    graph_manage,
    graph_node,
    graph_node_snapshot,
    load_cookies,
    open_course,
    open_menu,
)


PREFERRED_PARENT = {
    "快速排序": "220926188",
    "归并排序": "220926188",
    "冒泡排序": "220926184",
    "选择排序": "220926184",
    "二分查找": "220926174",
}


async def list_nodes(page) -> List[Dict[str, Any]]:
    return await page.locator("li.topicList[data-id]").evaluate_all(
        """els => els.map(el => ({
            id: el.getAttribute("data-id") || "",
            name: (el.querySelector(".tree_text[id^=listtopicname_]")?.innerText || "")
                .replace(/\\s+/g, " ").trim(),
            parent_id: el.getAttribute("parentid") || "",
            level: Number(el.getAttribute("level") || 0)
        })).filter(x => x.id && x.name)"""
    )


async def resource_counts(page, node_id: str) -> Dict[str, int]:
    node = graph_node(page, node_id)
    detail = node.locator("a.topicdetails").first
    if await detail.count() != 1:
        raise RuntimeError(f"PARSE_ERROR: 节点 {node_id} 无详情入口")
    await detail.evaluate("el => el.click()")
    topic_id = page.locator(".topicDetailsStatisPop #statisTopicId")
    for _ in range(30):
        if await topic_id.count() == 1 and await topic_id.input_value() == node_id:
            break
        await page.wait_for_timeout(200)
    else:
        raise RuntimeError(f"VERIFY_FAILED: 详情面板未切换到节点 {node_id}")
    # 节点 ID 会早于统计数据刷新。等待统计文本连续三次相同，避免把上一
    # 个节点的关联数误判给当前节点。
    panel = page.locator(".topicDetailsStatisPop .xdcDashboard__info")
    await page.wait_for_timeout(1500)
    stable_value = None
    stable_rounds = 0
    for _ in range(20):
        text = " ".join((await panel.inner_text()).split())
        questions = re.findall(r"关联试题数[：:]\s*(\d+)", text)
        resources = re.findall(r"关联学习资源数[：:]\s*(\d+)", text)
        if questions and resources:
            value = {
                "questions": int(questions[-1]),
                "resources": int(resources[-1]),
            }
            if value == stable_value:
                stable_rounds += 1
            else:
                stable_value = value
                stable_rounds = 1
            if stable_rounds >= 3:
                return value
        await page.wait_for_timeout(300)
    raise RuntimeError(f"PARSE_ERROR: 节点 {node_id} 关联数未稳定")


async def delete_empty_node(page, node_id: str) -> Dict[str, Any]:
    before = await graph_node_snapshot(page, node_id)
    counts = await resource_counts(page, node_id)
    if counts["questions"] or counts["resources"]:
        raise RuntimeError(
            f"SAFETY_STOP: 节点 {node_id} 仍有关联内容 {counts}，拒绝删除"
        )
    children = page.locator(f'li.topicList[parentid="{node_id}"]')
    if await children.count():
        child_ids = await children.evaluate_all(
            "els => els.map(el => el.getAttribute('data-id'))"
        )
        raise RuntimeError(
            f"SAFETY_STOP: 节点 {node_id} 仍有子节点 {child_ids}，拒绝删除"
        )
    trigger = graph_node(page, node_id).locator("a.tree_dele").first
    if await trigger.count() != 1:
        raise RuntimeError(f"PARSE_ERROR: 节点 {node_id} 删除入口不唯一")
    await trigger.evaluate("el => el.click()")
    confirm = page.locator(".popDleShowHide:visible a.jb_btn").first
    if await confirm.count() != 1:
        raise RuntimeError(f"PARSE_ERROR: 节点 {node_id} 删除确认按钮不唯一")
    await confirm.evaluate("el => el.click()")
    for _ in range(20):
        if await graph_node(page, node_id).count() == 0:
            return {"node": before, "counts": counts, "verified": True}
        await page.wait_for_timeout(300)
    raise RuntimeError(f"VERIFY_FAILED: 节点 {node_id} 删除后仍存在")


async def build_plan(page) -> Dict[str, Any]:
    rows = await list_nodes(page)
    by_name: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    by_id = {row["id"]: row for row in rows}
    for row in rows:
        by_name[row["name"]].append(row)
    groups = {name: group for name, group in by_name.items() if len(group) > 1}

    counts: Dict[str, Dict[str, int]] = {}
    for group in groups.values():
        for row in group:
            counts[row["id"]] = await resource_counts(page, row["id"])

    keepers: Dict[str, str] = {}
    protected_duplicates: Dict[str, List[str]] = {}
    for name, group in groups.items():
        content_nodes = [
            row
            for row in group
            if counts[row["id"]]["questions"] or counts[row["id"]]["resources"]
        ]
        if content_nodes:
            # 旧图谱节点的 ID 通常更小，也是实际承载资源的节点。即使多个
            # 重名节点都有关联内容，也只选择一个作为结构调整的保留节点，
            # 其余有内容的节点进入保护列表，绝不删除。
            keeper = min(content_nodes, key=lambda row: int(row["id"]))
            if len(content_nodes) > 1:
                protected_duplicates[name] = [
                    row["id"] for row in content_nodes if row["id"] != keeper["id"]
                ]
        elif name in PREFERRED_PARENT:
            keeper = next(
                (
                    row
                    for row in group
                    if row["parent_id"] == PREFERRED_PARENT[name]
                ),
                max(group, key=lambda row: (row["parent_id"] != "0", row["level"])),
            )
        else:
            keeper = max(group, key=lambda row: (row["parent_id"] != "0", row["level"]))
        keepers[name] = keeper["id"]

    delete_to_keeper = {
        row["id"]: keepers[name]
        for name, group in groups.items()
        for row in group
        if row["id"] != keepers[name]
        and counts[row["id"]]["questions"] == 0
        and counts[row["id"]]["resources"] == 0
    }

    moves = []
    for name, group in groups.items():
        keeper_id = keepers[name]
        keeper = by_id[keeper_id]
        if name in PREFERRED_PARENT:
            desired_parent = PREFERRED_PARENT[name]
        else:
            hierarchical = sorted(
                (row for row in group if row["parent_id"] != "0"),
                key=lambda row: (-row["level"], row["id"]),
            )
            desired_parent = hierarchical[0]["parent_id"] if hierarchical else "0"
        desired_parent = delete_to_keeper.get(desired_parent, desired_parent)
        if desired_parent != "0" and keeper["parent_id"] != desired_parent:
            moves.append(
                {
                    "node_id": keeper_id,
                    "target_id": desired_parent,
                    "reason": f"将“{name}”保留节点迁入章节",
                }
            )

    # 删除父节点前，把不属于待删除集合的直接子节点转移给对应保留节点。
    for delete_id, keeper_id in delete_to_keeper.items():
        for child in rows:
            if child["parent_id"] == delete_id and child["id"] not in delete_to_keeper:
                if child["id"] != keeper_id:
                    moves.insert(
                        0,
                        {
                            "node_id": child["id"],
                            "target_id": keeper_id,
                            "reason": f"删除 {delete_id} 前保留其子节点",
                        },
                    )

    # 去重且避免把节点移动到自己。
    unique_moves = []
    seen = set()
    for move in moves:
        key = (move["node_id"], move["target_id"])
        if move["node_id"] != move["target_id"] and key not in seen:
            seen.add(key)
            unique_moves.append(move)
    return {
        "node_count": len(rows),
        "duplicate_groups": len(groups),
        "keepers": keepers,
        "counts": counts,
        "protected_duplicates": protected_duplicates,
        "moves": unique_moves,
        # 先删最深层副本，避免父节点删除弹窗连带删除仍待独立校验的子节点。
        "delete_ids": sorted(
            delete_to_keeper,
            key=lambda node_id: by_id[node_id]["level"],
            reverse=True,
        ),
    }


async def run(
    course_id: str, cookie_file: Path, execute: bool, confirm_token: str
) -> Dict[str, Any]:
    from playwright.async_api import async_playwright

    if execute and confirm_token != f"WRITE:{course_id}:merge-graph-duplicates":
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
            plan = await build_plan(page)
            if not execute:
                return {"success": True, "executed": False, "plan": plan}
            if plan["protected_duplicates"]:
                raise RuntimeError(
                    "SAFETY_STOP: 以下重名节点均有关联内容，无法在不迁移资源的"
                    f"前提下删除 {plan['protected_duplicates']}"
                )

            moved, deleted = [], []
            child_moves = [
                move for move in plan["moves"] if move["reason"].startswith("删除 ")
            ]
            keeper_moves = [
                move for move in plan["moves"] if not move["reason"].startswith("删除 ")
            ]
            for move in child_moves:
                current = await graph_node_snapshot(page, move["node_id"])
                if current["parent_id"] == move["target_id"]:
                    continue
                result = await graph_manage(
                    page,
                    {
                        "action": "move-node",
                        "node_id": move["node_id"],
                        "target_id": move["target_id"],
                        "mode": "child",
                    },
                    submit=True,
                )
                moved.append({"request": move, "result": result})
            for node_id in plan["delete_ids"]:
                deleted.append(await delete_empty_node(page, node_id))
            for move in keeper_moves:
                current = await graph_node_snapshot(page, move["node_id"])
                if current["parent_id"] == move["target_id"]:
                    continue
                result = await graph_manage(
                    page,
                    {
                        "action": "move-node",
                        "node_id": move["node_id"],
                        "target_id": move["target_id"],
                        "mode": "child",
                    },
                    submit=True,
                )
                moved.append({"request": move, "result": result})

            remaining = await list_nodes(page)
            remaining_groups: Dict[str, int] = defaultdict(int)
            for row in remaining:
                remaining_groups[row["name"]] += 1
            duplicates = {
                name: count for name, count in remaining_groups.items() if count > 1
            }
            if duplicates:
                raise RuntimeError(f"VERIFY_FAILED: 合并后仍有重名节点 {duplicates}")
            return {
                "success": True,
                "executed": True,
                "moved_count": len(moved),
                "deleted_count": len(deleted),
                "remaining_node_count": len(remaining),
                "remaining_duplicates": duplicates,
            }
        finally:
            await browser.close()


def main() -> None:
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
