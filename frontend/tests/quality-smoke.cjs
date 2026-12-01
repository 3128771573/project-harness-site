// Regression for filing settings, privacy, project editing and public content.
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const base = process.env.HARNESS_PREVIEW_URL || 'http://127.0.0.1:5173';
const output = path.resolve(__dirname, '../.test-artifacts');
fs.mkdirSync(output, { recursive:true });
(async () => {
 const browser = await chromium.launch({executablePath:process.env.HARNESS_BROWSER_PATH || undefined,headless:true});
 try {
  const context = await browser.newContext({viewport:{width:1440,height:1000}});
  let role = 'super_admin', conflict = false, savingSite = false;
  let site = {site_name:'测试手记',site_description:'个人开发记录',icp_number:'',police_record_number:'',police_record_icon:'',operator_name:'',contact_email:''};
  const policy = {page_enabled:true,page_days:30,security_days:200,login_days:365,audit_days:365};
  const seed = i => ({id:`p${i}`,slug:`project-${i}`,title:`项目 ${i}`,summary:'本人开发实践',body:'第一段\n\n第二段',tech_stack:['Vue'],status:'draft',version:1,published_at:null,created_at:'2026-10-20T01:00:00Z',updated_at:'2026-10-20T01:00:00Z',pinned:false,sort_order:0});
  let rows = Array.from({length:11}, (_,i) => seed(i + 1));
  const writes = [];
  await context.addInitScript(() => {
   localStorage.setItem('harness_access','test-access');
   localStorage.setItem('harness_refresh','test-refresh');
   if (!localStorage.getItem('harness_user')) localStorage.setItem('harness_user',JSON.stringify({uid:'owner',username:'owner',role:'super_admin'}));
  });
  await context.route('**/api/v1/**', async route => {
   const request = route.request(), url = new URL(request.url()), endpoint = url.pathname, method = request.method();
   let body = {}, status = 200;
   if (endpoint.endsWith('/system/visit')) { await route.fulfill({status:204}); return; }
   if (endpoint.endsWith('/system/site')) body = {...site,log_retention:policy};
   else if (endpoint.endsWith('/user/profile')) body = {uid:'owner',username:'owner',nickname:'测试站主',role,created_time:'2026-01-01T00:00:00Z'};
   else if (endpoint.endsWith('/admin/settings')) {
    if (method === 'PUT') { savingSite = true; await new Promise(resolve => setTimeout(resolve,250)); site = {...site,...request.postDataJSON()}; savingSite = false; }
    body = site;
   } else if (endpoint.endsWith('/admin/projects')) {
    if (method === 'POST') { const next = {...seed(12),...request.postDataJSON()}; rows.unshift(next); body = next; }
    else { const page = +(url.searchParams.get('page') || 1); body = {items:rows.slice((page-1)*10,page*10),total:rows.length,page,page_size:10}; }
   } else if (endpoint.includes('/admin/projects/')) {
    const parts = endpoint.split('/'), id = parts[5], row = rows.find(entry => entry.id === id);
    if (method === 'PUT') {
     writes.push(request.postDataJSON());
     await new Promise(resolve => setTimeout(resolve,150));
     if (conflict) { status = 409; body = {detail:'其他窗口已修改，你的输入仍保留'}; }
     else { Object.assign(row,request.postDataJSON(),{version:row.version+1}); body = row; }
    } else { row.status = parts[6] === 'archive' ? 'archived' : 'draft'; row.version++; body = row; }
   } else if (endpoint.endsWith('/content/projects')) body = {items:rows.slice(0,2).map(row => ({...row,status:'published'})),total:2,page:1,page_size:9};
   else if (endpoint.includes('/content/projects/')) { const slug = decodeURIComponent(endpoint.split('/').at(-1)); if (slug === 'missing') {status = 404;body = {detail:'作品不存在'};} else body = {...rows[0],slug,status:'published'}; }
   await route.fulfill({status,contentType:'application/json',body:JSON.stringify(body)});
  });
  await context.route('**/api/v1/system/availability',route=>route.fulfill({json:{blocked:false,server_time:new Date().toISOString()}}));
  const page = await context.newPage(), errors = [];
  page.on('pageerror', error => errors.push(error.message));
  await page.goto(base + '/admin/settings');
  await page.getByLabel('网站名称',{exact:true}).waitFor();
  await page.getByLabel('运营者名称',{exact:true}).fill('测试运营者');
  await page.getByLabel('公开联系邮箱',{exact:true}).fill('owner@example.com');
  await page.getByRole('textbox',{name:/公安联网备案号/}).fill('苏公网安备32010000000000号');
  await page.getByRole('button',{name:'保存设置',exact:true}).click();
  await page.waitForFunction(() => document.querySelector('fieldset').disabled);
  assert.equal(await page.getByLabel('网站名称',{exact:true}).isDisabled(),true);
  await page.getByRole('button',{name:'保存设置',exact:true}).waitFor();
  await page.getByText('站点信息已更新',{exact:true}).waitFor();
  assert.equal(savingSite,false);
  await page.screenshot({path:path.join(output,'quality-site-settings.png'),fullPage:true});
  await page.locator('.preview-link[href="/privacy"]').click();
  await page.locator('#operator strong').filter({hasText:'测试运营者'}).waitFor();
  assert.equal(await page.locator('.police-record').getAttribute('href'),'https://beian.mps.gov.cn/#/query/webSearch?code=32010000000000');
  assert.equal(await page.locator('.police-record img').count(),0);

  assert((await page.locator('main').innerText()).includes('365 天'));
  assert((await page.locator('main').innerText()).includes('200 天'));
  assert.equal(await page.locator('#operator a[href^="mailto:owner%40example.com"]').count(),1);
  await page.goto(base + '/admin/projects');
  await page.getByRole('button',{name:'下一页',exact:true}).click();
  await page.getByText('项目 11',{exact:true}).waitFor();
  await page.getByRole('button',{name:'编辑',exact:true}).click();
  const editor = page.locator('.editor');
  const title = page.getByLabel('标题 *',{exact:true});
  await title.fill('保存后留在第二页');
  await page.getByRole('button',{name:'预览内容',exact:true}).click();
  await editor.getByRole('heading',{name:'保存后留在第二页',exact:true}).waitFor();
  await page.getByRole('button',{name:'继续编辑',exact:true}).click();
  await page.getByRole('button',{name:'关闭',exact:true}).click();
  await page.getByRole('heading',{name:'放弃未保存的作品？'}).waitFor();
  await page.locator('.confirm-dialog').getByRole('button',{name:'取消',exact:true}).click();
  assert.equal(await title.inputValue(),'保存后留在第二页');
  conflict = true;
  await page.getByRole('button',{name:'保存修改',exact:true}).click();
  await page.getByText('其他窗口已修改，你的输入仍保留',{exact:true}).waitFor();
  assert.equal(await title.inputValue(),'保存后留在第二页');
  conflict = false;
  await page.getByRole('button',{name:'保存修改',exact:true}).click();
  await page.waitForFunction(() => !document.querySelector('.editor'));
  await page.getByText('保存后留在第二页',{exact:true}).waitFor();
  assert((await page.locator('.admin-pager-summary').innerText()).includes('11'));
  assert((await page.locator('.admin-page-info').innerText()).includes('2 / 2'));
  assert.equal(writes.length,2);
  await page.getByRole('button',{name:'归档',exact:true}).click();
  await page.locator('.confirm-dialog').getByRole('button',{name:'归档',exact:true}).click();
  await page.getByRole('button',{name:'恢复为草稿',exact:true}).click();
  await page.getByText('已恢复为草稿，尚未公开',{exact:true}).waitFor();
  await page.getByRole('button',{name:'新建作品',exact:true}).click();
  await page.keyboard.press('Escape');
  await page.waitForFunction(() => !document.querySelector('.editor'));
  assert.equal(await page.evaluate(() => document.body.style.overflow),'');
  await page.goto(base + '/projects/missing');
  await page.getByText('作品不存在或尚未公开。',{exact:true}).waitFor();
  assert.equal(await page.getByRole('button',{name:'重新加载'}).count(),1);
  await page.setViewportSize({width:320,height:780});
  await page.goto(base + '/projects');
  await page.locator('.project-card').first().waitFor();
  assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
  await page.screenshot({path:path.join(output,'quality-projects-mobile.png'),fullPage:true});
  role = 'admin';
  await page.evaluate(() => localStorage.setItem('harness_user',JSON.stringify({uid:'owner',username:'owner',role:'admin'})));
  await page.goto(base + '/admin/projects');
  await page.waitForURL('**/admin/dashboard');
  assert.equal(await page.locator('.workspace-sidebar a[href="/admin/projects"]').count(),0);
  assert.deepEqual(errors,[]);
  console.log('Quality regression passed: filing/contact settings, effective privacy policy, edit preview/discard/conflict/pagination, archive restore, permissions, 404 and mobile.');
 } finally { await browser.close(); }
})().catch(error => {console.error(error);process.exit(1);});
