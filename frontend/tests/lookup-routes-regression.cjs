// Local production preview only. Every API call uses synthetic fixture data.
const {chromium}=require('playwright-core')
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path')
const base=process.env.HARNESS_PREVIEW_URL||'http://127.0.0.1:5174'
const out=path.resolve(__dirname,'../.test-artifacts/lookup')
fs.mkdirSync(out,{recursive:true})
;(async()=>{
 const browser=await chromium.launch({executablePath:process.env.HARNESS_BROWSER_PATH,headless:true})
 let checks=0;const errors=[],requests=[]
 const check=(value,label)=>{assert(value,label);checks++}
 try{
  const context=await browser.newContext(),page=await context.newPage()
  page.on('pageerror',error=>errors.push(error.message))
  const at='2026-10-24T10:00:00Z',number='1234567890'
  await context.route('**/api/v1/**',async route=>{
   const request=route.request(),url=new URL(request.url());requests.push({path:url.pathname,headers:request.headers()})
   let data={}
   if(url.pathname.endsWith('/system/site'))data={site_name:'Harness',log_retention:{page_enabled:false,security_days:200,login_days:365,audit_days:365}}
   else if(url.pathname.endsWith('/system/availability'))data={blocked:false}
   else if(url.pathname.endsWith('/challenge'))data={id:'fixture',image:'data:image/svg+xml,'+encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" width="210" height="70"><text y="40">ABCDE</text></svg>')}
   else if(url.pathname.endsWith('/access'))data={token:'fixture-grant',server_time:new Date().toISOString(),expires_at:new Date(Date.now()+900000).toISOString(),order:{number,title:'隔离测试记录',created_at:at,version:1,stage:'shipped',delivery_mode:'shipping',total_cents:10000,received_cents:6000,refunded_cents:1000,net_cents:5000,payment_notice:'金额为人民币，由管理人员手工登记，不代表本站核验到账。',payments:[{direction:'received',amount_cents:6000,occurred_at:at},{direction:'refund',amount_cents:1000,occurred_at:at}],events:[{id:'fixture',kind:'shipment',customer_visible:true,occurred_at:at,recorded_at:at,payload:{title:'已发货',text:'隔离测试'}}]}}
   else if(url.pathname.endsWith('/view')){await new Promise(resolve=>setTimeout(resolve,150));data={changed:false,server_time:new Date().toISOString()}}
   await route.fulfill({json:data}).catch(()=>{})
  })
  await page.goto(base+'/');await page.locator('.home-lookup-card').waitFor()
  check(await page.locator('.home-lookup-card').getAttribute('href')==='/lookup','Home card uses the canonical lookup URL')
  check((await page.locator('.home-lookup-card').innerText()).includes('信息查询'),'Home card describes its use directly')
  await page.goto(base+'/orders#order='+number);await page.locator('input[name="record-number"]').waitFor()
  check(new URL(page.url()).pathname==='/lookup','Existing query links redirect')
  check(await page.locator('input[name="record-number"]').inputValue()===number,'Existing prefilled numbers survive migration')
  await page.goto(base+'/orders/receipt#order='+number);await page.getByRole('heading',{name:'收货确认',exact:true}).waitFor()
  check(new URL(page.url()).pathname==='/lookup/confirm','Existing printed cards redirect')
  check(await page.locator('input[readonly]').inputValue()===number,'Printed card number survives migration')
  check(await page.locator('a').count()===0,'Confirmation stays focused on one action')
  check((await page.locator('main').innerText()).includes('更新收货状态'),'Confirmation explains its real effect')
  check(await page.getByRole('button',{name:'确认已收货',exact:true}).isDisabled(),'Explicit acknowledgement is required')
  for(const theme of ['light','dark'])for(const width of [320,390,1440]){
   await page.emulateMedia({colorScheme:theme});await page.setViewportSize({width,height:900})
   check(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'Confirmation fits '+width+' '+theme)
  }
  await page.setViewportSize({width:390,height:844});await page.screenshot({path:path.join(out,'confirmation-mobile.png'),fullPage:true})
  await page.goto(base+'/lookup#access=ot_'+'A'.repeat(43));await page.getByRole('heading',{name:'隔离测试记录',exact:true}).waitFor()
  await page.locator('.order-amount-details summary').click()
  const text=await page.locator('.order-amount-details').innerText()
  check(text.includes('金额记录（人民币）')&&text.includes('已登记收款')&&text.includes('退款登记'),'Money keeps accurate financial labels')
  check(text.includes('100.00')&&text.includes('50.00'),'Actual amounts and remaining balance are unchanged')
  for(const theme of ['light','dark'])for(const width of [320,390,1440]){
   await page.emulateMedia({colorScheme:theme});await page.setViewportSize({width,height:900})
   check(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'Result fits '+width+' '+theme)
  }
  await page.setViewportSize({width:390,height:844});await page.screenshot({path:path.join(out,'result-mobile.png'),fullPage:true})
  await page.waitForFunction(()=>document.querySelector('.order-live-status').textContent.includes('记录已更新'))
  check(requests.some(r=>r.path==='/api/v1/lookup/public/view'&&r.headers['x-query-token']==='fixture-grant'),'Polling uses the migrated API and grant header')
  await page.goto(base+'/privacy');await page.locator('#records-query').waitFor()
  const privacy=await page.locator('#records-query').innerText()
  check(privacy.includes('订单金额')&&privacy.includes('收退款')&&privacy.includes('IP 与设备'),'Privacy describes actual data processing')
  check(privacy.includes('不会自动提交')&&privacy.includes('更新该记录的收货状态'),'Privacy describes actual confirmation consequences')
  check(!privacy.includes('技术演示'),'Real confirmation is not represented as a synthetic demo')
  check(errors.length===0,'No browser exceptions: '+errors.join('; '))
  console.log(JSON.stringify({passed:true,checks,scope:'URL migration, existing links, truthful financial and confirmation labels, mobile layout'}))
 }finally{await browser.close()}
})().catch(error=>{console.error(error);process.exitCode=1})
