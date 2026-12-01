const { chromium } = require('playwright-core')
const assert = require('node:assert/strict')
const base = process.env.HARNESS_PREVIEW_URL || 'http://127.0.0.1:5177'

;(async () => {
  const browser = await chromium.launch({ executablePath: process.env.HARNESS_BROWSER_PATH || 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', headless: true })
  try {
    const context = await browser.newContext({ viewport: { width: 1440, height: 1000 } })
    const profile = { uid: 'qa-owner', username: 'owner', nickname: '测试管理员', role: 'super_admin' }
    await context.addInitScript(profile => {
      localStorage.setItem('harness_access', 'test-only')
      localStorage.setItem('harness_refresh', 'test-only')
      localStorage.setItem('harness_user', JSON.stringify(profile))
    }, profile)
    let failUsers = false, failSessions = false, sessionQuery = '', singleSession = false, policyWrites = 0
    const session = n => ({ id: `session-${n}`, username: `账号 ${n}`, device: 'Edge · Windows', active: true, current: n === 1, online: true, ip: '192.0.2.1', location: { label: '测试地区' }, created_at: '2026-10-23T00:00:00Z', last_seen_at: '2026-10-23T01:00:00Z', expires_at: '2026-11-23T00:00:00Z' })
    await context.route('**/api/v1/**', async route => {
      const request = route.request(), url = new URL(request.url()), p = url.pathname
      let status = 200, body = {}
      if (p.endsWith('/system/availability')) body = { blocked: false }
      else if (p.endsWith('/system/site')) body = { site_name: 'Harness' }
      else if (p.endsWith('/user/profile')) body = profile
      else if (p.endsWith('/admin/users')) {
        const n = Number(url.searchParams.get('page') || 1)
        if (failUsers) { status = 500; body = { detail: '测试：账号翻页失败' } }
        else body = { items: [{ uid: `user-${n}`, username: `user_${n}`, role: 'user', is_active: true, created_time: '2026-10-23T00:00:00Z' }], total: 21 }
      } else if (p.endsWith('/admin/sessions')) {
        sessionQuery = url.searchParams.get('q') || ''
        const n = Number(url.searchParams.get('page') || 1)
        if (failSessions) { status = 500; body = { detail: '测试：会话翻页失败' } }
        else body = { items: [session(n)], total: 41, summary: { online_users: 1 } }
      } else if (p.endsWith('/admin/session-audit')) body = { items: [], total: 0 }
      else if (p.endsWith('/user/security/preferences')) {
        if (request.method() === 'PUT') {
          policyWrites++
          const submitted = request.postDataJSON()
          assert.equal(submitted.single_session, true)
          await new Promise(resolve => setTimeout(resolve, 200))
          singleSession = submitted.single_session
        }
        body = { single_session: singleSession }
      } else if (p.endsWith('/user/security/sessions')) body = { items: [session(1), session(2)] }
      else if (p.endsWith('/user/security/events')) body = { items: [] }
      await route.fulfill({ status, json: body })
    })
    const page = await context.newPage(), errors = []
    page.on('pageerror', error => errors.push(error.message))
    await page.goto(base + '/admin/users')
    await page.waitForFunction(() => document.querySelector('.admin-page-info')?.textContent === '1 / 3')
    failUsers = true
    await page.getByRole('button', { name: '下一页', exact: true }).click()
    await page.getByRole('alert').filter({ hasText: '账号翻页失败' }).waitFor()
    assert.equal(await page.locator('.admin-page-info').textContent(), '1 / 3', 'Failed request must retain the page matching the rows')
    assert.equal(await page.locator('.identity-copy b').textContent(), 'user_1')
    failUsers = false
    await page.getByRole('button', { name: '重试', exact: true }).click()
    await page.waitForFunction(() => document.querySelector('.admin-page-info')?.textContent === '2 / 3')

    await page.goto(base + '/admin/sessions')
    await page.locator('.security-session').waitFor()
    await page.getByRole('textbox', { name: '搜索会话账号或 IP' }).fill('unsubmitted-filter')
    await page.getByRole('button', { name: '刷新记录', exact: true }).click()
    await page.waitForFunction(() => !document.querySelector('.admin-security-head button')?.disabled)
    assert.equal(sessionQuery, '', 'Refresh must not apply an unsubmitted search')
    await page.getByRole('button', { name: '搜索', exact: true }).click()
    await page.waitForFunction(() => !document.querySelector('.admin-security-head button')?.disabled)
    assert.equal(sessionQuery, 'unsubmitted-filter')
    failSessions = true
    await page.getByRole('button', { name: '下一页', exact: true }).click()
    await page.getByRole('alert').filter({ hasText: '会话翻页失败' }).waitFor()
    assert.match(await page.locator('.security-pagination').textContent(), /第 1 \/ 3 页/)
    failSessions = false
    await page.getByRole('button', { name: '重试', exact: true }).click()
    await page.waitForFunction(() => document.querySelector('.security-pagination')?.textContent.includes('第 2 / 3 页'))

    await page.goto(base + '/account/security')
    const policySwitch = page.getByRole('switch', { name: '只允许一个登录会话' })
    await policySwitch.waitFor()
    await page.waitForFunction(() => !document.querySelector('.security-switch')?.disabled)
    await policySwitch.click()
    await page.getByLabel('验证当前密码', { exact: true }).fill('TestPassword123!')
    await page.getByRole('button', { name: '刷新', exact: true }).click()
    await page.waitForFunction(() => !document.querySelector('.security-switch')?.disabled)
    assert.equal(await policySwitch.getAttribute('aria-checked'), 'true', 'Refresh must retain an unsaved policy choice')
    assert.equal(await page.getByLabel('验证当前密码', { exact: true }).inputValue(), 'TestPassword123!')
    await page.getByRole('button', { name: '取消修改', exact: true }).click()
    assert.equal(await policySwitch.getAttribute('aria-checked'), 'false')
    assert.equal(await page.locator('.security-policy-form').count(), 0)
    await policySwitch.click()
    await page.getByLabel('验证当前密码', { exact: true }).fill('TestPassword123!')
    await page.getByRole('button', { name: '保存登录策略', exact: true }).click()
    await page.getByRole('dialog', { name: '开启单会话保护？' }).waitFor()
    assert.equal(await policySwitch.isDisabled(), true, 'Policy change must remain locked during confirmation')
    assert.equal(await page.getByRole('button', { name: '退出所有会话', exact: true }).isDisabled(), true)
    assert.equal(policyWrites, 0)
    await page.getByRole('dialog').getByRole('button', { name: '保存策略', exact: true }).click()
    await page.waitForFunction(() => !document.querySelector('.security-switch')?.disabled)
    assert.equal(policyWrites, 1)
    assert.equal(singleSession, true)
    assert.equal(await policySwitch.getAttribute('aria-checked'), 'true')
    assert.equal(await page.locator('.security-policy-form').count(), 0)
    for (const route of ['/admin/users', '/admin/sessions', '/account/security']) {
      await page.goto(base + route)
      for (const width of [390, 320]) {
        await page.setViewportSize({ width, height: 900 })
        assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1), true, `${route} at ${width}px must fit horizontally`)
      }
    }
    assert.deepEqual(errors, [])
    console.log('PASS: account/session failed-page recovery; explicit filters; retained/cancelled login-policy draft; confirmation lock and one policy write; six mobile layout checks; no page errors.')
  } finally {
    await browser.close()
  }
})().catch(error => { console.error(error); process.exitCode = 1 })
