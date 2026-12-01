from datetime import datetime, timedelta, timezone
import pytest
from sqlalchemy import select
from tests.test_api import client, database, headers, login, login_response  # noqa: F401
from app.models import AuditLog, MaintenanceRule, User

BASE = "/api/v1/admin/maintenance"
STATE = "/api/v1/system/availability"


async def save(client, owner, key="site", **data):
    result = await client.put(BASE + "/" + key, headers=headers(owner), json={"enabled": True, "reason": "正在维护，请稍候", **data})
    assert result.status_code == 200, result.text
    return result.json()


async def test_global_enforced_owner_recovery_and_audit(client, database):
    owner = await login(client)
    member = await login(client, "member")
    row = await save(client, owner)
    assert (await client.get(STATE)).json()["blocked"]
    blocked = await client.get("/api/v1/content/projects")
    assert blocked.status_code == 503 and blocked.headers["retry-after"] == "30"
    assert blocked.json()["detail"]["code"] == "site_maintenance"
    assert (await client.get("/api/v1/content/projects", headers=headers(member))).status_code == 503
    assert (await client.get(BASE, headers=headers(owner))).status_code == 200
    assert (await client.get(BASE, headers={"Authorization":"Bearer invalid"})).status_code == 401
    refreshed = await client.post('/api/v1/auth/refresh',json={'refresh_token':owner['refresh_token']})
    assert refreshed.status_code == 200
    assert (await client.get(BASE,headers=headers(refreshed.json()))).status_code == 200
    assert (await client.get(STATE, headers=headers(owner))).json()["bypassed"]
    assert (await client.get("/api/v1/user/security/sessions", headers=headers(member))).status_code == 200
    assert (await client.get("/api/v1/system/status")).status_code == 200
    assert (await login_response(client, {"account":"member","password":"TestPass123!"})).status_code == 200
    await save(client, owner, enabled=False, version=row["version"])
    assert not (await client.get(STATE)).json()["blocked"]
    async with database() as db:
        assert len((await db.execute(select(AuditLog).where(AuditLog.resource == "maintenance"))).scalars().all()) == 2


async def test_schedule_expiry_and_conflict(client, database):
    owner = await login(client)
    now = datetime.now(timezone.utc)
    row = await save(client, owner, starts_at=(now+timedelta(hours=1)).isoformat(), ends_at=(now+timedelta(hours=2)).isoformat())
    state = (await client.get(STATE)).json()
    assert not state["blocked"] and state["next_change_at"]
    result = await client.put(BASE+"/site", headers=headers(owner), json={"version":0,"enabled":False})
    assert result.status_code == 409
    async with database() as db:
        r = await db.get(MaintenanceRule, "site")
        r.starts_at = now-timedelta(hours=2)
        r.ends_at = now-timedelta(hours=1)
        await db.commit()
    assert not (await client.get(STATE)).json()["blocked"]
    assert (await client.get(BASE, headers=headers(owner))).json()["items"][0]["state"] == "expired"


async def test_personal_restriction_private_and_not_anonymous_ban(client, database):
    owner = await login(client)
    member = await login(client, "member")
    manager = await login(client, "manager")
    uid = member["user"]["uid"]
    await save(client, owner, "user:"+uid, reason="账号暂时限制，请联系站主")
    assert not (await client.get(STATE)).json()["blocked"]
    assert not (await client.get(STATE, headers=headers(manager))).json()["blocked"]
    state = (await client.get(STATE, headers=headers(member))).json()
    assert state["scope"] == "account" and state["maintenance"]["reason"] == "账号暂时限制，请联系站主"
    assert (await client.get("/api/v1/content/projects", headers=headers(member))).status_code == 423
    assert "账号暂时限制" not in (await client.get("/api/v1/system/status")).text
    assert (await client.put(BASE+"/user:"+owner['user']['uid'], headers=headers(owner), json={"enabled":True})).status_code == 409
    assert (await client.put(BASE+"/site", headers=headers(manager), json={"enabled":True})).status_code == 403


@pytest.mark.parametrize("payload", [
    {"action":"redirect","redirect_url":"javascript:alert(1)"},
    {"action":"redirect","redirect_url":"//evil.test"},
    {"action":"redirect","redirect_url":"/admin"},
    {"action":"redirect","redirect_url":"https://user:pass@example.com"},
    {"starts_at":"2026-10-21T10:00:00"},
    {"starts_at":"2028-01-02T00:00:00Z","ends_at":"2028-01-01T00:00:00Z"},
])
async def test_reject_invalid_settings(client, payload):
    owner=await login(client)
    assert (await client.put(BASE+"/site", headers=headers(owner), json={"enabled":True,**payload})).status_code==422


async def test_public_status_unknown_gaps_and_no_internal_details(client, database, monkeypatch, tmp_path):
    from app.services import public_status
    monkeypatch.setattr(public_status.settings,"UPLOAD_DIR",str(tmp_path))
    monkeypatch.setattr(public_status,"LATEST",None)
    empty=(await client.get('/api/v1/system/status')).json()
    assert empty['stale'] and all(c['status']=='unknown' for c in empty['components'])
    await public_status.sample_once(database)
    result=(await client.get('/api/v1/system/status')).json()
    assert not result['stale'] and len(result['components'])==4
    assert all(c['status']=='operational' for c in result['components'])
    assert sum(d['samples'] for d in result['history'])==1
    assert str(tmp_path) not in str(result) and 'secret' not in str(result).lower()
    monkeypatch.setattr(public_status,"LATEST",{"checked_at":datetime.now(timezone.utc)-timedelta(minutes=5),"components":{"api":"operational"}})
    assert all(c['status']=='unknown' for c in (await client.get('/api/v1/system/status')).json()['components'])


async def test_deployment_hook_preserves_manual_rule_and_checks_owner(client, database, monkeypatch):
    from app import maintenance_cli
    monkeypatch.setattr(maintenance_cli,"SessionLocal",database)
    owner=await login(client)
    await save(client,owner)
    await maintenance_cli.run('begin','20261021-150001')
    assert (await client.get(STATE)).json()['maintenance']['automatic']
    with pytest.raises(RuntimeError):
        await maintenance_cli.run('begin','20261021-150002')
    with pytest.raises(RuntimeError):
        await maintenance_cli.run('end','20261021-150002')
    await maintenance_cli.run('end','20261021-150001')
    state=(await client.get(STATE)).json()
    assert state['blocked'] and not state['maintenance']['automatic']
