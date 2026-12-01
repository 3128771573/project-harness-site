// IP-only compact greeting regression. All providers synthetic; no production writes.
const {chromium}=require('playwright-core'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path')
const out=path.resolve(__dirname,'../.test-artifacts/welcome'),base=process.env.HARNESS_PREVIEW_URL||'http://127.0.0.1:5174';fs.mkdirSync(out,{recursive:true})
;(async()=>{
 const browser=await chromium.launch({executablePath:process.env.HARNESS_BROWSER_PATH,headless:true}),checks=[],errors=[],requests=[]
 const check=(name,value)=>{assert(value,name);checks.push(name);console.log('PASS',name)}
 async function mock(context,fail=false){
  await context.route('**/api/v1/**',r=>r.fulfill({json:{site_name:'Harness',public_interactions_enabled:false,blocked:false,items:[],total:0}}))
  await context.route('https://ipwho.is/**',r=>{requests.push(r.request());return fail?r.abort():r.fulfill({json:{success:true,country:'中国',region:'江苏省',city:'南京市',latitude:32.06,longitude:118.79}})})
  await context.route('https://api.ip.sb/**',r=>r.abort())
  await context.route('https://api.open-meteo.com/**',r=>{requests.push(r.request());return r.fulfill({json:{current:{temperature_2m:0,weather_code:0,is_day:1},daily:{temperature_2m_max:[0],temperature_2m_min:[-5]}}})})
 }
 try{
  const context=await browser.newContext({viewport:{width:1440,height:900}});await mock(context);const page=await context.newPage();page.on('pageerror',e=>errors.push(e.message));await page.clock.install();await page.goto(base);await page.locator('.landing-page').waitFor();await page.clock.fastForward(800);await page.locator('.home-welcome').waitFor();await page.locator('.welcome-location').filter({hasText:'中国江苏省南京市'}).waitFor()
  check('Welcome copies the region greeting',await page.locator('.welcome-hello').innerText()==='你好，来自中国江苏省南京市的朋友')
  check('Greeting excludes weather and device clutter',await page.locator('.home-welcome .welcome-weather,.home-welcome .welcome-device,.welcome-locate').count()===0)
  check('Approximate location is labelled',(await page.locator('.welcome-privacy').innerText()).includes('IP 估算'))
  check('Third party calls omit credentials and referrer',requests.every(r=>!r.headers().authorization&&!r.headers().cookie&&!r.headers().referer))
  check('No location is persisted',await page.evaluate(()=>sessionStorage.getItem('harness-visitor-welcomed')==='1'&&Object.keys(sessionStorage).every(k=>!sessionStorage.getItem(k).includes('南京'))))
  await page.locator('.home-welcome').hover();await page.clock.fastForward(20000);check('Hover pauses automatic dismissal',await page.locator('.home-welcome').count()===1)
  for(const theme of ['light','dark'])for(const width of [320,390,1440]){
   await page.setViewportSize({width,height:900});await page.getByRole('radio',{name:theme==='light'?'浅色':'深色',exact:true}).click();await page.locator('.welcome-close').focus();await page.clock.fastForward(800)
   check('Card fits '+width+' '+theme,await page.locator('.home-welcome').evaluate(el=>{const r=el.getBoundingClientRect();return r.left>=0&&r.right<=innerWidth+1&&r.bottom<=innerHeight&&r.top>=0}))
   await page.screenshot({path:path.join(out,`${width}-${theme}.png`),fullPage:false})
  }
  check('Keyboard focus pauses dismissal',await page.locator('.home-welcome.paused').count()===1)
  check('Toasts reserve room above welcome',await page.evaluate(()=>parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--home-welcome-offset'))>document.querySelector('.home-welcome').getBoundingClientRect().height))
  await page.keyboard.press('Escape');await page.clock.fastForward(500);await page.locator('.home-welcome').waitFor({state:'detached'});check('Escape dismisses the welcome',await page.locator('.home-welcome').count()===0)
  check('Toast spacing resets',await page.evaluate(()=>!document.documentElement.style.getPropertyValue('--home-welcome-offset')))
  await page.reload();await page.locator('.landing-page').waitFor();await page.clock.fastForward(2000);check('Reload in same tab does not repeat greeting',await page.locator('.home-welcome').count()===0)
  await page.getByRole('button',{name:'访客问候',exact:true}).click();await page.locator('.home-welcome').waitFor();check('Manual preview can reopen',true)
  await page.locator('h1').click();await page.mouse.move(1,1);await page.clock.fastForward(14000);await page.clock.fastForward(500);await page.locator('.home-welcome').waitFor({state:'detached'});check('Unattended card auto-dismisses',await page.locator('.home-welcome').count()===0)
  await page.getByRole('button',{name:'访客问候',exact:true}).click();await page.locator('.home-welcome').waitFor();await page.evaluate(()=>{Object.defineProperty(document,'hidden',{configurable:true,value:true});document.dispatchEvent(new Event('visibilitychange'))});await page.clock.fastForward(20000);check('Hidden tab pauses countdown',await page.locator('.home-welcome').count()===1);await page.evaluate(()=>{delete document.hidden;document.dispatchEvent(new Event('visibilitychange'))})
  await page.locator('.welcome-privacy').click();await page.waitForURL('**/privacy#visitor-welcome');check('Privacy link explains real third party use',(await page.locator('#visitor-welcome').innerText()).includes('ipwho.is'))
  check('Leaving removes welcome and spacing',await page.locator('.home-welcome').count()===0&&await page.evaluate(()=>!document.documentElement.style.getPropertyValue('--home-welcome-offset')))
  await context.close()
  const offline=await browser.newContext({viewport:{width:390,height:844},reducedMotion:'reduce'});await mock(offline,true);await offline.addInitScript(()=>{Object.defineProperty(Storage.prototype,'setItem',{value:()=>{throw Error('Blocked')}})})
  const p=await offline.newPage();p.on('pageerror',e=>errors.push(e.message));await p.goto(base);await p.locator('.home-welcome').waitFor();check('Network failure has an honest fallback',(await p.locator('.welcome-hello').innerText()).includes('远方'))
  check('Reduced motion has no countdown animation',await p.locator('.welcome-progress').evaluate(el=>getComputedStyle(el).display==='none'))
  await p.getByRole('button',{name:'关闭问候',exact:true}).click();await p.getByRole('link',{name:'网站说明',exact:true}).first().click();await p.waitForURL('**/docs');await p.getByRole('link',{name:'首页',exact:true}).first().click();await p.locator('.landing-page').waitFor();await p.waitForTimeout(900);check('Unavailable storage uses in-page memory',await p.locator('.home-welcome').count()===0)
  check('No browser exceptions',errors.length===0);fs.writeFileSync(path.join(out,'results.json'),JSON.stringify({checks,errors},null,2));console.log('Completed '+checks.length+' welcome checks')
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
