"""Portable public snapshot for Pages Direct Upload; no account data or credentials."""
import io, json, zipfile, base64
from pathlib import Path
from .code_library import ORIGIN, project_zip

ASSETS=Path(__file__).resolve().parents[1]/'data'/'code_mirror'
def bundle(obj,rev):
    data={**rev.data,'slug':obj.slug,'category':obj.category,'version':rev.number,'origin':ORIGIN}
    data['downloads']=[{'path':f['path'],'url':f'files/{i}.txt'} for i,f in enumerate(data['files'])]
    images=rev.data.get('images',[])
    data['images']=[{'alt':im.get('alt',''),'url':f'media/{im["id"]}.webp'} for im in images]
    output=io.BytesIO()
    with zipfile.ZipFile(output,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for name in ('index.html','viewer.js','style.css','_headers'):z.writestr(name,(ASSETS/name).read_bytes())
        z.writestr('data.js','globalThis.CODE_PACKAGE='+json.dumps(data,ensure_ascii=True)+';')
        z.writestr('project.zip',project_zip(rev.data))
        for i,f in enumerate(data['files']):z.writestr(f'files/{i}.txt',f['content'])
        for im in images:z.writestr(f'media/{im["id"]}.webp',base64.b64decode(im['data']))
        z.writestr('DEPLOY.txt',f'将包解压后上传至Cloudflare Pages；保持全部文件同级。\n主站项目：{ORIGIN}/code/{obj.slug}?v={rev.number}\n发布后，在代码库后台登记实际Pages页面URL并确认版本v{rev.number}。\n本包只含公开内容，不含后台密钥。撤回需要在Pages删除或重新部署；已下载副本不能收回。\n交互统计需访客主动开启，可能因CF挑战、离线或拦截漏报。\n')
    return output.getvalue()
