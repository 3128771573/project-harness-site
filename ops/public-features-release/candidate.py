"""Only run inside the synthetic, isolated candidate backend (never production)."""
import json, os, urllib.request, urllib.error, uuid
assert os.environ.get('SUPERADMIN_USERNAME') == 'feature_qa_owner'
assert '@pg:5432/feature_qa' in os.environ['DATABASE_URL']
BASE = 'http://127.0.0.1:8000/api/v1'
def request(path, body=None, token=None, method=None, expected=200):
    headers={'Content-Type':'application/json'}
    if token: headers['Authorization']='Bearer '+token
    req=urllib.request.Request(BASE+path, data=json.dumps(body).encode() if body is not None else None,
                               method=method or ('POST' if body is not None else 'GET'), headers=headers)
    try:
        r=urllib.request.urlopen(req,timeout=15); code=r.status; data=r.read()
    except urllib.error.HTTPError as e:
        code=e.code; data=e.read()
    assert code==expected,(path,code)
    return json.loads(data) if data else None

mode=os.environ.get('QA_MODE','off')
session=request('/auth/login', {'account':'feature_qa_owner','password':os.environ['SUPERADMIN_PASSWORD']})
token=session['access_token']
control='/admin/features/public-interactions'
if mode=='on':
    assert not request('/system/site')['public_interactions_enabled']
    request('/system/interactive-gate',expected=403)
    for method,path in [('GET','capabilities'),('GET','challenge'),('POST','query'),('POST','access'),('POST','verify-confirmation'),('GET','view'),('GET','images/example'),('POST','confirm')]:
        request('/lookup/public/'+path,method=method,expected=503)
    request(control,{'enabled':True},method='PUT',expected=401)
    request('/admin/users',{'username':'feature_qa_member','password':os.environ['SUPERADMIN_PASSWORD'],'role':'user'},token=token,expected=201)
    member=request('/auth/login',{'account':'feature_qa_member','password':os.environ['SUPERADMIN_PASSWORD']})
    request(control,{'enabled':True},token=member['access_token'],method='PUT',expected=403)
    order=request('/admin/orders',{'request_key':str(uuid.uuid4()),'title':'Isolated QA record','kind':'custom','customer_label':'QA','phone':'13812345678','total':'100.00','private_note':'Synthetic candidate data','customer_summary':'QA'},token=token,expected=201)
    assert request('/admin/orders/'+order['id']+'/audit-export',token=token)['integrity_valid']
    request(control,{'enabled':True},token=token,method='PUT')
    request('/system/interactive-gate',expected=204)
    request('/lookup/public/challenge')
    assert request('/system/site')['public_interactions_enabled']
    request('/auth/logout',{'refresh_token':member['refresh_token']},expected=204)
else:
    request(control,{'enabled':False},token=token,method='PUT')
    request('/system/interactive-gate',expected=403)
    request('/lookup/public/capabilities',expected=503)
    orders=request('/admin/orders',token=token)
    assert orders['total']==1
    assert request('/admin/orders/'+orders['items'][0]['id']+'/audit-export',token=token)['integrity_valid']
request('/auth/logout',{'refresh_token':session['refresh_token']},expected=204)
print('Isolated PostgreSQL permissions, feature '+mode+', order encryption/audit and session checks passed')
