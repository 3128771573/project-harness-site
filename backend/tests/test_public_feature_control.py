from sqlalchemy import select
from tests.test_api import client, database, headers, login  # noqa: F401
from app.models import AuditLog
import pytest

async def test_public_features_are_fail_closed_and_superadmin_controlled(client, database):
    owner = await login(client)
    manager = await login(client, 'manager')
    paths = [('GET','capabilities'),('GET','challenge'),('POST','query'),('POST','access'),('POST','verify-confirmation'),('GET','view'),('GET','images/example'),('POST','confirm')]
    assert not (await client.get('/api/v1/system/site')).json()['public_interactions_enabled']
    assert (await client.get('/api/v1/system/interactive-gate')).status_code == 403
    for method, path in paths:
        assert (await client.request(method, '/api/v1/lookup/public/' + path)).status_code == 503
    url = '/api/v1/admin/features/public-interactions'
    assert (await client.put(url, json={'enabled': True})).status_code == 401
    assert (await client.put(url, headers=headers(manager), json={'enabled': True})).status_code == 403
    assert (await client.put(url, headers=headers(owner), json={'enabled': True})).json() == {'enabled': True}
    assert (await client.get('/api/v1/system/site')).json()['public_interactions_enabled']
    assert (await client.get('/api/v1/system/interactive-gate')).status_code == 204
    assert (await client.get('/api/v1/lookup/public/capabilities')).status_code == 200
    assert (await client.put(url, headers=headers(owner), json={'enabled': False})).json() == {'enabled': False}
    assert (await client.get('/api/v1/lookup/public/capabilities')).status_code == 503
    async with database() as db:
        assert len((await db.execute(select(AuditLog).where(AuditLog.action == 'features.public_interactions.update'))).scalars().all()) == 2


async def test_unknown_or_unavailable_feature_state_fails_closed(client, database, monkeypatch):
    from app.services.settings import set_setting
    from app.services import settings as service
    async with database() as db:
        await set_setting(db, 'features.public_interactions', 'unexpected')
        await db.commit()
    assert (await client.get('/api/v1/system/interactive-gate')).status_code == 403
    async def unavailable(db):
        raise RuntimeError('isolated unavailable setting')
    monkeypatch.setattr(service, 'public_interactions_enabled', unavailable)
    assert (await client.get('/api/v1/lookup/public/view', headers={'X-Query-Token': 'old-token'})).status_code == 503
