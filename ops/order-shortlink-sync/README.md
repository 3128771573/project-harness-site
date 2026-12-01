# 订单短链失效同步（已停用）

2026-11-01用户确认“由订单规则决定，短链平台永不过期”，已移除订单同步cron、将sync.py入口改为停用、恢复2条订单短链为永久。当前代码运行不读订单或写短链；新链接仍由订单页显式指定never。专项入口retire.py先备份再限定范围恢复，5项隔离回归已通过。当前规则、发布号和回滚见 [最新交付](../../docs/order-shortlink-permanent-20261101.md)。以下为历史说明，不得据此重新启用旧任务或deploy.py。

用户要求订单链接到期/撤销时，在短链平台也失效。本任务仅更新短链服务与宿主定时任务，不改主站应用、数据库结构、密钥、端口或订单数据。

每分钟由 root cron 调用 `sync.py`：读取短链 SQLite 中仍有效的本站订单目标，私密令牌只转换为 SHA-256；通过既有 `docker exec` 的标准输入交给后端容器中的 `probe.py`。探针使用既有 SQLAlchemy 连接，PostgreSQL 事务显式 READ ONLY，只读取编号、查询开关、链接开关/版本、到期时间和撤销状态，不读取联系人、密文、图片或授权记录。不增加公开接口，不读取/传递管理令牌，不生成查询授权。

对已失效短链只更新 `expires_at=当前UTC时间`，保留短链与历史订单。已有过期记录不再处理，不延长人工短链有效期，也不自动复活已过期短链。并发改换目标的记录通过 WHERE target 比较保护；全部批次成功后才写 SQLite，探针失败不把未知状态判为失效。

规则与现有订单接口一致：专用链接不存在、撤销、策略版本改变、关闭通道、单条到期或结束后的宽限期届满即失效；普通查询与签收二维码在记录不存在或查询关闭时失效；新版签收二维码的校验标识与当前访问版本不匹配时，其短链也失效。订单完成本身不关闭普通查询；全站临时维护/暂停不批量永久注销短链。归档不改变原查询规则。

短链服务 `cache_get` 对主站 `/lookup`、`/lookup/confirm` 和旧 `/orders`、`/orders/receipt` 重新读 SQLite，防止旧的永久缓存绕过同步结果；其他短链缓存照常。失效后短链与其二维码落到现有 410 页面，公开/管理元数据显示 expired。二维码图片本身不变。

部署位置 `/srv/subdomain-short/order-sync/{sync.py,probe.py}`，root 0700 目录、脚本 0600；独立 cron `/etc/cron.d/harness-order-shortlinks`（每分钟）。状态 `/srv/subdomain-short/order-sync/state.json` 仅有时间、成功与计数，日志 `/var/log/harness-order-shortlinks.log` 只记变更计数/通用错误，不含原链接或客户资料。`sync.lock` 防止任务重叠。正常约一分钟内同步；停机或数据库故障时会延迟，原订单接口仍执行自己的权限/过期检查。

先备份并校验当前短链 app 与 SQLite，再候选验证、只读预览、切换 app 并重启短链容器、执行首次同步并安装 cron。发布脚本使用项目公共发布锁，基线漂移时停止；只读预览命令为 `/usr/bin/python3 /srv/subdomain-short/order-sync/sync.py --dry-run`。

本机回归（仅合成 SQLite/HTTP 资料，依赖现有测试包）：

```powershell
$env:PYTHONPATH='D:\ds harness\website\backend\.test-packages'
& backend/.venv/Scripts/python.exe ops/order-shortlink-sync/test_sync.py
```

另在临时 PostgreSQL 16 容器验证实际 SQL 与只读事务，容器无公开端口、使用独立合成凭据，完成后移除。无需重跑前端构建。

回滚只禁用本次独立 cron，并恢复备份中的短链 app、重启该容器。不导入数据库备份，不恢复已经失效的订单授权；已正确置为过期的短链保留失效状态。具体发布号、备份和验收见 `docs/order-shortlink-expiry-20261031.md`。

2026-10-31 签收扫码增强：sync.py 只传新版 qr 标识的 SHA-256，probe.py 在只读事务中与当前访问版本的标识哈希比较；不传明文标识。已有签收短链原址升级和版本见 [交付](../../docs/receipt-scans-20261031.md)。
