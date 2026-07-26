# 发布说明

## 📦 仓库信息

**名称：** teaching-skills  
**地址：** https://github.com/xvshiting/teaching-skills  
**类型：** 通用教学平台技能库

---

## 🚀 安装方式

### 用户安装（推荐）

```bash
npx skills add xvshiting/teaching-skills --skill chaoxing
```

### 其他安装方式

```bash
# 安装到特定 agent
npx skills add xvshiting/teaching-skills --skill chaoxing -a claude-code

# 全局安装
npx skills add xvshiting/teaching-skills --skill chaoxing -g

# 从本地安装
git clone https://github.com/xvshiting/teaching-skills.git
npx skills add ./teaching-skills --skill chaoxing
```

---

## 📁 项目结构

```
teaching-skills/
├── skills/
│   ├── chaoxing/              # 学习通（✅ 可用）
│   │   ├── SKILL.md           # 技能定义
│   │   ├── scripts/           # 27 个 Python 脚本
│   │   ├── references/        # 5 个参考文档
│   │   ├── tests/             # 测试
│   │   └── assets/            # 官方模板
│   │
│   └── teaching-analysis/     # 教学分析（📋 规划中）
│       └── SKILL.md
│
├── README.md                  # 项目说明
├── INSTALL.md                 # 安装指南
├── package.json               # npm 配置
└── .gitignore                 # Git 忽略配置
```

---

## ✨ 核心特性

### 符合 Agent Skills 规范
- ✅ 标准 `SKILL.md` 格式
- ✅ 包含必需的 front matter
- ✅ 清晰的能力路由
- ✅ 支持 70+ AI Agents

### 功能完善
- ✅ 27 个 Python 脚本
- ✅ 5 个参考文档
- ✅ 完整的安全机制
- ✅ 统一的错误处理

### 安全可靠
- ✅ 风险等级分类
- ✅ 写操作三步确认
- ✅ 敏感数据保护
- ✅ 完善的错误处理

---

## 📊 统计信息

| 项目 | 数量 |
|-----|------|
| 可用技能 | 1 个 |
| 规划技能 | 1 个 |
| Python 脚本 | 27 个 |
| 参考文档 | 5 个 |
| 总代码量 | ~11,000 行 |

---

## 🎯 支持的操作

### 查询功能
- ✅ 学生/教师课程列表
- ✅ 课程班级信息
- ✅ 作业列表和题目
- ✅ 考试列表和成绩
- ✅ 班级活动
- ✅ 知识图谱、题库、章节、讨论

### 管理功能
- ✅ 创建题目
- ✅ 创建随堂测试
- ✅ 创建试卷
- ✅ 管理知识图谱
- ✅ 新建章节和讨论

### 敏感操作
- ✅ 学生名单查询
- ✅ 成绩查询和导出
- ✅ 未交卷名单

---

## 📝 发布步骤

### 1. 创建 GitHub 仓库

访问 https://github.com/new 创建仓库：
- **名称：** teaching-skills
- **描述：** 通用教学平台技能库 - 支持学习通、雨课堂、智慧树等多个平台
- **公开：** Public
- **不要初始化：** README、.gitignore、LICENSE（我们已有）

### 2. 推送代码

```bash
cd teaching-skills
git remote add origin git@github.com:xvshiting/teaching-skills.git
git push -u origin main
```

### 3. 测试安装

```bash
# 在另一个目录测试
npx skills add xvshiting/teaching-skills --skill chaoxing
```

---

## 🌟 未来规划

### 短期（1-2 周）
- [ ] 添加使用示例和教程
- [ ] 完善错误提示
- [ ] 收集用户反馈

### 中期（1-2 月）
- [ ] 开发 teaching-analysis 技能
- [ ] 添加更多测试覆盖
- [ ] 性能优化

### 长期（3-6 月）
- [ ] 支持雨课堂平台
- [ ] 支持智慧树平台
- [ ] 提供可视化界面

---

**GitHub：** https://github.com/xvshiting/teaching-skills  
**发布状态：** 🟢 准备就绪  
**发布日期：** 2025-01-09  
**版本：** 1.0.0  
**维护者：** xvshiting
