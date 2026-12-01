const { chromium } = require('playwright-core')
const assert = require('node:assert/strict')
const base = process.env.HARNESS_PREVIEW_URL || 'http://127.0.0.1:5175'

;(async () => {
  const browser = await chromium.launch({ headless: true, executablePath: process.env.HARNESS_BROWSER_PATH || 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe' })
  try {
    const context = await browser.newContext({ viewport: { width: 1440, height: 1000 } })
    const profile = { uid: 'qa-owner', username: 'owner', role: 'super_admin', nickname: '测试管理员' }
    await context.addInitScript(profile => {
      localStorage.setItem('harness_access', 'test-only')
      localStorage.setItem('harness_refresh', 'test-only')
      localStorage.setItem('harness_user', JSON.stringify(profile))
    }, profile)
    const rules = [
      { key: 'site', version: 7, enabled: false, title: '原全站规则', reason: '原维护原因', action: 'page', target_uid: null },
      { key: 'deployment', version: 3, enabled: true, automatic: true, title: '自动更新维护', reason: '发布中', action: 'page', target_uid: null },
      { key: 'user:qa-user', version: 2, enabled: false, username: 'qa_user', target_uid: 'qa-user', title: '账号规则', reason: '账号原因', action: 'page' },
    ]
    let failGet = false, releasePut = null
    const writes = [], errors = []
    await context.route('**/api/v1/**', async route => {
      const request = route.request(), url = new URL(request.url()), p = url.pathname
      let status = 200, body = {}
      if (p.endsWith('/system/availability')) body = { blocked: false }
      else if (p.endsWith('/system/site')) body = { site_name: 'Harness' }
      else if (p.endsWith('/user/profile')) body = profile
      else if (p.endsWith('/admin/maintenance') && request.method() === 'GET') {
        if (failGet) { status = 500; body = { detail: '测试：规则读取失败' } }
        else body = { items: rules, server_time: new Date().toISOString() }
      } else if (p.includes('/admin/maintenance/') && request.method() === 'PUT') {
        const payload = request.postDataJSON(), key = decodeURIComponent(p.split('/').at(-1))
        writes.push({ key, payload })
        await new Promise(resolve => { releasePut = resolve })
        const index = rules.findIndex(item => item.key === key)
        rules[index] = { ...rules[index], ...payload, version: payload.version + 1 }
        body = rules[index]
      }
      await route.fulfill({ status, json: body })
    })
    const page = await context.newPage()
    page.on('pageerror', error => errors.push(error.message))
    await page.goto(base + '/admin/maintenance')
    const title = page.getByLabel('页面标题', { exact: true })
    await page.waitForFunction(() => document.querySelector('.maintenance-revision')?.textContent === '版本 7')
    await title.fill('已确认的全站维护 A')
    await page.getByLabel('维护或限制原因', { exact: true }).fill('这一份内容应该与确认框和提交目标一致。')
    await page.getByRole('switch', { name: '启用全站维护' }).check()
    await page.getByRole('button', { name: '保存维护设置', exact: true }).click()
    const confirm = page.getByRole('dialog', { name: '应用访问维护？' })
    await confirm.waitFor()
    assert.equal(await page.locator('.maintenance-editor fieldset').evaluate(element => element.disabled), true)
    assert.equal(await page.getByRole('button', { name: '＋ 账号限制', exact: true }).isDisabled(), true)
    assert.equal(writes.length, 0)
    // Native dialogs already block pointer input; also exercise the handler guard.
    await page.locator('.maintenance-rule').last().evaluate(element => element.click())
    assert.equal(await page.locator('.maintenance-editor h2').textContent(), '全站维护设置')
    await Promise.all([
      page.waitForRequest(request => request.method() === 'PUT' && request.url().includes('/admin/maintenance/site')),
      confirm.getByRole('button', { name: '确认保存', exact: true }).click(),
    ])
    assert.equal(writes.length, 1)
    // Hold the response while the rule list remains clickable to a real pointer.
    await page.locator('.maintenance-rule').last().click()
    await page.locator('.maintenance-rule').filter({ hasText: '自动更新维护' }).click()
    assert.equal(await page.locator('.maintenance-editor h2').textContent(), '全站维护设置')
    assert.equal(await title.inputValue(), '已确认的全站维护 A')
    assert.equal(writes[0].key, 'site')
    assert.equal(writes[0].payload.title, '已确认的全站维护 A')
    assert.equal(writes[0].payload.reason, '这一份内容应该与确认框和提交目标一致。')
    assert.equal(writes[0].payload.enabled, true)
    assert.equal(writes[0].payload.version, 7)
    releasePut()
    await page.waitForFunction(() => document.querySelector('.maintenance-revision')?.textContent === '版本 8' && !document.querySelector('.maintenance-editor fieldset')?.disabled)

    await title.fill('刷新失败时保留的草稿')
    failGet = true
    await page.getByRole('button', { name: '刷新规则 ↻', exact: true }).click()
    await page.getByRole('dialog', { name: '放弃未保存的设置？' }).getByRole('button', { name: '放弃输入', exact: true }).click()
    await page.getByRole('alert').filter({ hasText: '规则读取失败' }).waitFor()
    assert.equal(await title.inputValue(), '刷新失败时保留的草稿')
    assert.equal(await page.locator('.maintenance-revision').textContent(), '版本 8')
    assert.equal(writes.length, 1)

    // A fresh failed load must not let a blank/default rule overwrite the server.
    const freshPage = await context.newPage()
    freshPage.on('pageerror', error => errors.push(error.message))
    await freshPage.goto(base + '/admin/maintenance')
    await freshPage.getByRole('alert').filter({ hasText: '规则读取失败' }).waitFor()
    assert.equal(await freshPage.locator('.maintenance-editor fieldset').evaluate(element => element.disabled), true)
    assert.equal(await freshPage.getByRole('button', { name: '保存维护设置', exact: true }).isDisabled(), true)
    await freshPage.locator('.maintenance-editor form').evaluate(element => element.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true })))
    assert.equal(await freshPage.getByRole('dialog').count(), 0)
    assert.equal(writes.length, 1)
    assert.deepEqual(errors, [])
    console.log('PASS: confirmation lock and original target/payload during delayed PUT; switching/reloading blocked while saving; failed refresh retains draft; failed initial load cannot submit defaults; no page errors.')
  } finally {
    await browser.close()
  }
})().catch(error => { console.error(error); process.exitCode = 1 })
