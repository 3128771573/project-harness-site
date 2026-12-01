"""Package only this six-project collection; no network or production writes.
Run with the project's Python QA environment (Pydantic/Pillow available).
"""
from pathlib import Path
import sys,json,uuid,hashlib
ROOT=Path(__file__).resolve().parent
REPO=ROOT.parents[2]
sys.path.insert(0,str(REPO/'backend'))
from app.code_schemas import Save
from app.services.code_media import prepare_image

WORK=REPO/'.deploy-work/creative-20261111'
SLUGS=['aurora-flow','harmonic-studio','pocket-pixel','pathfinding-lab','c-maze-forge','python-generative-posters']
data=[];manifest={}
for slug in SLUGS:
    p=ROOT/slug
    entry=json.loads((p/'entry.json').read_text(encoding='utf-8'))
    files=[]
    for file in sorted(p.iterdir()):
        if not file.is_file() or file.name=='entry.json':continue
        if file.suffix not in ('.html','.css','.js','.md','.c','.py','.bat','.sh','.svg') and file.name!='LICENSE':continue
        files.append({'path':file.name,'content':file.read_text(encoding='utf-8')})
        manifest[slug+'/'+file.name]=hashlib.sha256(file.read_bytes()).hexdigest()
    assert len(files)>=6
    image=prepare_image((WORK/(slug+'.png')).read_bytes())
    image['id']=str(uuid.uuid5(uuid.NAMESPACE_URL,'https://platformharness.ltd/code/'+slug+'/v1/preview'))
    image['alt']='本项目实际运行预览：'+entry['content']['title'].split('：')[0]
    entry['content'].update(files=files,images=[image],videos=[])
    payload=Save.model_validate(entry).model_dump()
    data.append(payload)
(WORK/'collection.json').write_text(json.dumps(data,ensure_ascii=False),encoding='utf-8')
(ROOT/'source-manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
print(json.dumps({'projects':len(data),'files':sum(len(x['content']['files']) for x in data),'images':len(data),'payload_bytes':(WORK/'collection.json').stat().st_size}))
