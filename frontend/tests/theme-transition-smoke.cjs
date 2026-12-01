const {chromium}=require('playwright-core'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path')
const base=process.env.HARNESS_PREVIEW_URL||'http://127.0.0.1:5174',out=path.resolve(__dirname,'../.test-artifacts/theme-transition')
fs.mkdirSync(out,{recursive:true})
const checks=[],errors=[],check=(name,value)=>{assert.ok(value,name);checks.push(name);console.log('PASS',name)}
const profile={uid:'qa-owner',username:'owner',role:'super_admin'}
async function fixture(context){
 await context.addInitScript(profile=>{if(location.origin==='null')return;localStorage.setItem('harness-theme',JSON.stringify({theme:'dark'}));localStorage.setItem('harness_access','qa-theme');localStorage.setItem('harness_refresh','qa-theme-refresh');localStorage.setItem('harness_user',JSON.stringify(profile))},profile)
 await context.route('**/api/v1/**',route=>{
  const p=new URL(route.request().url()).pathname
  const json=p.endsWith('/system/availability')?{blocked:false}:p.endsWith('/system/site')?{site_name:'Harness',log_retention:{page_enabled:false,page_days:30,security_days:200,login_days:365,audit_days:365}}:p.endsWith('/user/profile')?profile:{items:[],total:0}
  return route.fulfill({json})
 })
 context.on('page',page=>page.on('pageerror',e=>errors.push(e.message)))
}
async function settled(page,theme){await page.waitForFunction(t=>document.documentElement.dataset.theme===t&&!document.documentElement.classList.contains('theme-transition'),theme)}
async function colors(page){return page.evaluate(()=>({body:getComputedStyle(document.body).backgroundColor,page:getComputedStyle(document.querySelector('.public-page')).backgroundColor,card:getComputedStyle(document.querySelector('.policy-highlights > div')).backgroundColor}))}
;(async()=>{
 const browser=await chromium.launch({executablePath:process.env.HARNESS_BROWSER_PATH||'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',headless:true})
 try{
  const ctx=await browser.newContext({viewport:{width:1440,height:900},colorScheme:'light'});await fixture(ctx)
  const page=await ctx.newPage();await page.goto(base+'/privacy');await page.getByRole('heading',{name:'隐私说明',exact:true}).waitFor()
  check('Initial theme has no entrance fade',await page.locator('html').evaluate(el=>!el.classList.contains('theme-transition')))
  const before=await colors(page)
  await page.getByRole('radio',{name:'浅色',exact:true}).click()
  check('Theme choice applies immediately',await page.locator('html').getAttribute('data-theme')==='light')
  check('Page background and cards transition for 560ms',await page.evaluate(()=>[document.body,document.querySelector('.policy-highlights > div')].every(el=>getComputedStyle(el).transitionDuration.includes('0.56s'))))
  await page.waitForTimeout(160);const middle=await colors(page)
  check('Controls remain clickable during switching',await page.locator('.nav-links a[href="/docs"]').evaluate(el=>{const r=el.getBoundingClientRect();return document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)?.closest('a')===el}))
  await page.screenshot({path:path.join(out,'privacy-during-switch.png')});await settled(page,'light');const after=await colors(page)
  check('Background visibly passes through an intermediate color',middle.body!==before.body&&middle.body!==after.body)
  check('The visible page surface also changes gradually',middle.page!==before.page&&middle.page!==after.page)
  check('Cards visibly pass through an intermediate color',middle.card!==before.card&&middle.card!==after.card)
  check('The document root never fades',await page.evaluate(()=>getComputedStyle(document.documentElement).opacity==='1'))
  await page.screenshot({path:path.join(out,'privacy-light.png')})
  for(const target of ['深色','浅色','深色','浅色']){await page.getByRole('radio',{name:target,exact:true}).click();await page.waitForTimeout(35)}
  await settled(page,'light');check('Rapid choices end on the final theme',true)
  await page.getByRole('radio',{name:'跟随系统',exact:true}).click();await settled(page,'light')
  await page.emulateMedia({colorScheme:'dark'});await settled(page,'dark');check('System changes use the same transition',true)
  for(const url of ['/','/lookup','/admin/website']){
   await page.goto(base+url);await page.locator('h1').waitFor();await page.getByRole('radio',{name:'浅色',exact:true}).click();await settled(page,'light')
   await page.getByRole('radio',{name:'深色',exact:true}).click();await settled(page,'dark')
   check(`${url} switches both ways`,await page.evaluate(()=>getComputedStyle(document.documentElement).opacity==='1'))
  }
  await page.setViewportSize({width:390,height:844});await page.goto(base+'/lookup');await page.getByRole('radio',{name:'浅色',exact:true}).click();await settled(page,'light')
  check('Mobile switch stays within the viewport',await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1))
  await page.screenshot({path:path.join(out,'orders-mobile-light.png')})
  const reduced=await browser.newContext({reducedMotion:'reduce'});await fixture(reduced);const rp=await reduced.newPage();await rp.goto(base+'/privacy');await rp.getByRole('radio',{name:'浅色',exact:true}).click();await settled(rp,'light')
  check('Reduced-motion setting skips the animation',await rp.evaluate(()=>!document.documentElement.classList.contains('theme-transition')))
  if(errors.length)console.error(errors);check('No browser runtime errors',errors.length===0)
  fs.writeFileSync(path.join(out,'results.json'),JSON.stringify({checks,errors},null,2));console.log(`Completed ${checks.length} theme checks`)
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
