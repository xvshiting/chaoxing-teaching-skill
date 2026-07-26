# 教学平台技能库 (Teaching Skills)

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

> 通用教学平台技能库，支持学习通、雨课堂、智慧树等多个平台的教学自动化

## 📦 包含技能

### ✅ 已发布

#### [学习通](skills/chaoxing/) (chaoxing)
超星学习通教学自动化技能，支持课程管理、班级管理、作业考试、知识图谱等功能。

```bash
# 安装
npx skills add xvshiting/teaching-skills --skill chaoxing
```

**功能特性：**
- 🔍 课程、班级、作业、考试查询
- 📝 题目、随堂测试、试卷创作
- 🗂️ 知识图谱管理
- 📊 学生名单、成绩管理
- 🔒 完善的安全机制

---

### 📋 规划中

#### [教学分析](skills/teaching-analysis/) (teaching-analysis)
通用教学分析技能（规划中）

**规划功能：**
- 成绩分布分析
- 学生学习行为分析
- 教学效果评估
- 可视化报告生成

---

## 🚀 快速开始

### 安装技能

```bash
# 安装学习通技能
npx skills add xvshiting/teaching-skills --skill chaoxing

# 或安装所有可用技能
npx skills add xvshiting/teaching-skills

# 全局安装
npx skills add xvshiting/teaching-skills -g
```

### 从本地安装

```bash
# 克隆仓库
git clone https://github.com/xvshiting/teaching-skills.git

# 本地安装
npx skills add ./teaching-skills
```

---

## 🎯 支持的教学平台

| 平台 | 状态 | 技能名称 | 说明 |
|-----|------|---------|------|
| 超星学习通 | ✅ 可用 | chaoxing | 完整的教学管理功能 |
| 雨课堂 | 📋 规划中 | yuketang | 雨课堂自动化 |
| 智慧树 | 📋 规划中 | zhihuishu | 智慧树自动化 |

---

## 📖 使用示例

安装后，直接向你的 AI Agent 提问：

### 学习通

```
# 课程管理
"查询我的学习通课程列表"
"查看课程 236123335 的班级信息"

# 作业考试
"查看课程 236123335 的作业列表"
"查询课程 236123335 的考试情况"

# 知识图谱
"查看课程 236123335 的知识图谱"
"帮我整理知识图谱的结构"

# 学生管理
"查询课程 236123335 的学生名单"
"导出班级成绩"
```

Agent 会自动调用相应的技能完成任务！

---

## 🔧 技能结构

```
teaching-skills/
├── skills/
│   ├── chaoxing/              # 学习通（✅ 可用）
│   │   ├── SKILL.md
│   │   ├── scripts/           # 27 个 Python 脚本
│   │   ├── references/        # 5 个参考文档
│   │   ├── tests/
│   │   └── assets/
│   │
│   └── teaching-analysis/     # 教学分析（📋 规划中）
│       └── SKILL.md
│
├── package.json
└── README.md
```

---

## 🤝 贡献指南

欢迎贡献新的教学平台技能！

1. Fork 本仓库
2. 创建新技能目录 `skills/<platform>/`
3. 遵循 Agent Skills 规范
4. 提交 Pull Request

---

## 📊 项目统计

| 项目 | 数量 |
|-----|------|
| 可用技能 | 1 个 |
| 规划技能 | 1+ 个 |
| Python 脚本 | 27 个 |
| 参考文档 | 5 个 |
| 总代码量 | ~11,000 行 |

---

## 📚 文档

- [安装指南](INSTALL.md)
- [学习通文档](skills/chaoxing/README.md)
- [安全与契约](skills/chaoxing/references/safety-and-contracts.md)
- [内容创作规范](skills/chaoxing/references/authoring.md)

---

## 🔗 相关链接

- [Agent Skills 规范](https://github.com/vercel-labs/skills)
- [npx skills 文档](https://www.npmjs.com/package/skills)
- [GitHub 仓库](https://github.com/xvshiting/teaching-skills)

---

## 📄 许可证

本项目采用 MIT 许可证，详见 [LICENSE](LICENSE) 文件。

---

**维护者：** xvshiting  
**状态：** 🟢 活跃开发中  
**版本：** 1.0.0
