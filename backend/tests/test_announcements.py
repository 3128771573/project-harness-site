"""公告在隔离数据库验证，不发布生产内容。"""
from datetime import datetime, timedelta, timezone
import pytest
from sqlalchemy import select
from tests.test_api import client, database, headers, login  # noqa: F401
from app.models import Announcement, AuditLog

BASE = "/api/v1/admin/announcements"
PUBLIC = "/api/v1/system/announcements"
CONTENT = {"title": "网站更新", "body": "新的交互展示已经准备好。", "kind": "update"}


async def create(client, session, **extra):
    response = await client.post(BASE, headers=headers(session), json={**CONTENT, **extra})
    assert response.status_code == 201, response.text
    return response.json()


async def change(client, session, row, action, expected=200):
    r = await client.post(f"{BASE}/{row['id']}/{action}?version={row['version']}", headers=headers(session))
    assert r.status_code == expected, r.text
    return r.json()


async def test_announcement_permissions(client):
    assert (await client.get(BASE)).status_code == 401
    for account in ("member", "manager"):
        session = await login(client, account)
        assert (await client.get(BASE, headers=headers(session))).status_code == (403 if account == "member" else 200)
        assert (await client.post(BASE, headers=headers(session), json=CONTENT)).status_code == 403
        assert (await client.put(BASE+"/unknown", headers=headers(session), json={**CONTENT,"version":1})).status_code == 403
        assert (await client.post(BASE+"/unknown/publish?version=1", headers=headers(session))).status_code == 403
    assert (await client.get(PUBLIC)).json()["items"] == []


async def test_draft_publish_snapshot_conflict_and_audit(client, database):
    owner = await login(client)
    row = await create(client, owner)
    assert row["state"] == "draft" and row["published"] is None
    assert (await client.get(PUBLIC)).json()["items"] == []
    live = await change(client, owner, row, "publish")
    assert live["state"] == "live"
    result = (await client.get(PUBLIC)).json()["items"][0]
    assert result["title"] == CONTENT["title"] and "draft" not in result and "version" not in result
    edit = await client.put(BASE+"/"+row["id"], headers=headers(owner), json={**CONTENT,"title":"尚未发布的内容","version":live["version"]})
    assert edit.status_code == 200
    edited = edit.json()
    assert edited["has_changes"]
    assert (await client.get(PUBLIC)).json()["items"][0]["title"] == CONTENT["title"]
    assert (await client.get(PUBLIC)).json()["items"][0]["revision"] == result["revision"]
    await change(client, owner, live, "publish", 409)
    published = await change(client, owner, edited, "publish")
    assert not published["has_changes"]
    assert (await client.get(PUBLIC)).json()["items"][0]["title"] == "尚未发布的内容"
    assert (await client.get(PUBLIC)).json()["items"][0]["revision"] > result["revision"]
    async with database() as db:
        events=(await db.execute(select(AuditLog).where(AuditLog.resource=="announcement"))).scalars().all()
        assert {e.action for e in events} == {"announcement.create","announcement.save","announcement.publish"}
        assert len(events) == 4


async def test_withdraw_archive_restore_and_stale_edit(client):
    owner = await login(client)
    draft = await create(client, owner)
    await change(client, owner, draft, "withdraw", 409)
    live = await change(client, owner, draft, "publish")
    withdrawn = await change(client, owner, live, "withdraw")
    assert withdrawn["state"] == "draft" and (await client.get(PUBLIC)).json()["items"] == []
    archived = await change(client, owner, withdrawn, "archive")
    await change(client, owner, archived, "publish", 409)
    assert (await client.put(BASE+'/'+draft['id'],headers=headers(owner),json={**CONTENT,"version":archived['version']})).status_code==409
    assert (await client.get(BASE,headers=headers(owner))).json()["total"] == 0
    assert (await client.get(BASE+'?archived=true',headers=headers(owner))).json()["total"] == 1
    restored = await change(client, owner, archived, "restore")
    assert restored["state"] == "draft" and restored["published"] is None
    assert (await client.put(BASE+'/'+draft['id'],headers=headers(owner),json={**CONTENT,"version":1})).status_code==409
    assert (await client.get(BASE+'/unknown',headers=headers(owner))).status_code == 404


async def test_scheduling_expiry_priority_and_public_limit(client, database):
    owner = await login(client)
    now = datetime.now(timezone.utc)
    future = (now+timedelta(days=1)).isoformat()
    scheduled = await create(client,owner,title="明天公告",starts_at=future)
    scheduled = await change(client,owner,scheduled,"publish")
    assert scheduled["state"] == "scheduled" and (await client.get(PUBLIC)).json()["items"] == []
    assert (await client.get(PUBLIC)).json()["next_change_at"] is not None
    for i in range(4):
        row = await create(client,owner,title=f"公告 {i}",pinned=i==0)
        await change(client,owner,row,"publish")
    result = (await client.get(PUBLIC)).json()["items"]
    assert len(result)==3 and result[0]["title"]=="公告 0"
    async with database() as db:
        row=await db.get(Announcement,scheduled["id"])
        row.starts_at=now-timedelta(days=2);row.ends_at=now-timedelta(days=1)
        await db.commit()
    assert (await client.get(BASE+'/'+scheduled['id'],headers=headers(owner))).json()["state"]=="expired"
    assert all(i['title']!='明天公告' for i in (await client.get(PUBLIC)).json()['items'])
    past=await create(client,owner,ends_at=(now-timedelta(seconds=5)).isoformat())
    await change(client,owner,past,"publish",409)


@pytest.mark.parametrize("extra",[
    {"title":" "}, {"body":"x"*1201}, {"kind":"unknown"},
    {"link_label":"打开","link_url":"javascript:alert(1)"},
    {"link_label":"打开","link_url":"//evil.example"},
    {"link_label":"打开","link_url":"https://user:password@example.com"},
    {"link_label":"打开","link_url":"/\\evil.example"},
    {"link_label":"打开","link_url":"/%5cevil.example"},
    {"link_url":"/demo"}, {"starts_at":"2026-10-01T12:00:00"},
    {"starts_at":"2026-10-22T12:00:00+08:00","ends_at":"2026-10-21T12:00:00+08:00"},
    {"unrecognized":"value"},
])
async def test_announcement_validation(client, extra):
    owner=await login(client)
    assert (await client.post(BASE,headers=headers(owner),json={**CONTENT,**extra})).status_code==422


async def test_search_pagination_and_safe_links(client):
    owner=await login(client)
    await create(client,owner,title="100% 完成",link_label="看看",link_url="/demo")
    await create(client,owner,title="其他公告",link_label="源代码",link_url="https://github.com/3128771573")
    result=(await client.get(BASE+'?q=%25',headers=headers(owner))).json()
    assert result['total']==1 and result['items'][0]['draft']['title']=='100% 完成'
    paged=(await client.get(BASE+'?page_size=1&page=2',headers=headers(owner))).json()
    assert paged['total']==2 and len(paged['items'])==1
    assert (await client.get(BASE+'?page_size=51',headers=headers(owner))).status_code==422
