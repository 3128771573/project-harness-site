const {chromium}=require('playwright-core'),assert=require('node:assert/strict')
const base=process.env.HARNESS_PREVIEW_URL||'http://127.0.0.1:5177'
assert(['127.0.0.1','localhost'].includes(new URL(base).hostname))
;(async()=>{
 const browser=await chromium.launch({executablePath:'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',headless:true})
 try{
  for(const [width,theme,fail] of [[390,'light',false],[1440,'dark',false],[390,'dark',true]]){
   const context=await browser.newContext({viewport:{width,height:844},hasTouch:width<600,isMobile:width<600}),page=await context.newPage(),errors=[],chunks=[]
   await context.addInitScript(theme=>{localStorage.setItem('harness-theme',JSON.stringify({theme}));sessionStorage.setItem('harness-visitor-welcomed','1');navigator.geolocation.getCurrentPosition=()=>{throw Error('GPS forbidden')}},theme)
   await context.route('**/api/v1/**',r=>r.fulfill({json:{site_name:'Harness',public_interactions_enabled:true,blocked:false,items:[],total:0}}))
   await context.route(/^https:\/\//,r=>r.abort())
   await context.route('**/assets/HomeWeather-*.js',r=>{chunks.push(r.request().url());return fail?r.abort('failed'):r.continue()})
   page.on('pageerror',e=>errors.push(e.message))
   await page.goto(base);await page.locator('#landing-title').waitFor()
   assert.equal(chunks.length,0,'weather code must not compete with the first screen')
   await page.locator('.home-weather-section').scrollIntoViewIfNeeded()
   if(fail){await page.getByRole('button',{name:'重新加载页面',exact:true}).waitFor();assert.equal(await page.locator('.home-weather').count(),0)}
   else{await page.locator('.home-weather').waitFor();await page.getByRole('button',{name:'切换城市',exact:true}).click();await page.getByRole('textbox',{name:'城市或区县名称'}).waitFor()}
   // A failed modulepreload may be requested again by native import().
   assert.equal(new Set(chunks).size,1);if(!fail)assert.equal(chunks.length,1)
   assert.equal(errors.length,0,errors.join('\n'))
   assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
   console.log(`PASS ${width} ${theme}: no initial weather code, scroll loading${fail?', safe failure':', city controls'}, no GPS/runtime errors/overflow`)
   await context.close()
  }
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
