# 教学平台技能库 (Teaching Skills)

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

> 通用教学平台技能库，支持学习通、雨课堂、智慧树等多个平台的教学自动化

## 📦 包含技能

### ✅ 已发布

#### [学习通教师端](skills/chaoxing-teaching/) (chaoxing-teaching)
超星学习通教师端自动化技能，支持课程管理、班级管理、作业考试、知识图谱等功能。

```bash
# 安装
npx skills add xvshiting/teaching-skills --skill chaoxing-teaching
```

**功能特性：**
- 🔍 课程、班级、作业、考试查询
- 📝 题目、随堂测试、试卷创作
- 🗂️ 知识图谱管理
- 🔒 完善的安全机制

---

### 🚧 开发中

#### [学习通学生端](skills/chaoxing-student/) (chaoxing-student)
学习通学生端自动化技能（开发中）

**规划功能：**
- 课程学习进度查询
- 作业完成情况查询
- 考试成绩查询
- 学习统计报告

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

### 安装所有技能

```bash
# 安装所有可用技能
npx skills add xvshiting/teaching-skills

# 或全局安装
npx skills add xvshiting/teaching-skills -g
```

### 安装特定技能

```bash
# 只安装学习通教师端
npx skills add xvshiting/teaching-skills --skill chaoxing-teaching

# 安装到特定 agent
npx skills add xvshiting/teaching-skills --skill chaoxing-teaching -a claude-code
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
| 超星学习通 | ✅ 可用 | chaoxing-teaching | 教师端完整功能 |
| 超星学习通 | 🚧 开发中 | chaoxing-student | 学生端功能 |
| 雨课堂 | 📋 规划中 | yuketang | 雨课堂自动化 |
| 智慧树 | 📋 规划中 | zhihuishu | 智慧树自动化 |

---

## 📖 使用示例

安装后，直接向你的 AI Agent 提问：

### 学习通教师端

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
```

Agent 会自动调用相应的技能完成任务！

---

## 🔧 技能开发

### 技能结构

```
teaching-skills/
├── skills/
│   ├── chaoxing-teaching/     # 学习通教师端
│   │   ├── SKILL.md
│   │   ├── scripts/
│   │   ├── references/
│   │   └── tests/
│   │
│   ├── chaoxing-student/      # 学习通学生端（开发中）
│   │   └── SKILL.md
│   │
│   └── teaching-analysis/     # 教学分析（规划中）
│       └── SKILL.md
│
├── package.json
└── README.md
```

### 添加新技能

1. 在 `skills/` 下创建新目录
2. 添加 `SKILL.md` 文件
3. 实现脚本和文档
4. 提交 PR

---

## 🤝 贡献指南

欢迎贡献新的教学平台技能！

1. Fork 本仓库
2. 创建新技能目录 `skills/<platform>-<feature>/`
3. 遵循 Agent Skills 规范
4. 提交 Pull Request

---

## 📊 项目统计

| 项目 | 数量 |
|-----|------|
| 可用技能 | 1 个 |
| 开发中技能 | 1 个 |
| 规划技能 | 1+ 个 |
| 总代码量 | ~11,000 行 |

---

## 📚 文档

- [安装指南](INSTALL.md)
- [发布说明](PUBLISH.md)
- [学习通教师端文档](skills/chaoxing-teaching/README.md)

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
