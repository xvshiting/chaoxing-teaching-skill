#!/usr/bin/env python3
"""学习通教师端内容创作：题目、导入、随堂测试、试卷和知识图谱。"""

import argparse
import asyncio
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import urljoin


OPERATIONS = {
    "question-create": {"menu": "题库", "entry": "创建题目", "kind": "form"},
    "question-import": {"menu": "题库", "entry": "批量导入", "kind": "upload"},
    "quiz-create": {"menu": "班级活动", "entry": "随堂测试", "kind": "activity"},
    "paper-create": {"menu": "考试", "entry": "试卷库", "kind": "paper"},
    "graph-manage": {"menu": "课程图谱", "entry": None, "kind": "graph"},
    "graph-import": {"menu": "课程图谱", "entry": "批量导入", "kind": "upload"},
    "course-graph-manage": {"menu": "课程图谱", "entry": None, "kind": "graph"},
    "course-graph-import": {"menu": "课程图谱", "entry": "批量导入", "kind": "upload"},
    "chapter-create": {"menu": "章节", "entry": "添加", "kind": "form"},
    "discussion-create": {"menu": "讨论", "entry": "新建话题", "kind": "form"},
}

QUESTION_TYPES = {
    "single": "单选题",
    "multiple": "多选题",
    "true-false": "判断题",
    "fill": "填空题",
    "short-answer": "简答题",
}


def result(operation: str, course_id: str) -> Dict[str, Any]:
    return {
        "success": False,
        "operation": operation,
        "course_id": course_id,
        "phase": "validate",
        "plan": [],
        "data": {},
        "error": None,
        "warnings": [],
        "timestamp": datetime.now().isoformat(),
    }


def read_json(path: Optional[str]) -> Dict[str, Any]:
    if not path:
        return {}
    with Path(path).open("r", encoding="utf-8") as handle:
        value = json.load(handle)
    if not isinstance(value, dict):
        raise ValueError("规格文件顶层必须是 JSON 对象")
    return value


def require_text(spec: Dict[str, Any], key: str) -> str:
    value = spec.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"缺少非空字符串字段: {key}")
    return value.strip()


def validate_question(question: Dict[str, Any]) -> None:
    qtype = require_text(question, "type")
    if qtype not in QUESTION_TYPES:
        raise ValueError(f"不支持的题型: {qtype}")
    require_text(question, "content")
    if qtype in {"single", "multiple"}:
        options = question.get("options")
        if not isinstance(options, list) or len(options) < 2:
            raise ValueError("选择题 options 至少需要两个选项")
        if not all(isinstance(item, str) and item.strip() for item in options):
            raise ValueError("options 必须全部为非空字符串")
    if qtype != "short-answer" and question.get("answer") in (None, "", []):
        raise ValueError("客观题必须提供 answer")
    difficulty = question.get("difficulty", 0.5)
    if not isinstance(difficulty, (int, float)) or not 0 <= difficulty <= 1:
        raise ValueError("difficulty 必须在 0 到 1 之间")


def validate_spec(operation: str, spec: Dict[str, Any], upload_file: Optional[str]) -> List[str]:
    warnings: List[str] = []
    if operation in {"question-import", "graph-import", "course-graph-import"}:
        if not upload_file:
            raise ValueError("导入操作必须提供 --file")
        path = Path(upload_file)
        if not path.is_file():
            raise ValueError(f"导入文件不存在: {path}")
        allowed = (
            {".xls", ".xlsx", ".xmind"}
            if operation in {"graph-import", "course-graph-import"}
            else {".doc", ".docx", ".xls", ".xlsx", ".zip"}
        )
        if path.suffix.lower() not in allowed:
            raise ValueError(f"该操作仅允许: {', '.join(sorted(allowed))}")
    elif operation == "question-create":
        validate_question(spec)
        if spec.get("knowledge_points"):
            warnings.append(
                "knowledge_points 已校验但当前不会自动关联；平台知识点选择缺少稳定 ID，"
                "为避免误关联，需在保存后人工关联"
            )
    elif operation == "quiz-create":
        require_text(spec, "title")
        require_text(spec, "clazz_id")
        questions = spec.get("questions", [])
        question_ids = spec.get("question_ids", [])
        if not questions and not question_ids:
            raise ValueError("随堂测试必须提供 questions 或 question_ids")
        for question in questions:
            if not isinstance(question, dict):
                raise ValueError("questions 中每项必须是对象")
            validate_question(question)
        duration = spec.get("duration_minutes", 10)
        if not isinstance(duration, int) or not 1 <= duration <= 180:
            raise ValueError("duration_minutes 必须为 1 到 180 的整数")
    elif operation == "paper-create":
        require_text(spec, "title")
        questions = spec.get("questions", [])
        question_ids = spec.get("question_ids", [])
        if not questions and not question_ids:
            raise ValueError("试卷必须提供 questions 或 question_ids")
        for question in questions:
            validate_question(question)
        total = sum(float(question.get("score", 0)) for question in questions)
        if questions and total <= 0:
            raise ValueError("试卷题目必须提供正数 score")
    elif operation in {"graph-manage", "course-graph-manage"}:
        action = require_text(spec, "action")
        if action not in {
            "list", "create-node", "update-node", "move-node",
            "set-relation", "link-nodes"
        }:
            raise ValueError(f"不支持的图谱操作: {action}")
        if action in {"create-node", "update-node"}:
            require_text(spec, "name")
        if action == "update-node":
            require_text(spec, "node_id")
        if action == "move-node":
            require_text(spec, "node_id")
            require_text(spec, "target_id")
            if spec.get("mode") not in {"child", "sibling"}:
                raise ValueError("move-node mode 必须是 child 或 sibling")
            if spec["node_id"] == spec["target_id"]:
                raise ValueError("node_id 与 target_id 不能相同")
        if action in {"set-relation", "link-nodes"}:
            require_text(spec, "source_id")
            require_text(spec, "target_id")
            relation = spec.get("relation", "related")
            if relation not in {"related", "prerequisite", "postrequisite"}:
                raise ValueError(
                    "relation 必须是 related、prerequisite 或 postrequisite"
                )
            if spec["source_id"] == spec["target_id"]:
                raise ValueError("source_id 与 target_id 不能相同")
    elif operation == "chapter-create":
        require_text(spec, "title")
        parent_id = spec.get("parent_id")
        if parent_id is not None and not isinstance(parent_id, str):
            raise ValueError("parent_id 必须是字符串")
    elif operation == "discussion-create":
        require_text(spec, "title")
        require_text(spec, "content")
    return warnings


def load_cookies(path: Path) -> List[Dict[str, str]]:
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


async def unique_text(page, text: str):
    locator = page.get_by_text(text, exact=True)
    count = 0
    for _ in range(10):
        count = await locator.count()
        if count == 1:
            return locator
        await page.wait_for_timeout(500)
    raise RuntimeError(f"PARSE_ERROR: “{text}”入口数量为 {count}")


async def selected_page(context, before: int, fallback):
    await fallback.wait_for_timeout(800)
    return context.pages[-1] if len(context.pages) > before else fallback


async def open_course(context, course_id: str):
    page = await context.new_page()
    await page.goto(
        "https://mooc1-1.chaoxing.com/mooc-ans/visit/courselistdata",
        wait_until="networkidle",
        timeout=30000,
    )
    link = await page.query_selector(
        f'a[href*="coursecontroller/isNewCourse"][href*="{course_id}"]'
    )
    if not link:
        raise RuntimeError(f"NOT_FOUND: 未找到课程 {course_id}")
    before = len(context.pages)
    await link.click()
    course = await selected_page(context, before, page)
    await course.wait_for_load_state("domcontentloaded", timeout=30000)
    await course.wait_for_timeout(1800)
    return course


async def open_menu(course, context, title: str):
    candidates = []
    for _ in range(4):
        candidates = await course.query_selector_all("a[title]")
        available = [
            (await candidate.get_attribute("title") or "").replace("\u200b", "")
            for candidate in candidates
        ]
        if title in available:
            break
        await course.wait_for_timeout(1000)
    target = None
    normalized = title.replace("班级活动", "")
    for candidate in candidates:
        value = (await candidate.get_attribute("title") or "").replace("\u200b", "")
        if value == title or (normalized == "" and value == "班级活动"):
            target = candidate
            break
    if not target:
        raise RuntimeError(f"NOT_FOUND: 当前课程没有“{title}”菜单")
    before = len(context.pages)
    await target.click()
    opened = await selected_page(context, before, course)
    if opened is not course:
        await opened.wait_for_load_state("domcontentloaded", timeout=30000)
        return opened
    frames = await course.query_selector_all("iframe[src]")
    if not frames:
        raise RuntimeError(f"PARSE_ERROR: “{title}”菜单没有页面")
    src = await frames[-1].get_attribute("src")
    src = urljoin(course.url, src)
    page = await context.new_page()
    await page.goto(src, wait_until="domcontentloaded", timeout=30000)
    return page


async def fill_first(page, selectors: List[str], value: str) -> bool:
    for selector in selectors:
        locator = page.locator(selector)
        if await locator.count() == 1 and await locator.is_visible():
            await locator.fill(value)
            return True
    return False


async def fill_ueditor(page, iframe_id: str, textarea_id: str, value: str) -> bool:
    """填写 UEditor，并同步其隐藏 textarea，兼容学习通创建题目页。"""
    frame = page.frame_locator(f"iframe#{iframe_id}")
    body = frame.locator("body.view")
    if await body.count() == 1:
        # 选项 UEditor 的 iframe 在部分主题下尺寸为 0，但仍是实际数据源。
        # 直接更新编辑文档可避免 Playwright 对“可见”的误判。
        await body.evaluate(
            """(el, text) => {
                el.textContent = text;
                el.dispatchEvent(new InputEvent("input", {
                    bubbles: true, inputType: "insertText", data: text
                }));
                el.dispatchEvent(new Event("change", {bubbles: true}));
            }""",
            value,
        )
        await page.locator(f"#{textarea_id}").evaluate(
            """(el, text) => {
                el.value = text;
                el.dispatchEvent(new Event("input", {bubbles: true}));
                el.dispatchEvent(new Event("change", {bubbles: true}));
            }""",
            value,
        )
        return True
    return False


async def set_input_value(page, selector: str, value: str) -> bool:
    locator = page.locator(selector)
    if await locator.count() != 1:
        return False
    await locator.evaluate(
        """(el, text) => {
            el.value = text;
            el.dispatchEvent(new Event("input", {bubbles: true}));
            el.dispatchEvent(new Event("change", {bubbles: true}));
        }""",
        value,
    )
    return True


async def click_submit(page) -> str:
    for text in ("保存", "确定", "完成", "创建", "开始导入", "确认导入"):
        locator = page.get_by_text(text, exact=True)
        if await locator.count() == 1 and await locator.is_visible():
            await locator.click()
            return text
    raise RuntimeError("PARSE_ERROR: 未找到唯一的提交按钮")


async def verify_success(page) -> bool:
    await page.wait_for_timeout(1000)
    content = await page.locator("body").inner_text()
    return any(token in content for token in ("成功", "已保存", "创建完成", "导入完成"))


async def upload_operation(page, context, entry: str, upload_file: str) -> Dict[str, Any]:
    trigger = await unique_text(page, entry)
    before = len(context.pages)
    await trigger.click()
    editor = await selected_page(context, before, page)
    inputs = editor.locator('input[type="file"]')
    count = await inputs.count()
    if count != 1:
        raise RuntimeError(f"PARSE_ERROR: 文件上传控件数量为 {count}")
    await inputs.set_input_files(str(Path(upload_file).resolve()))
    submitted_by = await click_submit(editor)
    if not await verify_success(editor):
        raise RuntimeError("VERIFY_FAILED: 页面未出现导入成功信号")
    return {"submitted_by": submitted_by, "file_name": Path(upload_file).name}


async def question_create(
    page, context, spec: Dict[str, Any], submit: bool = True
) -> Dict[str, Any]:
    before = len(context.pages)
    await (await unique_text(page, "创建题目")).click()
    await page.wait_for_timeout(300)
    manual = page.get_by_text("手动创建", exact=True)
    if await manual.count() == 1 and await manual.is_visible():
        # 下拉菜单有收起动画，常被题库导航层短暂遮挡。
        await manual.click(force=True)
    editor = await selected_page(context, before, page)
    await editor.wait_for_load_state("domcontentloaded", timeout=30000)
    await editor.wait_for_timeout(800)

    type_label = QUESTION_TYPES[spec["type"]]
    if spec["type"] != "single":
        type_choice = editor.get_by_text(type_label, exact=True)
        if await type_choice.count() != 1:
            raise RuntimeError(f"PARSE_ERROR: 未找到唯一题型“{type_label}”")
        await type_choice.click()
        await editor.wait_for_timeout(500)

    content_ok = await fill_ueditor(editor, "ueditor_0", "content", spec["content"])
    if not content_ok:
        raise RuntimeError("PARSE_ERROR: 未找到题干编辑器")

    option_letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    for index, option in enumerate(spec.get("options", [])):
        letter = option_letters[index]
        if not await fill_ueditor(
            editor, f"ueditor_{index + 2}", f"answer{letter}", option
        ):
            raise RuntimeError(f"PARSE_ERROR: 未找到选项 {letter} 编辑器")

    answer = spec.get("answer")
    if spec["type"] in {"single", "multiple"}:
        answers = [answer] if isinstance(answer, str) else list(answer)
        for item in answers:
            letter = str(item).strip().upper()
            if letter not in option_letters[: len(spec.get("options", []))]:
                raise RuntimeError(f"INVALID_ARGUMENT: 无效选项答案 {item}")
            controls = editor.locator('input[name="defAnswer"]')
            target = controls.nth(option_letters.index(letter))
            if await target.count() != 1:
                raise RuntimeError(f"PARSE_ERROR: 未找到答案选项 {letter}")
            await target.evaluate(
                """el => {
                    el.checked = true;
                    el.dispatchEvent(new Event("input", {bubbles: true}));
                    el.dispatchEvent(new Event("change", {bubbles: true}));
                }"""
            )
    elif isinstance(answer, str):
        await set_input_value(editor, "#answerForTF", answer)

    if spec.get("analysis"):
        if not await fill_ueditor(
            editor, "ueditor_1", "answerAnalysis", str(spec["analysis"])
        ):
            raise RuntimeError("PARSE_ERROR: 未找到答案解析编辑器")

    difficulty = str(spec.get("difficulty", 0.5))
    await set_input_value(editor, "#difficulty", difficulty)
    await set_input_value(editor, "#easy", difficulty)

    prepared = {
        "type": spec["type"],
        "content": await editor.locator("#content").input_value(),
        "options": [
            await editor.locator(f"#answer{option_letters[index]}").input_value()
            for index in range(len(spec.get("options", [])))
        ],
        "answer": answer,
        "analysis": (
            await editor.locator("#answerAnalysis").input_value()
            if spec.get("analysis")
            else ""
        ),
        "difficulty": await editor.locator("#difficulty").input_value(),
    }
    if not submit:
        return {"prepared": True, "submitted": False, **prepared}

    submitted_by = await click_submit(editor)
    if not await verify_success(editor):
        raise RuntimeError("VERIFY_FAILED: 未验证到题目创建成功")
    return {"submitted_by": submitted_by, "submitted": True, **prepared}


async def paper_create(page, context, spec: Dict[str, Any]) -> Dict[str, Any]:
    library = await unique_text(page, "试卷库")
    before = len(context.pages)
    await library.click()
    paper_page = await selected_page(context, before, page)
    for label in ("新建试卷", "创建试卷"):
        locator = paper_page.get_by_text(label, exact=True)
        if await locator.count() == 1:
            before = len(context.pages)
            await locator.click()
            paper_page = await selected_page(context, before, paper_page)
            break
    else:
        raise RuntimeError("PARSE_ERROR: 未找到新建试卷入口")
    if not await fill_first(
        paper_page,
        ['input[placeholder*="试卷"]', 'input[name*="title"]', 'input[name*="name"]'],
        spec["title"],
    ):
        raise RuntimeError("PARSE_ERROR: 未找到试卷名称输入框")
    # 题目选择依赖平台题库 ID；内联题目应先通过 question-create 创建。
    ids = [str(item) for item in spec.get("question_ids", [])]
    if not ids:
        raise RuntimeError("INVALID_ARGUMENT: 实际创建试卷必须提供 question_ids")
    chosen = 0
    for qid in ids:
        checkbox = paper_page.locator(f'input[type="checkbox"][value="{qid}"]')
        if await checkbox.count() == 1:
            await checkbox.check()
            chosen += 1
    if chosen != len(ids):
        raise RuntimeError(f"NOT_FOUND: 仅找到 {chosen}/{len(ids)} 道题")
    submitted_by = await click_submit(paper_page)
    if not await verify_success(paper_page):
        raise RuntimeError("VERIFY_FAILED: 未验证到试卷创建成功")
    return {"submitted_by": submitted_by, "question_count": chosen}


async def quiz_create(page, context, spec: Dict[str, Any]) -> Dict[str, Any]:
    clazz_id = spec["clazz_id"]
    candidates = page.locator(
        f'a[href*="{clazz_id}"], [data-clazzid="{clazz_id}"], [data-id="{clazz_id}"]'
    )
    count = await candidates.count()
    if count != 1:
        # 某些版本把班级 ID 放在 onclick 中。
        candidates = page.locator(f'[onclick*="{clazz_id}"]')
        count = await candidates.count()
    if count != 1:
        raise RuntimeError(f"NOT_FOUND: 班级活动入口数量为 {count}")
    before = len(context.pages)
    await candidates.click()
    activity_page = await selected_page(context, before, page)

    create = None
    for text in ("创建活动", "Create Activity", "发起活动"):
        locator = activity_page.get_by_text(text, exact=True)
        if await locator.count() == 1:
            create = locator
            break
    if create is None:
        raise RuntimeError("PARSE_ERROR: 未找到创建活动入口")
    await create.click()
    for text in ("随堂测试", "随堂练习", "测验"):
        locator = activity_page.get_by_text(text, exact=True)
        if await locator.count() == 1:
            await locator.click()
            break
    else:
        raise RuntimeError("PARSE_ERROR: 未找到随堂测试类型")

    if not await fill_first(
        activity_page,
        ['input[placeholder*="标题"]', 'input[name*="title"]', 'input[type="text"]'],
        spec["title"],
    ):
        raise RuntimeError("PARSE_ERROR: 未找到随堂测试标题输入框")
    duration = str(spec.get("duration_minutes", 10))
    await fill_first(
        activity_page,
        ['input[name*="duration"]', 'input[placeholder*="时长"]', 'input[type="number"]'],
        duration,
    )
    ids = [str(item) for item in spec.get("question_ids", [])]
    if not ids:
        raise RuntimeError("INVALID_ARGUMENT: 实际创建随堂测试必须提供 question_ids")
    chosen = 0
    for qid in ids:
        checkbox = activity_page.locator(f'input[type="checkbox"][value="{qid}"]')
        if await checkbox.count() == 1:
            await checkbox.check()
            chosen += 1
    if chosen != len(ids):
        raise RuntimeError(f"NOT_FOUND: 仅找到 {chosen}/{len(ids)} 道题")
    submitted_by = await click_submit(activity_page)
    if not await verify_success(activity_page):
        raise RuntimeError("VERIFY_FAILED: 未验证到随堂测试创建成功")
    return {"submitted_by": submitted_by, "question_count": chosen}


def graph_node(page, node_id: str):
    return page.locator(f'li.topicList[data-id="{node_id}"]')


async def graph_node_snapshot(page, node_id: str) -> Dict[str, Any]:
    node = graph_node(page, node_id)
    count = 0
    for _ in range(20):
        count = await node.count()
        if count == 1:
            break
        await page.wait_for_timeout(500)
    if count != 1:
        raise RuntimeError(f"NOT_FOUND: 知识点 {node_id} 数量为 {count}")
    return await node.evaluate(
        """el => ({
            id: el.getAttribute("data-id") || "",
            name: (el.querySelector(".tree_text[id^=listtopicname_]")?.innerText || "").trim(),
            parent_id: el.getAttribute("parentid") || "",
            level: Number(el.getAttribute("level") || 0)
        })"""
    )


async def graph_list(page) -> List[Dict[str, Any]]:
    return await page.locator("li.topicList[data-id]").evaluate_all(
        """els => els.map(el => ({
            id: el.getAttribute("data-id") || "",
            name: (el.querySelector(".tree_text[id^=listtopicname_]")?.innerText || "").trim(),
            parent_id: el.getAttribute("parentid") || "",
            level: Number(el.getAttribute("level") || 0)
        })).filter(x => x.id && x.name)"""
    )


async def graph_manage(
    page, spec: Dict[str, Any], submit: bool = True
) -> Dict[str, Any]:
    action = spec["action"]
    await page.wait_for_timeout(1500)
    if action == "list":
        nodes = await graph_list(page)
        return {"nodes": nodes}
    if action == "create-node":
        await (await unique_text(page, "添加知识点")).click()
        if not await fill_first(
            page,
            ['input[placeholder*="知识点"]', 'input[name*="name"]', 'input[type="text"]'],
            spec["name"],
        ):
            raise RuntimeError("PARSE_ERROR: 未找到知识点名称输入框")
        if not submit:
            return {
                "prepared": True,
                "submitted": False,
                "action": action,
                "name": spec["name"],
            }
    elif action == "move-node":
        source = await graph_node_snapshot(page, spec["node_id"])
        target = await graph_node_snapshot(page, spec["target_id"])
        expected_parent = (
            target["id"] if spec["mode"] == "child" else target["parent_id"]
        )
        expected_level = target["level"] + (1 if spec["mode"] == "child" else 0)
        prepared = {
            "action": action,
            "source": source,
            "target": target,
            "mode": spec["mode"],
            "expected_parent_id": expected_parent,
            "expected_level": expected_level,
        }
        if submit:
            batch_move_type = "2" if spec["mode"] == "child" else "1"
            course_id = await page.locator("#courseid").input_value()
            cpi = await page.locator("#cpi").input_value()
            response = await page.context.request.get(
                urljoin(page.url, "/mooc2-ans/questionBankTopic/batchtopicsort"),
                params={
                    "courseid": course_id,
                    "cpi": cpi,
                    "batchMoveTopicIds": spec["node_id"],
                    "batchMoveType": batch_move_type,
                    "batchMoveOldTopicId": spec["target_id"],
                },
            )
            if not response.ok:
                raise RuntimeError(f"WRITE_FAILED: 移动接口 HTTP {response.status}")
            payload = await response.json()
            if not payload.get("status"):
                raise RuntimeError(f"WRITE_FAILED: 移动接口返回 {payload}")
            await page.reload(wait_until="domcontentloaded")
            await page.wait_for_timeout(1500)
            actual = await graph_node_snapshot(page, spec["node_id"])
            if (
                actual["parent_id"] != expected_parent
                or actual["level"] != expected_level
            ):
                raise RuntimeError(
                    f"VERIFY_FAILED: 预期 parent={expected_parent}, level={expected_level}，"
                    f"实际 parent={actual['parent_id']}, level={actual['level']}"
                )
            return {"submitted": True, "verified": True, "node": actual, **prepared}
        await graph_node(page, spec["node_id"]).locator(".tree_entry").first.evaluate(
            """el => {
                el.dispatchEvent(new MouseEvent("mouseover", {bubbles: true}));
                el.dispatchEvent(new MouseEvent("mouseenter", {bubbles: true}));
            }"""
        )
        await page.wait_for_timeout(200)
        # 移动接口实际从已勾选节点读取源 ID；即使从行内“移动到”打开弹窗，
        # 未勾选时确认按钮也只关闭弹窗而不发请求。
        await page.locator('input[name="check"]').evaluate_all(
            "els => els.forEach(el => { el.checked = false; })"
        )
        checkbox = graph_node(page, spec["node_id"]).locator('input[name="check"]')
        if await checkbox.count() != 1:
            raise RuntimeError("PARSE_ERROR: 未找到源知识点复选框")
        await checkbox.check(force=True)
        move = page.locator("a.batchMoveTopic")
        if await move.count() != 1:
            raise RuntimeError("PARSE_ERROR: 未找到源知识点的“移动到”入口")
        await move.click(force=True)
        await page.wait_for_timeout(400)
        search = page.locator("#queryMoveTopic")
        if await search.count() == 1:
            await search.fill(target["name"])
            await page.locator(
                ".popMoveShowHide:visible input.dataSearch_bnt"
            ).click(force=True)
            await page.wait_for_timeout(500)
        mode_class = "moveChildlevel" if spec["mode"] == "child" else "moveSamelevel"
        choice = page.locator(
            f'#moveoperation_{spec["target_id"]} .{mode_class}'
        )
        if await choice.count() != 1:
            raise RuntimeError("PARSE_ERROR: 未找到目标层级选择控件")
        if await choice.is_visible():
            await choice.click()
        else:
            await choice.evaluate("el => el.click()")
        await page.wait_for_timeout(200)
        if not submit:
            return {
                "prepared": True,
                "submitted": False,
                "choice_class": await choice.get_attribute("class"),
                "choice_parent_class": await choice.locator("..").get_attribute("class"),
                "confirm_class": await page.locator(
                    "a.batchMoveSureBtn"
                ).get_attribute("class"),
                **prepared,
            }
    elif action in {"set-relation", "link-nodes"}:
        source = await graph_node_snapshot(page, spec["source_id"])
        target = await graph_node_snapshot(page, spec["target_id"])
        relation_name = spec.get("relation", "related")
        relation_codes = {"related": "0", "prerequisite": "1", "postrequisite": "2"}
        relation_code = relation_codes[relation_name]
        await graph_node(page, spec["source_id"]).locator(".tree_entry").first.evaluate(
            """el => {
                el.dispatchEvent(new MouseEvent("mouseover", {bubbles: true}));
                el.dispatchEvent(new MouseEvent("mouseenter", {bubbles: true}));
            }"""
        )
        await page.wait_for_timeout(200)
        trigger = graph_node(page, spec["source_id"]).get_by_text(
            "关系设置", exact=True
        )
        if await trigger.count() != 1:
            raise RuntimeError("PARSE_ERROR: 未找到唯一的关系设置入口")
        await trigger.evaluate("el => el.click()")
        await page.wait_for_timeout(400)
        choice = page.locator(
            f"#relation_{spec['target_id']}_{relation_code}"
        )
        if await choice.count() != 1:
            raise RuntimeError("PARSE_ERROR: 未找到目标知识点的关系控件")
        await choice.evaluate("el => el.click()")
        prepared = {
            "action": "set-relation",
            "source": source,
            "target": target,
            "relation": relation_name,
            "relation_code": relation_code,
        }
        if not submit:
            selected = await choice.get_attribute("setrealtion")
            return {
                "prepared": True,
                "submitted": False,
                "selection_state": selected,
                **prepared,
            }
        confirm = page.locator("a.sureTopicRealtionBtn")
        if await confirm.count() != 1:
            raise RuntimeError("PARSE_ERROR: 未找到唯一的关系确认按钮")
        await confirm.evaluate("el => el.click()")
        await page.wait_for_timeout(1200)
        # 保存后重新打开，目标项 data2 表示当前关系类型。
        trigger = graph_node(page, spec["source_id"]).get_by_text(
            "关系设置", exact=True
        )
        await trigger.evaluate("el => el.click()")
        await page.wait_for_timeout(400)
        relation_item = page.locator(f"#topicli_{spec['target_id']}")
        actual_code = await relation_item.get_attribute("data2")
        if actual_code != relation_code:
            raise RuntimeError(
                f"VERIFY_FAILED: 预期关系类型 {relation_code}，实际 {actual_code}"
            )
        return {
            "submitted": True,
            "verified": True,
            "actual_relation_code": actual_code,
            **prepared,
        }
    elif action == "update-node":
        raise RuntimeError(
            "NOT_IMPLEMENTED: update-node 属性弹窗字段仍需独立稳定契约"
        )
    else:
        raise RuntimeError(f"NOT_IMPLEMENTED: {action}")
    submitted_by = await click_submit(page)
    if not await verify_success(page):
        raise RuntimeError("VERIFY_FAILED: 未验证到知识点创建成功")
    return {"submitted_by": submitted_by, "name": spec["name"]}


async def chapter_create(page, spec: Dict[str, Any]) -> Dict[str, Any]:
    trigger = page.get_by_text("添加", exact=True)
    if await trigger.count() != 1:
        trigger = page.get_by_text("添加章节", exact=True)
    if await trigger.count() != 1:
        raise RuntimeError("PARSE_ERROR: 未找到唯一的添加章节入口")
    await trigger.click()
    if not await fill_first(
        page,
        ['input[placeholder="请输入标题"]', 'input[name*="title"]', 'input[name*="name"]'],
        spec["title"],
    ):
        raise RuntimeError("PARSE_ERROR: 未找到章节标题输入框")
    submitted_by = await click_submit(page)
    if not await verify_success(page):
        raise RuntimeError("VERIFY_FAILED: 未验证到章节创建成功")
    return {"submitted_by": submitted_by, "title": spec["title"]}


async def discussion_create(page, spec: Dict[str, Any]) -> Dict[str, Any]:
    await (await unique_text(page, "新建话题")).click()
    if not await fill_first(
        page,
        ['input[name="title"]', 'input[placeholder="请输入标题"]'],
        spec["title"],
    ):
        raise RuntimeError("PARSE_ERROR: 未找到话题标题输入框")
    content_ok = await fill_first(
        page,
        ['textarea[name*="content"]', 'textarea[placeholder*="内容"]', "textarea"],
        spec["content"],
    )
    if not content_ok:
        editors = page.locator('[contenteditable="true"]')
        if await editors.count() == 1:
            await editors.fill(spec["content"])
            content_ok = True
    if not content_ok:
        raise RuntimeError("PARSE_ERROR: 未找到话题内容编辑器")
    submitted_by = await click_submit(page)
    if not await verify_success(page):
        raise RuntimeError("VERIFY_FAILED: 未验证到话题创建成功")
    return {"submitted_by": submitted_by, "title": spec["title"]}


async def execute(
    operation: str,
    course_id: str,
    spec: Dict[str, Any],
    upload_file: Optional[str],
    cookie_file: Path,
    prepare_only: bool = False,
) -> Dict[str, Any]:
    try:
        from playwright.async_api import async_playwright
    except ImportError as exc:
        raise RuntimeError("DEPENDENCY_MISSING: 请安装 playwright 和 Chromium") from exc

    cookies = load_cookies(cookie_file)
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=True)
        try:
            context = await browser.new_context(viewport={"width": 1600, "height": 1000})
            await context.add_cookies(cookies)
            course = await open_course(context, course_id)
            config = OPERATIONS[operation]
            page = await open_menu(course, context, config["menu"])
            if operation in {"question-import", "graph-import", "course-graph-import"}:
                return await upload_operation(page, context, config["entry"], upload_file)
            if operation == "question-create":
                return await question_create(page, context, spec, submit=not prepare_only)
            if operation == "paper-create":
                return await paper_create(page, context, spec)
            if operation == "quiz-create":
                return await quiz_create(page, context, spec)
            if operation in {"graph-manage", "course-graph-manage"}:
                return await graph_manage(page, spec, submit=not prepare_only)
            if operation == "chapter-create":
                return await chapter_create(page, spec)
            if operation == "discussion-create":
                return await discussion_create(page, spec)
            raise RuntimeError("NOT_IMPLEMENTED: 未实现的创作操作")
        finally:
            await browser.close()


def build_plan(
    operation: str, course_id: str, spec: Dict[str, Any], upload_file: Optional[str]
) -> List[Dict[str, Any]]:
    config = OPERATIONS[operation]
    steps = [
        {"step": "authenticate", "detail": "加载 Cookie 并验证教师课程访问"},
        {"step": "resolve-course", "detail": f"动态打开课程 {course_id}"},
        {"step": "open-menu", "detail": config["menu"]},
    ]
    if config["entry"]:
        steps.append({"step": "open-entry", "detail": config["entry"]})
    steps.append(
        {
            "step": "prepare",
            "detail": Path(upload_file).name if upload_file else sorted(spec.keys()),
        }
    )
    steps.extend(
        [
            {"step": "submit", "detail": "仅 execute 模式执行"},
            {"step": "verify", "detail": "检查成功信号并回读结果"},
        ]
    )
    return steps


def main() -> None:
    parser = argparse.ArgumentParser(description="学习通教师端内容创作工具")
    parser.add_argument("operation", choices=sorted(OPERATIONS))
    parser.add_argument("course_id")
    parser.add_argument("--spec", help="JSON 规格文件")
    parser.add_argument("--file", help="题目或图谱导入文件")
    parser.add_argument("--cookie-file", default=str(Path.home() / ".chaoxing" / "cookies.json"))
    parser.add_argument("--execute", action="store_true", help="执行真实写操作；默认仅 dry-run")
    parser.add_argument(
        "--prepare-only",
        action="store_true",
        help="仅 question-create：填写并回读编辑器，但不点击保存",
    )
    parser.add_argument("--confirm-token", help="格式 WRITE:<course_id>:<operation>")
    parser.add_argument("--output", choices=["json", "table"], default="json")
    args = parser.parse_args()

    response = result(args.operation, args.course_id)
    try:
        spec = read_json(args.spec)
        response["warnings"] = validate_spec(args.operation, spec, args.file)
        if args.prepare_only and args.operation not in {
            "question-create", "graph-manage", "course-graph-manage"
        }:
            raise ValueError(
                "--prepare-only 仅支持 question-create、graph-manage、course-graph-manage"
            )
        if args.prepare_only and args.execute:
            raise ValueError("--prepare-only 与 --execute 不能同时使用")
        response["plan"] = build_plan(args.operation, args.course_id, spec, args.file)
        response["phase"] = "dry-run"
        if args.prepare_only:
            response["phase"] = "prepare"
            response["data"] = asyncio.run(
                execute(
                    args.operation,
                    args.course_id,
                    spec,
                    args.file,
                    Path(args.cookie_file),
                    prepare_only=True,
                )
            )
            response["success"] = True
        elif not args.execute:
            response["success"] = True
            response["data"] = {"ready": True, "executed": False}
        else:
            expected = f"WRITE:{args.course_id}:{args.operation}"
            if args.confirm_token != expected:
                raise ValueError(f"真实写操作需要 --confirm-token {expected}")
            response["phase"] = "execute"
            response["data"] = asyncio.run(
                execute(
                    args.operation,
                    args.course_id,
                    spec,
                    args.file,
                    Path(args.cookie_file),
                )
            )
            response["phase"] = "verify"
            response["success"] = True
    except (ValueError, OSError, json.JSONDecodeError) as exc:
        response["error"] = f"INVALID_ARGUMENT: {exc}"
    except Exception as exc:
        response["error"] = str(exc)

    if args.output == "json":
        print(json.dumps(response, ensure_ascii=False, indent=2))
    else:
        print(f"{response['operation']}: {'成功' if response['success'] else '失败'}")
        if response["error"]:
            print(response["error"], file=sys.stderr)
    raise SystemExit(0 if response["success"] else 1)


if __name__ == "__main__":
    main()
