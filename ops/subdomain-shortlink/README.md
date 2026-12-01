# 短链服务（s.platformharness.ltd）

源码：`app.py`（Python 3 标准库单文件，无第三方依赖）。服务器部署在 `/srv/subdomain-short/app.py`，容器 `harness-subdomain-short`，数据 `/srv/subdomain-short/links.db`（SQLite WAL：`links` + `settings` 策略表）。

站外链接：默认仅管理员可建（管理端 `/admin/new` 勾选「允许站外域名」或带令牌调 API），公开接口仍白名单；策略 `/admin/policy` 可切 off/admin/all（all=开放重定向，慎用）。

安全（2026-10-31）：`/admin` 与 `/api/admin/*` 由 Cloudflare Access（两个应用）+ 原令牌双重保护，源站 nginx 只接受 CF 回源（直连 403）；脚本调用后台 API 需 Access Service Token。

能力（2026-10-31 v2）：后台新建并预览二维码（`/admin/new`，自托管 `qrcode.js`）、溯源（`source`/`actor`/`created_ip`，机器记服务名、人工记 IP）、服务启停（`/admin/power`、`POST /api/admin/power`、公开 `GET /api/status`，停用后创建/跳转 503）、随机 6 位短链或自定义别名、过期时间（`expires_in` / `expires_at`，到期 410）、批量生成 `POST /api/create/batch`、管理端批量导入、策略页 `/admin/policy`（默认/最大有效期、过期保留天数、ID 长度）、管理端统计卡/搜索/筛选/详情、公开元数据 `GET /api/item/<id>`、`POST /api/admin/purge` 清理过期。

- 完整 API 文档：[`docs/shortlink-service-20261031.md`](../../docs/shortlink-service-20261031.md)
- 快速验证：`curl -s https://s.platformharness.ltd/healthz`
- 管理令牌：`ssh harness 'cat /srv/subdomain-short/admin.token'`
- 重建容器：

```bash
docker run -d --name harness-subdomain-short --restart unless-stopped \
  --network harness_harness-net -v /srv/subdomain-short:/data \
  python:3.12-alpine python3 -u /data/app.py
```

改 `app.py` 后：上传到 `/srv/subdomain-short/app.py` → `docker restart harness-subdomain-short`（数据不丢，旧库自动补列迁移）→ `curl https://s.platformharness.ltd/healthz`。
