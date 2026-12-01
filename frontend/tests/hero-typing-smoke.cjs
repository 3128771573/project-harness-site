// Local preview only; all API calls are fixtures, public features stay disabled.
const {chromium}=require('playwright-core'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path')
const base=process.env.HARNESS_PREVIEW_URL||'http://127.0.0.1:5174',out=path.resolve(__dirname,'../.test-artifacts/hero-typing')
fs.mkdirSync(out,{recursive:true})
;(async()=>{
 const browser=await chromium.launch({executablePath:process.env.HARNESS_BROWSER_PATH,headless:true}),checks=[],errors=[]
 const check=(name,value)=>{assert(value,name);checks.push(name);console.log('PASS',name)}
 async function fixture(context){await context.route('**/api/v1/**',route=>route.fulfill({json:{site_name:'Harness',public_interactions_enabled:false,blocked:false,items:[],total:0,log_retention:{page_enabled:false,security_days:200,login_days:365,audit_days:365}}}))}
 try{
  const context=await browser.newContext({viewport:{width:1440,height:900}});await fixture(context)
  const page=await context.newPage();page.on('pageerror',e=>errors.push(e.message));await page.goto(base)
  await page.locator('.home-typed-line[data-phase="holding"]').waitFor()
  check('Large title uses original site-specific wording',(await page.locator('h1').innerText()).includes('把好奇，写进日常')&&await page.locator('h1').evaluate(el=>parseFloat(getComputedStyle(el).fontSize)>=80))
  check('Disabled public features remain absent',await page.locator('.home-terminal,.home-particles,a[href="/lookup"],a[href="/demo"]').count()===0)
  const first=await page.locator('.typed-visible').innerText(),before=await page.locator('.hero-actions').boundingBox()
  await page.waitForTimeout(650);check('Full phrase holds before deletion',await page.locator('.typed-visible').innerText()===first)
  await page.locator('.home-typed-line[data-phase="deleting"]').waitFor();await page.waitForTimeout(150)
  const part=await page.locator('.typed-visible').innerText();check('Deletion removes characters from the end',first.startsWith(part)&&part.length<first.length)
  await page.locator('.home-typed-line[data-phase="holding"]').waitFor();const second=await page.locator('.typed-visible').innerText()
  check('Next phrase is typed after deletion',second!==first&&second.includes('在代码'))
  check('Buttons do not jump between phrases',Math.abs((await page.locator('.hero-actions').boundingBox()).y-before.y)<1)
  const spoken=await page.locator('.typed-accessible').innerText();check('Screen readers get a stable description',spoken===first&&await page.locator('.typed-visible').getAttribute('aria-hidden')==='true')
  await page.setViewportSize({width:1440,height:400});await page.evaluate(()=>scrollTo(0,document.documentElement.scrollHeight));await page.locator('.home-typed-line[data-running="false"]').waitFor()
  const paused=await page.locator('.typed-visible').innerText();await page.waitForTimeout(700);check('Offscreen typing pauses',await page.locator('.typed-visible').innerText()===paused)
  await page.evaluate(()=>scrollTo(0,0));await page.locator('.home-typed-line[data-running="true"]').waitFor()
  await page.evaluate(()=>{Object.defineProperty(document,'hidden',{configurable:true,value:true});document.dispatchEvent(new Event('visibilitychange'))})
  await page.locator('.home-typed-line[data-running="false"]').waitFor();const hidden=await page.locator('.typed-visible').innerText();await page.waitForTimeout(700);check('Hidden tab pauses typing',await page.locator('.typed-visible').innerText()===hidden)
  await page.evaluate(()=>{delete document.hidden;document.dispatchEvent(new Event('visibilitychange'))})
  for(const theme of ['light','dark'])for(const width of [320,390,768,1440]){
   await page.setViewportSize({width,height:900});await page.getByRole('radio',{name:theme==='light'?'浅色':'深色',exact:true}).click();await page.waitForFunction(()=>!document.documentElement.classList.contains('theme-transition'))
   check('Layout fits '+width+' '+theme,await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1)&&await page.locator('h1').evaluate(el=>el.scrollWidth<=el.clientWidth))
   await page.screenshot({path:path.join(out,`${width}-${theme}.png`),fullPage:false})
  }
  await page.emulateMedia({reducedMotion:'reduce'});await page.locator('.home-typed-line[data-phase="static"]').waitFor()
  const still=await page.locator('.typed-visible').innerText();await page.waitForTimeout(700)
  check('Reduced motion shows a complete static phrase',still===first&&await page.locator('.typed-visible').innerText()===still&&await page.locator('.typed-cursor').evaluate(el=>getComputedStyle(el).display==='none'))
  await page.emulateMedia({reducedMotion:'no-preference'});await page.locator('.home-typed-line[data-phase="typing"]').waitFor();check('Motion preference changes apply live',true)
  await page.getByRole('button',{name:'浏览内容',exact:true}).first().click();await page.waitForFunction(()=>document.activeElement.id==='explore-heading');check('Browse button retains keyboard focus behavior',true)
  await page.goto(base+'/docs');await page.locator('main').waitFor();check('Leaving removes the typing component',await page.locator('.home-typed-line').count()===0)
  check('No runtime errors',errors.length===0)
  fs.writeFileSync(path.join(out,'results.json'),JSON.stringify({checks,errors},null,2));console.log('Completed '+checks.length+' hero checks')
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
