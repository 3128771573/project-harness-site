const { chromium } = require('playwright-core'), assert = require('node:assert/strict')
const base = process.env.HARNESS_PREVIEW_URL || 'http://127.0.0.1:5174'
const checks = [], errors = [], check = (name, value) => { assert.ok(value, name); checks.push(name); console.log('PASS', name) }
const blocked = { blocked: true, scope: 'account', server_time: new Date().toISOString(), maintenance: { title: '账号暂时受限', reason: '仅旧账号可见的维护原因', action: 'page', ends_at: null } }
async function fixture(context, availability) {
  context.on('page', p => p.on('pageerror', e => errors.push({message:e.message,stack:e.stack,url:p.url()})))
  await context.route('**/api/v1/**', async route => {
    const url = new URL(route.request().url())
    if (url.pathname.endsWith('/system/availability')) return availability(route)
    if (url.pathname.includes('/content/projects')) return route.fulfill({ json: { items: [], total: 0, page: 1, page_size: 9 } })
    if (url.pathname.endsWith('/system/site')) return route.fulfill({ json: { site_name: 'Harness', public_interactions_enabled:true, site_description: '个人项目', contact_email: 'owner@example.com', log_retention: { page_enabled: false, page_days: 30, security_days: 200, login_days: 365, audit_days: 365 } } })
    return route.fulfill({ json: { items: [], server_time: new Date().toISOString() } })
  })
}
;(async () => {
  const browser = await chromium.launch({ executablePath: 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', headless: true })
  try {
    const noStorage = await browser.newContext({ viewport: { width: 390, height: 844 }, hasTouch: true })
    await noStorage.addInitScript(() => {
      Storage.prototype.getItem = () => { throw new DOMException('Unavailable', 'SecurityError') }
      Storage.prototype.setItem = () => { throw new DOMException('Unavailable', 'SecurityError') }
    })
    let underMaintenance = false
    await fixture(noStorage, route => route.fulfill({ json: underMaintenance ? blocked : { blocked: false } }))
    const p = await noStorage.newPage()
    for (const [route, selector] of [['/', '.landing-page'], ['/projects', '.projects-page'], ['/docs', '.docs-page'], ['/privacy', '.policy-page']]) {
      await p.goto(base + route)
      // Main content, rather than the initial availability placeholder, must have loaded.
      await p.locator('main').waitFor(); await p.locator('.site-nav').waitFor()
      await p.waitForFunction(() => !document.querySelector('.availability-wait'))
      check(`Public ${route} works when browser storage is blocked`, await p.locator('main').isVisible())
    }
    underMaintenance = true; await p.goto(base + '/projects'); await p.locator('.maintenance-scene').waitFor()
    check('Maintenance explanation works without browser storage', (await p.locator('.maintenance-reason').innerText()).includes('仅旧账号'))
    await noStorage.close()

    const context = await browser.newContext()
    await context.addInitScript(() => {
      if(location.origin==='null')return
      localStorage.setItem('harness_access', 'alice-access'); localStorage.setItem('harness_refresh', 'alice-refresh'); localStorage.setItem('harness_user', JSON.stringify({ uid: 'alice', role: 'user' }))
    })
    let failNew = true, requests = 0
    await fixture(context, route => {
      requests++
      if (route.request().headers().authorization === 'Bearer alice-access') return route.fulfill({ json: blocked })
      return route.fulfill(failNew ? { status: 503, json: { detail: 'Connection failed' } } : { json: { blocked: false } })
    })
    const q = await context.newPage(); await q.goto(base + '/demo'); await q.locator('.maintenance-scene').waitFor()
    const before = requests
    await q.evaluate(() => {
      localStorage.setItem('harness_access', 'bob-access'); localStorage.setItem('harness_refresh', 'bob-refresh'); localStorage.setItem('harness_user', JSON.stringify({ uid: 'bob', role: 'user' })); window.dispatchEvent(new Event('harness-auth-change'))
    })
    await q.getByRole('heading', { name: '暂时无法连接网站' }).waitFor()
    check('Account change checks availability on the current page', requests > before)
    check('New account never inherits the previous private restriction', !(await q.locator('body').innerText()).includes('仅旧账号可见的维护原因'))
    failNew = false; await q.getByRole('button', { name: '重新连接' }).click(); await q.locator('.lab-directory-intro').waitFor()
    check('Availability retry recovers the original page', true)
    await context.close()

    const hidden = await browser.newContext(); let releaseOld, oldEntered
    const entered = new Promise(r => { oldEntered = r }), held = new Promise(r => { releaseOld = r })
    await hidden.addInitScript(() => { if(location.origin==='null')return; localStorage.setItem('harness_access', 'alice-access'); localStorage.setItem('harness_user', JSON.stringify({ uid: 'alice', role: 'user' })); window.__hiddenForTest = false; Object.defineProperty(document, 'hidden', { configurable: true, get: () => window.__hiddenForTest }) })
    await fixture(hidden, async route => {
      if (route.request().headers().authorization === 'Bearer alice-access') { oldEntered(); await held; await route.fulfill({ json: blocked }).catch(() => {}) }
      else await route.fulfill({ json: { blocked: false } })
    })
    const h = await hidden.newPage(); await h.goto(base + '/demo'); await entered
    await h.evaluate(() => { window.__hiddenForTest = true; localStorage.setItem('harness_access', 'bob-access'); localStorage.setItem('harness_user', JSON.stringify({ uid: 'bob', role: 'user' })); window.dispatchEvent(new Event('harness-auth-change')) })
    releaseOld(); await h.waitForTimeout(150)
    check('Hidden-tab identity change invalidates the old availability response', !(await h.locator('body').innerText()).includes('仅旧账号可见的维护原因'))
    await h.evaluate(() => { window.__hiddenForTest = false; document.dispatchEvent(new Event('visibilitychange')) }); await h.locator('.lab-directory-intro').waitFor()
    check('Hidden tab resumes with the new account status', true)
    await hidden.close(); if(errors.length)console.error(errors); check('No browser runtime errors', errors.length === 0)
    console.log(`Completed ${checks.length} availability/storage checks`)
  } finally { await browser.close() }
})().catch(e => { console.error(e); process.exitCode = 1 })
