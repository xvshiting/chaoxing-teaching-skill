# 学习通自动化技能 (Chaoxing Skill)

[![npm version](https://badge.fury.io/js/@quenda-skill%2Fchaoxing.svg)](https://badge.fury.io/js/@quenda-skill%2Fchaoxing)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

> 安全、可靠的超星学习通自动化技能，支持课程查询、班级管理、作业考试、知识图谱等功能

## 快速安装

### 通过 npx skills 安装（推荐）

```bash
# 从 GitHub 安装
npx skills add xvshiting/chaoxing-teaching-skill

# 或指定特定 skill
npx skills add xvshiting/chaoxing-teaching-skill --skill chaoxing
```

### 从本地安装

```bash
# 克隆仓库
git clone https://github.com/xvshiting/chaoxing-teaching-skill.git

# 本地安装
npx skills add ./chaoxing-teaching-skill
```

## 功能特性

### 🔒 安全优先
- ✅ 所有写操作需要明确确认
- ✅ 敏感数据按规范处理
- ✅ 支持 dry-run 模式预览变更
- ✅ 完整的错误分类和恢复建议

### 📊 功能完善
- **查询能力**: 课程、班级、作业、考试、学生名单等
- **管理能力**: 课程图谱、题库、章节、讨论等
- **创作能力**: 题目创建、随堂测试、试卷等

### 🛠️ 支持的 Agent
- Claude Code
- Cursor
- Cline
- Codex
- OpenCode
- 以及其他 70+ 支持 Agent Skills 规范的工具

## 快速开始

### 1. 安装依赖

```bash
pip install requests playwright
playwright install chromium
```

### 2. 登录

Agent 会自动提示你运行扫码登录：

```bash
python scripts/chaoxing_qr_login.py
```

### 3. 使用示例

直接向你的 AI Agent 提问：

```
# 查询课程
"帮我查询学习通的课程列表"

# 查询班级
"查询课程 236123335 的班级信息"

# 管理知识图谱
"查看课程 236123335 的知识图谱"
```

Agent 会自动调用相应的脚本完成操作。

## 文档

- [安全与结果契约](skills/chaoxing/references/safety-and-contracts.md)
- [API 参考](skills/chaoxing/references/api-reference.md)
- [内容创作规范](skills/chaoxing/references/authoring.md)
- [导入模板](skills/chaoxing/references/import-templates.md)
- [登录指南](skills/chaoxing/references/login-guide.md)

## 安全机制

### 风险等级

| 等级 | 操作类型 | 执行规则 |
|-----|---------|---------|
| 只读 | 课程、班级、活动列表 | 可直接执行 |
| 敏感只读 | 名单、学号、成绩 | 返回必要字段，保存前确认 |
| 写操作 | 发布、评分、配置 | 三步流程：dry-run → 确认 → 验证 |
| 高风险 | 删除、批量覆盖 | 默认拒绝自动执行 |

### 写操作确认流程

所有写操作遵循三步流程：

1. **Dry-run**: Agent 预览变更，不执行
2. **用户确认**: Agent 展示目标和影响范围
3. **执行验证**: Agent 执行并回读验证

## 支持的操作

### 只读查询
- 学生/教师课程列表
- 课程班级信息
- 作业列表和题目
- 考试列表和成绩
- 班级活动
- 课程模块（图谱、题库、章节、讨论）

### 敏感只读
- 学生名单
- 未交卷名单
- 考试成绩详情

### 写操作
- 新建题目
- 创建随堂测试
- 创建试卷
- 管理课程图谱
- 新建章节和讨论

## 错误处理

Agent 会自动处理以下错误：

- `AUTH_REQUIRED`: Cookie 缺失或过期
- `INVALID_ARGUMENT`: 缺少或错误的参数
- `NOT_FOUND`: 目标不存在
- `PARSE_ERROR`: 页面结构变化
- `RATE_LIMITED`: 触发限流
- `NOT_IMPLEMENTED`: 功能未实现

## 依赖要求

- Python 3.8+
- `requests` >= 2.28.0
- `playwright` >= 1.40.0
- Chromium 浏览器（Playwright 自动安装）

## 注意事项

1. **仅供学习研究使用**
2. 遵守学习通平台使用条款
3. 不要用于自动答题、代提交等违规行为
4. 控制请求频率，避免触发限流
5. Cookie 有效期约 7 天，过期需重新登录

## 更新日志

查看 [CHANGELOG.md](skills/chaoxing/CHANGELOG.md) 了解版本更新历史。

## 许可证

本项目采用 MIT 许可证，详见 [LICENSE](LICENSE) 文件。

## 贡献

欢迎贡献新的原子能力！请查看 [贡献指南](CONTRIBUTING.md)。

---

**维护者：** xvshiting  
**状态：** 🟢 稳定发布  
**版本：** 1.0.0
