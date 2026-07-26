# 安装指南

## 方法一：通过 npx skills 安装（推荐）

### 从 GitHub 安装

```bash
# 安装整个仓库
npx skills add xvshiting/chaoxing-teaching-skill

# 只安装 chaoxing skill
npx skills add xvshiting/chaoxing-teaching-skill --skill chaoxing

# 安装到特定 agent
npx skills add xvshiting/chaoxing-teaching-skill -a claude-code

# 全局安装（所有项目可用）
npx skills add xvshiting/chaoxing-teaching-skill -g
```

### 从本地安装

```bash
# 克隆仓库
git clone https://github.com/xvshiting/chaoxing-teaching-skill.git

# 本地安装
npx skills add ./chaoxing-teaching-skill
```

## 方法二：手动安装

### 安装到项目

```bash
# 复制到项目的 skill 目录
cp -r chaoxing-skill/skills/chaoxing ./.claude/skills/
# 或
cp -r chaoxing-skill/skills/chaoxing ./.cursor/skills/
```

### 安装到全局

```bash
# 复制到用户全局 skill 目录
cp -r chaoxing-skill/skills/chaoxing ~/.claude/skills/
# 或
cp -r chaoxing-skill/skills/chaoxing ~/.cursor/skills/
```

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

运行测试脚本验证安装：

```bash
python skills/chaoxing/tests/test_basic.py
```

## 使用示例

安装后，你可以直接向你的 AI Agent 提问：

### Claude Code

```
# 查询课程
帮我查询学习通的课程列表

# 查询班级信息
查询课程 236123335 的班级信息

# 管理知识图谱
查看课程 236123335 的知识图谱
```

### Cursor / Codex / 其他 Agent

使用相同的方式提问，Agent 会自动识别并调用相应的 skill。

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

## 更新 Skill

```bash
# 使用 skills 命令更新
npx skills update chaoxing

# 或手动更新
cd chaoxing-skill
git pull
npx skills add ./
```

## 卸载

```bash
# 使用 skills 命令卸载
npx skills remove chaoxing

# 或手动删除
rm -rf ./.claude/skills/chaoxing
rm -rf ~/.claude/skills/chaoxing
```

---

**需要帮助？** 查看 [常见问题](FAQ.md) 或 [提交 Issue](https://github.com/xvshiting/chaoxing-teaching-skill/issues)
