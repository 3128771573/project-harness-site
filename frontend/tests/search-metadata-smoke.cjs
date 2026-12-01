// Local preview fixtures only; no real accounts or third-party requests.
const {chromium}=require('playwright-core'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path')
const base=process.env.HARNESS_PREVIEW_URL||'http://127.0.0.1:5174',out=path.resolve(__dirname,'../.test-artifacts/search-metadata')
fs.mkdirSync(out,{recursive:true})
;(async()=>{
 const browser=await chromium.launch({executablePath:process.env.HARNESS_BROWSER_PATH,headless:true}),checks=[],errors=[]
 const check=(name,value)=>{assert(value,name);checks.push(name);console.log('PASS',name)}
 let brand='Harness',enabled=false
 const context=await browser.newContext({viewport:{width:390,height:844}})
 await context.addInitScript(()=>sessionStorage.setItem('harness-visitor-welcomed','1'))
 await context.route('**/*',route=>{
  const u=new URL(route.request().url())
  if(u.origin!==base)return route.abort()
  if(u.pathname.startsWith('/api/v1/'))return route.fulfill({json:{site_name:brand,public_interactions_enabled:enabled,blocked:false,items:[],total:0,log_retention:{page_enabled:false,security_days:200,login_days:365,audit_days:365}}})
  return route.continue()
 })
 try{
  const html=await(await context.request.get(base)).text()
  check('Raw HTML has a complete home title',html.includes('<title>Harness｜个人作品与技术记录</title>'))
  check('Raw HTML has descriptive Chinese copy',html.includes('Harness 的个人网站，分享个人作品、技术实践与日常记录。'))
  const identity=JSON.parse(html.match(/<script id="site-identity"[^>]*>([\s\S]*?)<\/script>/)[1])
  check('Raw site identity has name and public URL',identity['@type']==='WebSite'&&identity.name==='Harness'&&identity.url==='https://platformharness.ltd/')
  for(const [file,size] of [['favicon-48.png',48],['apple-touch-icon.png',180]]){
   const response=await context.request.get(base+'/'+file),bytes=await response.body()
   check(file+' is a real square PNG',response.status()===200&&bytes.subarray(1,4).toString()==='PNG'&&bytes.readUInt32BE(16)===size&&bytes.readUInt32BE(20)===size)
  }
  const ico=await(await context.request.get(base+'/favicon.ico')).body()
  check('ICO contains 16/32/48px images',ico.readUInt16LE(2)===1&&ico.readUInt16LE(4)===3&&ico[6]===16&&ico[22]===32&&ico[38]===48)
  const page=await context.newPage();page.on('pageerror',e=>errors.push(e.message));await page.goto(base);await page.locator('.landing-page').waitFor()
  check('Site response no longer overwrites the home title',await page.title()==='Harness｜个人作品与技术记录')
  check('Home controls are excluded from snippets',await page.locator('.hero-bottom[data-nosnippet]').count()===1)
  await page.getByRole('button',{name:'访客问候',exact:true}).click();await page.locator('.home-welcome').waitFor()
  check('Personalized greeting is excluded from snippets',await page.locator('.home-welcome').evaluate(el=>!!el.closest('[data-nosnippet]')))
  await page.getByRole('button',{name:'关闭问候',exact:true}).click()
  for(const [url,title] of [['/projects','作品'],['/docs','网站说明'],['/privacy?from=sample#visitor-welcome','隐私说明'],['/status','运行状态']]){
   await page.goto(base+url);await page.waitForFunction(title=>document.title===title+'｜Harness',title)
   const head=await page.evaluate(()=>({title:document.title,canonical:document.querySelector('link[rel="canonical"]').href,og:document.querySelector('meta[property="og:title"]').content,description:document.querySelector('meta[name="description"]').content,robots:document.querySelector('meta[name="robots"]').content}))
   check(title+' has unique public metadata',head.og===head.title&&head.robots==='index, follow'&&head.canonical==='https://platformharness.ltd'+url.split(/[?#]/)[0]&&!head.description.includes('浏览器快捷键'))
  }
  await page.goto(base+'/privacy');await page.waitForFunction(()=>document.title==='隐私说明｜Harness')
  brand='Harness Test';await page.evaluate(()=>document.dispatchEvent(new Event('visibilitychange')));await page.waitForFunction(()=>document.title==='隐私说明｜Harness Test')
  check('Late site refresh preserves current page title',true)
  check('Late brand update stays consistent across tags',await page.evaluate(()=>document.querySelector('meta[property="og:site_name"]').content==='Harness Test'&&JSON.parse(document.getElementById('site-identity').textContent).name==='Harness Test'))
  brand='Harness';await page.goto(base+'/login?redirect=%2Fadmin%2Fwebsite#sample')
  await page.waitForFunction(()=>document.title==='账号登录｜Harness')
  check('Account page requests no indexing',await page.locator('meta[name="robots"]').getAttribute('content')==='noindex, nofollow')
  check('Account metadata does not expose URL parameters',await page.locator('link[rel="canonical"]').count()===0&&await page.locator('meta[property="og:url"]').count()===0)
  await page.goto(base+'/missing-page');await page.waitForFunction(()=>document.title==='页面未找到｜Harness')
  check('Missing page is not described as home',await page.locator('meta[name="robots"]').getAttribute('content')==='noindex, nofollow')
  enabled=true;await page.goto(base);await page.locator('.home-terminal').waitFor()
  check('Terminal helper text is excluded from snippets',await page.locator('.home-terminal[data-nosnippet]').count()===1)
  check('Returning home restores indexability',await page.locator('meta[name="robots"]').getAttribute('content')==='index, follow'&&await page.locator('link[rel="canonical"]').getAttribute('href')==='https://platformharness.ltd/')
  check('Head elements are not duplicated',await page.locator('meta[name="description"]').count()===1&&await page.locator('meta[property="og:title"]').count()===1&&await page.locator('link[rel="canonical"]').count()===1)
  check('Visible home content is unchanged',(await page.locator('h1').innerText()).includes('把好奇'))
  check('No browser exceptions',errors.length===0)
  fs.writeFileSync(path.join(out,'results.json'),JSON.stringify({checks,errors},null,2));console.log('Completed '+checks.length+' metadata checks')
 }finally{await context.close();await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
