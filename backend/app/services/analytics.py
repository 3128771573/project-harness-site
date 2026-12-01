"""第一方页面分析：只聚合 PAGE，不把 API 安全日志当成浏览量。"""
from collections import Counter
from datetime import datetime, time, timedelta, timezone
from urllib.parse import urlsplit

from sqlalchemy import distinct, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import settings
from ..models import VisitLog
from . import cache

SITE_TZ = timezone(timedelta(hours=8))
CHANNELS = {
    "direct": "直接或未知", "internal": "站内跳转", "search": "搜索引擎",
    "social": "社交与社区", "referral": "其他外部链接", "other": "其他来源（已合并）",
}


def source_of(referer: str | None, own_hosts: set[str]) -> tuple[str, str]:
    try:
        parts = urlsplit(referer or "")
        host = (parts.hostname or "").lower().removeprefix("www.")
        if parts.scheme not in ("http", "https") or not host:
            return "直接或未知", "direct"
    except ValueError:
        return "直接或未知", "direct"
    if host in own_hosts:
        return "站内跳转", "internal"
    matches = lambda domains: any(host == domain or host.endswith("." + domain) for domain in domains)
    if matches(("baidu.com", "bing.com", "google.com", "google.com.hk", "sogou.com", "so.com", "duckduckgo.com")):
        return host, "search"
    if matches(("github.com", "zhihu.com", "bilibili.com", "weibo.com", "qq.com", "xiaohongshu.com", "reddit.com", "x.com")):
        return host, "social"
    return host, "referral"


def browser_of(ua: str | None) -> str:
    ua = (ua or "").lower()
    if not ua:
        return "未知"
    if any(token in ua for token in ("bot", "spider", "crawler", "headless")):
        return "自动化或爬虫"
    for tokens, name in [(("edg/", "edga/", "edgios/"), "Edge"), (("firefox/", "fxios/"), "Firefox"),
                         (("chrome/", "crios/"), "Chrome"), (("safari/",), "Safari")]:
        if any(token in ua for token in tokens):
            return name
    return "其他"


def device_of(ua: str | None) -> str:
    ua = (ua or "").lower()
    if not ua:
        return "未知"
    if any(token in ua for token in ("bot", "spider", "crawler", "headless")):
        return "自动化或爬虫"
    if "ipad" in ua or "tablet" in ua or ("android" in ua and "mobile" not in ua):
        return "平板"
    if any(token in ua for token in ("mobile", "iphone", "android", "ipod")):
        return "手机"
    return "电脑"


async def traffic_analytics(db: AsyncSession, days: int, host: str, now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    today = now.astimezone(SITE_TZ).date()
    first = today - timedelta(days=days - 1)
    start = datetime.combine(first, time.min, SITE_TZ).astimezone(timezone.utc)
    today_start = datetime.combine(today, time.min, SITE_TZ).astimezone(timezone.utc)
    own_hosts = {host.lower().removeprefix("www."), "platformharness.ltd", "localhost", "127.0.0.1", "::1"}
    key = f"admin:analytics:{days}:{today}:{host}"
    cached = cache.get(key, settings.VISITS_STATS_CACHE_SECONDS)
    if cached is not None:
        return cached
    filters = [VisitLog.method == "PAGE", VisitLog.created_time >= start, VisitLog.created_time <= now]
    total, ips, pages = (await db.execute(select(func.count(), func.count(distinct(VisitLog.ip)),
        func.count(distinct(VisitLog.path))).select_from(VisitLog).where(*filters))).one()
    today_views = (await db.execute(select(func.count()).select_from(VisitLog)
        .where(*filters, VisitLog.created_time >= today_start))).scalar_one()
    # 在数据库内按北京时间分桶，兼容生产 PostgreSQL 和隔离测试 SQLite。
    day = (func.date(VisitLog.created_time, "+8 hours") if db.get_bind().dialect.name == "sqlite"
           else func.date(VisitLog.created_time.op("AT TIME ZONE")("Asia/Shanghai")))
    daily = (await db.execute(select(day, func.count(), func.count(distinct(VisitLog.ip)))
        .where(*filters).group_by(day).order_by(day))).all()
    by_day = {str(row[0]): {"views": row[1], "unique_ips": row[2]} for row in daily}
    trend = [{"date": str(first + timedelta(days=i)), **by_day.get(str(first + timedelta(days=i)), {"views": 0, "unique_ips": 0})}
             for i in range(days)]
    page_rows = (await db.execute(select(VisitLog.path, func.count(), func.count(distinct(VisitLog.ip)))
        .where(*filters).group_by(VisitLog.path).order_by(func.count().desc(), VisitLog.path).limit(12))).all()
    source_counts, channel_counts = Counter(), Counter()
    # 上限限制高基数来源/UA 的内存；未列出的计数归入“其他”，不冒充直接访问。
    source_rows = (await db.execute(select(VisitLog.referer, func.count()).where(*filters)
        .group_by(VisitLog.referer).order_by(func.count().desc()).limit(2000))).all()
    for referer, count in source_rows:
        label, channel = source_of(referer, own_hosts)
        source_counts[(label, channel)] += count
        channel_counts[channel] += count
    remainder = total - sum(channel_counts.values())
    if remainder:
        source_counts[(CHANNELS["other"], "other")] += remainder
        channel_counts["other"] += remainder
    source_list = [{"label": label, "channel": channel, "views": count}
                   for (label, channel), count in source_counts.most_common(10)]
    tail = total - sum(item["views"] for item in source_list)
    if tail:
        source_list.append({"label": "其余来源", "channel": "other", "views": tail})
    ua_rows = (await db.execute(select(VisitLog.user_agent, func.count()).where(*filters)
        .group_by(VisitLog.user_agent).order_by(func.count().desc()).limit(2000))).all()
    browsers, devices = Counter(), Counter()
    for ua, count in ua_rows:
        browsers[browser_of(ua)] += count
        devices[device_of(ua)] += count
    remainder = total - sum(browsers.values())
    if remainder:
        browsers["其他（已合并）"] += remainder
        devices["其他（已合并）"] += remainder
    result = {
        "days": days, "timezone": "Asia/Shanghai", "from_date": str(first), "to_date": str(today),
        "generated_at": now.isoformat(), "page_analysis_enabled": settings.VISIT_LOG_ENABLED,
        "retention_days": settings.log_retention["page_days"],
        "summary": {"page_views": total, "unique_ips": ips, "active_pages": pages, "today_views": today_views,
                    "external_views": sum(channel_counts[c] for c in ("search", "social", "referral"))},
        "trend": trend,
        "pages": [{"path": path, "views": views, "unique_ips": unique} for path, views, unique in page_rows],
        "sources": source_list,
        "channels": [{"key": key, "label": label, "views": channel_counts[key]} for key, label in CHANNELS.items() if channel_counts[key]],
        "devices": [{"label": label, "views": count} for label, count in devices.most_common()],
        "browsers": [{"label": label, "views": count} for label, count in browsers.most_common()],
    }
    cache.put(key, result)
    return result
