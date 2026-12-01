"""Only the isolated candidate: source nginx logs -> private CLI -> authorized UI API."""
import asyncio,http.client,json,os,pathlib,subprocess,sys,time,urllib.request,urllib.error
assert os.environ.get('SUPERADMIN_USERNAME')=='feature_qa_owner'
assert '@pg:5432/feature_qa' in os.environ['DATABASE_URL']
BASE='http://127.0.0.1:8000/api/v1'


def request(path,body=None,token=None,expected=200,method=None):
    headers={'Content-Type':'application/json'}
    if token:headers['Authorization']='Bearer '+token
    req=urllib.request.Request(BASE+path,data=json.dumps(body).encode() if body is not None else None,headers=headers,method=method or ('POST' if body is not None else 'GET'))
    try:
        with urllib.request.urlopen(req,timeout=15) as response:code=response.status;data=response.read()
    except urllib.error.HTTPError as e:code=e.code;data=e.read()
    assert code==expected,(path,code,expected)
    return json.loads(data) if data else None


async def main():
    from app.database import SessionLocal,engine
    from app.models import VisitLog
    session=request('/auth/login',{'account':'feature_qa_owner','password':os.environ['SUPERADMIN_PASSWORD']});owner=session['access_token']
    control='/admin/features/public-interactions'
    if os.environ.get('QA_MODE')=='off':
        request(control,{'enabled':False},owner,method='PUT')
        assert request('/admin/subdomain-visits',token=owner)['total']==3
        request('/auth/logout',{'refresh_token':session['refresh_token']},expected=204)
        await engine.dispose();print('Candidate: subdomain security logs remain available to superadmin with public interaction off');return
    request(control,{'enabled':True},owner,method='PUT')
    async with SessionLocal() as db:
        db.add(VisitLog(id='candidate-main-history',path='/keep-main-history',method='PAGE'));await db.commit()
    for host,path,expected in [('test.platformharness.ltd','/healthz?token=fixture-query-secret',200),('s.platformharness.ltd','/admin?token=fixture-query-secret',403),('status.platformharness.ltd','/fixture-status?c=fixture-query-secret',308)]:
        c=http.client.HTTPConnection('web',80,timeout=15);c.request('GET',path,headers={'Host':host,'CF-Connecting-IP':'203.0.113.17','User-Agent':'fixture "quoted" browser'});r=c.getresponse();r.read();assert r.status==expected,(host,r.status);c.close()
    source=pathlib.Path('/tmp/edge-logs/access.jsonl')
    for _ in range(15):
        if source.exists() and len(source.read_text().splitlines())>=3:break
        time.sleep(.5)
    raw=source.read_text();assert 'fixture-query-secret' not in raw,'Query data entered raw central spool'
    rows=[json.loads(line) for line in raw.splitlines()]
    assert len(rows)==3 and all(r['ip']==r['peer'] and r['ip']!='203.0.113.17' for r in rows),'Untrusted CF header was accepted'
    payload=json.dumps({'events':rows,'backlog_bytes':0})
    for expected in [3,0]:
        result=subprocess.run([sys.executable,'-m','app.subdomain_log_cli'],input=payload,text=True,capture_output=True,check=True)
        assert json.loads(result.stdout)['inserted']==expected,'Idempotent import failed'
    result=request('/admin/subdomain-visits',token=owner)
    assert result['total']==3 and result['collection']['last_ingested_at']
    assert request('/admin/subdomain-visits?host=s.platformharness.ltd',token=owner)['total']==1
    async with SessionLocal() as db:assert (await db.get(VisitLog,'candidate-main-history')).path=='/keep-main-history'
    request('/admin/users',{'username':'candidate_log_admin','password':os.environ['SUPERADMIN_PASSWORD'],'role':'admin'},owner,expected=201)
    manager=request('/auth/login',{'account':'candidate_log_admin','password':os.environ['SUPERADMIN_PASSWORD']})
    request('/admin/visits',token=manager['access_token'])
    request('/admin/subdomain-visits',token=manager['access_token'],expected=403)
    request('/admin/subdomain-visits',expected=401)
    request('/auth/logout',{'refresh_token':manager['refresh_token']},expected=204)
    request('/auth/logout',{'refresh_token':session['refresh_token']},expected=204)
    await engine.dispose()
    print('Candidate PostgreSQL: nginx 3-domain logging, query stripping, spoofed-IP rejection, private CLI dedupe, main history and superadmin-only access passed')


asyncio.run(main())
