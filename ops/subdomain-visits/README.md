# 子域名运行日志采集器

由用户明确要求主站后台统一查看子域访问而增加。数据源为 nginx 三个白名单域的 JSONL，不是页面JS追踪，也不混入主站页面分析。

线上 cron `/etc/cron.d/harness-subdomain-visits` 每分钟调用本目录部署副本的 collector.py。原始缓冲、锁和成功游标位于宿主 `/data/harness/subdomain-logs/`，每次只顺序读取有界批次、经后端私有 CLI 入库，再保存游标；重启/重放按请求ID去重。超管在主站访问记录中选择站点，普通管理员不能读取新表。

排查先只读查看 collector-state.json 的 last_ok/malformed、collector.log 的通用结果，以及后台“最近同步/积压”；不要把原始JSONL、IP、UA或短链路径复制进聊天。后端不可用时保留未确认内容，不通过清空缓冲“修复”。手工运行 collector.py 会按授权采集真实请求，不能误称只读预检。

发布与回滚使用 [专项入口](../subdomain-visits-release/README.md)。该入口固定本次基线，未来使用先核对版本；新的 nginx 和持久挂载不能被旧配置覆盖。完整当前哈希、验证范围、保留策略和回滚见 [交付](../../docs/subdomain-visits-20261031.md)。
