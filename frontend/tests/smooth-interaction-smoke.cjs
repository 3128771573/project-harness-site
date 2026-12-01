// Production build in an owned browser; API responses are isolated fixtures.
const { chromium } = require('playwright-core')
const assert = require('node:assert/strict')
const fs = require('node:fs'), path = require('node:path')
const base = process.env.HARNESS_PREVIEW_URL || 'http://127.0.0.1:5174'
const out = path.resolve(__dirname, '../.test-artifacts/smooth-interaction')
fs.mkdirSync(out, { recursive: true })
const checks = [], errors = [], metrics = {}
const check = (name, value) => { assert.ok(value, name); checks.push(name); console.log('PASS', name) }
async function fixture(context) {
  await context.route('**/api/v1/**', route => {
    const url = route.request().url()
    const json = url.includes('/content/projects') ? { items: [], total: 0, page: 1, page_size: 9 } : {
      site_name: 'Harness', site_description: '个人项目与交互创作', blocked: false,
      items: [], server_time: new Date().toISOString(), contact_email: 'owner@example.com',
      github_url: 'https://github.com/3128771573', log_retention: { page_enabled: false, page_days: 30, security_days: 200, login_days: 365, audit_days: 365 },
    }
    return route.fulfill({ json })
  })
  await context.addInitScript(() => {
    const raf = requestAnimationFrame.bind(window), caf = cancelAnimationFrame.bind(window)
    window.__frames = new Set()
    window.requestAnimationFrame = cb => { let id = raf(time => { __frames.delete(id); cb(time) }); __frames.add(id); return id }
    window.cancelAnimationFrame = id => { __frames.delete(id); caf(id) }
  })
}
async function settle(page) { await page.evaluate(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))) }
async function stableInput(page) {
  const input = page.locator('#home-command')
  await input.scrollIntoViewIfNeeded(); await settle(page)
  const before = (await input.boundingBox()).y
  await input.fill('par'); await settle(page)
  const delta = (await input.boundingBox()).y - before
  await input.fill(''); await settle(page)
  return delta
}
;(async () => {
  const browser = await chromium.launch({ executablePath: process.env.HARNESS_BROWSER_PATH || 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', headless: true })
  try {
    const context = await browser.newContext({ viewport: { width: 1440, height: 1000 } })
    await fixture(context)
    const page = await context.newPage(); page.on('pageerror', e => errors.push(e.message))
    await page.goto(base); await page.locator('.home-particles[data-state="running"]').waitFor()
    await page.waitForFunction(() => document.querySelector('.terminal-boot pre')?.textContent.includes('欢迎使用终端。输入 help 查看命令。'))
    metrics.pointer = await page.evaluate(async () => {
      const host = document.querySelector('.landing-hero'), original = host.getBoundingClientRect.bind(host), box = original()
      let reads = 0; host.getBoundingClientRect = () => { reads++; return original() }
      for (let i = 0; i < 500; i++) host.dispatchEvent(new PointerEvent('pointermove', { pointerType: 'mouse', clientX: box.x + 100 + i % 500, clientY: box.y + 120, bubbles: true }))
      const syncReads = reads; await new Promise(r => setTimeout(r, 120))
      host.getBoundingClientRect = original
      return { events: 500, syncReads, totalReads: reads }
    })
    check('Pointer burst does not synchronously read hero layout', metrics.pointer.syncReads === 0)
    check('Spotlight moves its own gradient layer', await page.locator('.hero-spotlight').evaluate(el => el.style.getPropertyValue('--spot-x').endsWith('px') && getComputedStyle(el).transform !== 'none'))
    metrics.inputShift = await stableInput(page)
    check('Desktop command suggestions do not move the input', Math.abs(metrics.inputShift) < 1)
    await page.locator('#home-command').fill('help')
    const count = await page.locator('.terminal-entry').count()
    await page.locator('#home-command').evaluate(el => {
      el.dispatchEvent(new CompositionEvent('compositionstart', { bubbles: true }))
      el.form.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }))
    })
    check('IME composition cannot accidentally execute a command', await page.locator('.terminal-entry').count() === count)
    await page.locator('#home-command').evaluate(el => el.dispatchEvent(new CompositionEvent('compositionend', { bubbles: true })))
    await page.locator('#home-command').fill('')
    await page.keyboard.press('Control+k'); await page.getByRole('combobox').waitFor()
    const scrollBefore = await page.evaluate(() => scrollY)
    for (let i = 0; i < 8; i++) await page.keyboard.press('ArrowDown')
    check('Palette keyboard scrolling keeps the page stationary', Math.abs(await page.evaluate(() => scrollY) - scrollBefore) < 1)
    await page.mouse.move(4, 800); await page.mouse.wheel(0, 500); await page.waitForTimeout(120)
    check('Palette backdrop blocks background scrolling', Math.abs(await page.evaluate(() => scrollY) - scrollBefore) < 1)
    await page.getByRole('combobox').fill('终端'); await page.keyboard.press('Enter')
    check('Palette terminal action restores input focus', await page.locator('#home-command').evaluate(el => document.activeElement === el))
    await page.keyboard.press('Control+k'); await page.getByRole('dialog').waitFor(); await page.mouse.click(4, 4)
    check('Palette backdrop closes without leaving an overlay', await page.getByRole('dialog').count() === 0)
    check('Closing palette restores native page scrolling', await page.evaluate(() => document.documentElement.style.overflow !== 'hidden'))
    await page.getByRole('radio', { name: '跟随系统', exact: true }).click()
    await page.emulateMedia({ colorScheme: 'dark' }); await page.waitForFunction(() => document.documentElement.dataset.theme === 'dark')
    await page.emulateMedia({ colorScheme: 'light' }); await page.waitForFunction(() => document.documentElement.dataset.theme === 'light')
    check('System theme follows changes while the page is open', true)
    await page.getByRole('radio', { name: '深色', exact: true }).click()
    await page.emulateMedia({ colorScheme: 'dark' }); await page.emulateMedia({ colorScheme: 'light' })
    check('Explicit theme remains stable across system changes', await page.locator('html').getAttribute('data-theme') === 'dark')
    await page.evaluate(() => scrollTo({ top: 1200, behavior: 'instant' })); await settle(page)
    metrics.beforeNavigation = await page.evaluate(() => scrollY)
    await page.locator('.nav-links a[href="/docs"]').click(); await page.waitForURL('**/docs'); await settle(page)
    metrics.routeScroll = await page.evaluate(() => scrollY)
    check('Cross-page navigation starts at the top immediately', metrics.routeScroll === 0)
    await page.goBack(); await page.locator('.landing-page').waitFor(); await settle(page)
    await page.waitForFunction(y => Math.abs(scrollY - y) < 2, metrics.beforeNavigation, { timeout: 1000 })
    metrics.backScroll = await page.evaluate(() => scrollY)
    check('Back navigation restores reading position immediately', Math.abs(metrics.backScroll - metrics.beforeNavigation) < 2)
    await page.locator('.home-particles[data-state="paused"]').waitFor(); await page.waitForTimeout(150)
    check('Offscreen homepage work is paused', await page.evaluate(() => __frames.size) === 0)
    await page.evaluate(() => scrollTo({ top: 0, behavior: 'instant' })); await page.locator('.home-particles[data-state="running"]').waitFor()
    await page.waitForFunction(() => document.querySelector('.terminal-boot pre')?.textContent.includes('欢迎使用终端。输入 help 查看命令。'))
    await page.screenshot({ path: path.join(out, 'desktop-dark.png'), fullPage: true })
    await page.getByRole('radio', { name: '浅色', exact: true }).click(); await page.waitForTimeout(250)
    await page.screenshot({ path: path.join(out, 'desktop-light.png'), fullPage: true })
    for (const width of [320, 390, 601, 768, 850, 1024]) {
      const mobile = await browser.newContext({ viewport: { width, height: 844 }, hasTouch: true, isMobile: width < 600 })
      await fixture(mobile); const p = await mobile.newPage(); p.on('pageerror', e => errors.push(e.message)); await p.goto(base)
      await p.locator('.landing-hero').waitFor(); await settle(p)
      check(`No page or navigation overflow at ${width}px`, await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth && [...document.querySelectorAll('.nav-links a')].every(a => a.getBoundingClientRect().right <= innerWidth)))
      check(`Navigation stays compact at ${width}px`, await p.locator('.site-nav').evaluate(el => el.getBoundingClientRect().height < 160))
      check(`Brand mark remains visible at ${width}px`, await p.locator('.site-nav .brand-logo').evaluate(el => el.getBoundingClientRect().height > 0))
      const shift = await stableInput(p); check(`Suggestion input is stable at ${width}px`, Math.abs(shift) < 1)
      if (width === 390) {
        check('Phone terminal input prevents focus zoom', await p.locator('#home-command').evaluate(el => parseFloat(getComputedStyle(el).fontSize) >= 16))
        check('Theme controls have 44px touch targets', await p.locator('.ts-option').evaluateAll(els => els.every(el => el.getBoundingClientRect().height >= 44 && el.getBoundingClientRect().width >= 44)))
        await p.keyboard.press('Control+k'); await p.getByRole('dialog').waitFor()
        check('Phone palette input prevents focus zoom', await p.getByRole('combobox').evaluate(el => parseFloat(getComputedStyle(el).fontSize) >= 16))
        await p.screenshot({ path: path.join(out, 'phone-menu.png') }); await p.keyboard.press('Escape')
        await p.locator('.home-terminal').scrollIntoViewIfNeeded()
        await p.waitForFunction(() => document.querySelector('.terminal-boot pre')?.textContent.includes('欢迎使用终端。输入 help 查看命令。'))
        await p.evaluate(() => scrollTo({ top: 0, behavior: 'instant' })); await p.screenshot({ path: path.join(out, 'phone.png'), fullPage: true })
      }
      if (width === 320 || width === 601) {
        await p.locator('.nav-links a[href="/docs"]').click(); await p.waitForURL('**/docs'); await settle(p)
        check(`Public navigation stays compact at ${width}px`, await p.locator('.site-nav').evaluate(el => el.getBoundingClientRect().height < 160) && await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
      }
      await mobile.close()
    }
    const quiet = await browser.newContext({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true, reducedMotion: 'reduce' })
    await fixture(quiet); const q = await quiet.newPage(); await q.goto(base); await q.locator('.home-particles[data-state="static"]').waitFor(); await q.waitForTimeout(150)
    check('Reduced motion schedules no animation frames', await q.evaluate(() => __frames.size) === 0)
    await q.locator('.hero-actions').getByRole('button', { name: '浏览内容', exact: true }).click(); await settle(q)
    check('Reduced-motion exploration remains usable', await q.evaluate(() => document.activeElement.id === 'explore-heading' && scrollY > 0))
    await quiet.close()
    const low = await browser.newContext({ viewport: { width: 1280, height: 900 }, deviceScaleFactor: 3 })
    await fixture(low)
    await low.addInitScript(() => { Object.defineProperty(navigator, 'hardwareConcurrency', { get: () => 2 }); Object.defineProperty(navigator, 'deviceMemory', { get: () => 2 }); Object.defineProperty(navigator, 'connection', { get: () => ({ saveData: true }) }) })
    const l = await low.newPage(); await l.goto(base); await l.locator('.home-particles[data-state="running"]').waitFor()
    check('Low-resource screens cap the particle backing resolution', await l.locator('.home-particles').evaluate(el => el.width <= Math.ceil(el.getBoundingClientRect().width * 1.25)))
    const host = await l.locator('.landing-hero').boundingBox(); await l.mouse.move(host.x + 150, host.y + 160)
    check('Save-data mode skips the moving spotlight', await l.locator('.landing-hero').evaluate(el => el.style.getPropertyValue('--spot-opacity') !== '1'))
    await low.close()
    // Simulate a genuinely slow lazy-loaded chunk, then a failed one.
    const slow = await browser.newContext({ viewport: { width: 1280, height: 900 } }); await fixture(slow)
    await slow.route('**/assets/ProjectsView-*.js', async r => { await new Promise(resolve => setTimeout(resolve, 650)); await r.continue() })
    const s = await slow.newPage(); await s.goto(base); await s.locator('.landing-page').waitFor()
    await s.locator('.nav-links a[href="/projects"]').click(); await s.getByRole('status', { name: '正在打开页面' }).waitFor()
    check('Slow navigation displays nonblocking feedback', await s.locator('.landing-page').isVisible() && await s.locator('.navigation-progress').evaluate(el => getComputedStyle(el).pointerEvents === 'none'))
    await s.waitForURL('**/projects'); await s.locator('.navigation-progress').waitFor({ state: 'detached' })
    check('Navigation feedback clears after success', true)
    await slow.close()
    const cancel = await browser.newContext(); await fixture(cancel)
    let releaseChunk
    const heldChunk = new Promise(resolve => { releaseChunk = resolve })
    await cancel.route('**/assets/ProjectsView-*.js', async r => { await heldChunk; await r.abort('failed') })
    const c = await cancel.newPage(); await c.goto(base); await c.locator('.landing-page').waitFor()
    await c.locator('.nav-links a[href="/projects"]').click(); await c.locator('.navigation-progress').waitFor()
    await c.locator('.nav-links a[href="/"]').click(); await c.locator('.navigation-progress').waitFor({ state: 'detached', timeout: 1000 })
    check('Selecting the current page cancels pending feedback', true)
    releaseChunk(); await c.waitForTimeout(200)
    check('An obsolete chunk failure cannot overwrite the current page', await c.locator('.navigation-error').count() === 0 && await c.locator('.landing-page').isVisible())
    await cancel.close()
    const fail = await browser.newContext(); await fixture(fail)
    await fail.route('**/assets/ProjectsView-*.js', r => r.abort('failed'))
    const f = await fail.newPage(); await f.goto(base); await f.locator('.landing-page').waitFor()
    await f.locator('.nav-links a[href="/projects"]').click(); await f.locator('.navigation-error').waitFor()
    check('Chunk failure offers retry while keeping current content usable', await f.locator('.landing-page').isVisible() && await f.getByRole('button', { name: '重新加载', exact: true }).isVisible())
    await f.getByRole('button', { name: '关闭加载提示' }).click(); check('Failure feedback can be dismissed', await f.locator('.navigation-error').count() === 0)
    await fail.close()
    check('No browser errors on working pages', errors.length === 0)
    fs.writeFileSync(path.join(out, 'results.json'), JSON.stringify({ checks, metrics, errors }, null, 2))
    console.log(JSON.stringify({ passed: checks.length, metrics }))
  } finally { await browser.close() }
})().catch(e => { console.error(e); process.exitCode = 1 })
