"""Anonymous read-only checks against candidate or deployed origin."""
import hashlib,json,sys,urllib.request,urllib.error
base,filename,mode=sys.argv[1:]
manifest=json.load(open(filename))
def get(path,expected=200):
    try:
        r=urllib.request.urlopen(base+path,timeout=15); code=r.status; data=r.read()
    except urllib.error.HTTPError as e:
        code=e.code; data=e.read()
    assert code==expected,(path,code,expected)
    return data
enabled=mode=='on'
assert json.loads(get('/api/v1/health'))['version']=='0.21.0'
assert json.loads(get('/api/v1/system/site'))['public_interactions_enabled']==enabled
for path in ['/demo','/demo/ink','/lookup','/lookup/confirm','/orders','/orders/receipt','/play/pelican-ride.html','/play/black-hole.html']:
    get(path,200 if enabled else 403)
maintenance=json.loads(get('/api/v1/system/availability'))['blocked']
capabilities=json.loads(get('/api/v1/lookup/public/capabilities',200 if enabled and not maintenance else 503))
if enabled and maintenance:
    assert isinstance(capabilities.get('detail'),dict) and capabilities['detail'].get('code')=='site_maintenance','Expected the active maintenance gate'
count=0
for name,digest in manifest['assets'].items():
    if name.startswith('play/') and not enabled:
        get('/'+name,403)
    else:
        assert hashlib.sha256(get('/'+name)).hexdigest()==digest,name
    count+=1
for path in ['/','/docs','/privacy','/projects','/code','/code/example','/login','/admin/settings','/admin/code','/records']:
    get(path)
print(f'Anonymous checks: {count} assets, public pages and feature {mode} enforcement passed',flush=True)

if not maintenance:
    assert isinstance(json.loads(get("/api/v1/code/catalog"))["items"],list)
    get("/api/v1/admin/code/entries",401)
