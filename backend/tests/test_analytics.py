"""流量口径、北京时间、来源脱敏及管理员权限；只使用隔离 SQLite。"""
from datetime import datetime, timezone

import pytest
from sqlalchemy import select

from tests.test_api import client, database, headers, login  # noqa: F401 fixtures
from app.models import VisitLog
from app.services import cache
from app.services.analytics import browser_of, device_of, source_of, traffic_analytics


@pytest.fixture(autouse=True)
def clear_analytics_cache():
    cache.drop()
    yield
    cache.drop()


async def test_analytics_only_admins_and_bounded_range(client):
    assert (await client.get("/api/v1/admin/analytics")).status_code == 401
    member = await login(client, "member")
    assert (await client.get("/api/v1/admin/analytics", headers=headers(member))).status_code == 403
    manager = await login(client, "manager")
    response = await client.get("/api/v1/admin/analytics?days=7", headers=headers(manager))
    assert response.status_code == 200
    data = response.json()
    assert len(data["trend"]) == 7
    assert data["summary"]["page_views"] == 0  # 登录/API 请求没有混入 PV
    for invalid in (0, 91, "bad"):
        assert (await client.get(f"/api/v1/admin/analytics?days={invalid}", headers=headers(manager))).status_code == 422
    assert "ip" not in str(data) or "unique_ips" in str(data)


async def test_timezone_sources_and_daily_ip_count(database):
    now = datetime(2026, 10, 20, 1, tzinfo=timezone.utc)
    desktop = "Mozilla/5.0 (Windows NT 10.0) Chrome/130.0 Safari/537.36 Edg/130.0"
    mobile = "Mozilla/5.0 (Linux; Android 14; Mobile) Chrome/130.0 Safari/537.36"
    async with database() as db:
        db.add_all([
            VisitLog(path="/", method="PAGE", ip="1.2.3.4", user_agent=desktop,
                     created_time=datetime(2026,10,19,15,59,tzinfo=timezone.utc)),
            VisitLog(path="/demo", method="PAGE", ip="1.2.3.4", user_agent=desktop,
                     referer="https://www.baidu.com/s?secret=hidden#lab=private",
                     created_time=datetime(2026,10,19,16,tzinfo=timezone.utc)),
            VisitLog(path="/demo/ink", method="PAGE", ip="1.2.3.4", user_agent=mobile,
                     referer="https://platformharness.ltd/demo?secret=hidden",
                     created_time=datetime(2026,10,20,0,tzinfo=timezone.utc)),
            VisitLog(path="/demo/ink", method="PAGE", ip="2.3.4.5", user_agent=mobile,
                     referer="https://github.com/account/private?token=hidden",
                     created_time=datetime(2026,10,20,0,30,tzinfo=timezone.utc)),
            VisitLog(path="/future", method="PAGE", ip="3.3.3.3", created_time=datetime(2026,10,21,tzinfo=timezone.utc)),
            VisitLog(path="/old", method="PAGE", ip="3.3.3.3", created_time=datetime(2026,9,1,tzinfo=timezone.utc)),
            *[VisitLog(path="/api/v1/admin/system", method="GET", ip="9.9.9.9", created_time=now) for _ in range(20)],
        ])
        await db.commit()
        result = await traffic_analytics(db, 7, "platformharness.ltd", now)
    assert result["summary"] == {"page_views":4,"unique_ips":2,"active_pages":3,"today_views":3,"external_views":2}
    assert result["trend"][-1] == {"date":"2026-10-20","views":3,"unique_ips":2}
    assert result["trend"][-2]["views"] == 1
    assert result["trend"][0]["views"] == 0
    assert result["pages"][0] == {"path":"/demo/ink","views":2,"unique_ips":2}
    assert sum(row["views"] for row in result["sources"]) == 4
    assert sum(row["views"] for row in result["devices"]) == 4
    assert sum(row["views"] for row in result["channels"]) == 4
    assert {row["label"] for row in result["devices"]} == {"手机", "电脑"}
    assert "hidden" not in str(result) and "1.2.3.4" not in str(result)
    assert "github.com" in str(result) and "baidu.com" in str(result)


def test_source_spoofing_and_device_parsing():
    hosts = {"platformharness.ltd"}
    assert source_of("https://www.google.com/url?q=private", hosts) == ("google.com","search")
    assert source_of("https://baidu.com.evil.example/x", hosts)[1] == "referral"
    assert source_of("https://[broken", hosts)[1] == "direct"
    assert source_of("javascript:alert(1)", hosts)[1] == "direct"
    assert source_of("https://platformharness.ltd/", hosts)[1] == "internal"
    assert device_of("Mozilla (Linux; Android 14; Mobile)") == "手机"
    assert device_of("Mozilla (Linux; Android 14)") == "平板"
    assert browser_of("Mozilla Chrome/1.0 Edg/1.0") == "Edge"
    assert browser_of("Googlebot") == "自动化或爬虫"
    from app.services.client import parse_device
    assert "Android" in parse_device("Mozilla (Linux; Android 14; Mobile) Chrome/1.0")
    assert "iOS" in parse_device("Mozilla (iPhone; CPU iPhone OS like Mac OS X) Safari/1.0")


async def test_visit_report_rejects_fragments_and_queries(client, database):
    for path in ("/demo#lab=private", "/?email=private", "https://example.com", "//example.com", "/bad\\path"):
        assert (await client.post("/api/v1/system/visit", json={"path":path})).status_code == 422
    response = await client.post("/api/v1/system/visit", json={"path":"/demo/ink","referer":"https://github.com/?private=yes#secret"})
    assert response.status_code == 204
    async with database() as db:
        pages = (await db.execute(select(VisitLog).where(VisitLog.method == "PAGE"))).scalars().all()
        assert len(pages) == 1
        assert pages[0].referer == "https://github.com/"
