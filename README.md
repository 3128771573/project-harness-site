# Project Harness

一个个人网站项目，包含公开内容、代码分享、交互实验、在线练习和账号管理。前端使用 Vue 3 与 Vite，后端使用 FastAPI、SQLAlchemy 与 PostgreSQL 16。

[主站](https://platformharness.ltd/) · [代码库](https://platformharness.ltd/code) · [实验站](https://test.platformharness.ltd/) · [运行状态](https://status.platformharness.ltd/) · [短链](https://s.platformharness.ltd/)

## 系统架构

```mermaid
flowchart TD
    Browser["访客浏览器"] -->|"HTTPS"| Edge["Cloudflare · Nginx"]
    Edge -->|"主域名"| Main["主站 · Vue 3<br/>首页 · 个人空间 · 后台"]
    Edge -->|"test 子域名"| Labs["实验站 · 静态页面<br/>Fourier Canvas 与交互实验"]
    Edge -->|"s 子域名"| Short["短链 · Python<br/>重定向与点击统计"]
    Edge -->|"status 子域名"| Status["状态站 · 静态页面<br/>主站与短链运行状态"]
    Main -->|"/api/v1，经 Nginx 代理"| API["FastAPI · SQLAlchemy<br/>账号 · 权限 · 订单 · 代码库"]
    API --> DB[("PostgreSQL · 业务与状态历史")]
    API --> Files[("持久文件 · 上传与附件")]
    Short --> ShortDB[("SQLite · 短链数据")]
    Labs --> Stats["实验站访问计数服务"]
    Status -.->|"站点状态"| API
    Status -.->|"服务状态"| Short
```

更多路由、数据存储和权限边界见[架构说明](docs/architecture.md)。

[两步验证与通行密钥](docs/authentication.md)详解扫码绑定、Face ID 登录、挑战验签和恢复码流程。

## 功能与代码位置

| 功能 | 源码 |
| --- | --- |
| 首页、个人空间、后台管理 | [Vue 页面与路由](frontend/src/) |
| 账号、通行密钥、权限、订单工作台、代码库 | [FastAPI 应用](backend/app/) |
| 马原刷题、FOC Lab、在线试玩 | [练习页](frontend/src/views/MarxPracticeView.vue) · [FOC Lab](frontend/public/foc/) · [试玩](frontend/public/play/) |
| 测试子站、Fourier Canvas、短链服务 | [子站首页](ops/subdomain-home/) · [Fourier Canvas](ops/subdomain-home/fourier/) · [短链](ops/subdomain-shortlink/) |
| 独立状态页、数据库初始化与迁移 | [状态页](status-site/) · [数据库结构](db/) |

## 本地启动

准备 Python 3.12、Node.js 20 和 PostgreSQL 16。已有本地 PostgreSQL 时，可以直接创建开发库。也可以用 Docker 在本机启动一个实例。

```bash
docker run --detach --name harness-local-db --publish 127.0.0.1:5432:5432 --env POSTGRES_USER=harness --env POSTGRES_PASSWORD=harness_local_only --env POSTGRES_DB=harness --volume harness-local-db:/var/lib/postgresql/data postgres:16-alpine
```

在 `backend/.env` 写入开发配置。替换 JWT 密钥与管理员密码的占位值，管理员密码至少 8 位并包含至少三类字符。首次启动会创建数据库表、初始化角色和权限，并在空库中按下列配置创建开发管理员。

```dotenv
DATABASE_URL=postgresql+asyncpg://harness:harness_local_only@127.0.0.1:5432/harness
JWT_SECRET=replace_with_your_random_local_secret
UPLOAD_DIR=./uploads
SUPERADMIN_USERNAME=harness_dev
SUPERADMIN_PASSWORD=replace_with_a_local_password
```

从仓库根目录打开两个终端，分别启动后端和前端。

```bash
# 后端终端
cd backend
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

```bash
# 前端终端
cd frontend
npm ci
npm run dev -- --host 127.0.0.1
```

打开 [http://localhost:5173](http://localhost:5173)。Vite 将 `/api` 转发到本地后端。可访问 [API 健康检查](http://localhost:8000/api/v1/health) 确认服务已启动。

本地调试订单或验证器两步验证功能时，还需在 `backend/.env` 配置 `ORDER_DATA_KEY`。可用以下命令生成 32 字节 Base64 开发密钥，并在使用同一开发库时保留它。

```bash
python -c "import base64, secrets; print(base64.b64encode(secrets.token_bytes(32)).decode())"
```

## 验证与数据准备

| 目的 | 在对应目录运行 |
| --- | --- |
| 检查 Vue 组件和构建 | `frontend/` 中运行 `node check-sfc.mjs` 与 `npm run build` |
| 运行后端回归 | `backend/` 中安装 `requirements-dev.txt` 并运行 `python -m pytest` |
| 准备题库 | 从仓库根目录运行 `python ops/import-marx-bank.py INPUT.docx frontend/public/practice/marx-bank.json`。如要提供 Word 下载，将原件另存为同目录的 `marx-bank.docx` |

文档分享页提供[示例](frontend/public/resources/example/)。实际题库、分享文件、生产数据库、日志和密钥由部署环境单独管理。Compose 与运维工具需要根据目标环境配置域名、证书和存储路径。
