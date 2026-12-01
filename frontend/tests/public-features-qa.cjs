// Only a dedicated local QA backend with synthetic credentials. Never production.
const {chromium, request}=require('playwright-core');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const origin='http://127.0.0.1:5174', api='http://127.0.0.1:18017';
(async()=>{
 const http=await request.newContext();
 assert.equal((await (await http.get(api+'/api/v1/health')).json()).version,'0.20.0');
 const login=await http.post(api+'/api/v1/auth/login',{data:{account:'feature_qa_owner',password:'QaFeature2026!Local'}});
 assert.equal(login.status(),200);const session=await login.json();
 const browser=await chromium.launch({executablePath:process.env.HARNESS_BROWSER_PATH||'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',headless:true});
 const errors=[];
 async function context(width,theme,owner=false){
  const c=await browser.newContext({viewport:{width,height:960},reducedMotion:'reduce'});
  await c.addInitScript(({theme,session})=>{if(location.origin!=='http://127.0.0.1:5174')return;localStorage.setItem('harness-theme',JSON.stringify({theme}));if(session){localStorage.setItem('harness_access',session.access_token);localStorage.setItem('harness_refresh',session.refresh_token);localStorage.setItem('harness_user',JSON.stringify(session.user))}},{theme,session:owner?session:null});
  await c.route('**/api/v1/**',async route=>{const u=new URL(route.request().url());const response=await route.fetch({url:api+u.pathname+u.search});await route.fulfill({response})});
  c.on('page',p=>p.on('pageerror',e=>errors.push(e.message)));return c;
 }
 try{
  const admin=await context(1440,'dark',true),p=await admin.newPage();await p.goto(origin+'/admin/settings');
  await p.getByText('当前已停用',{exact:true}).waitFor();
  await p.getByRole('button',{name:'启用公开功能',exact:true}).click();
  await p.getByRole('dialog').getByRole('button',{name:'取消',exact:true}).click();
  assert.equal((await (await http.get(api+'/api/v1/system/site')).json()).public_interactions_enabled,false);
  await p.getByRole('button',{name:'启用公开功能',exact:true}).click();
  await p.getByRole('button',{name:'确认启用',exact:true}).click();
  await p.getByText('当前已启用',{exact:true}).waitFor();
  const guest=await context(390,'light'),q=await guest.newPage();await q.goto(origin+'/demo');await q.getByRole('heading',{name:'交互实验室',exact:true}).waitFor();
  await p.getByRole('button',{name:'停用公开功能',exact:true}).click();await p.getByRole('button',{name:'确认停用',exact:true}).click();await p.getByText('当前已停用',{exact:true}).waitFor();
  await q.evaluate(()=>document.dispatchEvent(new Event('visibilitychange')));await q.waitForURL(origin+'/');
  console.log('PASS local real API: superadmin enable/disable, confirmation cancel, existing-tab withdrawal');
  await guest.close();await admin.close();
  for(const width of [320,390,768,1440])for(const theme of ['light','dark']){
   const c=await context(width,theme),page=await c.newPage();await page.goto(origin+'/');await page.getByRole('heading',{name:/^Harness\s*\.$/}).waitFor();
   assert.equal(await page.locator('.home-terminal,.home-particles,.home-lookup-section,.nav-palette-shortcut').count(),0);
   assert.equal(await page.locator('a[href="/demo"],a[href="/lookup"]').count(),0);
   assert.equal(await page.locator('html').getAttribute('data-theme'),theme);
   assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
   await page.keyboard.press('Control+k');assert.equal(await page.getByRole('dialog',{name:'快捷菜单'}).count(),0);
   for(const path of ['/demo','/demo/ink','/lookup','/lookup/confirm','/orders','/orders/receipt']){await page.goto(origin+path);await page.waitForURL(origin+'/')}
   await page.goto(origin+'/docs');await page.getByRole('heading',{name:'关于这个网站'}).waitFor();assert.equal(await page.locator('a[href="/demo"],a[href="/lookup"]').count(),0);
   await page.goto(origin+'/privacy');await page.getByText('公开查询、收货确认与实验服务当前未开放。已有资料和安全记录仍按下列范围处理；停用不代表历史资料已删除。',{exact:true}).waitFor();
   console.log(`PASS disabled ${width}px ${theme}: public UI, legacy routes, privacy and no horizontal overflow`);
   await c.close();
  }
  assert.deepEqual(errors,[]);
 }finally{
  await http.put(api+'/api/v1/admin/features/public-interactions',{headers:{Authorization:'Bearer '+session.access_token},data:{enabled:false}});
  await http.post(api+'/api/v1/auth/logout',{data:{refresh_token:session.refresh_token}});
  await browser.close();await http.dispose();
 }
})().catch(e=>{console.error(e);process.exit(1)});
