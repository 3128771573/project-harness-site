// Local cold-load comparison. API timing is synthetic, never production traffic.
const {chromium}=require('playwright-core'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path')
const base=process.env.HARNESS_PREVIEW_URL||'http://127.0.0.1:5177',label=process.env.ENTRY_METRIC_LABEL||'after',runs=Number(process.env.ENTRY_METRIC_RUNS||3)
assert(['127.0.0.1','localhost'].includes(new URL(base).hostname))
const out=path.resolve(__dirname,'../.test-artifacts/entry-performance');fs.mkdirSync(out,{recursive:true})
;(async()=>{
 const browser=await chromium.launch({executablePath:'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',headless:true}),results=[]
 try{
  for(let i=0;i<runs;i++){
   const context=await browser.newContext({viewport:{width:390,height:844},hasTouch:true,isMobile:true}),page=await context.newPage(),errors=[]
   await context.addInitScript(()=>{
    localStorage.setItem('harness-theme',JSON.stringify({theme:'dark'}));sessionStorage.setItem('harness-visitor-welcomed','1')
    window.__heroAt=0
    new MutationObserver(()=>{if(!window.__heroAt&&document.querySelector('#landing-title'))window.__heroAt=performance.now()}).observe(document,{subtree:true,childList:true})
   })
   await context.route('**/api/v1/**',async r=>{
    await new Promise(resolve=>setTimeout(resolve,180))
    const p=new URL(r.request().url()).pathname
    await r.fulfill({json:p.endsWith('/system/site')?{site_name:'Harness',public_interactions_enabled:true}:{blocked:false,maintenance:null,items:[],server_time:new Date().toISOString()}})
   })
   await context.route(/^https:\/\//,r=>r.abort())
   page.on('pageerror',e=>errors.push(e.message))
   const cdp=await context.newCDPSession(page)
   await cdp.send('Network.enable');await cdp.send('Network.emulateNetworkConditions',{offline:false,latency:150,downloadThroughput:200000,uploadThroughput:90000});await cdp.send('Emulation.setCPUThrottlingRate',{rate:4})
   await page.goto(base,{waitUntil:'domcontentloaded'});await page.locator('#landing-title').waitFor();await page.locator('.hero-terminal').waitFor()
   const metrics=await page.evaluate(()=>({heroMs:Math.round(__heroAt),fcpMs:Math.round(performance.getEntriesByName('first-contentful-paint')[0]?.startTime||0),jsBytes:performance.getEntriesByType('resource').filter(x=>/\.js(?:\?|$)/.test(x.name)&&x.responseEnd<=__heroAt).reduce((n,x)=>n+x.decodedBodySize,0),cssBytes:performance.getEntriesByType('resource').filter(x=>/\.css(?:\?|$)/.test(x.name)&&x.responseEnd<=__heroAt).reduce((n,x)=>n+x.decodedBodySize,0),weatherChunks:performance.getEntriesByType('resource').filter(x=>/HomeWeather-/.test(x.name)).length}))
   assert.equal(errors.length,0,errors.join('\n'));results.push(metrics);await context.close()
  }
  const median=key=>results.map(r=>r[key]).sort((a,b)=>a-b)[Math.floor(results.length/2)]
  const summary={label,profile:'390px, 150ms network latency, 200KB/s, CPU 4x, fresh context, synthetic API 180ms',runs:results,medianHeroMs:median('heroMs'),medianJsBytes:median('jsBytes'),medianCssBytes:median('cssBytes')}
  fs.writeFileSync(path.join(out,label+'.json'),JSON.stringify(summary,null,2));console.log(JSON.stringify(summary))
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
