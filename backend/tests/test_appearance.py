"""Appearance persistence, authorization and hostile image/path checks on isolated SQLite."""
import io
from pathlib import Path
import pytest
from PIL import Image, PngImagePlugin
from sqlalchemy import select
from tests.test_api import client, database, headers, login  # noqa: F401
from app.config import settings
from app.models import AuditLog

BASE='/api/v1/admin/appearance'


def picture():
    output=io.BytesIO()
    info=PngImagePlugin.PngInfo();info.add_text('private-note','must-be-stripped')
    Image.new('RGB',(640,360),(40,100,120)).save(output,'PNG',pnginfo=info)
    return output.getvalue()


async def test_appearance_permissions_and_partial_update(client):
    assert (await client.get(BASE)).status_code==401
    for role in ['member','manager']:
        auth=headers(await login(client,role))
        assert (await client.get(BASE,headers=auth)).status_code==403
        assert (await client.put(BASE,headers=auth,json={'accent_color':'#123456'})).status_code==403
        assert (await client.post(BASE+'/background',headers=auth,files={'file':('x.png',picture(),'image/png')})).status_code==403
    owner=headers(await login(client))
    assert (await client.get(BASE,headers=owner)).json()=={'accent_color':'','home_background':''}
    changed=await client.put(BASE,headers=owner,json={'accent_color':'#AABBCC'})
    assert changed.status_code==200 and changed.json()['accent_color']=='#aabbcc'
    public=(await client.get('/api/v1/system/site')).json()
    assert public['accent_color']=='#aabbcc' and not public['public_interactions_enabled']
    assert (await client.put(BASE,headers=owner,json={'home_background':''})).json()['accent_color']=='#aabbcc'
    assert (await client.put(BASE,headers=owner,json={'accent_color':''})).json()['accent_color']==''


@pytest.mark.parametrize('payload',[
    {'accent_color':'red'}, {'accent_color':'#fff'}, {'accent_color':'#123456;display:none'},
    {'accent_color':None}, {'home_background':'https://example.com/x.webp'},
    {'home_background':'/uploads/site-backgrounds/../private.webp'},
    {'home_background':'/uploads/avatars/abc.webp'},
    {'home_background':'/uploads/site-backgrounds/'+'a'*32+'.webp?x=1'},
    {'public_interactions_enabled':True},
])
async def test_appearance_rejects_untrusted_values(client,payload):
    auth=headers(await login(client))
    assert (await client.put(BASE,headers=auth,json=payload)).status_code==422


async def test_upload_reencodes_audits_and_requires_explicit_save(client,database,tmp_path,monkeypatch):
    monkeypatch.setattr(settings,'UPLOAD_DIR',str(tmp_path))
    auth=headers(await login(client))
    uploaded=await client.post(BASE+'/background',headers=auth,files={'file':('../../secret.png',picture(),'image/png')})
    assert uploaded.status_code==201,uploaded.text
    result=uploaded.json();path=result['path'];assert path.startswith('/uploads/site-backgrounds/') and path.endswith('.webp')
    actual=tmp_path/'site-backgrounds'/path.rsplit('/',1)[-1]
    with Image.open(actual) as image:
        assert image.format=='WEBP' and image.size==(640,360)
        assert not image.getexif() and 'private-note' not in image.info
    assert (await client.get('/api/v1/system/site')).json()['home_background']==''
    assert (await client.put(BASE,headers=auth,json={'home_background':path})).status_code==200
    assert (await client.get('/api/v1/system/site')).json()['home_background']==path
    assert (await client.put(BASE,headers=auth,json={'home_background':''})).status_code==200
    assert actual.exists()  # Clearing display never silently deletes shared/public data.
    async with database() as db:
        entries=(await db.execute(select(AuditLog).where(AuditLog.action.in_(['settings.background.upload','settings.appearance.update'])))).scalars().all()
        assert len(entries)==3
        assert all('secret.png' not in (entry.detail or '') for entry in entries)


async def test_invalid_upload_and_missing_background(client,tmp_path,monkeypatch):
    monkeypatch.setattr(settings,'UPLOAD_DIR',str(tmp_path));auth=headers(await login(client))
    for data,mime in [(b'<svg/>','image/svg+xml'),(b'not a picture','image/png'),(b'x'*(6*1024*1024+1),'image/png')]:
        response=await client.post(BASE+'/background',headers=auth,files={'file':('x.png',data,mime)})
        assert response.status_code in [400,413]
    assert (await client.put(BASE,headers=auth,json={'home_background':'/uploads/site-backgrounds/'+'a'*32+'.webp'})).status_code==400
    assert not list(tmp_path.rglob('*.webp'))
