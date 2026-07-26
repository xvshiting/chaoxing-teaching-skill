# 安装指南

## 方法一：通过 npx skills 安装（推荐）

### 安装所有技能

```bash
npx skills add xvshiting/teaching-skills
```

### 安装特定技能

```bash
# 只安装学习通教师端
npx skills add xvshiting/teaching-skills --skill chaoxing-teaching

# 安装到特定 agent
npx skills add xvshiting/teaching-skills --skill chaoxing-teaching -a claude-code

# 全局安装（所有项目可用）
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

## 方法二：手动安装

### 安装到项目

```bash
# 复制到项目的 skill 目录
cp -r teaching-skills/skills/chaoxing-teaching ./.claude/skills/
# 或
cp -r teaching-skills/skills/chaoxing-teaching ./.cursor/skills/
```

### 安装到全局

```bash
# 复制到用户全局 skill 目录
cp -r teaching-skills/skills/chaoxing-teaching ~/.claude/skills/
# 或
cp -r teaching-skills/skills/chaoxing-teaching ~/.cursor/skills/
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
# 运行测试脚本
python skills/chaoxing-teaching/tests/test_basic.py
```

---

## 可用技能

### ✅ chaoxing-teaching（学习通教师端）

**安装：**
```bash
npx skills add xvshiting/teaching-skills --skill chaoxing-teaching
```

**功能：**
- 课程、班级、作业、考试查询
- 题目、随堂测试、试卷创作
- 知识图谱管理
- 完善的安全机制

**文档：** [skills/chaoxing-teaching/README.md](skills/chaoxing-teaching/README.md)

---

### 🚧 chaoxing-student（学习通学生端）

**状态：** 开发中

**规划功能：**
- 课程学习进度查询
- 作业完成情况查询
- 考试成绩查询

---

### 📋 teaching-analysis（教学分析）

**状态：** 规划中

**规划功能：**
- 成绩分布分析
- 学生学习行为分析
- 教学效果评估

---

## 使用示例

安装后，直接向 AI Agent 提问：

### Claude Code / Cursor / 其他 Agent

```
# 查询课程
帮我查询学习通的课程列表

# 查询班级信息
查询课程 236123335 的班级信息

# 管理知识图谱
查看课程 236123335 的知识图谱
```

Agent 会自动识别并调用相应的技能。

---

## 故障排除

### "No skills found"

确保：
- `skills/*/SKILL.md` 文件存在
- SKILL.md 包含必需的 front matter（name 和 description）

### Skill 未加载

检查：
- Agent 的 skill 目录路径是否正确
- SKILL.md 的 YAML 格式是否正确
- Agent 是否支持 Agent Skills 规范

### 权限错误

确保：
- 对目标目录有写权限
- Python 环境正确配置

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
npx skills update chaoxing-teaching

# 或手动更新
cd teaching-skills
git pull
npx skills add ./
```

---

## 卸载

```bash
# 使用 skills 命令卸载
npx skills remove chaoxing-teaching

# 或手动删除
rm -rf ./.claude/skills/chaoxing-teaching
rm -rf ~/.claude/skills/chaoxing-teaching
```

---

**需要帮助？** 
- 查看 [学习通教师端文档](skills/chaoxing-teaching/README.md)
- [提交 Issue](https://github.com/xvshiting/teaching-skills/issues)
