# 学习通 API 参考文档

> 本文档是已观察端点的简要记录，不是完整或稳定的官方 API 契约。调用前应通过已认证页面发现必要参数；不要硬编码其他账号的 `cpi`、`openc` 等上下文字段。

## 基础 URL

- 登录：`https://passport2.chaoxing.com`
- 个人中心：`https://i.chaoxing.com`
- 课程平台：`https://mooc1-1.chaoxing.com`

## 认证相关

### 获取用户信息

```
GET /base/user/getuserinfo
Host: i.chaoxing.com
```

**响应：**
```json
{
  "result": true,
  "msg": {
    "name": "用户名",
    "studentNo": "学号",
    "school": "学校"
  }
}
```

## 课程相关

### 课程列表

```
GET /visit/interaction
Host: mooc1-1.chaoxing.com
```

需要解析 HTML 提取课程信息。

### 课程详情

```
GET /visit/stucoursemiddle?courseId={course_id}&clazzid={class_id}
Host: mooc1-1.chaoxing.com
```

## 作业相关

### 作业列表

```
GET /work/getAllWork?courseId={course_id}&clazzid={class_id}
```

### 作业详情

```
GET /work/doHomeWork?courseId={course_id}&workId={work_id}
```

## 签到相关

当前 Skill 尚未提供稳定的签到脚本。以下端点仅供后续调研，不得将其描述为已实现能力。

### 检查签到

```
GET /active/getCourseActiveList?courseId={course_id}
```

### 签到信息

```
GET /sign/getSignDetail?activeId={active_id}
```

## 注意事项

1. 大部分 API 需要 Cookie 认证
2. 部分请求需要特定的 Referer 和 User-Agent
3. 频繁请求可能触发限流
