// Regression for interrupted pagination, concurrent profile edits and login return paths.
const assert = require('node:assert/strict')
const { chromium } = require('playwright-core')
const base = process.env.HARNESS_PREVIEW_URL || 'http://127.0.0.1:5176'
const owner = { uid:'audit-owner', username:'owner', nickname:'原显示名', bio:'原介绍', role:'super_admin', created_time:'2026-10-01T00:00:00Z' }
const check = []
;(async () => {
  const browser = await chromium.launch({ headless:true, executablePath:process.env.HARNESS_BROWSER_PATH || 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe' })
  try {
    async function context(auth = false) {
      const ctx = await browser.newContext({viewport:{width:390,height:844}})
      await ctx.addInitScript(({auth, owner}) => {
        localStorage.setItem('harness-theme','light')
        if (auth) {
          localStorage.setItem('harness_access','audit-access')
          localStorage.setItem('harness_refresh','audit-refresh')
          localStorage.setItem('harness_user',JSON.stringify(owner))
        }
      }, {auth, owner})
      await ctx.route('**/api/v1/**', async route => {
        const p = new URL(route.request().url()).pathname
        let data = {}
        if (p.endsWith('/system/site')) data = {site_name:'Harness',site_description:'个人项目与交互展示'}
        else if (p.endsWith('/system/availability')) data = {blocked:false,server_time:new Date().toISOString()}
        else if (p.endsWith('/auth/challenge')) data = {id:'ab'.repeat(16), image:'/avatar-placeholder.png'}
        else if (p.endsWith('/user/profile')) data = owner
        else if (p.endsWith('/user/login-logs')) data = {items:[]}
        else if (p.endsWith('/user/sessions')) data = []
        else if (p.endsWith('/admin/orders')) data = {items:[],total:0,counts:{},archived_total:0}
        else if (p.endsWith('/content/announcements')) data = {items:[]}
        await route.fulfill({json:data})
      })
      return ctx
    }

    // Native submit events can bypass a disabled button. Only one login may be in flight.
    const login = await context()
    let loginCount = 0, releaseLogin, loginStarted
    const startedLogin = new Promise(resolve => { loginStarted = resolve })
    await login.route('**/api/v1/auth/login', async route => {
      const payload = route.request().postDataJSON()
      assert.equal(payload.challenge_id, 'ab'.repeat(16))
      assert.equal(payload.captcha, 'A2B3C')
      loginCount++; loginStarted()
      await new Promise(resolve => { releaseLogin = resolve })
      await route.fulfill({json:{access_token:'audit-access',refresh_token:'audit-refresh',user:owner}})
    })
    const lp = await login.newPage()
    await lp.goto(`${base}/login?redirect=${encodeURIComponent('/records?view=archived')}`)
    await lp.getByLabel('账号',{exact:true}).fill('owner')
    await lp.getByLabel('密码',{exact:true}).fill('PreviewPass123!')
    await lp.getByLabel('图形验证码',{exact:true}).fill('A2B3C')
    await lp.locator('form').evaluate(form => { form.dispatchEvent(new Event('submit',{bubbles:true,cancelable:true})); form.dispatchEvent(new Event('submit',{bubbles:true,cancelable:true})) })
    await startedLogin
    assert.equal(loginCount,1)
    assert.equal(await lp.getByLabel('账号',{exact:true}).isDisabled(),true)
    releaseLogin()
    await lp.getByRole('heading',{name:'订单总览',exact:true}).waitFor()
    assert.equal(new URL(lp.url()).pathname,'/records')
    assert.equal(new URL(lp.url()).searchParams.get('view'),'archived')
    check.push('single login request; disabled in-flight fields; independent order workspace return path and query')
    await login.close()

    const rejected = await context()
    await rejected.route('**/api/v1/auth/login',route=>route.fulfill({status:429,json:{detail:{code:'rate_limited',message:'登录太频繁，请稍后再试'}}}))
    const rp = await rejected.newPage()
    await rp.goto(base+'/login')
    await rp.getByLabel('账号',{exact:true}).fill('owner')
    await rp.getByLabel('密码',{exact:true}).fill('PreviewPass123!')
    await rp.getByLabel('图形验证码',{exact:true}).fill('A2B3C')
    await rp.getByRole('button',{name:'登录',exact:true}).click()
    await rp.getByRole('alert').filter({hasText:'登录太频繁，请稍后再试'}).waitFor()
    assert.equal(await rp.getByLabel('账号',{exact:true}).isEnabled(),true)
    check.push('structured login errors remain readable and retry is enabled')
    await rejected.close()

    const projects = await context()
    const requested = []
    await projects.route('**/api/v1/content/projects?*',async route=>{
      const page = Number(new URL(route.request().url()).searchParams.get('page'))
      requested.push(page)
      if (page === 2 && requested.filter(p=>p===2).length === 1) return route.fulfill({status:503,json:{detail:'暂时不可用'}})
      await route.fulfill({json:{page,total:18,items:[{slug:`page-${page}`,title:`第 ${page} 页作品`,summary:'分页验收',tech_stack:[]}]}})
    })
    const pp = await projects.newPage()
    await pp.goto(base+'/projects')
    await pp.getByRole('heading',{name:'第 1 页作品',exact:true}).waitFor()
    await pp.getByRole('button',{name:'下一页',exact:true}).click()
    await pp.getByRole('alert').waitFor()
    await pp.getByRole('button',{name:'重试',exact:true}).click()
    await pp.getByRole('heading',{name:'第 2 页作品',exact:true}).waitFor()
    assert.deepEqual(requested,[1,2,2])
    assert.equal(await pp.getByText('第 2 / 2 页',{exact:true}).count(),1)
    check.push('page 2 failure retries page 2 without reverting to page 1')
    await projects.close()

    const settings = await context(true)
    let profile = {...owner}, saves = [], releaseSave, saveStarted
    const startedSave = new Promise(resolve => { saveStarted = resolve })
    await settings.route('**/api/v1/user/profile',async route=>{
      if (route.request().method() === 'PUT') {
        const payload = route.request().postDataJSON(); saves.push(payload)
        if (saves.length === 1) { saveStarted(); await new Promise(resolve=>{releaseSave=resolve}) }
        profile = {...profile,...payload}
      }
      await route.fulfill({json:profile})
    })
    const sp = await settings.newPage()
    await sp.goto(base+'/settings')
    await sp.getByLabel('显示名称',{exact:true}).fill('第一次提交')
    await sp.getByRole('button',{name:'保存资料',exact:true}).click()
    await startedSave
    assert.equal(await sp.getByRole('button',{name:'更换头像',exact:true}).isDisabled(),true)
    await sp.getByLabel('显示名称',{exact:true}).fill('保存期间的新输入')
    await sp.getByLabel('个人介绍',{exact:false}).fill('保存期间的新介绍')
    releaseSave()
    await sp.getByText('已保存提交的资料，新增修改仍待保存',{exact:true}).waitFor()
    assert.equal(await sp.getByLabel('显示名称',{exact:true}).inputValue(),'保存期间的新输入')
    assert.equal(await sp.getByText('有未保存的修改',{exact:true}).count(),1)
    await sp.getByRole('button',{name:'保存资料',exact:true}).click()
    await sp.getByText('个人资料已保存',{exact:true}).waitFor()
    assert.deepEqual(saves,[{nickname:'第一次提交',bio:'原介绍'},{nickname:'保存期间的新输入',bio:'保存期间的新介绍'}])
    assert.equal(await sp.getByText('有未保存的修改',{exact:true}).count(),0)
    assert.equal(await sp.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true)
    check.push('slow profile save preserves new edits; avatar writes wait; second save persists draft; mobile has no overflow')

    await sp.goto(base+'/projects')
    await sp.getByRole('link',{name:'个人空间',exact:true}).waitFor()
    await sp.evaluate(()=>{localStorage.removeItem('harness_access');localStorage.removeItem('harness_refresh');window.dispatchEvent(new Event('harness-auth-ended'))})
    await sp.locator('.nav-actions').getByRole('link',{name:'登录',exact:true}).waitFor()
    assert.equal(new URL(sp.url()).pathname,'/projects')
    check.push('public navigation immediately follows account clear without route navigation')
    await settings.close()
    console.log(JSON.stringify({passed:check.length,checks:check},null,2))
  } finally { await browser.close() }
})().catch(error=>{console.error(error);process.exitCode=1})
