# Project Harness

个人站点源码快照。应用版本为前端 0.42.0、后端 0.25.0。技术栈为 Vue 3、Vite、FastAPI、SQLAlchemy 和 PostgreSQL 16。

| 目录 | 内容 |
| --- | --- |
| `frontend/` | 公开主站、后台、代码库、订单工作台、练习页和 FOC Lab |
| `backend/` | API、登录与通行密钥、权限、会话、订单和代码库 |
| `status-site/` | 独立运行状态页 |
| `ops/` | 测试子站、Fourier Canvas、短链与统计服务、代码示例和部署工具 |
| `db/` | 初始化与迁移 SQL |

## 本地开发

1. 使用 PostgreSQL 16 创建开发数据库。以 `.env.example` 为参考配置 `DATABASE_URL`、自己的 `JWT_SECRET` 和本地 `UPLOAD_DIR`。若需初始化开发管理员，另外设置 `SUPERADMIN_USERNAME` 和 `SUPERADMIN_PASSWORD`。
2. 从 `backend/` 安装 `requirements.txt`，运行 `uvicorn app.main:app --host 127.0.0.1 --port 8000`。
3. 从 `frontend/` 运行 `npm ci` 和 `npm run dev`。Vite 会把 API 请求转发到本地 8000 端口。

前端可运行 `node check-sfc.mjs` 和 `npm run build`。后端测试使用隔离数据库，安装 `requirements-dev.txt` 后从 `backend/` 运行 `pytest`。Compose 与运维脚本保留原拓扑，使用前需按自己的环境配置路径、域名和证书。

## 数据与资源

- 马原刷题的页面和导入脚本已保留。用有权使用的原题库运行 `python ops/import-marx-bank.py INPUT.docx frontend/public/practice/marx-bank.json`。如需提供 Word 下载，将原件另存为同目录的 `marx-bank.docx`。
- 文档分享功能带有虚构示例 `/resources/example/`。实际文档、专用链接和二维码由部署方单独配置。
- 示例代码和公开第三方资源随源码提供，许可证见对应目录。生产数据、环境文件、真实上传、历史日志和部署备份由各自环境管理。
