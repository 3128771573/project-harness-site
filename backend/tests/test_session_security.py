from datetime import datetime, timedelta, timezone
import pytest
from sqlalchemy import select
from tests.test_api import client, database, headers, login, login_response, PASSWORD  # noqa: F401
from app.models import AccountSession, AuditLog, SecurityPreference
from app.security import create_access_token, decode_token
from app.services.geolocation import lookup

ROOT = '/api/v1/user/security'


async def test_default_multi_sessions_and_immediate_revoke(client):
    first = await login(client, 'member')
    second = await login(client, 'member')
    preference = (await client.get(ROOT+'/preferences',headers=headers(first))).json()
    assert preference['single_session'] is False
    sid = decode_token(second['access_token'])['sid']
    rows = (await client.get(ROOT+'/sessions',headers=headers(first))).json()['items']
    assert len(rows)==2 and all(r['active'] for r in rows)
    response=await client.post(ROOT+f'/sessions/{sid}/revoke',headers=headers(first),json={'reason':'不是我在使用'})
    assert response.status_code==200 and response.json()['revoked']==1
    ended=await client.get('/api/v1/user/profile',headers=headers(second))
    assert ended.status_code==401 and ended.json()['detail']['code']=='session_revoked'
    assert ended.json()['detail']['event']['session']['device']
    assert (await client.post('/api/v1/auth/refresh',json={'refresh_token':second['refresh_token']})).status_code==401
    assert (await client.get('/api/v1/user/profile',headers=headers(first))).status_code==200


async def test_single_session_enable_and_new_login_warning(client):
    first=await login(client,'member'); second=await login(client,'member')
    response=await client.put(ROOT+'/preferences',headers=headers(first),json={'single_session':True,'password':PASSWORD})
    assert response.status_code==200 and response.json()['revoked']==1
    assert (await client.get('/api/v1/user/profile',headers=headers(second))).status_code==401
    latest=await login_response(client, {'account':'member','password':PASSWORD},headers={'x-real-ip':'114.114.114.114','user-agent':'Mozilla/5.0 (iPhone) Safari/604.1'})
    assert latest.status_code==200
    warning=await client.get('/api/v1/user/profile',headers=headers(first))
    detail=warning.json()['detail'];assert detail['code']=='session_revoked'
    assert detail['event']['reason']=='single_session'
    assert detail['event']['login']['ip']=='114.114.114.114'
    assert 'Safari' in detail['event']['login']['device']
    new=latest.json();assert new['security_notice']['reasons']
    assert (await client.get('/api/v1/user/profile',headers=headers(new))).status_code==200
    await client.put(ROOT+'/preferences',headers=headers(new),json={'single_session':False,'password':PASSWORD})
    await login(client,'member')
    assert (await client.get('/api/v1/user/profile',headers=headers(new))).status_code==200


async def test_reauth_required_rate_limited_and_audited(client):
    session=await login(client)
    for _ in range(5):
        r=await client.put(ROOT+'/preferences',headers=headers(session),json={'single_session':True,'password':'wrong'})
        assert r.status_code==400
    r=await client.put(ROOT+'/preferences',headers=headers(session),json={'single_session':True,'password':PASSWORD})
    assert r.status_code==429
    events=(await client.get('/api/v1/admin/session-audit',headers=headers(session))).json()['items']
    failures=[e for e in events if e['action']=='security.reauth_failed']
    assert len(failures)==5 and all(not e['success'] for e in failures)
    assert all('wrong' not in str(e) and PASSWORD not in str(e) for e in failures)


async def test_admin_online_summary_and_ip_revoke(client):
    owner=await login(client); member=await login(client,'member');manager=await login(client,'manager')
    for token in (member,manager):
        assert (await client.get('/api/v1/admin/sessions',headers=headers(token))).status_code==403
        assert (await client.get('/api/v1/admin/session-audit',headers=headers(token))).status_code==403
        assert (await client.post('/api/v1/admin/sessions/revoke-ip',headers=headers(token),json={'ip':'127.0.0.1','password':PASSWORD,'reason':'test'})).status_code==403
    data=(await client.get('/api/v1/admin/sessions',headers=headers(owner))).json()
    assert data['summary']['online_users']==3 and data['summary']['online_sessions']==3
    own=next(r for r in data['items'] if r['username']=='owner')
    response=await client.post('/api/v1/admin/sessions/'+own['id']+'/revoke',headers=headers(owner),json={'reason':'test'})
    assert response.status_code==409
    ip=next(r for r in data['items'] if r['username']=='member')['ip']
    ended=await client.post('/api/v1/admin/sessions/revoke-ip',headers=headers(owner),json={'ip':ip,'password':PASSWORD,'reason':'同一来源异常'})
    assert ended.status_code==200 and ended.json()['revoked']==2 and ended.json()['current_preserved']
    assert not ended.json()['future_logins_blocked']
    assert (await client.get('/api/v1/user/profile',headers=headers(member))).status_code==401
    assert (await client.get('/api/v1/user/profile',headers=headers(owner))).status_code==200
    fresh=await login(client,'member')
    assert (await client.get('/api/v1/user/profile',headers=headers(fresh))).status_code==200
    events=(await client.get(ROOT+'/events',headers=headers(fresh))).json()['items']
    assert any(e['context'].get('reason')=='admin_ip_revoke' for e in events)


async def test_logout_revokes_access_not_only_refresh(client):
    session=await login(client,'member')
    assert (await client.post('/api/v1/auth/logout',json={'refresh_token':session['refresh_token']})).status_code==204
    r=await client.get('/api/v1/user/profile',headers=headers(session))
    assert r.status_code==401 and r.json()['detail']['event']['reason']=='logout'


async def test_session_binding_upgrade_ownership_and_expiry(client,database):
    member=await login(client,'member');owner=await login(client)
    sid=decode_token(owner['access_token'])['sid']
    assert (await client.post(ROOT+f'/sessions/{sid}/revoke',headers=headers(member),json={'reason':'test'})).status_code==404
    legacy=create_access_token(member['user']['uid'])
    r=await client.get('/api/v1/user/profile',headers={'Authorization':'Bearer '+legacy})
    assert r.status_code==401 and r.json()['detail']['code']=='session_upgrade'
    sid=decode_token(member['access_token'])['sid']
    async with database() as db:
        row=await db.get(AccountSession,sid);row.expires_at=datetime.now(timezone.utc)-timedelta(seconds=1);await db.commit()
    r=await client.get('/api/v1/user/profile',headers=headers(member))
    assert r.status_code==401 and r.json()['detail']['code']=='session_expired'


async def test_heartbeat_online_window_and_network_audit(client,database):
    owner=await login(client)
    sid=decode_token(owner['access_token'])['sid']
    async with database() as db:
        row=await db.get(AccountSession,sid);row.last_seen_at=datetime.now(timezone.utc)-timedelta(minutes=6);await db.commit()
    assert (await client.get('/api/v1/admin/sessions',headers=headers(owner))).json()['summary']['online_users']==0
    r=await client.post(ROOT+'/heartbeat',headers={**headers(owner),'x-real-ip':'1.1.1.1'})
    assert r.status_code==200
    data=(await client.get('/api/v1/admin/sessions',headers=headers(owner))).json()
    assert data['summary']['online_users']==1
    assert data['items'][0]['last_ip']=='1.1.1.1'
    events=(await client.get('/api/v1/admin/session-audit',headers=headers(owner))).json()['items']
    assert any(e['action']=='session.network_changed' for e in events)


async def test_region_change_is_a_hint_not_auto_block(client,monkeypatch):
    import app.services.sessions as svc
    monkeypatch.setattr(svc,'lookup',lambda ip:{'source':'ip2region','country':'中国','province':'江苏' if ip=='1.1.1.1' else '北京','city':'南京' if ip=='1.1.1.1' else '北京','label':'示例区域'})
    for ip in ('1.1.1.1','8.8.8.8'):
        r=await login_response(client, {'account':'member','password':PASSWORD},headers={'x-real-ip':ip,'user-agent':'Same Browser'})
        assert r.status_code==200
    data=r.json();assert 'region_changed' in data['security_notice']['reasons']
    assert (await client.get('/api/v1/user/profile',headers=headers(data))).status_code==200


def test_offline_ip_database_v4_v6_and_reserved():
    from ip2region import util
    from app.services.geolocation import DATA
    for name in ('ip2region_v4.xdb','ip2region_v6.xdb'):
        util.verify_from_file(str(DATA/name))
    assert lookup('127.0.0.1')['source']=='reserved'
    assert lookup('not-an-ip')['source']=='unavailable'
    assert lookup('114.114.114.114')['source']=='ip2region'
    assert lookup('2001:4860:4860::8888')['source']=='ip2region'
