# 学习通登录指南

## 登录方式

### 方式一：扫码登录（推荐）

**优点：** 安全、无需输入密码、不易触发验证码

**流程：**
1. 打开浏览器访问 `https://passport2.chaoxing.com/login`
2. 使用学习通 APP 扫描二维码
3. 登录成功后保存 Cookie

**Cookie 保存位置：** `~/.chaoxing/cookies.json`

### 方式二：Cookie 登录

如果已有有效的 Cookie，可以直接加载使用。

### 验证登录状态

访问用户信息 API：
```
GET https://i.chaoxing.com/base/user/getuserinfo
```

成功响应：
```json
{
  "result": true,
  "msg": {
    "name": "张三",
    "studentNo": "20240001",
    "school": "某某大学"
  }
}
```

## 关键 Cookie

| Cookie 名称 | 说明 |
|------------|------|
| `JSESSIONID` | 会话标识 |
| `UID` / `uid` | 用户 ID |
| `uf` | 用户标识 |

## Cookie 有效期

- 默认有效期：约 7 天
- 过期后需要重新登录

## 常见问题

### 登录后立即过期

检查 Cookie 的 domain 是否为 `.chaoxing.com`

### 触发验证码

使用扫码登录，减少账号密码登录频率
