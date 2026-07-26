# 安装指南

## 快速安装

### 安装学习通技能

```bash
npx skills add xvshiting/teaching-skills --skill chaoxing
```

### 其他安装方式

```bash
# 安装到特定 agent
npx skills add xvshiting/teaching-skills --skill chaoxing -a claude-code

# 全局安装（所有项目可用）
npx skills add xvshiting/teaching-skills --skill chaoxing -g

# 从本地安装
git clone https://github.com/xvshiting/teaching-skills.git
npx skills add ./teaching-skills --skill chaoxing
```

---

## 安装后配置

### 1. 安装 Python 依赖

```bash
pip install requests playwright
```

### 2. 安装浏览器

```bash
playwright install chromium
```

### 3. 验证安装

```bash
python skills/chaoxing/tests/test_basic.py
```

---

## 可用技能

### ✅ chaoxing（学习通）

**安装：**
```bash
npx skills add xvshiting/teaching-skills --skill chaoxing
```

**功能：**
- 🔍 课程、班级、作业、考试查询
- 📝 题目、随堂测试、试卷创作
- 🗂️ 知识图谱管理
- 📊 学生名单、成绩管理
- 🔒 完善的安全机制

**详细文档：** [skills/chaoxing/README.md](skills/chaoxing/README.md)

---

## 使用示例

安装后，直接向 AI Agent 提问：

```
# 查询课程
"帮我查询学习通的课程列表"

# 查询班级信息
"查询课程 236123335 的班级信息"

# 管理知识图谱
"查看课程 236123335 的知识图谱"

# 学生管理
"查询课程 236123335 的学生名单"
```

Agent 会自动识别并调用相应的技能。

---

## 故障排除

### "No skills found"

确保：
- `skills/chaoxing/SKILL.md` 文件存在
- SKILL.md 包含必需的 front matter（name 和 description）

### Skill 未加载

检查：
- Agent 的 skill 目录路径是否正确
- SKILL.md 的 YAML 格式是否正确
- Agent 是否支持 Agent Skills 规范

### Python 依赖问题

```bash
# 重新安装依赖
pip install --upgrade requests playwright
playwright install chromium
```

---

## 更新技能

```bash
# 使用 skills 命令更新
npx skills update chaoxing

# 或手动更新
cd teaching-skills
git pull
npx skills add ./
```

---

## 卸载

```bash
# 使用 skills 命令卸载
npx skills remove chaoxing

# 或手动删除
rm -rf ./.claude/skills/chaoxing
rm -rf ~/.claude/skills/chaoxing
```

---

**需要帮助？** 
- 查看 [学习通文档](skills/chaoxing/README.md)
- [提交 Issue](https://github.com/xvshiting/teaching-skills/issues)
