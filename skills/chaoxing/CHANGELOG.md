# 更新日志

所有重要的变更都会记录在此文件中。

格式基于 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.0.0/)，
版本号遵循 [语义化版本](https://semver.org/lang/zh-CN/)。

## [1.0.0] - 2025-01-09

### 新增

#### 认证模块
- ✅ 扫码登录功能 (`chaoxing_qr_login.py`)
- ✅ Cookie 管理和自动验证 (`chaoxing_api_utils.py`)

#### 查询模块
- ✅ 学生课程列表查询 (`get_student_courses.py`)
- ✅ 教师课程列表查询 (`get_teacher_courses.py`)
- ✅ 课程班级列表查询 (`get_course_classes.py`)
- ✅ 课程详情查询 (`get_course_detail.py`)
- ✅ 学生名单查询 (`get_student_list.py`)
- ✅ 课程管理配置查询 (`get_course_manage_info.py`)
- ✅ 作业列表查询 (`get_homework_list.py`)
- ✅ 作业题目查询 (`get_homework_questions.py`)
- ✅ 班级活动查询 (`get_class_activities.py`)
- ✅ 考试管理（列表、未交卷、成绩）(`manage_exam.py`)

#### 管理模块
- ✅ 课程模块查看（图谱、题库、考试、章节、讨论）(`manage_course_modules.py`)
- ✅ 内容创作管理（题目、随堂测试、试卷、图谱、章节、讨论）(`manage_authoring.py`)
- ✅ 官方模板同步 (`sync_official_templates.py`)
- ✅ 官方模板填充 (`fill_official_template.mjs`)

#### 安全机制
- ✅ 风险等级分类（只读、敏感只读、写操作、高风险）
- ✅ 写操作三步确认流程（dry-run、确认、验证）
- ✅ 错误分类和错误码
- ✅ 敏感数据处理规范

#### 文档
- ✅ 安全与结果契约 (`references/safety-and-contracts.md`)
- ✅ API 参考 (`references/api-reference.md`)
- ✅ 内容创作规范 (`references/authoring.md`)
- ✅ 导入模板规范 (`references/import-templates.md`)
- ✅ 登录指南 (`references/login-guide.md`)

#### 诊断工具
- ✅ 页面结构检查工具 (`inspect_*.py`)
- ✅ 浏览器观察工具 (`observe_browser.py`)
- ✅ 图谱重复检查工具 (`audit_graph_duplicate_resources.py`)

### 改进
- 📝 统一 JSON 输出格式
- 📝 完善错误处理和提示
- 📝 添加命令行参数支持
- 📝 优化脚本质量（89% 脚本符合标准）

### 安全
- 🔒 默认禁用高风险操作
- 🔒 写操作需要确认令牌
- 🔒 敏感数据最小化返回

---

## 未来规划

### [1.1.0] - 计划中

#### 新增
- 🔜 学习进度查询
- 🔜 视频进度查询
- 🔜 成绩报告查询

#### 改进
- 🔜 添加自动化测试
- 🔜 优化错误提示
- 🔜 性能优化

### [1.2.0] - 计划中

#### 新增
- 🔜 签到管理
- 🔜 批量操作优化
- 🔜 更多导入格式支持

---

**版本格式说明：**
- 主版本号：不兼容的重大变更
- 次版本号：向后兼容的功能新增
- 修订号：向后兼容的问题修复
