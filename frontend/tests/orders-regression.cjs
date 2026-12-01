// Run against a local Vite server; every API response is an isolated fixture.
const {chromium}=require('playwright-core')
const assert=require('node:assert/strict')
const base=process.env.HARNESS_PREVIEW_URL||'http://127.0.0.1:5175'
const profile={uid:'order-review-owner',username:'owner',nickname:'订单测试',role:'super_admin'}
const at='2026-10-22T08:23:45Z',firstId='11111111-1111-4111-8111-111111111111'
function fixture(number='1234567890',title='订单测试商品'){
  return {id:firstId,number,title,kind:'custom',delivery_mode:'shipping',stage:'confirmed',stage_label:'已确认',version:1,
    created_at:at,updated_at:at,total_cents:10000,net_cents:0,received_cents:0,refunded_cents:0,query_enabled:true,
    link_enabled:false,link_grace_hours:24,link_open:false,archived:false,attachments:[],payments:[],
    private:{customer_label:'隔离客户',phone:'5678',private_note:''},
    events:[{id:'event1',seq:1,kind:'created',customer_visible:true,occurred_at:at,recorded_at:at,actor_name:'owner',payload:{title:'订单已确认',text:'已确认需求',stage:'confirmed'}}]}
}
const clone=value=>JSON.parse(JSON.stringify(value))
const pause=ms=>new Promise(resolve=>setTimeout(resolve,ms))
;(async()=>{
  const browser=await chromium.launch({executablePath:process.env.HARNESS_BROWSER_PATH||'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',headless:true})
  const errors=[];let checks=0
  const check=(condition,message)=>{assert(condition,message);checks++}
  try{
    const admin=await browser.newContext({viewport:{width:1440,height:1000}})
    await admin.addInitScript(profile=>{localStorage.setItem('harness_access','fixture-token');localStorage.setItem('harness_user',JSON.stringify(profile))},profile)
    let order=fixture()
    await admin.route('**/api/v1/**',async route=>{
      const request=route.request(),url=new URL(request.url()),path=url.pathname;let data={}
      if(path.endsWith('/system/availability'))data={blocked:false}
      else if(path.endsWith('/system/site'))data={site_name:'Harness',public_interactions_enabled:true}
      else if(path.endsWith('/user/profile'))data=profile
      else if(path.endsWith('/admin/orders/config'))data={carriers:{sf:'顺丰速运'},quota_bytes:10485760,used_bytes:0}
      else if(path.endsWith('/access-links'))data={items:[]}
      else if(path.endsWith('/admin/orders'))data={items:url.searchParams.get('q')||url.searchParams.get('archived')==='true'?[]:[{...order,customer_label:'隔离客户'}],total:url.searchParams.get('q')||url.searchParams.get('archived')==='true'?0:1,counts:{confirmed:1},archived_total:0}
      else if(path.endsWith('/payments')||path.endsWith('/events')){order.version++;data=clone(order)}
      else if(path.endsWith('/attachments')){order.version++;order.attachments=[{id:'fixture-image',label:'测试图片',purpose:'payment'}];data=clone(order)}
      else if(path.endsWith('/images/fixture-image'))return route.fulfill({contentType:'image/png',body:Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aBfoAAAAASUVORK5CYII=','base64')})
      else if(path.includes('/admin/orders/'+firstId))data=clone(order)
      await route.fulfill({json:data})
    })
    const p=await admin.newPage();p.on('pageerror',e=>errors.push(e.message))
    await p.goto(base+'/records/'+firstId)
    await p.locator('.order-stage-track').waitFor()
    await p.getByRole('button',{name:'订单资料',exact:true}).click()
    await p.getByLabel('订单标题',{exact:true}).fill('未提交的标题草稿')
    await p.getByRole('button',{name:'收款与退款',exact:true}).click()
    await p.getByLabel('金额（人民币）',{exact:true}).fill('1.00')
    await p.getByLabel('记录说明（仅后台）',{exact:true}).fill('隔离登记')
    await p.getByRole('button',{name:'确认登记收款',exact:true}).click()
    await p.getByRole('button',{name:'确认保存',exact:true}).click()
    await p.waitForFunction(()=>document.querySelector('.order-admin-detail-heading p')?.textContent.includes('#2'))
    await p.getByRole('button',{name:'订单资料',exact:true}).click()
    check(await p.getByLabel('订单标题',{exact:true}).inputValue()==='未提交的标题草稿','Saving a payment must preserve unsaved details')
    await p.getByRole('button',{name:'查询与分享',exact:true}).click()
    await p.getByLabel('开启此订单的专用查询链接').check()
    await p.getByRole('button',{name:'进度与交付',exact:true}).click()
    await p.getByLabel('详细说明',{exact:true}).fill('另一标签保存后仍保留的草稿')
    await p.getByRole('button',{name:'保存记录',exact:true}).click()
    await p.getByRole('button',{name:'确认保存',exact:true}).click()
    await p.waitForFunction(()=>document.querySelector('.order-admin-detail-heading p')?.textContent.includes('#3'))
    await p.getByRole('button',{name:'查询与分享',exact:true}).click()
    check(await p.getByLabel('开启此订单的专用查询链接').isChecked(),'Unsubmitted link policy must survive unrelated writes')
    await p.getByRole('button',{name:'图片资料库',exact:true}).click()
    await p.getByLabel('选择图片').setInputFiles({name:'proof.png',mimeType:'image/png',buffer:Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aBfoAAAAASUVORK5CYII=','base64')})
    await p.getByRole('button',{name:'上传图片',exact:true}).click()
    await p.waitForFunction(()=>document.querySelector('.order-admin-detail-heading p')?.textContent.includes('#4'))
    await p.getByRole('button',{name:'订单资料',exact:true}).click()
    check(await p.getByLabel('订单标题',{exact:true}).inputValue()==='未提交的标题草稿','Uploading evidence must preserve unsaved details')
    await p.getByRole('button',{name:'进度与交付',exact:true}).click()
    await p.getByLabel('详细说明',{exact:true}).fill('刷新后仍未提交的进度')
    await p.getByRole('button',{name:'刷新订单 ↻',exact:true}).click()
    await p.getByRole('button',{name:'核对最新订单',exact:true}).click()
    await p.waitForFunction(()=>!document.querySelector('.order-detail-refresh').disabled)
    check(await p.getByLabel('详细说明',{exact:true}).inputValue()==='刷新后仍未提交的进度','Explicit reload preserves pending progress')
    await p.getByRole('link',{name:'订单总览',exact:true}).click()
    await p.locator('.confirm-dialog[open]').waitFor()
    check((await p.locator('.confirm-dialog').innerText()).includes('未保存'),'Preserved progress remains protected by a leave confirmation')
    await p.locator('.confirm-dialog').getByRole('button',{name:'取消',exact:true}).click()
    await p.getByRole('link',{name:'新建订单',exact:true}).click()
    await p.locator('.confirm-dialog[open]').waitFor()
    check(p.url().endsWith(firstId),'Changing order id also protects unsaved input')
    await p.getByRole('button',{name:'放弃输入',exact:true}).click()
    await p.waitForURL('**/records/new')
    check(await p.getByLabel('订单标题',{exact:true}).inputValue()==='','Opening a new order resets the previous order form')
    await p.getByRole('link',{name:'订单总览',exact:true}).click()
    await p.getByLabel('搜索订单').fill('找不到的订单')
    await p.getByRole('button',{name:'筛选',exact:true}).click()
    await p.getByRole('heading',{name:'没有符合筛选条件的订单'}).waitFor();checks++
    await p.getByRole('button',{name:'清除筛选',exact:true}).click()
    await p.locator('.order-directory-table').waitFor();checks++
    await p.getByRole('tab').filter({hasText:'已归档'}).click()
    await p.getByRole('heading',{name:'暂无归档订单'}).waitFor();checks++

    const guest=await browser.newContext({viewport:{width:390,height:844},isMobile:true,hasTouch:true})
    const requests=[]
    await guest.route('**/api/v1/**',async route=>{
      const request=route.request(),path=new URL(request.url()).pathname;let data={}
      if(path.endsWith('/system/availability'))data={blocked:false}
      else if(path.endsWith('/system/site'))data={site_name:'Harness',public_interactions_enabled:true}
      else if(path.endsWith('/challenge'))data={id:'fixture-challenge',image:'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aBfoAAAAASUVORK5CYII='}
      else if(path.endsWith('/access')){const token=request.postDataJSON().token;requests.push(token);await pause(token.includes('A')?700:100);data={token:'fixture-grant',order:fixture(token.includes('B')?'2222222222':'1111111111',token.includes('B')?'第二份订单':'第一份订单'),expires_at:new Date(Date.now()+900000).toISOString(),server_time:new Date().toISOString()}}
      else if(path.endsWith('/query')){requests.push('form');await pause(700);data={token:'form-grant',order:fixture('3333333333','表单查询的旧单'),expires_at:new Date(Date.now()+900000).toISOString(),server_time:new Date().toISOString()}}
      else if(path.endsWith('/view')){await pause(300);data={changed:false,server_time:new Date().toISOString()}}
      await route.fulfill({json:data}).catch(()=>{})
    })
    const g=await guest.newPage();g.on('pageerror',e=>errors.push(e.message))
    const accessA='ot_'+'A'.repeat(43),accessB='ot_'+'B'.repeat(43)
    await g.goto(base+'/lookup#access='+accessA)
    await g.waitForFunction(()=>document.querySelector('.order-link-notice'))
    await g.evaluate(hash=>location.hash=hash,'access='+accessB)
    await g.getByRole('heading',{name:'第二份订单',exact:true}).waitFor()
    await pause(850)
    check((await g.locator('.order-result-title h1').innerText())==='第二份订单','Late first-link response must not replace the newer order')
    check(requests.includes(accessA)&&requests.includes(accessB),'New link must start immediately while the previous request is pending')
    await g.getByRole('button',{name:'退出查询'}).click()
    await g.locator('input[name=record-number]').fill('3333333333')
    await g.locator('input[name=phone-suffix]').fill('5678')
    await g.locator('input[name=captcha-answer]').fill('ABCD')
    await g.getByRole('button',{name:'查看记录进度'}).click()
    while(!requests.includes('form'))await pause(10)
    await g.evaluate(hash=>location.hash=hash,'access='+accessB)
    await g.getByRole('heading',{name:'第二份订单',exact:true}).waitFor()
    await pause(850)
    check((await g.locator('.order-result-title h1').innerText())==='第二份订单','A cancelled form result must not overwrite a link result')
    for(const width of [320,390,768]){await g.setViewportSize({width,height:844});check(await g.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'Mobile result overflow '+width)}
    await g.goto(base+'/lookup/confirm#ref=1234567890')
    await g.getByRole('heading',{name:'收货确认',exact:true}).waitFor()
    check(await g.locator('a').count()===0,'Receipt page remains limited to confirmation')
    await guest.addInitScript(()=>{const original=window.setTimeout;window.setTimeout=(callback,delay,...args)=>original(callback,delay===30000?50:delay,...args)})
    const slow=await guest.newPage();slow.on('pageerror',e=>errors.push(e.message))
    await slow.goto(base+'/lookup#access='+accessA)
    await slow.getByRole('alert').filter({hasText:'连接超时'}).waitFor()
    check(await slow.getByRole('button',{name:'重新打开链接'}).isEnabled(),'A stalled access request returns an actionable retry')
    await slow.close();await guest.close();await admin.close()
    check(errors.length===0,'No browser exceptions: '+errors.join('; '))
    console.log(JSON.stringify({passed:true,checks,scope:'order draft preservation, query races/timeouts, filtering and mobile receipt'}))
  }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
