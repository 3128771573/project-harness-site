// Anonymous, read-only production verification. No account login or business writes.
const {chromium,request}=require('playwright-core');
const assert=require('node:assert/strict');
const crypto=require('node:crypto');
const fs=require('node:fs');
const manifest=JSON.parse(fs.readFileSync(process.argv[2],'utf8'));
const origin='https://www.platformharness.ltd';
function assetHash(bytes,name){
 if(name==='index.html'){
  const html=bytes.toString('utf8');
  const scripts=html.match(/<script>[^]*?<\/script>/g)||[];
  const challenge=scripts.filter(s=>s.includes('/cdn-cgi/challenge-platform/scripts/jsd/main.js')&&s.includes('window.__CF$cv$params='));
  assert(challenge.length<=1,'Unexpected Cloudflare injection count');
  if(challenge.length)bytes=Buffer.from(html.replace(challenge[0],''));
 }
 return crypto.createHash('sha256').update(bytes).digest('hex');
}
(async()=>{
 const http=await request.newContext(),browser=await chromium.launch({executablePath:process.env.HARNESS_BROWSER_PATH||'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',headless:true});
 try{
  for(const host of [origin,'https://platformharness.ltd']){
   const health=await http.get(host+'/api/v1/health');assert.equal(health.status(),200);assert.equal((await health.json()).version,'0.20.0');
   const site=await (await http.get(host+'/api/v1/system/site')).json();assert.equal(site.public_interactions_enabled,false);
   assert.equal((await (await http.get(host+'/api/v1/system/availability')).json()).blocked,false);
   const home=await http.get(host+'/');assert.equal(home.status(),200);assert.equal(assetHash(await home.body(),'index.html'),manifest.assets['index.html']);
   for(const path of ['/demo','/demo/gravity','/demo/ink','/demo/kaleidoscope','/demo/sound','/demo/clock','/demo/wheel','/lookup','/lookup/confirm','/orders','/orders/receipt','/play/pelican-ride.html','/play/black-hole.html']){
    const r=await http.get(host+path);assert.equal(r.status(),403,path);assert.match(r.headers()['cache-control']||'',/no-store/);
   }
   for(const path of ['capabilities','challenge','view','images/example'])assert.equal((await http.get(host+'/api/v1/lookup/public/'+path,{headers:{'X-Query-Token':'invalid-audit-test'}})).status(),503,path);
   assert.equal((await http.get(host+'/api/v1/admin/features/public-interactions')).status(),401);
   console.log(JSON.stringify({host,originChecks:'passed',htmlCache:home.headers()['cf-cache-status']||'not-reported',icpPresent:!!site.icp_number,policeRecordPresent:!!site.police_record_number,operatorPresent:!!site.operator_name}));
  }
  let assets=0;
  for(const [name,sha] of Object.entries(manifest.assets)){
   const response=await http.get(origin+'/'+name);
   if(name.startsWith('play/'))assert.equal(response.status(),403,name);
   else{assert.equal(response.status(),200,name);assert.equal(assetHash(await response.body(),name),sha,name)}
   assets++;
  }
  console.log('PASS public CDN assets: '+assets);
  const errors=[];
  for(const width of [320,390,1440])for(const theme of ['dark','light']){
   const c=await browser.newContext({viewport:{width,height:960},reducedMotion:'reduce'});
   await c.addInitScript(theme=>{if(location.hostname.endsWith('platformharness.ltd'))localStorage.setItem('harness-theme',JSON.stringify({theme}))},theme);
   const p=await c.newPage();p.on('pageerror',e=>errors.push(e.message));
   await p.goto(origin+'/',{waitUntil:'networkidle'});await p.locator('.hero-copy h1').waitFor();
   assert.equal(await p.locator('html').getAttribute('data-theme'),theme);
   assert.equal(await p.locator('.home-terminal,.home-particles,.home-lookup-section,.nav-palette-shortcut').count(),0);
   assert.equal(await p.locator('a[href="/demo"],a[href="/lookup"]').count(),0);
   assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
   await p.keyboard.press('Control+k');assert.equal(await p.getByRole('dialog',{name:'快捷菜单'}).count(),0);
   if(width===1440||width===390)await p.screenshot({path:`.deploy-work/public-features-release/home-${width}-${theme}.png`,fullPage:true});
   await p.goto(origin+'/docs');await p.getByRole('heading',{name:'关于这个网站'}).waitFor();
   assert.equal(await p.locator('a[href="/demo"],a[href="/lookup"]').count(),0);
   await p.goto(origin+'/privacy');await p.getByText('公开查询、收货确认与实验服务当前未开放。已有资料和安全记录仍按下列范围处理；停用不代表历史资料已删除。',{exact:true}).waitFor();
   console.log(`PASS public browser ${width}px ${theme}`);await c.close();
  }
  assert.deepEqual(errors,[]);
 }finally{await browser.close();await http.dispose()}
})().catch(e=>{console.error(e);process.exit(1)});
