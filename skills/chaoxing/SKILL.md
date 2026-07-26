---
name: chaoxing
description: 查询和管理超星学习通课程内容。用户提到学习通、超星、Chaoxing 时自动触发。涉及写操作必须 dry-run 并确认。
version: "1.0.0"
resources:
  references:
    - path: "references/safety-and-contracts.md"
      description: "安全边界与错误契约"
    - path: "references/authoring.md"
      description: "内容创作规范"
    - path: "references/import-templates.md"
      description: "官方导入模板"
---

# 学习通自动化

使用脚本查询和管理学习通课程。优先只读查询；不推测 ID，按"课程 → 班级 → 资源"顺序发现参数。

## 认证

运行前检查 `~/.chaoxing/cookies.json`；缺失或过期时执行扫码登录：

```bash
python scripts/chaoxing_qr_login.py
```

## 能力路由

按用户意图选择脚本。机器处理始终使用 `--output json`，检查退出码和 `success` 字段。

### 只读查询

直接执行，无需确认。

| 意图 | 脚本 |
|-----|------|
| 学生课程 | `scripts/get_student_courses.py` |
| 教师课程 | `scripts/get_teacher_courses.py` |
| 课程班级 | `scripts/get_course_classes.py <course_id>` |
| 作业列表 | `scripts/get_homework_list.py <course_id>` |
| 考试列表 | `scripts/manage_exam.py <course_id> --action list` |
| 班级活动 | `scripts/get_class_activities.py <course_id> --clazz-id <clazz_id>` |
| 课程模块 | `scripts/manage_course_modules.py <module> list <course_id>` |

`<module>` 可选：`course-graph`、`question-bank`、`exam`、`chapter`、`discussion`。

### 敏感只读

返回必要字段；用户要求保存时确认。

| 意图 | 脚本 |
|-----|------|
| 学生名单 | `scripts/get_student_list.py <course_id> --clazz-id <clazz_id>` |
| 作业题目 | `scripts/get_homework_questions.py <course_id> [--work-id <work_id>]` |
| 未交卷名单 | `scripts/manage_exam.py <course_id> --action unsubmitted --exam-id <exam_id>` |
| 考试成绩 | `scripts/manage_exam.py <course_id> --action results --exam-id <exam_id>` |

### 写操作

三步流程：dry-run → 确认 → 执行验证。

| 意图 | 脚本 |
|-----|------|
| 新建题目 | `scripts/manage_authoring.py question-create` |
| 新建随堂测试 | `scripts/manage_authoring.py quiz-create` |
| 新建试卷 | `scripts/manage_authoring.py paper-create` |
| 管理课程图谱 | `scripts/manage_authoring.py course-graph-manage` |
| 新建章节 | `scripts/manage_authoring.py chapter-create` |
| 新建讨论 | `scripts/manage_authoring.py discussion-create` |

**执行模型：**

1. 默认 dry-run，只输出计划
2. 需验证页面但不保存：`--prepare-only`
3. 真实执行：`--execute --confirm-token WRITE:<course_id>:<action>`

执行前读取 [内容创作规范](references/authoring.md)；导入操作读取 [官方导入模板](references/import-templates.md)。

## 参数发现

- `course_id`：调用学生或教师课程列表
- `clazz_id`：调用 `get_course_classes.py`
- `work_id`：调用 `get_homework_list.py`
- `exam_id`：调用 `manage_exam.py --action list`

发现多个匹配时列出名称和 ID，请用户选择。

## 错误处理

检查退出码为 `0` 且 JSON `success` 为 `true`。失败时查看 `error` 和 `error_code`。

**错误码：**
- `AUTH_REQUIRED` - Cookie 缺失或过期
- `INVALID_ARGUMENT` - 缺少或错误的 ID
- `NOT_FOUND` - 目标不存在或无权访问
- `PARSE_ERROR` - 页面结构变化
- `RATE_LIMITED` - 触发限流
- `NOT_IMPLEMENTED` - 功能未实现

详见 [安全与结果契约](references/safety-and-contracts.md)。

## 安全边界

- 不自动保存或展示姓名、学号、成绩、手机号
- 不输出 Cookie 内容
- 写操作必须展示目标、影响范围和变更，获得确认后执行
- 不执行自动答题、代提交、伪造签到
- 遇验证码或限流时停止重试

## 禁用能力

- `manage_exam.py --action extend` 当前禁用
- `scripts/get_course_full_info.py` 和 `scripts/observe_browser.py` 是诊断工具，不作为稳定能力
