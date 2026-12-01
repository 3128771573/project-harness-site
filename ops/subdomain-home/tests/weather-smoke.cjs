const { chromium } = require('playwright-core');
const http = require('http');
const fs = require('fs');
const path = require('path');
const assert = require('assert');
const root = path.resolve(__dirname, '..');
const server = http.createServer((req, res) => {
  const file = path.join(root, decodeURIComponent(new URL(req.url, 'http://localhost').pathname === '/' ? '/index.html' : new URL(req.url, 'http://localhost').pathname));
  if (!file.startsWith(root + path.sep)) { res.writeHead(403).end(); return; }
  fs.readFile(file, (err, data) => {
    if (err) { res.writeHead(404).end(); return; }
    const type = { '.html': 'text/html', '.css': 'text/css', '.js': 'application/javascript' }[path.extname(file)] || 'text/plain';
    res.writeHead(200, { 'Content-Type': type }); res.end(data);
  });
});
const forecast = { current: { time:'2026-10-28T12:00', temperature_2m:22, apparent_temperature:21, weather_code:0, is_day:1, cloud_cover:10, surface_pressure:1010, precipitation:0 }, hourly:{time:['2026-10-28T12:00'],visibility:[10000],uv_index:[3]}, daily:{time:['2026-10-28'], temperature_2m_max:[25],temperature_2m_min:[16],weather_code:[0]} };
(async () => {
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  const browser = await chromium.launch({headless:true, executablePath:process.env.HARNESS_BROWSER_PATH || 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'});
  try {
    for (const width of [320, 390, 1440]) {
      const context = await browser.newContext({viewport:{width,height:844}, colorScheme: width === 390 ? 'light' : 'dark', reducedMotion:'reduce'});
      const page = await context.newPage();
      let forecastCount = 0, fallbackCount = 0;
      const errors = [];
      page.on('pageerror', e => errors.push(e.message));
      await page.route('**/*', async route => {
        const url = route.request().url();
        if (url.startsWith('http://127.0.0.1:')) {
          if (url.includes('/api/stats')) return route.fulfill({json:{views:0,visits:0,visitors:0}});
          return route.continue();
        }
        const json = data => route.fulfill({json:data}).catch(() => {});
        if (url.startsWith('https://myip.ipip.net/')) { await new Promise(r => setTimeout(r, 2500)); return json({ret:'ok',data:{location:['中国','江苏','南京']}}); }
        if (url.startsWith('https://ipwho.is/')) { fallbackCount++; return json({success:true,country:'中国',country_code:'CN',region:'江苏',city:'南京',latitude:32.06,longitude:118.78}); }
        if (url.startsWith('https://geocoding-api.open-meteo.com/')) return json({results:[{name:'上海',admin1:'上海市',country:'中国',country_code:'CN',latitude:31.23,longitude:121.47}]});
        if (url.startsWith('https://api.ip.sb/')) return route.abort().catch(() => {});
        if (url.startsWith('https://api.open-meteo.com/')) { forecastCount++; if (forecastCount > 1 && !url.includes('latitude=31.230')) return route.abort(); return json(forecast); }
        if (url.startsWith('https://air-quality-api.open-meteo.com/')) { await new Promise(r => setTimeout(r, 2500)); return json({current:{us_aqi:35,pm2_5:8}}); }
        return route.abort().catch(() => {});
      });
      await page.goto(`http://127.0.0.1:${server.address().port}/`,{waitUntil:'domcontentloaded'});
      await page.locator('#wxDegC').getByText('22').waitFor({timeout:2000});
      assert(fallbackCount === 1, 'slow primary must start a backup');
      assert((await page.locator('#wxAqiC').innerText()) === '--', 'forecast should render before slow air quality');
      await page.locator('#wxToggle').click();
      await page.locator('#wxAqiC').getByText('AQI 35').waitFor({timeout:4000});
      await page.locator('#welcomeTestBtn').click();
      await page.locator('#welcomeHello').getByText('中国江苏省南京市').waitFor();
      assert((await page.locator('#wxTemp').innerText()).includes('22'));
      await page.locator('#wxRefresh').click();
      await page.getByText('晴 · 体感 21° · 更新失败').waitFor();
      assert((await page.locator('#wxDegC').innerText()).includes('22'), 'failed refresh should preserve weather');
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true, 'no horizontal overflow');
      assert.equal(await page.evaluate(() => window.PH_QUOTES.length), 80);
      const firstQuote = await page.locator('#qText').innerText();
      await page.locator('#qNext').click();
      assert.notEqual(await page.locator('#qText').innerText(), firstQuote, 'next quote should change');
      await page.locator('#qPrev').click();
      assert.equal(await page.locator('#qText').innerText(), firstQuote, 'previous returns to last quote');
      assert(await page.locator('#qPrev').isDisabled());
      await page.locator('#wxCityToggle').click();
      await page.locator('#wxCityInput').fill('上海');
      await page.locator('#wxCityForm button').click();
      await page.locator('#wxCityResults button').first().click();
      await page.locator('#wxPlaceC').getByText('上海市').waitFor();
      await page.locator('#wxDegC').getByText('22').waitFor();
      assert.equal(await page.locator('#welcomeHello').innerText(), '你好，来自中国上海市的朋友');
      assert((await page.locator('#wxLocationNote').innerText()).includes('已设置城市'));
      if (width === 390) {
        fs.mkdirSync(path.resolve(root,'../../.deploy-work/weather-polish'),{recursive:true});
        await page.locator('#wxToggle').click();
        await page.locator('#weatherCard').screenshot({path:path.resolve(root,'../../.deploy-work/weather-polish/card.png')});
        await page.locator('#welcomeTestBtn').click();
        await page.locator('#welcome').screenshot({path:path.resolve(root,'../../.deploy-work/weather-polish/welcome.png')});
      }
      assert.deepEqual(errors, []);
      await context.close();
      console.log(`PASS ${width}px: hedged location, forecast, air quality, popup, failed refresh`);
    }
    const context = await browser.newContext();
    const page = await context.newPage();
    await page.route('**/*', route => route.request().url().startsWith('http://127.0.0.1:') ? (route.request().url().includes('/api/stats') ? route.fulfill({json:{views:0,visits:0,visitors:0}}) : route.continue()) : route.abort());
    await page.goto(`http://127.0.0.1:${server.address().port}/`);
    await page.getByText('定位暂不可用').waitFor({timeout:4000});
    await page.getByText('天气暂不可用').first().waitFor();
    await page.locator('#welcomeHello').getByText('远方').waitFor();
    console.log('PASS location failure fallback');
    await context.close();
    const geoContext = await browser.newContext();
    const geoPage = await geoContext.newPage();
    let correctCoordinates = false;
    await geoPage.route('**/*', async route => {
      const url = route.request().url();
      if (url.startsWith('http://127.0.0.1:')) return url.includes('/api/stats') ? route.fulfill({json:{}}) : route.continue();
      if (url.startsWith('https://myip.ipip.net/')) return route.fulfill({json:{ret:'ok',data:{location:['中国','江苏','南京']}}});
      if (url.startsWith('https://geocoding-api.open-meteo.com/')) {
        assert(url.includes('countryCode=CN'));
        return route.fulfill({json:{results:[
          {name:'南京',admin1:'其他省',country_code:'CN',latitude:20,longitude:110},
          {name:'南京',admin1:'江苏省',country_code:'CN',latitude:32.06,longitude:118.78}
        ]}});
      }
      if (url.startsWith('https://api.open-meteo.com/')) {
        correctCoordinates = url.includes('latitude=32.060') && url.includes('longitude=118.780');
        return route.fulfill({json:forecast});
      }
      return route.abort();
    });
    await geoPage.goto(`http://127.0.0.1:${server.address().port}/`);
    await geoPage.locator('#wxDegC').getByText('22').waitFor();
    assert(correctCoordinates, 'same-name city must match province');
    await geoContext.close();
    console.log('PASS country/province matching');
  } finally { await browser.close(); server.close(); }
})().catch(err => { console.error(err); server.close(); process.exitCode = 1; });
