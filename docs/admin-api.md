# 后台管理 API 对接文档

本文档供前端开发后台管理页面使用。当前后台第一版只包含用户管理。

## 1. 基本信息

- Base URL: `http://127.0.0.1:8000`
- 后台接口前缀: `/admin`
- 鉴权方式: `Authorization: Bearer <token>`
- 管理员账号:
  - 登录邮箱: `admin@example.com`
  - 用户名: `admin`
  - 密码: `123456`

注意：登录接口使用的是 `email + password`，不是 `username + password`。

## 2. 接入流程

1. 调用 `POST /auth/login` 登录管理员账号。
2. 从响应中取 `token`。
3. 请求所有 `/admin/*` 接口时，在请求头带上：

```http
Authorization: Bearer <token>
```

如果 token 对应的用户不是管理员，后台接口会返回 `403`。

## 3. 数据结构

### User

```json
{
  "id": 1,
  "username": "admin",
  "email": "admin@example.com",
  "is_admin": true,
  "is_active": true
}
```

字段说明：

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `id` | number | 用户 ID |
| `username` | string | 用户名，长度 4-20 |
| `email` | string | 邮箱，也是登录账号 |
| `is_admin` | boolean | 是否管理员 |
| `is_active` | boolean | 是否启用；禁用后无法登录，也无法继续调用受保护接口 |

## 4. 登录接口

### POST `/auth/login`

管理员和普通用户共用该登录接口。

请求体：

```json
{
  "email": "admin@example.com",
  "password": "123456"
}
```

成功响应 `200`：

```json
{
  "user": {
    "id": 1,
    "username": "admin",
    "email": "admin@example.com",
    "is_admin": true,
    "is_active": true
  },
  "token": "eyJ..."
}
```

前端建议：

- 如果 `user.is_admin !== true`，不要进入后台页面。
- 如果接口返回 `403` 且 `detail` 为用户被禁用，清理本地 token 并跳回登录页。

常见错误：

| 状态码 | 场景 |
| --- | --- |
| `400` | 用户不存在、邮箱或密码错误 |
| `403` | 用户已被禁用 |
| `422` | 请求体字段格式不合法 |

## 5. 用户列表

### GET `/admin/users`

分页查询用户列表。需要管理员 token。

请求头：

```http
Authorization: Bearer <token>
```

Query 参数：

| 参数 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `page` | number | `1` | 页码，从 1 开始，最小 1 |
| `page_size` | number | `20` | 每页条数，最小 1，最大 100 |
| `keyword` | string | 无 | 按邮箱或用户名模糊搜索 |
| `is_admin` | boolean | 无 | 传 `true` 只看管理员，传 `false` 只看普通用户 |
| `is_active` | boolean | 无 | 传 `true` 只看启用用户，传 `false` 只看禁用用户 |

示例请求：

```http
GET /admin/users?page=1&page_size=20&keyword=admin&is_admin=true&is_active=true
Authorization: Bearer <token>
```

成功响应 `200`：

```json
{
  "total": 1,
  "page": 1,
  "page_size": 20,
  "items": [
    {
      "id": 1,
      "username": "admin",
      "email": "admin@example.com",
      "is_admin": true,
      "is_active": true
    }
  ]
}
```

前端分页计算：

```ts
const totalPages = Math.ceil(total / page_size)
```

前端建议：

- 列表列：`ID`、`用户名`、`邮箱`、`角色`、`状态`、`操作`。
- `is_admin=true` 显示为“管理员”，否则显示“普通用户”。
- `is_active=true` 显示为“启用”，否则显示“禁用”。
- 搜索框建议绑定 `keyword`。
- 角色和状态筛选用下拉框或分段控件。

## 6. 用户详情

### GET `/admin/users/{user_id}`

查询单个用户详情。需要管理员 token。

示例请求：

```http
GET /admin/users/1
Authorization: Bearer <token>
```

成功响应 `200`：

```json
{
  "id": 1,
  "username": "admin",
  "email": "admin@example.com",
  "is_admin": true,
  "is_active": true
}
```

常见错误：

| 状态码 | 场景 |
| --- | --- |
| `401` | 未携带 token 或 token 格式不正确 |
| `403` | token 用户不是管理员，或用户已禁用 |
| `404` | 用户不存在 |

## 7. 更新用户

### PATCH `/admin/users/{user_id}`

更新用户基础管理字段。需要管理员 token。

可更新字段：

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `username` | string | 用户名，长度 4-20 |
| `is_admin` | boolean | 是否管理员 |
| `is_active` | boolean | 是否启用 |

请求体可以只传需要更新的字段。

示例：禁用用户

```http
PATCH /admin/users/2
Authorization: Bearer <token>
Content-Type: application/json

{
  "is_active": false
}
```

示例：启用用户并设为管理员

```http
PATCH /admin/users/2
Authorization: Bearer <token>
Content-Type: application/json

{
  "is_active": true,
  "is_admin": true
}
```

示例：修改用户名

```http
PATCH /admin/users/2
Authorization: Bearer <token>
Content-Type: application/json

{
  "username": "newname"
}
```

成功响应 `200`：

```json
{
  "id": 2,
  "username": "newname",
  "email": "user@example.com",
  "is_admin": false,
  "is_active": true
}
```

后端保护规则：

- 管理员不能禁用当前登录的自己。
- 管理员不能取消当前登录自己的管理员权限。
- 当前版本不支持删除用户，只能禁用/启用。

常见错误：

| 状态码 | 场景 |
| --- | --- |
| `400` | 没有传任何可更新字段 |
| `400` | 试图禁用当前管理员账号 |
| `400` | 试图取消当前管理员自己的管理员权限 |
| `401` | 未携带 token 或 token 格式不正确 |
| `403` | token 用户不是管理员，或用户已禁用 |
| `404` | 用户不存在 |
| `422` | 字段格式不合法，例如 `username` 太短 |

## 8. 错误响应格式

FastAPI 默认错误格式通常如下：

```json
{
  "detail": "仅管理员可访问"
}
```

字段校验错误通常如下：

```json
{
  "detail": [
    {
      "type": "string_too_short",
      "loc": ["body", "username"],
      "msg": "String should have at least 4 characters",
      "input": "abc"
    }
  ]
}
```

前端建议：

- 如果 `detail` 是字符串，直接 toast 展示。
- 如果 `detail` 是数组，取第一条的 `msg` 展示，或统一展示“参数格式错误”。
- `401` / `403` 可以统一跳登录页，但 `403` 非管理员场景建议显示“无后台权限”。

## 9. 前端页面建议

后台页面可以先做 2 个页面：

### 登录页

- 邮箱输入框，默认可填 `admin@example.com`。
- 密码输入框。
- 登录成功后保存 token，并跳转用户管理页。
- 登录成功但 `user.is_admin=false` 时，提示“该账号没有后台权限”。

### 用户管理页

- 顶部筛选：
  - 关键字搜索：`keyword`
  - 角色筛选：全部 / 管理员 / 普通用户
  - 状态筛选：全部 / 启用 / 禁用
- 表格：
  - ID
  - 用户名
  - 邮箱
  - 角色
  - 状态
  - 操作
- 操作按钮：
  - 启用 / 禁用
  - 设为管理员 / 取消管理员
  - 修改用户名
- 操作后重新请求当前页列表。

## 10. Fetch 示例

```ts
const API_BASE = "http://127.0.0.1:8000";

export async function adminLogin(email: string, password: string) {
  const res = await fetch(`${API_BASE}/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });

  if (!res.ok) throw await res.json();
  return res.json();
}

export async function getAdminUsers(token: string, params: {
  page?: number;
  page_size?: number;
  keyword?: string;
  is_admin?: boolean;
  is_active?: boolean;
}) {
  const search = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== "") {
      search.set(key, String(value));
    }
  });

  const res = await fetch(`${API_BASE}/admin/users?${search.toString()}`, {
    headers: { Authorization: `Bearer ${token}` },
  });

  if (!res.ok) throw await res.json();
  return res.json();
}

export async function updateAdminUser(token: string, userId: number, data: {
  username?: string;
  is_admin?: boolean;
  is_active?: boolean;
}) {
  const res = await fetch(`${API_BASE}/admin/users/${userId}`, {
    method: "PATCH",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify(data),
  });

  if (!res.ok) throw await res.json();
  return res.json();
}
```

