// Production build, real local SVG/WebGL previews; all API data here is a test fixture.
const { chromium } = require('playwright-core')
const assert = require('node:assert/strict')
const fs = require('node:fs'), path = require('node:path')
const base = process.env.HARNESS_PREVIEW_URL || 'http://127.0.0.1:5174'
const out = path.resolve(__dirname,'../.test-artifacts/showcase-privacy')
fs.mkdirSync(out,{recursive:true})
const checks=[], errors=[]
const check=(name,value)=>{assert.ok(value,name);checks.push(name);console.log('PASS',name)}
const wait=ms=>new Promise(r=>setTimeout(r,ms))
const policy={page_enabled:true,page_days:30,security_days:200,login_days:365,audit_days:365}
async function setup(context,{failSite=false,pageEnabled=true}={}) {
  const reports=[]
  await context.addInitScript(()=>{
    window.__rafPending=new Set()
    const raf=window.requestAnimationFrame.bind(window),caf=window.cancelAnimationFrame.bind(window)
    window.requestAnimationFrame=cb=>{let id=raf(t=>{__rafPending.delete(id);cb(t)});__rafPending.add(id);return id}
    window.cancelAnimationFrame=id=>{__rafPending.delete(id);caf(id)}
  })
  context.on('page',p=>p.on('pageerror',e=>errors.push(e.message)))
  await context.route('**/api/v1/**',async route=>{
    const req=route.request(),url=new URL(req.url())
    if(url.pathname.endsWith('/system/availability')){await route.fulfill({json:{blocked:false,server_time:new Date().toISOString()}});return}
    if(url.pathname.endsWith('/system/visit')){reports.push({...req.postDataJSON(),authorization:req.headers().authorization||null});await route.fulfill({status:204});return}
    if(url.pathname.endsWith('/user/security/heartbeat')){await route.fulfill({json:{server_time:new Date().toISOString()}});return}
    if(url.pathname.endsWith('/system/site')){await route.fulfill({status:failSite?503:200,json:{site_name:'Harness',site_description:'个人项目与交互创作',operator_name:'测试维护者',contact_email:'owner@example.com',github_url:'https://github.com/3128771573',log_retention:{...policy,page_enabled:pageEnabled}}});return}
    if(url.pathname.includes('/content/projects')){await route.fulfill({json:{items:[],total:0,page:1,page_size:9}});return}
    await route.fulfill({status:401,json:{detail:'测试环境'}})
  })
  return reports
}
;(async()=>{
 const browser=await chromium.launch({executablePath:process.env.HARNESS_BROWSER_PATH||'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',headless:true,args:['--mute-audio','--enable-unsafe-swiftshader']})
 try {
  const context=await browser.newContext({viewport:{width:1440,height:1000}})
  const reports=await setup(context)
  const page=await context.newPage()
  await page.goto(base+'/privacy');await page.locator('.retention-list').waitFor()
  check('Default optional statistics is off',await page.getByRole('switch').getAttribute('aria-checked')==='false')
  check('No page report before opting in',reports.length===0)
  await page.getByRole('switch').click()
  await page.evaluate(()=>localStorage.setItem('harness_access','test-token-must-not-be-sent-with-page-analysis'))
  check('Explicit opt in saved',await page.evaluate(()=>localStorage.getItem('harness-page-analytics'))==='allowed')
  await page.locator('.policy-index').getByRole('link',{name:'网站使用说明'}).click()
  await page.waitForURL('**/docs');await wait(150)
  check('Reports after opt in',reports.some(r=>r.path==='/docs'))
  check('Optional analysis never sends a login token',reports.every(r=>!r.authorization))
  await page.locator('.policy-inline-link[href="/privacy#choices"]').click();await page.waitForURL('**/privacy#choices');await page.getByRole('switch').waitFor()
  await page.waitForFunction(()=>document.querySelector('#choices')?.getBoundingClientRect().top>=90)
  check('Hash anchor respects sticky header',await page.locator('#choices').evaluate(el=>el.getBoundingClientRect().top)>=90)
  const second=await context.newPage();await second.goto(base+'/privacy');await second.getByRole('switch').waitFor()
  await page.getByRole('switch').click();await wait(150)
  check('Privacy withdrawal synchronizes across tabs',await second.getByRole('switch').getAttribute('aria-checked')==='false')
  await second.close();const before=reports.length
  await page.locator('.policy-index').getByRole('link',{name:'网站使用说明'}).click();await page.waitForURL('**/docs');await wait(100)
  check('No new page report after withdrawal',reports.length===before)
  await page.goto(base+'/demo');await page.locator('.guest-card').first().waitFor()
  const card=page.locator('.guest-card').first(), black=page.locator('.guest-card').nth(1)
  check('No guest engines loaded initially',await page.locator('.guest-card iframe').count()===0)
  await card.hover();await page.waitForSelector('.guest-visual.ready iframe',{timeout:15000})
  let child=page.frames().find(f=>f.url().includes('pelican-ride.html'))
  const beforeSpokes=await child.locator('#rearSpin').getAttribute('transform');await wait(350)
  check('Pelican preview is real animated SVG',beforeSpokes!==await child.locator('#rearSpin').getAttribute('transform'))
  check('Preview hides full page chrome',await child.locator('header').evaluate(el=>getComputedStyle(el).display)==='none')
  check('Embedded preview isolated',await page.locator('.guest-card iframe').getAttribute('sandbox')==='allow-scripts')
  await card.screenshot({path:path.join(out,'pelican-playing.png')})
  await page.mouse.move(5,5);await wait(100)
  check('Hover exit unloads scene',await page.locator('.guest-card iframe').count()===0)
  await card.getByRole('button').click();await page.waitForSelector('.guest-visual.ready iframe',{timeout:15000})
  await page.mouse.move(5,5);await wait(100)
  check('Manual preview can remain playing',await card.locator('iframe').count()===1)
  await black.getByRole('button').click();await black.locator('.guest-visual.ready iframe').waitFor({timeout:15000})
  check('Only one live guest scene at a time',await page.locator('.guest-card iframe').count()===1 && await card.locator('iframe').count()===0)
  child=page.frames().find(f=>f.url().includes('black-hole.html'))
  const image1=await child.locator('canvas').screenshot();await wait(450);const image2=await child.locator('canvas').screenshot()
  check('Black hole WebGL preview renders and moves',!image1.equals(image2))
  check('Black hole preview uses capped rendering resolution',await child.locator('canvas').evaluate(c=>c.width<innerWidth))
  await black.screenshot({path:path.join(out,'black-hole-playing.png')})
  await black.getByRole('button').press('Escape');await wait(50)
  check('Escape releases the preview',await page.locator('.guest-card iframe').count()===0)
  await card.getByRole('button').click();await card.locator('iframe').waitFor()
  await page.evaluate(()=>scrollTo(0,0));await wait(250)
  check('Offscreen preview is released',await page.locator('.guest-card iframe').count()===0)
  await card.locator('a').focus();await card.locator('.guest-visual.ready iframe').waitFor({timeout:15000})
  check('Keyboard focus previews a card',await card.locator('iframe').count()===1)
  await page.getByRole('link',{name:'首页',exact:true}).first().focus();await wait(50)
  check('Keyboard blur releases preview',await page.locator('.guest-card iframe').count()===0)
  await card.getByRole('button').click();await card.locator('iframe').waitFor()
  await page.evaluate(()=>{Object.defineProperty(document,'hidden',{configurable:true,value:true});document.dispatchEvent(new Event('visibilitychange'))});await wait(50)
  check('Hidden document unloads preview',await page.locator('.guest-card iframe').count()===0)
  await page.evaluate(()=>{delete document.hidden;document.dispatchEvent(new Event('visibilitychange'))})
  // Lightweight SVG previews animate in place rather than loading six engines.
  const first=page.locator('.lab-cards .lab-card').first();await first.hover()
  check('Inline orbit animates on hover',await first.locator('svg>circle').last().evaluate(el=>getComputedStyle(el).animationPlayState)==='running')
  await page.mouse.move(5,5)
  check('Inline orbit pauses after hover',await first.locator('svg>circle').last().evaluate(el=>getComputedStyle(el).animationPlayState)==='paused')
  await page.emulateMedia({reducedMotion:'reduce'});await card.hover();await wait(450)
  check('Reduced motion prevents automatic guest preview',await page.locator('.guest-card iframe').count()===0)
  check('Reduced motion removes inline preview animation',await first.locator('svg>circle').last().evaluate(el=>getComputedStyle(el).animationName)==='none')
  await card.getByRole('button').click();await card.locator('.guest-visual.ready iframe').waitFor({timeout:15000})
  check('Reduced motion still allows explicit play',await card.locator('iframe').count()===1)
  await page.goto(base+'/privacy')
  for(const theme of ['light','dark'])for(const width of [320,390,768,1440])for(const route of ['/privacy','/docs','/projects','/missing-page','/demo']){
    await page.setViewportSize({width,height:950});await page.emulateMedia({colorScheme:theme});await page.goto(base+route);await page.locator('main').waitFor();await wait(120)
    const layout=await page.evaluate(()=>({fits:document.documentElement.scrollWidth<=innerWidth+1,left:document.querySelector('main').getBoundingClientRect().left,padding:parseFloat(getComputedStyle(document.querySelector('main')).paddingLeft)}))
    check(`${route} ${theme} ${width}px fits with padding`,layout.fits&&layout.padding>=18)
    if(['/privacy','/docs','/demo'].includes(route)&&[390,1440].includes(width))await page.screenshot({path:path.join(out,`${route.slice(1)}-${theme}-${width}.png`),fullPage:true})
  }
  const failure=await browser.newContext();await setup(failure,{failSite:true});const failPage=await failure.newPage();await failPage.goto(base+'/privacy');await failPage.getByRole('button',{name:'重新读取'}).waitFor()
  check('Policy failure offers retry and no fabricated retention',await failPage.locator('.retention-list').count()===0)
  await failure.close()
  const storage=await browser.newContext();await setup(storage);await storage.addInitScript(()=>{const original=Storage.prototype.setItem;Storage.prototype.setItem=function(k,v){if(k==='harness-page-analytics')throw Error('Blocked storage');return original.call(this,k,v)}})
  const blocked=await storage.newPage();await blocked.goto(base+'/privacy');await blocked.getByRole('switch').click()
  check('Storage failure keeps analysis off and explains',await blocked.getByRole('switch').getAttribute('aria-checked')==='false'&&(await blocked.locator('.policy-caption').textContent()).includes('阻止'))
  await storage.close()
  const fallback=await browser.newContext();await setup(fallback)
  await fallback.addInitScript(()=>{const original=HTMLCanvasElement.prototype.getContext;HTMLCanvasElement.prototype.getContext=function(kind,...args){return kind==='webgl'?null:original.call(this,kind,...args)}})
  const unsupported=await fallback.newPage();await unsupported.goto(base+'/demo');await unsupported.locator('.guest-card').nth(1).getByRole('button').click()
  await unsupported.locator('.guest-card').nth(1).getByRole('status').filter({hasText:'设备暂不支持'}).waitFor()
  check('No WebGL falls back to poster and stops engine',await unsupported.locator('iframe').count()===0)
  await fallback.close()
  const saver=await browser.newContext();await setup(saver);await saver.addInitScript(()=>Object.defineProperty(navigator,'connection',{configurable:true,value:{saveData:true}}))
  const slow=await saver.newPage();await slow.goto(base+'/demo');await slow.locator('.guest-card').first().hover();await wait(500)
  check('Save data skips automatic scene downloads',await slow.locator('iframe').count()===0)
  await saver.close()
  const touch=await browser.newContext({viewport:{width:390,height:844},isMobile:true,hasTouch:true});await setup(touch);const phone=await touch.newPage();await phone.goto(base+'/demo');await phone.locator('.guest-card').first().getByRole('button').tap();await phone.locator('.guest-visual.ready iframe').waitFor({timeout:15000})
  check('Touch preview plays without navigating',phone.url().endsWith('/demo'))
  await phone.locator('.guest-card').first().getByRole('button').tap();check('Touch preview stops',await phone.locator('iframe').count()===0)
  await touch.close()
  // The full standalone pages must also stop their RAF loops in reduced motion.
  await page.emulateMedia({reducedMotion:'reduce'})
  for(const file of ['pelican-ride','black-hole']){
    await page.goto(`${base}/play/${file}.html`);await wait(700)
    check(`${file} reduced motion has no idle RAF`,await page.evaluate(()=>__rafPending.size)===0)
    await page.evaluate(()=>{Object.defineProperty(document,'hidden',{configurable:true,value:true});document.dispatchEvent(new Event('visibilitychange'))})
    check(`${file} hidden has no RAF`,await page.evaluate(()=>__rafPending.size)===0)
  }
  check('No browser runtime errors',errors.length===0)
  fs.writeFileSync(path.join(out,'results.json'),JSON.stringify({runAt:new Date().toISOString(),checks,errors,apiData:'mock fixtures',previewRendering:'real local SVG/WebGL'},null,2))
  console.log(`Completed ${checks.length} checks`)
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
