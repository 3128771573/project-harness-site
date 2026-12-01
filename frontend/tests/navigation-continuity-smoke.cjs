// Synthetic API fixtures only. No login, production requests or real order data.
const {chromium}=require('playwright-core')
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path')
const base=process.env.HARNESS_PREVIEW_URL||'http://127.0.0.1:5177'
const out=path.resolve(__dirname,'../.test-artifacts/navigation-continuity')
fs.mkdirSync(out,{recursive:true})
const checks=[],errors=[]
function check(name,value){assert.ok(value,name);checks.push(name);console.log('PASS '+name)}
async function fixture(context,theme='dark',enabled=true){
 const state={calls:0,enabled,delay:60}
 await context.addInitScript(theme=>{localStorage.setItem('harness-theme',JSON.stringify({theme}));sessionStorage.setItem('harness-visitor-welcomed','1')},theme)
 await context.route('**/api/v1/**',async route=>{
  const url=new URL(route.request().url())
  let data={items:[],total:0,blocked:false,maintenance:null,server_time:new Date().toISOString()}
  if(url.pathname==='/api/v1/system/site'){
   state.calls++;await new Promise(r=>setTimeout(r,state.delay))
   data={site_name:'Harness',public_interactions_enabled:state.enabled,contact_email:'owner@example.com',log_retention:{page_enabled:false,page_days:30,security_days:200,login_days:365,audit_days:365}}
  }
  await route.fulfill({json:data})
 })
 return state
}
async function settle(page){await page.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))))}
async function snapshot(page){return page.evaluate(()=>{
 const header=document.querySelector('.site-nav'),inner=header.querySelector('.nav-inner'),rect=inner.getBoundingClientRect()
 return {x:rect.x,y:rect.y,width:rect.width,height:rect.height,color:getComputedStyle(inner).backgroundColor,bg:getComputedStyle(document.querySelector('.public-shell')).backgroundColor}
})}
;(async()=>{
 const browser=await chromium.launch({executablePath:process.env.HARNESS_BROWSER_PATH||'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',headless:true})
 try{
  for(const [width,theme] of [[1440,'dark'],[390,'light']]){
   const context=await browser.newContext({viewport:{width,height:900},hasTouch:width<600,isMobile:width<600})
   const state=await fixture(context,theme),page=await context.newPage()
   page.on('pageerror',e=>errors.push(e.message))
   await page.goto(base+'/demo');await page.locator('.lab-directory').waitFor();await page.evaluate(()=>document.fonts.ready);await settle(page)
   check(`Direct showcase entry shares one settings request ${width}`,state.calls===1)
   await page.evaluate(()=>{window.__header=document.querySelector('.site-nav');window.__search=document.querySelector('.site-search input');window.__footer=document.querySelector('.site-footer')})
   const before=await snapshot(page)
   for(const dest of ['/docs','/projects','/','/demo']){
    await page.locator(`.nav-links a[href="${dest}"]`).evaluate(el=>el.click())
    await page.waitForURL(base+dest);await settle(page)
    check(`Header, search and footer persist ${width} ${dest}`,await page.evaluate(()=>__header===document.querySelector('.site-nav')&&__search===document.querySelector('.site-search input')&&__footer===document.querySelector('.site-footer')&&document.querySelectorAll('.site-nav').length===1))
    const after=await snapshot(page)
    check(`Navigation geometry and palette stay consistent ${width} ${dest}`,['x','y','width','height'].every(k=>Math.abs(before[k]-after[k])<1)&&before.color===after.color&&before.bg===after.bg)
    check(`Active route and scroll are correct ${width} ${dest}`,await page.locator('.nav-links a.active').getAttribute('href')===dest&&await page.evaluate(()=>scrollY===0))
   }
   check(`Recent settings avoid repeat navigation waits ${width}`,state.calls===1)
   const input=page.getByRole('combobox',{name:'搜索网站页面'})
   if(width<600)await page.getByRole('button',{name:'打开页面搜索'}).click()
   await input.fill('网站说明');await input.press('Enter');await page.waitForURL('**/docs')
   check(`Search navigation clears the shared popup ${width}`,await page.locator('.site-search input').inputValue()===''&&await page.locator('.search-results').count()===0)
   await settle(page)
   await page.evaluate(()=>scrollTo({top:600,behavior:'instant'}));await settle(page)
   const y=await page.evaluate(()=>scrollY)
   await page.locator('.nav-links a[href="/projects"]').evaluate(el=>el.click());await page.waitForURL('**/projects')
   await page.goBack();await page.waitForURL('**/docs');await page.waitForFunction(y=>Math.abs(scrollY-y)<2,y)
   check(`Back restores reading position ${width}`,true)
   await page.evaluate(()=>scrollTo({top:0,behavior:'instant'}));await settle(page)
   for(const size of width===1440?[1181,1180,1024,768]:[600,390,320]){
    await page.setViewportSize({width:size,height:900});await settle(page)
    check(`Header fits viewport ${size}`,await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth&&[...document.querySelectorAll('.nav-links a,.nav-actions [role=radio],.account-link')].every(el=>{const r=el.getBoundingClientRect();return r.x>=0&&r.right<=innerWidth&&r.height>=36})))
   }
   await page.setViewportSize({width,height:900});await settle(page)
   await page.getByRole('radio',{name:theme==='dark'?'浅色':'深色',exact:true}).click();await page.waitForFunction(()=>!document.documentElement.classList.contains('theme-transition'))
   check(`Theme switch preserves header ${width}`,await page.evaluate(()=>__header===document.querySelector('.site-nav')))
   await page.screenshot({path:path.join(out,`docs-${width}.png`)})
   state.enabled=false;await page.evaluate(()=>document.dispatchEvent(new Event('visibilitychange')))
   await page.waitForFunction(()=>!document.querySelector('.nav-links a[href="/demo"]'))
   check(`Fresh settings still remove disabled public tools ${width}`,true)
   await context.close()
  }
  const context=await browser.newContext({viewport:{width:390,height:844},reducedMotion:'reduce'})
  await fixture(context);const page=await context.newPage();page.on('pageerror',e=>errors.push(e.message))
  await context.route('**/assets/ProjectsView-*.js',async route=>{await new Promise(r=>setTimeout(r,650));await route.abort('failed')})
  await page.goto(base);await page.locator('.hero-actions').waitFor()
  await page.locator('.nav-links a[href="/projects"]').evaluate(el=>el.click());await page.locator('.navigation-progress').waitFor()
  check('Slow chunk keeps current header and page usable',await page.locator('.landing-page').isVisible()&&await page.locator('.site-nav').isVisible())
  await page.locator('.nav-links a[href="/"]').evaluate(el=>el.click());await page.locator('.navigation-progress').waitFor({state:'detached'})
  await page.waitForTimeout(750)
  check('Obsolete failure cannot replace the latest navigation',await page.locator('.landing-page').isVisible()&&await page.locator('.navigation-error').count()===0)
  check('Reduced motion stops indicator animation',await page.locator('.nav-indicator').evaluate(el=>getComputedStyle(el).transitionDuration==='0s'))
  await page.getByRole('button',{name:'打开快捷菜单',exact:true}).click();await page.getByRole('dialog').waitFor();await page.keyboard.press('Escape')
  check('Relocated home shortcuts still open and close',await page.getByRole('dialog').count()===0)
  await context.close()
  check('No runtime errors',errors.length===0)
  fs.writeFileSync(path.join(out,'results.json'),JSON.stringify({checks,errors},null,2));console.log(`Completed ${checks.length} checks`)
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
