// Synthetic browser acceptance only. No production login or log downloads.
const {chromium}=require('playwright-core'),assert=require('node:assert/strict'),{spawn}=require('node:child_process');
const base=process.env.HARNESS_PREVIEW_URL||'http://127.0.0.1:5174';
(async()=>{
 const server=process.env.HARNESS_PREVIEW_URL?null:spawn(process.execPath,['node_modules/vite/bin/vite.js','preview','--host','127.0.0.1','--port','5174','--strictPort'],{cwd:require('node:path').resolve(__dirname,'..'),windowsHide:true,stdio:'ignore'});
 let browser;
 try {
  for(let i=0;i<40;i++){try{if((await fetch(base)).ok)break}catch{}await new Promise(r=>setTimeout(r,150))}
  const {csvCell,recordsCsv}=await import('../src/utils/logRecords.js');
  assert.equal(csvCell('=HYPERLINK("bad")'),'"\'=HYPERLINK(""bad"")"');
  assert.equal(csvCell(' \t+1'),'"\' \t+1"');
  assert(recordsCsv([{detail:'a,"b"\nc'}],'audit').includes('"a,""b""\nc"'));
  browser=await chromium.launch({executablePath:process.env.HARNESS_BROWSER_PATH||'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',headless:true});
  const context=await browser.newContext({viewport:{width:1440,height:1000}});
  const profile={uid:'qa-owner',username:'owner',role:'super_admin'};
  await context.addInitScript(profile=>{localStorage.setItem('harness_access','qa-only');localStorage.setItem('harness_refresh','qa-only');localStorage.setItem('harness_user',JSON.stringify(profile))},profile);
  let fail=false, keyword=null;
  const records=Array.from({length:620},(_,i)=>({id:'log-'+i,uid:'qa-user',email:'user@example.test',actor_name:'owner',action:'user.create',resource:'settings',detail:i===0?'=1+1':JSON.stringify({before:'off',after:'on'}),success:i%2===0,ip:i%2?'192.0.2.2':'192.0.2.1',device:'Edge · Windows',path:'/api/test/'+i,method:i%2?'GET':'PAGE',status_code:i%2?403:200,reason:i%2?'验证失败':null,created_time:'2026-10-30T01:02:03Z'}));
  await context.route('**/*',route=>{
   const u=new URL(route.request().url());if(u.origin!==base)return route.abort();
   if(!u.pathname.startsWith('/api/v1/'))return route.continue();
   let body={};
   if(u.pathname.endsWith('/system/availability'))body={blocked:false};
   else if(u.pathname.endsWith('/system/site'))body={site_name:'Harness'};
   else if(u.pathname.endsWith('/user/profile'))body=profile;
   else if(u.pathname.endsWith('/user/security/sessions'))body={items:[]};
   else if(/\/admin\/(audit-logs|login-logs|visits)$/.test(u.pathname)){
    if(fail)return route.fulfill({status:500,json:{detail:'模拟读取失败'}});
    keyword=u.searchParams.get('keyword');const all=keyword?records.slice(0,8):records;
    const n=+(u.searchParams.get('page')||1);body={items:all.slice((n-1)*100,n*100),total:all.length};
   }
   return route.fulfill({json:body});
  });
  const page=await context.newPage(),errors=[];page.on('pageerror',e=>errors.push(e.message));
  let count=0;function check(value,msg){assert(value,msg);count++}
  for(const route of ['audit','security','visits']) {
   await page.goto(base+'/admin/'+route);
   await page.waitForFunction(()=>document.querySelector('.log-overview')?.textContent.includes('500')&&!document.querySelector('.log-buttons button')?.disabled);
   check(await page.locator('tbody tr').count()===20,'20 row page');
   await page.getByRole('button',{name:'下一页',exact:true}).click();check((await page.locator('.admin-page-info').textContent()).trim()==='2 / 25','local pagination');
   const search=page.getByRole('searchbox').last();await search.fill('192.0.2.2');
   check((await page.locator('.log-overview>div').first().textContent()).includes('250'),'IP search');
   await page.getByRole('button',{name:'重置筛选'}).click();
   await page.getByRole('combobox').filter({has:page.locator('option[value="failed"]')}).selectOption('failed');
   check((await page.locator('.log-overview>div').first().textContent()).includes('250'),'failed filter');
   await page.getByRole('button',{name:'重置筛选'}).click();
   await page.getByRole('button',{name:/查看记录详情/}).first().click();
   check(await page.getByRole('dialog').isVisible(),'detail dialog');await page.keyboard.press('Escape');
   check(!await page.getByRole('dialog').isVisible(),'escape closes');
   const [csv]=await Promise.all([page.waitForEvent('download'),page.getByRole('button',{name:'导出 CSV',exact:true}).click()]);
   let stream=await csv.createReadStream(),text='';for await(const c of stream)text+=c.toString();check(text.includes('北京时间'),'CSV header');if(route==='audit')check(text.includes("'=1+1"),'formula escaping');
   const [json]=await Promise.all([page.waitForEvent('download'),page.getByRole('button',{name:'JSON',exact:true}).click()]);
   stream=await json.createReadStream();text='';for await(const c of stream)text+=c.toString();check(JSON.parse(text).items.length===500,'JSON scope');
   fail=true;await page.getByRole('button',{name:'继续加载 500 条历史记录'}).click();await page.getByRole('alert').filter({hasText:'模拟读取失败'}).waitFor();
   check((await page.locator('.log-overview>div').nth(1).textContent()).includes('500'),'failure keeps rows');check(await page.getByRole('button',{name:'导出 CSV',exact:true}).isDisabled(),'no export during error');
   fail=false;await page.getByRole('button',{name:'重试',exact:true}).click();
   await page.waitForFunction(()=>document.querySelector('.log-overview')?.textContent.includes('620')&&!document.querySelector('.log-buttons button')?.disabled);
   check(!await page.getByRole('button',{name:'继续加载 500 条历史记录'}).count(),'history loaded');
  }
  await page.getByRole('searchbox',{name:'在全部访问记录中搜索 IP 或路径'}).fill('/api/test');
  check(keyword===null,'draft server query not applied');
  await page.getByRole('button',{name:'查询全部',exact:true}).click();
  await page.waitForFunction(()=>document.querySelector('.log-scope')?.textContent.includes('服务端查询'));
  check(keyword==='/api/test','explicit server query');
  for(const theme of ['dark','light'])for(const width of [320,390,1440]){
   await page.setViewportSize({width,height:900});await page.evaluate(theme=>document.documentElement.dataset.theme=theme,theme);
   await page.waitForTimeout(250); check(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),theme+' '+width+' overflow');
  }
  await page.setViewportSize({width:390,height:900});
  await page.getByRole('button',{name:'打开导航菜单'}).click();await page.getByRole('button',{name:'关闭导航菜单'}).last().click();
  check(await page.evaluate(()=>document.body.style.overflow!== 'hidden'),'drawer unlocks scroll');
  check(errors.length===0,errors.join('\n'));
  console.log('PASS '+count+' focused log UI/export checks');
 }finally{await browser?.close();server?.kill()}
})().catch(e=>{console.error(e);process.exitCode=1});
