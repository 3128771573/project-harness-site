import uuid
from datetime import datetime, timedelta, timezone
from sqlalchemy import select
from tests.test_api import client, database, login, headers  # noqa: F401
from app.models import VisitLog
from app.subdomain_models import SubdomainVisit
from app.services.subdomain_visits import ingest, normalize


def event(**changes):
    return {'v':1,'id':uuid.uuid4().hex,'time':datetime.now(timezone.utc).isoformat(),
        'host':'test.platformharness.ltd','ip':'203.0.113.17','peer':'127.0.0.1',
        'method':'GET','path':'/fourier/?c=private-data#ignored','status':200,'content_type':'text/html','ua':'Mozilla/5.0 fixture',**changes}


async def test_import_dedupes_and_sanitizes_without_touching_main_history(database):
    row=event()
    async with database() as db:
        db.add(VisitLog(id='keep-main-history',path='/keep-original',method='PAGE',ip='127.0.0.1'))
        await db.commit()
        assert (await ingest(db,[row,row,event(host='external.example'),event(method='bad method')]))=={'processed':4,'inserted':1,'ignored':2}
        assert (await ingest(db,[row]))['inserted']==0
        saved=(await db.execute(select(SubdomainVisit))).scalar_one()
        assert saved.path=='/fourier/' and saved.kind=='page'
        assert (await db.get(VisitLog,'keep-main-history')).path=='/keep-original'


async def test_only_superadmin_can_read_subdomains_and_search_is_scoped(client,database):
    async with database() as db:
        await ingest(db,[event(),event(host='s.platformharness.ltd',path='/shortfixture',status=302,content_type='')])
    for account,expected in [('member',403),('manager',403),('owner',200)]:
        token=await login(client,account)
        result=await client.get('/api/v1/admin/subdomain-visits',headers=headers(token))
        assert result.status_code==expected
        if expected==200:
            assert result.json()['total']==2 and result.json()['collection']['last_ingested_at']
            assert 'private-data' not in result.text
            scoped=await client.get('/api/v1/admin/subdomain-visits?host=s.platformharness.ltd',headers=headers(token))
            assert scoped.json()['total']==1 and scoped.json()['items'][0]['kind']=='redirect'
            assert (await client.get('/api/v1/admin/subdomain-visits?keyword=%25',headers=headers(token))).json()['total']==0
            assert (await client.get('/api/v1/admin/subdomain-visits?host=evil.example',headers=headers(token))).status_code==422
    assert (await client.get('/api/v1/admin/subdomain-visits')).status_code==401


def test_normalization_retention_ip_and_kinds():
    assert normalize(event(ip='not-ip',path='/api/status'))['ip']=='127.0.0.1'
    assert normalize(event(path='/api/status'))['kind']=='api'
    assert normalize(event(path='/assets/app.js',content_type='application/javascript'))['kind']=='resource'
    assert normalize(event(path='/admin?token=fixture-secret'))['path']=='/admin'
    import pytest
    for item in [event(id='not-a-request-id'),event(path='https://example.com/'),event(time=(datetime.now(timezone.utc)-timedelta(days=201)).isoformat()),event(status='200')]:
        with pytest.raises(ValueError):normalize(item)


async def test_new_table_obeys_existing_security_retention(database):
    from app.services.cleanup import cleanup_once
    async with database() as db:
        old=normalize(event());old['created_time']=datetime.now(timezone.utc)-timedelta(days=201)
        db.add(SubdomainVisit(**old));await db.commit()
        result=await cleanup_once(db);await db.commit()
        assert result['subdomain_visit_logs']==1
