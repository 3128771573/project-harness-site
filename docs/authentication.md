# 两步验证与通行密钥

Harness 有两条登录路径。密码入口先验证密码和图形验证码，已开启两步验证的账号还要提交动态码或恢复码。通行密钥入口请设备完成身份确认，再用公钥签名验证直接登录。两条路径验证成功后都会创建同一套账号会话。

| 机制 | 登录时提供什么 | 服务端保存什么 |
| --- | --- | --- |
| 密码 | 账号密码 | bcrypt 密码哈希 |
| 验证器两步验证 | 六位动态码，或者一枚一次性恢复码 | AES-GCM 加密的 TOTP 共享密钥、恢复码的带密钥摘要、上次接受的时间步 |
| 通行密钥 | 系统验证后生成的 WebAuthn 签名 | 凭证标识、公钥、账号关联、签名计数和使用时间 |

## 验证器两步验证

### 扫码绑定

1. 在「登录安全」里输入当前密码。后端复核会话和密码，用安全随机源生成 20 字节共享密钥，再把它编码成 Base32。
2. 后端把密钥和参数装进 `otpauth://` 地址，设置为 HMAC-SHA1、六位数字、30 秒一个时间步。前端在浏览器内把地址转成二维码。手机扫码保存的是这份共享密钥，之后可以离线计算动态码。
3. 绑定申请限当前登录会话，10 分钟有效。输入一个有效动态码后，后端正式启用两步验证、撤销其他登录会话，并在这次操作结果中展示十枚可下载的恢复码。

扫码二维码和手动密钥的权限相同。能读取其中任意一种的人，就能在设置有效后生成同一账户的动态码。 [RFC 6238](https://www.rfc-editor.org/rfc/rfc6238.html)

### 密码登录的第二步

服务器根据当前 Unix 时间计算 `floor(秒数 / 30)`，再用共享密钥对这个时间步做 HMAC，按 TOTP 规则取出六位数字。验证器按同一规则独立计算。服务器检查当前时间步和前后各一个时间步，以容许少量时钟差。每个账号保存上次接受的时间步，后续只接受更晚的时间步。 [RFC 6238](https://www.rfc-editor.org/rfc/rfc6238.html)

```mermaid
sequenceDiagram
    actor User as 用户
    participant Browser as 登录页
    participant API as FastAPI
    User->>Browser: 输入账号、密码和图形验证码
    Browser->>API: 请求密码登录
    API-->>Browser: 密码正确且开启了两步验证，返回临时票据
    User->>Browser: 输入动态码或恢复码
    Browser->>API: 提交票据和第二因子
    API->>API: 验证并消费动态码时间步或恢复码
    API-->>Browser: 签发账号会话
```

临时登录票据有效期为五分钟。服务器保存票据摘要，并把票据绑定到账号、密码版本和发起验证的客户端。第二步成功后删除票据，账号锁将票据和恢复码的消费与会话创建串行化。失败会进入登录限速。图形验证码在第一步消耗，用于限制自动化尝试。

恢复码在启用两步验证时随机生成。数据库保存带密钥摘要，成功使用一枚就从可用列表移除。没有可用验证器时，可输入密码和一枚未用过的恢复码登录。关闭验证器也要求当前密码，以及动态码或一枚恢复码。

## WebAuthn 通行密钥

### 添加通行密钥

1. 用户在已登录的「登录安全」页面确认当前密码。账号已开启两步验证时，还需要动态码或恢复码。
2. 服务器生成随机注册挑战。浏览器调用 `navigator.credentials.create()`，要求创建可发现凭证并完成设备上的用户验证。iPhone 可由系统引导使用 Face ID。
3. 设备或密码管理器创建并管理密钥对。浏览器把注册结果交给服务端。后端用 WebAuthn 库校验挑战、站点来源、站点标识（RP ID）和用户验证标志，再保存凭证标识、公钥和账号关联。

Face ID 在设备上完成。签名用的私钥由认证器或凭证提供方管理，网站收到的是 WebAuthn 注册结果和签名证明。 [WebAuthn 规范](https://www.w3.org/TR/webauthn-3/)

### 使用通行密钥登录

```mermaid
sequenceDiagram
    actor User as 用户
    participant Browser as 浏览器
    participant Device as 系统认证器
    participant API as FastAPI
    User->>Browser: 点击使用通行密钥登录
    Browser->>API: 请求登录挑战
    API-->>Browser: 返回随机挑战和站点标识
    Browser->>Device: 请求该站点的可发现凭证
    Device->>User: 请用 Face ID 或设备解锁方式确认
    User-->>Device: 完成设备验证
    Device-->>Browser: 返回签名和凭证标识
    Browser->>API: 提交签名与浏览器验证数据
    API->>API: 消费挑战，校验来源和签名
    API-->>Browser: 签发账号会话
```

可发现凭证允许系统先按站点找出可用账号，因此登录页无需预填用户名。服务器用凭证标识定位账号和公钥，同时核对返回的用户标识。验证库使用已存公钥检查签名，并核对当前挑战、HTTPS 来源、RP ID、用户验证标志及签名计数。来源受主站白名单限制，跨来源 WebAuthn 响应会被拒绝。 [WebAuthn 规范](https://www.w3.org/TR/webauthn-3/)

签名覆盖认证器数据与浏览器客户端数据的 SHA-256 摘要。前者包含站点标识的哈希和用户验证标志，后者包含发起验证的网页来源、挑战值和操作类型。这使签名同时绑定网站和当次登录。TOTP 动态码只随共享密钥和时间变化，因此没有站点绑定。 [WebAuthn 规范](https://www.w3.org/TR/webauthn-3/) · [RFC 6238](https://www.rfc-editor.org/rfc/rfc6238.html)

注册和登录挑战在服务端三分钟后失效。提交登录验证时，后端先用数据库的条件更新消费挑战，再检查证明。即使两个请求同时提交同一挑战，也只有一个能进入验签。密钥注册还绑定当前登录会话和账号验证状态。

通行密钥可逐把移除。移除后，该凭证失去登录资格，已建立的会话仍可从会话管理手动结束。管理员重置密码时会吊销该账号的现有会话并移除通行密钥。

## 代码入口与验证

| 要查看什么 | 代码位置 |
| --- | --- |
| 登录页如何选择两条路径 | [LoginView.vue](../frontend/src/views/LoginView.vue) |
| 绑定二维码、下载恢复码 | [AccountMfaPanel.vue](../frontend/src/components/AccountMfaPanel.vue) |
| 动态码计算、恢复码消费 | [MFA 服务](../backend/app/services/mfa.py) |
| 两步验证设置、登录限速和会话签发 | [MFA 路由](../backend/app/routers/mfa.py) · [登录路由](../backend/app/routers/auth.py) · [登录安全服务](../backend/app/services/login_security.py) |
| 浏览器 WebAuthn 调用 | [通行密钥设置面板](../frontend/src/components/AccountPasskeysPanel.vue) · [WebAuthn 工具](../frontend/src/utils/passkeys.js) |
| 服务端通行密钥挑战与验签 | [通行密钥路由](../backend/app/routers/passkeys.py) |
| 会话、凭证及挑战的 PostgreSQL 结构 | [模型](../backend/app/models.py) · [会话服务](../backend/app/services/sessions.py) |

隔离验收覆盖 TOTP 绑定、动态码和恢复码的一次性消费，以及通行密钥绑定、免密登录、来源与用户验证检查、重复提交拦截和移除。浏览器端用移动视口与虚拟认证器跑通流程。 [TOTP 回归](../backend/tests/test_mfa.py) · [通行密钥签名验收](../ops/security-release/verify_passkeys.py)
