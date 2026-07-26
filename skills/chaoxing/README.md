# 学习通自动化技能 (Chaoxing Skill)

> 安全、可靠的学习通平台自动化工具集

## 简介

这是一个为 Quenda Agent 设计的技能包，用于自动化超星学习通平台的常见操作。通过提供一系列脚本和规范文档，帮助用户安全地查询和管理课程内容。

## 核心特性

### 🔒 安全优先
- 所有写操作需要明确确认
- 敏感数据（姓名、学号、成绩）按规范处理
- 支持 dry-run 模式预览变更
- 完整的错误分类和恢复建议

### 📊 功能完善
- **查询能力**: 课程、班级、作业、考试、学生名单等
- **管理能力**: 课程图谱、题库、章节、讨论等
- **创作能力**: 题目创建、随堂测试、试卷等

### 🛠️ 易于使用
- 统一的 JSON 输出格式
- 完善的命令行接口
- 详细的错误提示
- 自动参数发现

## 快速开始

### 1. 安装依赖

```bash
pip install requests playwright
playwright install chromium
```

### 2. 登录

```bash
# 扫码登录（推荐）
python scripts/chaoxing_qr_login.py

# Cookie 将保存到 ~/.chaoxing/cookies.json
```

### 3. 查询课程

```bash
# 学生课程
python scripts/get_student_courses.py --output json

# 教师课程
python scripts/get_teacher_courses.py --output json

# 课程班级
python scripts/get_course_classes.py <course_id>
```

## 能力路由

| 用户意图 | 脚本 | 风险等级 |
|---------|------|---------|
| 扫码登录 | `chaoxing_qr_login.py` | 认证 |
| 查询学生课程 | `get_student_courses.py` | 只读 |
| 查询教师课程 | `get_teacher_courses.py` | 只读 |
| 查询课程班级 | `get_course_classes.py` | 只读 |
| 查询学生名单 | `get_student_list.py` | 敏感只读 |
| 查询作业列表 | `get_homework_list.py` | 只读 |
| 查询考试列表 | `manage_exam.py --action list` | 只读 |
| 查看课程图谱 | `manage_course_modules.py course-graph list` | 只读 |
| 新建题目 | `manage_authoring.py question-create` | 写操作 |
| 新建随堂测试 | `manage_authoring.py quiz-create` | 写操作 |

完整能力列表请查看 [SKILL.md](.quenda/skills/chaoxing/SKILL.md)

## 安全机制

### 风险等级

| 等级 | 说明 | 执行规则 |
|-----|------|---------|
| 只读 | 课程、班级、活动列表 | 可直接执行 |
| 敏感只读 | 名单、学号、成绩 | 只返回必要字段，保存前确认 |
| 写操作 | 发布、评分、配置 | 执行前确认，执行后验证 |
| 高风险 | 删除、批量覆盖 | 默认拒绝自动执行 |

### 写操作确认

所有写操作遵循三步流程：

1. **Dry-run**: 预览变更，不执行
2. **用户确认**: 展示目标和影响范围
3. **执行验证**: 执行并回读验证

```bash
# 第一步：预览
python scripts/manage_authoring.py question-create <course_id> --spec question.json

# 第二步：确认后执行
python scripts/manage_authoring.py question-create <course_id> \
  --spec question.json \
  --execute \
  --confirm-token WRITE:<course_id>:question-create
```

## 文档

- [安全与结果契约](references/safety-and-contracts.md) - 错误处理和安全规范
- [API 参考](references/api-reference.md) - 学习通 API 端点
- [内容创作规范](references/authoring.md) - 题目、测试、试卷创建
- [导入模板](references/import-templates.md) - 批量导入规范
- [登录指南](references/login-guide.md) - 登录方式和 Cookie 管理

## 脚本说明

### 核心脚本 (20个)

- **认证**: `chaoxing_qr_login.py`, `chaoxing_api_utils.py`
- **查询**: `get_student_courses.py`, `get_teacher_courses.py`, `get_course_classes.py`, 等
- **管理**: `manage_course_modules.py`, `manage_authoring.py`, `manage_exam.py`
- **工具**: `sync_official_templates.py`, `fill_official_template.mjs`

### 诊断工具 (7个)

仅供开发和调试使用：
- `inspect_*.py` - 页面结构检查
- `observe_browser.py` - 浏览器观察
- `audit_graph_duplicate_resources.py` - 图谱重复检查

## 错误处理

所有脚本遵循统一的错误返回格式：

```json
{
  "success": false,
  "error": "错误描述",
  "error_code": "AUTH_REQUIRED",
  "timestamp": "2025-01-09T10:30:00"
}
```

常见错误码：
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

### v1.0.0 (2025-01-09)

**首次发布**
- ✅ 完整的查询能力（课程、班级、作业、考试等）
- ✅ 完整的管理能力（图谱、题库、章节等）
- ✅ 完善的安全机制和错误处理
- ✅ 5 个参考文档
- ✅ 27 个脚本（20 个核心 + 7 个诊断）

## 许可证

本项目仅供学习和研究使用。

## 贡献

欢迎贡献新的原子能力！请参考 `SKILL.md` 中的规范。

---

**维护者：** Quenda Community  
**状态：** 🟢 稳定发布  
**版本：** 1.0.0
