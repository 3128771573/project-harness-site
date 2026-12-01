const { chromium } = require('playwright-core')
const assert = require('node:assert/strict')
const fs = require('node:fs')

const base = process.env.HARNESS_PREVIEW_URL || 'http://127.0.0.1:5177'
assert(['localhost', '127.0.0.1'].includes(new URL(base).hostname))

const collection = 'ops/code-library-examples/creative-20261111'
const previews = '.deploy-work/creative-20261111/collection.json'
const images = fs.existsSync(previews) ? new Map(JSON.parse(fs.readFileSync(previews, 'utf8')).flatMap(entry =>
  entry.content.images.map(image => [image.id, Buffer.from(image.data, 'base64')])
)) : new Map()
const projects = ['python-generative-posters', 'pathfinding-lab', 'pocket-pixel', 'aurora-flow'].map((slug, index) => {
  const entry = JSON.parse(fs.readFileSync(`${collection}/${slug}/entry.json`, 'utf8'))
  return { ...entry.content, id: slug, slug, category: entry.category, latest: 1, updated_at: `2026-11-${19 - index}T00:00:00Z` }
})

async function fixture(browser, { width, theme, enabled = true, failsInitially = false }) {
  const context = await browser.newContext({ viewport: { width, height: 920 }, isMobile: width < 600, hasTouch: width < 600, acceptDownloads: true })
  await context.addInitScript(theme => {
    localStorage.setItem('harness-theme', JSON.stringify({ theme }))
    localStorage.setItem('harness-page-analytics', 'denied')
    sessionStorage.setItem('harness-visitor-welcomed', '1')
  }, theme)
  const page = await context.newPage()
  const errors = []
  let catalogReads = 0
  page.on('pageerror', error => errors.push(error.message))
  await page.route(/^https:\/\//, route => route.abort())
  await page.route('**/api/v1/**', route => {
    const url = new URL(route.request().url())
    if (url.pathname.endsWith('/code/catalog')) {
      catalogReads++
      if (failsInitially && catalogReads === 1) return route.fulfill({ status: 503, json: { detail: 'unavailable' } })
      return route.fulfill({ json: { items: projects, categories: projects.map(item => item.category) } })
    }
    const previewId = url.pathname.match(/\/images\/([^/]+)$/)?.[1]
    if (previewId) return images.has(previewId)
      ? route.fulfill({ contentType: 'image/webp', body: images.get(previewId) })
      : route.fulfill({ status: 404 })
    const project = projects.find(item => url.pathname.endsWith('/code/entries/' + item.slug))
    if (project) return route.fulfill({ json: {
      ...project,
      version: Number(url.searchParams.get('v')) || 1,
      latest: 2,
      versions: [{ number: 2 }, { number: 1 }],
      files: [{ path: 'app.js', content: 'const project = 1' }],
      images: [],
    } })
    return route.fulfill({ json: { blocked: false, site_name: 'Harness', public_interactions_enabled: enabled, items: [] } })
  })
  return { context, page, errors }
}

;(async () => {
  const browser = await chromium.launch({ executablePath: 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', headless: true })
  const output = 'frontend/.test-artifacts/recent-projects'
  fs.mkdirSync(output, { recursive: true })
  try {
    for (const [width, theme, slug] of [[1440, 'dark', 'pathfinding-lab'], [390, 'light', 'pocket-pixel']]) {
      const { context, page, errors } = await fixture(browser, { width, theme })
      await page.goto(base)
      await page.getByRole('link', { name: '最近更新', exact: true }).click()
      await page.locator('.recent-card').first().waitFor()
      assert.deepEqual(await page.locator('.recent-card h3').allTextContents(), projects.slice(0, 3).map(item => item.title))
      if (images.size) await page.waitForFunction(() => [...document.querySelectorAll('.recent-card img')].filter(image => image.complete && image.naturalWidth).length === 3)
      assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
      await page.locator('#recent-projects').screenshot({ path: `${output}/home-${width}.png` })

      await page.locator(`.recent-project-link[href="/code/${slug}"]`).click()
      const play = page.getByRole('link', { name: '在线试玩', exact: true })
      const version = page.getByRole('combobox', { name: '发布版本' })
      await play.waitFor()
      await version.selectOption('2')
      await play.waitFor({ state: 'hidden' })
      await version.selectOption('1')
      await play.click()
      await page.locator('#canvas').waitFor()
      assert.equal(new URL(page.url()).pathname, `/play/${slug}-v1/index.html`)

      if (slug === 'pathfinding-lab') {
        await page.locator('#speed').fill('40')
        await page.locator('#solve').click()
        await page.getByText(/找到最短路径/).waitFor()
        const distance = await page.locator('#distance').textContent()
        await page.locator('#algorithm').selectOption('bfs')
        await page.locator('#solve').click()
        await page.getByText(/找到最短路径/).waitFor()
        assert.equal(await page.locator('#distance').textContent(), distance)
      } else {
        await page.getByText(/小机器人已就位/).waitFor()
        const savedCells = async () => {
          const download = page.waitForEvent('download')
          await page.locator('#json').click()
          return JSON.parse(fs.readFileSync(await (await download).path(), 'utf8')).cells
        }
        const before = await savedCells()
        assert(before.some(Boolean), 'robot sample should populate the canvas')
        await page.locator('#clear').click()
        assert((await savedCells()).every(cell => cell === null))
        await page.locator('#undo').click()
        assert.deepEqual(await savedCells(), before)
        const download = page.waitForEvent('download')
        await page.locator('#export').click()
        assert.equal((await download).suggestedFilename(), 'pocket-pixel.png')
      }
      assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
      await page.screenshot({ path: `${output}/${slug}-${width}.png`, fullPage: true })
      await page.getByRole('link', { name: /查看 v1 源码/ }).click()
      await play.waitFor()
      assert.deepEqual(errors, [])
      await context.close()
      console.log(`PASS ${width} ${theme}: homepage, version-specific play link, ${slug}, and return to source`)
    }

    const { context, page, errors } = await fixture(browser, { width: 320, theme: 'dark', enabled: false, failsInitially: true })
    await page.goto(base)
    await page.getByRole('link', { name: '最近更新', exact: true }).click()
    await page.getByRole('button', { name: '重试', exact: true }).click()
    await page.locator('.recent-card').first().waitFor()
    assert.equal(await page.locator('.recent-play').count(), 0)
    await page.locator('.recent-project-link[href="/code/pocket-pixel"]').click()
    await page.getByRole('heading', { name: /口袋像素工坊/ }).waitFor()
    assert.equal(await page.getByRole('link', { name: '在线试玩', exact: true }).count(), 0)
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
    assert.deepEqual(errors, [])
    await context.close()
    console.log('PASS 320: retry and disabled interaction links')
  } finally {
    await browser.close()
  }
})().catch(error => { console.error(error); process.exitCode = 1 })
