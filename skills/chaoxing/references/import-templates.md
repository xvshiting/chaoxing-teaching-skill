# 官方导入模板

官方原始模板保存在 `assets/templates/`，来源、下载时间、文件大小和 SHA-256 记录在
`assets/templates/manifest.json`。不得改写原始模板；每次导入都从原件生成新的 `.xlsx`。

## 当前模板

| 模板 ID | 原始文件 | 用途 |
|---|---|---|
| `question-bank-excel` | `question-bank-import.xls` | 题库批量导入 |
| `course-graph-excel` | `course-graph-import.xlsx` | 课程图谱批量导入 |

这两份模板来自当前课程管理页实际展示的官方入口。章节导入是课程内容/资源导入，不是结构化表格模板；
当前考试页没有展示独立的官方试卷模板。不得自行仿造“官方模板”。

需要重新同步时：

```bash
conda run -n kora python scripts/sync_official_templates.py <course_id>
```

同步后必须检查 `manifest.json`、文件类型、大小和哈希；页面没有显示的模板不能推断存在。

## 填充题库模板

输入 JSON 可以是题目数组，也可以是 `{"questions": [...]}`：

```json
{
  "questions": [
    {
      "directory": "动态规划",
      "type": "single",
      "content": "【AI录入】动态规划算法的核心特征是什么？",
      "options": ["子问题相互独立", "子问题重叠并保存解", "局部最优", "仅使用递归"],
      "answer": "B",
      "analysis": "动态规划利用重叠子问题并保存中间结果。",
      "difficulty": 0.5,
      "knowledge_points": ["动态规划"],
      "tags": ["AI录入"]
    }
  ]
}
```

支持 `single`、`multiple`、`true-false`、`fill` 和 `short-answer`。知识点、标签和数组形式的关系字段使用
英文分号连接。选择题最多 8 个选项。脚本会保留官方表头，清除说明和示例行，然后从第 2 行写入。

## 填充课程图谱模板

```json
{
  "nodes": [
    {
      "level": 1,
      "name": "动态规划",
      "prerequisites": ["递归", "分治"],
      "related": ["贪心算法"],
      "tags": ["重点"],
      "cognitive_dimension": "理解",
      "category": "概念性",
      "teaching_objective": "理解状态转移与最优子结构",
      "description": "通过保存重叠子问题的解降低重复计算。"
    }
  ]
}
```

`level` 必须是 1–7，每行只能在对应层级列填写一个知识点。关系总数受平台限制，单次最多 2000 个节点。
脚本会保留官方第 1 行说明和第 2 行表头，清除示例后从第 3 行写入。

## 生成文件

先通过工作区依赖加载器取得 Node 和 `node_modules` 路径，再运行：

```bash
CODEX_NODE_MODULES=<node_modules> <node> scripts/fill_official_template.mjs \
  --template-id question-bank-excel \
  --data questions.json \
  --output /tmp/questions.xlsx \
  --soffice <soffice>
```

课程图谱将模板 ID 改为 `course-graph-excel`。生成后应渲染检查表头、说明行、数据起始行和关系列，再把
输出文件交给 `manage_authoring.py question-import` 或 `course-graph-import`。真实上传仍需 dry-run、用户确认、
`--execute` 和确认令牌。
