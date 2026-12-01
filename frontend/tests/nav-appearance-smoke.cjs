// UI fixtures only; no external requests, real login, or production appearance changes.
const {chromium}=require('playwright-core'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path')
const base=process.env.HARNESS_PREVIEW_URL||'http://127.0.0.1:5174',out=path.resolve(__dirname,'../.test-artifacts/nav-appearance');fs.mkdirSync(out,{recursive:true})
const imagePath='/uploads/site-backgrounds/'+'a'.repeat(32)+'.webp'
;(async()=>{
 const browser=await chromium.launch({executablePath:process.env.HARNESS_BROWSER_PATH,headless:true}),checks=[],errors=[]
 const check=(name,value)=>{assert(value,name);checks.push(name);console.log('PASS',name)}
 async function fixture(context,owner=false){
  const state={accent_color:'',home_background:'',enabled:false,failSave:false,failUpload:false},requests=[]
  const profile={uid:'qa-owner',username:'owner',role:'super_admin'}
  await context.addInitScript(({owner,profile})=>{if(location.origin==='null')return;sessionStorage.setItem('harness-visitor-welcomed','1');localStorage.setItem('harness-theme',JSON.stringify({theme:'dark'}));if(owner){localStorage.setItem('harness_access','qa-nav');localStorage.setItem('harness_refresh','qa-nav-refresh');localStorage.setItem('harness_user',JSON.stringify(profile))}}, {owner,profile})
  await context.route('**/*',route=>{
   const request=route.request(),url=new URL(request.url());requests.push({url:url.href,method:request.method()})
   if(url.origin!==base)return route.abort()
   if(url.pathname===imagePath)return route.fulfill({contentType:'image/svg+xml',body:'<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="720"><defs><linearGradient id="g"><stop stop-color="#207b92"/><stop offset=".5" stop-color="#8852aa"/><stop offset="1" stop-color="#d3ab7e"/></linearGradient></defs><path fill="url(#g)" d="M0 0h1280v720H0z"/></svg>'})
   if(!url.pathname.startsWith('/api/v1/'))return route.continue()
   if(url.pathname.endsWith('/admin/appearance/background'))return state.failUpload?route.fulfill({status:400,json:{detail:'模拟上传失败'}}):route.fulfill({status:201,json:{path:imagePath,width:1280,height:720,bytes:4000}})
   if(url.pathname.endsWith('/admin/appearance')){if(request.method()==='PUT'){if(state.failSave)return route.fulfill({status:500,json:{detail:'模拟保存失败'}});Object.assign(state,request.postDataJSON())}return route.fulfill({json:{accent_color:state.accent_color,home_background:state.home_background}})}
   const json=url.pathname.endsWith('/system/site')?{site_name:'Harness',public_interactions_enabled:state.enabled,accent_color:state.accent_color,home_background:state.home_background,log_retention:{page_enabled:false,page_days:30,security_days:200,login_days:365,audit_days:365}}:url.pathname.endsWith('/user/profile')?profile:url.pathname.endsWith('/system/availability')?{blocked:false}:{items:[],total:0}
   return route.fulfill({json})
  })
  context.on('page',p=>p.on('pageerror',e=>errors.push(e.message)));return {state,requests}
 }
 async function searchInput(page){const input=page.getByRole('combobox',{name:'搜索网站页面'});if(!await input.isVisible())await page.getByRole('button',{name:'打开页面搜索',exact:true}).click();else await input.focus();return input}
 try{
  const ctx=await browser.newContext({viewport:{width:1440,height:900}}),f=await fixture(ctx),p=await ctx.newPage();await p.goto(base);await p.locator('.landing-page').waitFor()
  check('Glass navigation uses native backdrop blur',await p.locator('.nav-inner').evaluate(el=>getComputedStyle(el).backdropFilter.includes('blur')))
  let input=await searchInput(p);await input.fill('隐私');await p.getByRole('option',{name:/隐私说明/}).waitFor()
  check('Search matches a usable local page',await p.getByRole('option').count()===1)
  await p.waitForTimeout(350);check('Focused search has a flowing glow',await p.locator('.search-aura').evaluate(el=>getComputedStyle(el).animationName.startsWith('site-search-flow')&&Number(getComputedStyle(el).opacity)>.4))
  await input.press('Enter');await p.waitForURL('**/privacy');check('Enter opens the matching page',true)
  input=await searchInput(p);await input.fill('说明');await p.getByRole('option').nth(1).waitFor();await input.press('ArrowDown');check('Arrow key updates active result',(await input.getAttribute('aria-activedescendant'))===(await p.getByRole('option').nth(1).getAttribute('id')))
  await input.press('ArrowUp');await input.press('Enter');await p.waitForURL('**/docs');check('Navigation marks the active page',await p.locator('.nav-links a.active').innerText()==='网站说明')
  input=await searchInput(p);await input.fill('不存在的私密搜索词');await p.getByText('未找到页面，可尝试“作品”或“隐私”。',{exact:true}).waitFor();const before=p.url();await input.press('Enter');check('Empty search does not navigate',p.url()===before)
  check('Search words stay out of requests',!f.requests.some(r=>decodeURIComponent(r.url).includes('不存在的私密搜索词')))
  await p.getByRole('button',{name:'清空页面搜索',exact:true}).click();check('Clear keeps the input ready',await input.inputValue()===''&&await input.evaluate(el=>document.activeElement===el))
  await p.getByRole('button',{name:'关闭页面搜索',exact:true}).click();check('Desktop close does not reopen on restored focus',await p.locator('.search-results').count()===0)
  input=await searchInput(p);await input.fill('展示');check('Disabled functions are absent from search',await p.getByRole('option').count()===0);await input.press('Escape');check('Escape closes results',await p.locator('.search-results').count()===0)
  for(const theme of ['light','dark'])for(const width of [320,390,768,1024,1440]){
   await p.setViewportSize({width,height:900});await p.getByRole('radio',{name:theme==='light'?'浅色':'深色',exact:true}).click();await p.waitForFunction(()=>!document.documentElement.classList.contains('theme-transition'));input=await searchInput(p);await input.fill('');await p.locator('.search-results').waitFor()
   check('Navigation and search fit '+width+' '+theme,await p.evaluate(()=>{const nav=document.querySelector('.nav-inner').getBoundingClientRect(),search=document.querySelector('.search-results').getBoundingClientRect();return nav.left>=0&&nav.right<=innerWidth+1&&search.left>=0&&search.right<=innerWidth+1&&document.documentElement.scrollWidth<=innerWidth+1}))
   if([390,1440].includes(width))await p.screenshot({path:path.join(out,`search-${width}-${theme}.png`)})
   await input.press('Escape')
  }
  await ctx.close()
  const enabled=await browser.newContext({viewport:{width:1440,height:900},isMobile:false,hasTouch:true}),all=await fixture(enabled);all.state.enabled=true;const ep=await enabled.newPage();await ep.goto(base);await ep.locator('.home-terminal').waitFor()
  for(const width of [320,390,768,1024,1280,1440]){
   await ep.setViewportSize({width,height:900})
   check('Enabled navigation fits '+width,await ep.evaluate(()=>{const bounds=document.querySelector('.nav-inner').getBoundingClientRect();return document.documentElement.scrollWidth<=innerWidth+1&&[...document.querySelectorAll('.nav-links a,.nav-actions [role=radio],.account-link')].every(el=>{const r=el.getBoundingClientRect();return r.left>=bounds.left&&r.right<=bounds.right+1})}))
  }
  await enabled.close()
  const mobile=await browser.newContext({viewport:{width:320,height:568},isMobile:true,hasTouch:true,reducedMotion:'reduce'});await fixture(mobile);const m=await mobile.newPage();await m.goto(base);await m.locator('.landing-page').waitFor();input=await searchInput(m)
  check('Touch controls and header do not overflow',await m.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1&&[...document.querySelectorAll('.nav-actions [role=radio],.search-trigger,.account-link')].every(el=>{const r=el.getBoundingClientRect();return r.left>=0&&r.right<=innerWidth+1&&r.height>=44})))
  check('Reduced motion keeps a static glow',await m.locator('.search-aura').evaluate(el=>getComputedStyle(el).animationName==='none'))
  await input.press('Escape');check('Mobile close restores its trigger',await m.getByRole('button',{name:'打开页面搜索'}).evaluate(el=>document.activeElement===el))
  await m.evaluate(()=>sessionStorage.removeItem('harness-visitor-welcomed'));await m.getByRole('link',{name:'网站说明',exact:true}).first().click();await m.waitForURL('**/docs');await m.getByRole('link',{name:'首页',exact:true}).first().click();await m.waitForURL(base+'/');input=await searchInput(m);await m.locator('.home-welcome').waitFor()
  check('Search stays above the first-visit greeting',await m.evaluate(()=>Number(getComputedStyle(document.querySelector('.site-nav')).zIndex)>Number(getComputedStyle(document.querySelector('.home-welcome')).zIndex)))
  await m.getByRole('option',{name:/运行状态/}).click();await m.waitForURL('**/status');check('Greeting cannot block the last mobile search result',true)
  await mobile.close()
  const owner=await browser.newContext({viewport:{width:1440,height:900}}),a=await fixture(owner,true),admin=await owner.newPage();await admin.goto(base+'/admin/appearance');await admin.getByRole('heading',{name:'外观设置',exact:true}).waitFor();await admin.getByRole('button',{name:'鸢尾',exact:true}).click()
  check('Color preview waits for Save',await admin.locator('html').getAttribute('data-custom-accent')===null&&await admin.getByRole('button',{name:'保存外观',exact:true}).isEnabled())
  await admin.getByRole('button',{name:'保存外观',exact:true}).click();await admin.waitForFunction(()=>document.documentElement.hasAttribute('data-custom-accent'));check('Saved accent is applied globally',a.state.accent_color==='#7c6df4')
  await admin.getByLabel('上传首页背景图').setInputFiles({name:'cover.png',mimeType:'image/png',buffer:Buffer.from('synthetic fixture image')});await admin.getByText(/保存后公开展示/).first().waitFor();check('Upload does not apply the background immediately',a.state.home_background==='')
  await admin.getByRole('button',{name:'保存外观',exact:true}).click();await admin.waitForFunction(()=>!document.querySelector('.appearance-draft'));check('Saving selects the uploaded image',a.state.home_background===imagePath)
  await admin.getByRole('link',{name:'查看网站首页',exact:false}).click();await admin.waitForURL(base+'/');await admin.locator('.home-background img').waitFor();check('Saved background appears only on home',true)
  for(const theme of ['light','dark']){await admin.getByRole('radio',{name:theme==='light'?'浅色':'深色',exact:true}).click();await admin.waitForFunction(()=>!document.documentElement.classList.contains('theme-transition'));check('Home uses the adapted accent in '+theme,await admin.locator('.landing-page').evaluate(el=>getComputedStyle(el).getPropertyValue('--lab-accent').trim()===getComputedStyle(document.documentElement).getPropertyValue('--site-accent').trim()))}
  await admin.screenshot({path:path.join(out,'custom-background-glass.png')});await admin.getByRole('link',{name:'网站说明',exact:true}).first().click();await admin.waitForURL('**/docs');check('Documents retain a plain background',await admin.locator('.home-background').count()===0)
  await admin.goto(base+'/admin/appearance');await admin.getByRole('button',{name:'使用默认',exact:true}).click();await admin.getByRole('button',{name:'清除背景',exact:true}).click();await admin.getByRole('button',{name:'保存外观',exact:true}).click();await admin.waitForFunction(()=>!document.documentElement.hasAttribute('data-custom-accent'));check('Defaults restore without touching theme mode',a.state.accent_color===''&&a.state.home_background===''&&await admin.locator('html').getAttribute('data-theme')==='dark')
  a.state.failSave=true;await admin.getByRole('button',{name:'海蓝',exact:true}).click();await admin.getByRole('button',{name:'保存外观',exact:true}).click();await admin.getByText('模拟保存失败',{exact:false}).first().waitFor();check('Save failure preserves the draft',await admin.getByLabel('主题色十六进制值').inputValue()==='#2879d0')
  await admin.getByRole('button',{name:'撤销修改',exact:true}).click();check('Undo restores saved values',await admin.getByLabel('主题色十六进制值').inputValue()==='')
  await owner.close();if(errors.length)console.log(JSON.stringify(errors));check('No runtime exceptions',errors.length===0);fs.writeFileSync(path.join(out,'results.json'),JSON.stringify({checks,errors},null,2));console.log('Completed '+checks.length+' nav/appearance checks')
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
