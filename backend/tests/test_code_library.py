"""Focused code-library checks; only the isolated test database and synthetic users."""
import io, json, uuid, zipfile
import pytest
from tests.test_api import client, database, login, headers  # noqa: F401
from app.config import settings

A='/api/v1/admin/code';P='/api/v1/code'
def payload(slug='c-example'):
    return {'slug':slug,'category':'C语言/基础','content':{'title':'循环示例','summary':'测试夹具','files':[{'path':'main.c','content':'#include <stdio.h>\nint main(void){puts("hello");return 0;}\n'}],'main_file':'main.c','readme':'# 运行\n\n仅用于隔离测试','guide':{'linux':'cc main.c -o demo\n./demo'}}}

async def make(client,auth,slug='c-example'):
    r=await client.post(A+'/entries',headers=auth,json=payload(slug));assert r.status_code==201,r.text
    return r.json()
async def publish(client,auth,obj):
    r=await client.post(A+f'/entries/{obj["id"]}/state/publish',headers=auth,json={'lock':obj['lock']});assert r.status_code==200,r.text
    return r.json()

async def test_authorization_and_draft_boundary(client):
    assert (await client.get(A+'/entries')).status_code==401
    for role in ('member','manager'):
        auth=headers(await login(client,role))
        assert (await client.get(A+'/entries',headers=auth)).status_code==403
        assert (await client.post(A+'/entries',headers=auth,json=payload())).status_code==403
    auth=headers(await login(client));o=await make(client,auth)
    assert not (await client.get(P+'/catalog')).json()['items']
    assert (await client.get(P+'/entries/c-example')).status_code==404
    assert (await client.get(P+'/entries/c-example/download')).status_code==404
    o=await publish(client,auth,o)
    assert (await client.get(P+'/catalog')).json()['items'][0]['title']=='循环示例'
    assert (await client.get(P+'/entries/c-example')).json()['files'][0]['path']=='main.c'

async def test_versions_lock_and_withdrawal(client):
    auth=headers(await login(client));o=await publish(client,auth,await make(client,auth))
    updated=payload();updated['content']['title']='修改中的草稿';updated['lock']=o['lock']
    r=await client.put(A+'/entries/'+o['id'],headers=auth,json=updated);assert r.status_code==200,r.text
    assert (await client.get(P+'/entries/c-example')).json()['title']=='循环示例'
    assert (await client.put(A+'/entries/'+o['id'],headers=auth,json=updated)).status_code==409
    o=await publish(client,auth,r.json())
    assert (await client.get(P+'/entries/c-example')).json()['version']==2
    assert (await client.get(P+'/entries/c-example?v=1')).json()['title']=='循环示例'
    updated['lock']=o['lock'];updated['slug']='changed'
    assert (await client.put(A+'/entries/'+o['id'],headers=auth,json=updated)).status_code==400
    r=await client.post(A+'/entries/'+o['id']+'/state/withdraw',headers=auth,json={'lock':o['lock']});assert r.status_code==200
    assert (await client.get(P+'/entries/c-example?v=1')).status_code==404

async def test_categories_migration_and_no_overwrite(client):
    auth=headers(await login(client));o=await publish(client,auth,await make(client,auth))
    r=await client.post(A+'/categories',headers=auth,json={'path':'C语言','new_path':'编程/C'});assert r.status_code==200,r.text
    assert (await client.get(P+'/entries/c-example')).json()['category']=='编程/C/基础'
    dump=await client.get(A+'/export',headers=auth);assert dump.status_code==200
    conflict=await client.post(A+'/import',headers=auth,files={'file':('data.json',dump.content,'application/json')});assert conflict.status_code==409
    content=dump.json();content['entries'][0]['slug']='imported'
    r=await client.post(A+'/import',headers=auth,files={'file':('data.json',json.dumps(content).encode(),'application/json')});assert r.status_code==200,r.text
    assert (await client.get(P+'/entries/imported')).status_code==404
    rows=(await client.get(A+'/entries',headers=auth)).json()['items'];assert len(rows)==2

@pytest.mark.parametrize('path',['../evil.c','/etc/passwd','a/../x.c','a\\x.c','.env','secret.pem','node_modules/x.js','a//x.c'])
async def test_hostile_file_paths_rejected(client,path):
    auth=headers(await login(client));p=payload();p['content']['files'][0]['path']=path
    assert (await client.post(A+'/entries',headers=auth,json=p)).status_code==422

async def test_zip_and_download_are_text_only(client):
    auth=headers(await login(client));output=io.BytesIO()
    with zipfile.ZipFile(output,'w') as z:z.writestr('../evil.c','x')
    assert (await client.post(A+'/import-zip',headers=auth,files={'file':('x.zip',output.getvalue())})).status_code==400
    output=io.BytesIO()
    with zipfile.ZipFile(output,'w') as z:z.writestr('src/main.c','int main(void){return 0;}')
    r=await client.post(A+'/import-zip',headers=auth,files={'file':('x.zip',output.getvalue())});assert r.status_code==200,r.text
    o=await publish(client,auth,await make(client,auth))
    r=await client.get(P+'/entries/c-example/download?file=main.c');assert r.status_code==200
    assert r.headers['content-type'].startswith('text/plain') and r.headers['content-disposition'].startswith('attachment;')
    assert (await client.get(P+'/entries/c-example/download?file=../main.c')).status_code==404
    with zipfile.ZipFile(io.BytesIO((await client.get(P+'/entries/c-example/download')).content)) as z:assert 'main.c' in z.namelist()

async def test_share_attribution_dedup_and_mirror(client,monkeypatch):
    import app.routers.admin.code as admin_code
    def unavailable(*args,**kwargs):raise OSError('synthetic shortlink unavailable')
    monkeypatch.setattr(admin_code.urllib.request,'urlopen',unavailable)
    monkeypatch.setattr(settings,'VISIT_LOG_ENABLED',True)
    auth=headers(await login(client));o=await publish(client,auth,await make(client,auth))
    r=await client.post(A+'/entries/'+o['id']+'/shares',headers=auth,json={'label':'抖音视频A'});assert r.status_code==201,r.text
    s=r.json();assert not s['short_ready']
    r=await client.get(P+'/go/'+s['id']);assert r.status_code==302 and 'share='+s['id'] in r.headers['location']
    event={'event_id':str(uuid.uuid4()),'revision':1,'share':s['id'],'kind':'copy'}
    for _ in range(2):assert (await client.post(P+'/entries/c-example/events',json=event)).status_code==204
    counts=(await client.get(A+'/stats?ident='+o['id'],headers=auth)).json();assert counts['totals']['copy']==1 and counts['totals']['redirect']==1
    mirror={'revision':1,'url':'https://synthetic-code.pages.dev/c-example/v1/','confirmed':True}
    assert (await client.post(A+'/entries/'+o['id']+'/mirrors',headers=auth,json=mirror)).status_code==200
    r=await client.get(P+'/mirror-status/c-example?v=1',headers={'Origin':'https://synthetic-code.pages.dev'})
    assert r.status_code==200 and r.json()['enabled'] is True
    assert (await client.get(P+'/mirror-status/c-example?v=1',headers={'Origin':'https://evil.example'})).status_code==403
    assert (await client.post(A+'/entries/'+o['id']+'/mirrors',headers=auth,json={**mirror,'url':'https://synthetic-code.pages.dev:invalid/'})).status_code==400
    mirror_event={**event,'event_id':str(uuid.uuid4()),'kind':'mirror_download'}
    r=await client.post(P+'/mirror-events/c-example',content=json.dumps(mirror_event),headers={'Origin':'https://synthetic-code.pages.dev','Content-Type':'text/plain'})
    assert r.status_code==204 and r.headers['access-control-allow-origin']=='https://synthetic-code.pages.dev'
    assert (await client.post(P+'/mirror-events/c-example',content=json.dumps(mirror_event),headers={'Origin':'https://evil.example','Content-Type':'text/plain'})).status_code==403
    r=await client.get(A+'/entries/'+o['id']+'/mirror.zip',headers=auth);assert r.status_code==200,r.text
    with zipfile.ZipFile(io.BytesIO(r.content)) as z:
        assert {'index.html','data.js','viewer.js','style.css','project.zip','_headers'}<=set(z.namelist())
        assert b'Bearer' not in z.read('data.js') and b'globalThis.CODE_PACKAGE' in z.read('data.js')
    assert (await client.post(A+'/shares/'+s['id']+'/toggle',headers=auth)).status_code==200
    assert (await client.get(P+'/go/'+s['id'])).status_code==410


async def test_mixed_hardware_project_and_image_version_boundary(client):
    from PIL import Image
    import base64
    auth=headers(await login(client))
    raw=io.BytesIO();Image.new('RGB',(1800,1200),'navy').save(raw,format='JPEG',exif=b'Exif\x00\x00private')
    assert (await client.post(A+'/prepare-image',files={'file':('x.jpg',raw.getvalue())})).status_code==401
    r=await client.post(A+'/prepare-image',headers=auth,files={'file':('board.jpg',raw.getvalue())});assert r.status_code==200,r.text
    image=r.json();image['alt']='隔离夹具，不是真实设备照片'
    with Image.open(io.BytesIO(base64.b64decode(image['data']))) as im:
        assert im.format=='WEBP' and max(im.size)<=1600 and not im.info.get('exif')
    p=payload('hardware');p['content'].update(languages=['C','C++','Python'],platforms=['STM32','Windows'],target='STM32F103C8T6',images=[image],videos=[{'title':'演示链接','url':'https://www.bilibili.com/video/example'}])
    p['content']['guide'].update(hardware='板卡与接线',build='在IDE导入工程',flash='使用SWD')
    p['content']['files'] += [{'path':name,'content':'# text'} for name in ['board.ioc','demo.uvprojx','.project','.cproject','STM32.ld','startup.s','test.py']]
    r=await client.post(A+'/entries',headers=auth,json=p);assert r.status_code==201,r.text
    obj=r.json();image_url=P+'/entries/hardware/images/'+image['id']+'?v=1'
    assert (await client.get(image_url)).status_code==404
    obj=await publish(client,auth,obj)
    public=(await client.get(P+'/entries/hardware')).json();assert public['language']=='C' and public['languages']==['C','C++','Python']
    assert 'data' not in public['images'][0]
    pic=await client.get(image_url);assert pic.status_code==200 and pic.headers['content-type']=='image/webp'
    assert (await client.get(P+'/catalog')).json()['items'][0]['platforms']==['STM32','Windows']
    snapshot=await client.get(A+'/entries/'+obj['id']+'/mirror.zip',headers=auth)
    with zipfile.ZipFile(io.BytesIO(snapshot.content)) as z:
        assert 'media/'+image['id']+'.webp' in z.namelist()
        assert image['data'] not in z.read('data.js').decode()
    dump=(await client.get(A+'/export',headers=auth)).json();dump['entries'][0]['slug']='hardware-imported'
    r=await client.post(A+'/import',headers=auth,files={'file':('migration.json',json.dumps(dump).encode())});assert r.status_code==200,r.text
    imported=[x for x in (await client.get(A+'/entries',headers=auth)).json()['items'] if x['slug']=='hardware-imported'][0]
    assert (await client.get(A+'/entries/'+imported['id'],headers=auth)).json()['content']['images'][0]['data']==image['data']
    p['lock']=obj['lock'];p['content']['images']=[]
    saved=await client.put(A+'/entries/'+obj['id'],headers=auth,json=p);assert saved.status_code==200
    obj=await publish(client,auth,saved.json());assert not (await client.get(P+'/entries/hardware')).json()['images']
    assert (await client.get(image_url)).status_code==200
    await client.post(A+'/entries/'+obj['id']+'/state/withdraw',headers=auth,json={'lock':obj['lock']})
    assert (await client.get(image_url)).status_code==404

async def test_media_validation_and_generated_zip_files(client):
    auth=headers(await login(client))
    assert (await client.post(A+'/prepare-image',headers=auth,files={'file':('x.svg',b'<svg/>')})).status_code==400
    for bad in ['javascript:alert(1)','https://user:pw@example.com/x','http://example.com/v']:
        p=payload();p['content']['videos']=[{'url':bad}]
        assert (await client.post(A+'/entries',headers=auth,json=p)).status_code==422
    p=payload();p['content']['images']=[{'id':str(uuid.uuid4()),'data':'PHN2Zy8+'}]
    assert (await client.post(A+'/entries',headers=auth,json=p)).status_code==422
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w') as z:
        z.writestr('Core/main.c','x'*300000);z.writestr('board.ioc','Mcu.Name=STM32');z.writestr('Debug/main.o',b'\x00binary');z.writestr('build/demo.elf',b'\x00elf')
    r=await client.post(A+'/import-zip',headers=auth,files={'file':('board.zip',out.getvalue())});assert r.status_code==200,r.text
    assert len(r.json()['files'])==2 and r.json()['skipped']==2
