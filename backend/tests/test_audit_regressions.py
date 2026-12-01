"""Regression checks for credentials rotated while a browser is logging out."""
from tests.test_api import client, database, headers, login  # noqa: F401


async def test_logout_with_rotated_refresh_revokes_only_its_session(client):
    first = await login(client, 'member')
    other_device = await login(client, 'member')
    refreshed = await client.post('/api/v1/auth/refresh', json={'refresh_token': first['refresh_token']})
    assert refreshed.status_code == 200
    current = refreshed.json()
    # A logout can already be in flight with the preceding credential.
    result = await client.post('/api/v1/auth/logout', json={'refresh_token': first['refresh_token']})
    assert result.status_code == 204
    rejected = await client.get('/api/v1/user/profile', headers=headers(current))
    assert rejected.status_code == 401
    assert rejected.json()['detail']['event']['reason'] == 'logout'
    assert (await client.post('/api/v1/auth/refresh', json={'refresh_token': current['refresh_token']})).status_code == 401
    assert (await client.get('/api/v1/user/profile', headers=headers(other_device))).status_code == 200


async def test_unissued_refresh_cannot_revoke_a_session(client):
    from app.security import create_refresh_token, decode_token
    current = await login(client, 'member')
    sid = decode_token(current['access_token'])['sid']
    unissued, _, _ = create_refresh_token(current['user']['uid'], sid)
    assert (await client.post('/api/v1/auth/logout', json={'refresh_token': unissued})).status_code == 204
    assert (await client.get('/api/v1/user/profile', headers=headers(current))).status_code == 200
