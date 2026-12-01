// Real local QA backend + native Edge. Never point this at production: the credentials below are isolated test data.
const { chromium } = require('playwright-core')
const assert = require('node:assert/strict')
const fs = require('node:fs'), path = require('node:path')
const base = process.env.HARNESS_PREVIEW_URL || 'http://127.0.0.1:5174'
const output = path.resolve(__dirname, '../.test-artifacts/analytics-lab')
fs.mkdirSync(output, {recursive:true})
const labs=['gravity','ink','kaleidoscope','sound','clock','wheel']
const checks=[], errors=[]
const check=(name,condition,note='')=>{assert.ok(condition,`${name}: ${note}`);checks.push({name,note});console.log(`PASS ${name} ${note}`)}
const sleep=ms=>new Promise(r=>setTimeout(r,ms))
async function open(page, slug) { await page.goto(`${base}/demo/${slug}`); await page.locator('.lab-stage').waitFor(); await sleep(200) }
async function draw(page) {const box=await page.locator('canvas').last().boundingBox();await page.mouse.move(box.x+box.width*.45,box.y+box.height*.45);await page.mouse.down();await page.mouse.move(box.x+box.width*.63,box.y+box.height*.6,{steps:16});await page.mouse.up()}
;(async()=>{
 const browser=await chromium.launch({executablePath:process.env.HARNESS_BROWSER_PATH||'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',headless:true,args:['--mute-audio']})
 try{
  const context=await browser.newContext({viewport:{width:1440,height:1000}})
  await context.addInitScript(()=>{
   window.__qa={rafs:new Set(),audio:[],sources:0,copied:[],reports:[]}
   const raf=requestAnimationFrame.bind(window),caf=cancelAnimationFrame.bind(window)
   window.requestAnimationFrame=cb=>{let id=raf(ts=>{__qa.rafs.delete(id);cb(ts)});__qa.rafs.add(id);return id}
   window.cancelAnimationFrame=id=>{__qa.rafs.delete(id);caf(id)}
   if(window.AudioContext){const Real=window.AudioContext;window.AudioContext=new Proxy(Real,{construct(C,args){const ctx=new C(...args);__qa.audio.push(ctx);const original=ctx.createOscillator.bind(ctx);ctx.createOscillator=()=>{const o=original();__qa.sources++;o.addEventListener('ended',()=>__qa.sources--,{once:true});return o};return ctx}})}
   Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText:async text=>{__qa.copied.push(text);if(window.__copyDenied)throw new Error('Test clipboard rejection')}}})
   localStorage.setItem('harness-theme',JSON.stringify({theme:'light'}))
  })
  const page=await context.newPage();page.on('pageerror',e=>errors.push(e.message))
  page.on('request',r=>{if(r.url().includes('/system/visit'))checks.push({name:'visit-report',body:r.postDataJSON()})})
  await page.goto(base+'/demo');await page.locator('.lab-card').first().waitFor()
  check('目录六项入口',await page.locator('.lab-card').count()===6)
  check('目录不启动画布',await page.locator('canvas').count()===0)
  await page.screenshot({path:path.join(output,'directory-light-desktop.png'),fullPage:true})

  if(!process.env.HARNESS_FAST_QA) for(const theme of ['light','dark']){
   for(const width of [320,390,768,1440]){
    await page.setViewportSize({width,height:width<500?900:1000})
    for(const lab of labs){
     await open(page,lab)
     await page.evaluate(theme=>{const raw=JSON.stringify({theme});localStorage.setItem('harness-theme',raw);document.documentElement.dataset.theme=theme;window.scrollTo({top:0,behavior:'instant'})},theme)
     await sleep(450)
     const layout=await page.evaluate(()=>({overflow:document.documentElement.scrollWidth-innerWidth,footers:document.querySelectorAll('.site-footer').length,theme:document.documentElement.dataset.theme}))
     check(`布局 ${lab} ${width} ${theme}`,layout.overflow<=1&&layout.footers===1&&layout.theme===theme,JSON.stringify(layout))
     check(`无调试文本 ${lab}`,!(await page.locator('.lab-stage').innerText()).includes('"p50"'))
     await page.screenshot({path:path.join(output,`${lab}-${width}-${theme}.png`),fullPage:true})
    }
   }
  }
  await page.setViewportSize({width:1440,height:1000})
  await open(page,'ink');await sleep(1000)
  check('流光初始空闲无循环',await page.evaluate(()=>__qa.rafs.size)===0)
  await draw(page);await sleep(8500)
  check('流光余韵结束停止循环',await page.evaluate(()=>__qa.rafs.size)===0)
  const downloadPromise=page.waitForEvent('download');await page.getByRole('button',{name:/导出 PNG/}).click();const download=await downloadPromise
  const png=await download.path();check('流光导出真实 PNG',fs.statSync(png).size>1000)
  await open(page,'kaleidoscope');await draw(page)
  check('万花筒可撤销',await page.getByRole('button',{name:'撤销',exact:true}).isEnabled())
  await page.getByRole('button',{name:'撤销',exact:true}).click()
  check('万花筒重做可用',await page.getByRole('button',{name:'重做',exact:true}).isEnabled())
  await sleep(600);check('万花筒空闲无循环',await page.evaluate(()=>__qa.rafs.size)===0)
  await open(page,'gravity');await sleep(1400)
  const perf=await page.locator('[data-lab-perf]').getAttribute('data-lab-perf');const stats=JSON.parse(perf)
  check('引力实际绘制频率受限',stats.fps>0&&stats.fps<=65,perf)
  await page.locator('.lab-tools .primary').click();await sleep(150)
  check('引力手动暂停停止循环',await page.evaluate(()=>__qa.rafs.size)===0)
  await page.evaluate(()=>{document.dispatchEvent(new Event('visibilitychange'))});await sleep(100)
  check('可见性事件不取消手动暂停',await page.evaluate(()=>__qa.rafs.size)===0)
  await open(page,'sound');check('声音初始零 Context',await page.evaluate(()=>__qa.audio.length)===0)
  await page.locator('.sound-cell[aria-label="第 1 步，音高 C4"]').click()
  await page.locator('.sound-cell[aria-label="第 1 步，音高 D4"]').click()
  check('同一步支持和弦',await page.locator('.sound-cell[aria-label^="第 1 步，"][aria-pressed=true]').count()===3)
  await page.locator('.sound-cell').first().focus();await page.keyboard.press('ArrowRight')
  check('音符方向键移动焦点',await page.locator('.sound-cell').nth(1).evaluate(el=>el===document.activeElement))
  await page.locator('.lab-tools .primary').click();await sleep(800)
  check('声音点击后才启动',await page.evaluate(()=>__qa.audio.some(c=>c.state==='running')))
  const scan=await page.locator('.sound-grid').evaluate(el=>el.style.getPropertyValue('--scan'));check('扫描位置是合法百分比',/^\d+(\.\d+)?%$/.test(scan),scan)
  await page.locator('.lab-tools .primary').click();await sleep(500)
  check('停止后所有声源结束',await page.evaluate(()=>__qa.sources)===0)
  await page.getByRole('link',{name:/交互实验室/}).first().click();await sleep(250)
  check('离页关闭音频 Context',await page.evaluate(()=>__qa.audio.every(c=>c.state==='closed')))
  await open(page,'wheel');await page.locator('.lab-tools .primary').click();await sleep(5200)
  check('转盘能真实落定',/结果：/.test(await page.locator('.wheel-result').innerText()))
  check('转盘落定无循环',await page.evaluate(()=>__qa.rafs.size)===0)
  await page.getByRole('button',{name:'编辑选项',exact:true}).click();await page.getByRole('textbox',{name:'转盘选项，一行一个'}).fill('A\nB\nC')
  await page.locator('.lab-tools .primary').click();check('未应用编辑不会抽旧盘',await page.locator('.lab-tools .primary').innerText()==='开始转')
  await page.getByRole('button',{name:/应用选项/}).click();await page.locator('.lab-tools .primary').click();await page.getByRole('button',{name:'立即显示结果',exact:true}).last().click()
  check('立即显示保留既定结果',/结果：[ABC]/.test(await page.locator('.wheel-result').innerText()))
  await page.evaluate(()=>window.__copyDenied=true);await page.getByRole('button',{name:'复制选项链接',exact:true}).click()
  check('剪贴板失败展开展示备用链接',await page.locator('.lab-share-input').isVisible())

  for(const lab of labs){
   await page.goto(base+'/demo');await page.locator('.lab-card').first().waitFor()
   for(let i=0;i<10;i++){
    await page.locator(`.lab-card[href="/demo/${lab}"]`).click();await page.locator('.lab-stage').waitFor()
    await page.getByRole('link',{name:/交互实验室/}).first().click();await page.locator('.lab-card').first().waitFor()
   }
   await sleep(1000);check(`十次 SPA 往返释放 ${lab}`,await page.evaluate(()=>__qa.rafs.size)===0)
  }
  const reduced=await browser.newContext({viewport:{width:390,height:900},reducedMotion:'reduce'})
  const rp=await reduced.newPage();await open(rp,'gravity');await sleep(500)
  check('减少动效默认暂停',/已暂停/.test(await rp.locator('.lab-head-side').innerText()))
  await open(rp,'wheel');await rp.locator('.lab-tools .primary').click();await sleep(700)
  check('减少动效转盘快速展示结果',/结果：/.test(await rp.locator('.wheel-result').innerText()))
  await reduced.close()
  const login=await context.request.post(base+'/api/v1/auth/login',{data:{account:'qa_owner',password:'QaAnalytics2026!'}})
  check('隔离 QA 账号登录',login.ok());const session=await login.json()
  await page.evaluate(s=>{localStorage.setItem('harness_access',s.access_token);localStorage.setItem('harness_refresh',s.refresh_token);localStorage.setItem('harness_user',JSON.stringify(s.user))},session)
  await page.goto(base+'/admin/analytics');await page.getByRole('heading',{name:/流量概览/}).waitFor();await page.locator('.traffic-metrics').waitFor()
  check('真实分析数据正常加载',(await page.locator('.traffic-metrics strong').first().innerText())!=='0')
  await page.getByRole('button',{name:'近 30 天',exact:true}).click();await sleep(400)
  check('切换范围请求真实数据',/—/.test(await page.locator('.traffic-meta').innerText()))
  await page.getByRole('button',{name:'渠道分类',exact:true}).click();check('来源渠道可切换',(await page.locator('.traffic-bars').innerText()).includes('搜索引擎'))
  for(const theme of ['light','dark'])for(const width of [390,1440]){
   await page.setViewportSize({width,height:1000});await page.evaluate(t=>{document.documentElement.dataset.theme=t;window.scrollTo({top:0,behavior:'instant'})},theme);await sleep(450)
   check(`流量页面适配 ${width} ${theme}`,await page.evaluate(()=>document.documentElement.scrollWidth-innerWidth)<=1)
   await page.screenshot({path:path.join(output,`analytics-${width}-${theme}.png`),fullPage:true})
  }
  await context.route('**/admin/analytics?*',r=>r.fulfill({status:503,json:{detail:'测试失败场景'}}));await page.getByRole('button',{name:'刷新数据'}).click();await page.locator('.traffic-error').waitFor()
  check('加载失败保留已有数据',await page.locator('.traffic-metrics').isVisible())
  check('无页面运行异常',errors.length===0,errors.join('; '))
  check('页面上报仅含无查询无片段的路径',checks.filter(c=>c.name==='visit-report').every(c=>!/[?#]/.test(c.body.path)&&!/[?#]/.test(c.body.referer||'')))
  fs.writeFileSync(path.join(output,'results.json'),JSON.stringify({base,checks,errors,layoutCases:checks.filter(c=>c.name.startsWith('布局 ')).length,isolatedSyntheticData:true,runAt:new Date().toISOString()},null,2))
  console.log(`DONE ${checks.filter(c=>c.name!=='visit-report').length} checks`)
 } finally { await browser.close() }
})().catch(e=>{console.error(e);process.exitCode=1})
