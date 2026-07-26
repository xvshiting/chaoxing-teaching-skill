# 内容创作规范

使用 `scripts/manage_course_modules.py` 查看课程图谱、题库、考试、章节和讨论；使用 `scripts/manage_authoring.py` 执行创建或导入。

## 五个课程模块

```bash
python scripts/manage_course_modules.py course-graph list <course_id>
python scripts/manage_course_modules.py question-bank list <course_id>
python scripts/manage_course_modules.py exam list <course_id>
python scripts/manage_course_modules.py chapter list <course_id>
python scripts/manage_course_modules.py discussion list <course_id>
```

将 `list` 改为 `inspect` 可读取各层 iframe 中的管理按钮、表单和输入控件。课程图谱会递归读取外层页面、`questionBankIframe` 和设置 iframe。

## 执行模型

默认运行是 dry-run，只校验输入并输出计划：

```bash
python scripts/manage_authoring.py question-create <course_id> --spec question.json
```

需要验证真实页面适配、但不保存题目时，使用提交前验证：

```bash
python scripts/manage_authoring.py question-create <course_id> \
  --spec question.json \
  --prepare-only
```

该模式会进入“创建题目 → 手动创建”，填写并回读题干、选项、答案、解析和难度，然后关闭浏览器，不点击“保存”。页面结构诊断可运行
`python scripts/inspect_question_editor.py <course_id>`；该工具不填写表单。

真实写入必须同时提供 `--execute` 和绑定操作的确认令牌：

```bash
python scripts/manage_authoring.py question-create <course_id> \
  --spec question.json \
  --execute \
  --confirm-token WRITE:<course_id>:question-create
```

Agent 在获得用户对计划中目标课程、操作类型、题目数量和文件名的明确确认后，才可执行第二条命令。确认令牌不是用户口令，不得复用于其他课程或操作。

## 题目规格

```json
{
  "type": "single",
  "content": "以下哪项属于监督学习？",
  "options": ["聚类", "分类", "降维", "关联规则"],
  "answer": "B",
  "analysis": "分类使用带标签数据。",
  "difficulty": 0.4,
  "knowledge_points": ["机器学习基础"]
}
```

支持的 `type`：`single`、`multiple`、`true-false`、`fill`、`short-answer`。

## 随堂测试规格

```json
{
  "title": "机器学习基础随堂测试",
  "clazz_id": "141080817",
  "duration_minutes": 10,
  "question_ids": ["123", "456"]
}
```

dry-run 可使用内联 `questions` 校验内容；真实创建必须先把题目写入题库并提供平台 `question_ids`。

## 试卷规格

```json
{
  "title": "第一单元测试卷",
  "question_ids": ["123", "456"]
}
```

真实创建必须提供平台题目 ID。不要依赖题目标题匹配，以免选错同名题目。

## 课程图谱规格

列出节点：

```json
{"action": "list"}
```

创建知识点：

```json
{
  "action": "create-node",
  "name": "监督学习",
  "description": "从带标签样本学习映射关系"
}
```

课程图谱包含知识点、图谱资源和知识关系。先通过只读列表发现节点 ID，再执行层级或关系变更。

调整知识点层级：

```json
{
  "action": "move-node",
  "node_id": "45098578",
  "target_id": "40878365",
  "mode": "child"
}
```

`mode` 为 `child` 时成为目标知识点的子级；为 `sibling` 时成为目标知识点的同级。必须使用
`manage_course_modules.py course-graph list` 返回的稳定节点 ID，不按名称猜测。

设置知识点关系：

```json
{
  "action": "set-relation",
  "source_id": "40884254",
  "target_id": "40878365",
  "relation": "prerequisite"
}
```

`relation` 支持 `related`（关联）、`prerequisite`（目标是源节点的前置知识点）和
`postrequisite`（目标是源节点的后置知识点）。`link-nodes` 是 `set-relation` 的兼容别名。

图谱层级和关系可使用 `--prepare-only` 打开相应弹窗、选择目标并回读预期变更，但不点击确定。
真实执行必须使用 `--execute --confirm-token WRITE:<course_id>:course-graph-manage`。
执行后脚本会回读节点的 `parent_id`/`level` 或关系类型；不一致时返回 `VERIFY_FAILED`。

`update-node` 属性编辑尚未建立稳定字段契约，仍返回 `NOT_IMPLEMENTED`，不得报告成功。

## 导入

题目导入使用 `question-import`，接受 `doc`、`docx`、`xls`、`xlsx`、`zip`。课程图谱导入使用 `course-graph-import`，接受平台实际提供的 `xls`、`xlsx` 和 `xmind`。执行前向用户展示文件名、大小、目标课程和操作类型；不要上传未获授权的个人文件。

结构化批量导入必须优先使用 `assets/templates/` 中保存的官方模板，并按
[官方导入模板](import-templates.md) 生成新的导入文件。不要直接修改官方原件，也不要把示例数据连同真实数据一起上传。

## 章节与讨论

新建章节：

```json
{"title": "第七章 综合复习"}
```

操作名为 `chapter-create`。

新建讨论：

```json
{
  "title": "矩阵秩的计算方法",
  "content": "请比较初等变换法与子式法。"
}
```

操作名为 `discussion-create`。发布前必须向用户展示标题和正文，并获得明确确认。

## 验证

写操作只有在页面出现成功信号并完成回读时才返回 `success: true`。选择器不唯一、题目 ID 缺失、页面改版或成功信号缺失都必须返回失败。
