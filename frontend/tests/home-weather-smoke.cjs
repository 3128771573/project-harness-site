// Synthetic IP and weather fixtures only. Any device positioning call fails the test.
const {chromium}=require('playwright-core'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path')
const base=process.env.HARNESS_PREVIEW_URL||'http://127.0.0.1:5174',out=path.resolve(__dirname,'../.test-artifacts/home-weather');fs.mkdirSync(out,{recursive:true})
const forecast={current:{time:'2026-10-29T15:00',temperature_2m:0,apparent_temperature:-2,weather_code:45,is_day:1,cloud_cover:97,surface_pressure:1017,precipitation:.2,relative_humidity_2m:77},hourly:{time:['2026-10-29T14:00','2026-10-29T15:00'],visibility:[12000,3400],uv_index:[4,0]},daily:{time:['2026-10-29','2026-10-30','2026-10-31'],temperature_2m_max:[0,20,24],temperature_2m_min:[-5,12,15],weather_code:[45,61,0]}}
const air={current:{us_aqi:70,pm2_5:45,pm10:61,ozone:48,nitrogen_dioxide:29,sulphur_dioxide:0}}
;(async()=>{
 const browser=await chromium.launch({executablePath:process.env.HARNESS_BROWSER_PATH,headless:true}),checks=[],errors=[]
 const check=(name,value)=>{assert(value,name);checks.push(name);console.log('PASS',name)}
 async function fixture(options={}){
  const context=await browser.newContext({viewport:{width:1440,height:900}}),calls=[],pendingAir=[]
  await context.addInitScript(()=>{window.__gpsCalls=0;for(const method of ['getCurrentPosition','watchPosition'])Object.defineProperty(navigator.geolocation,method,{value:()=>{window.__gpsCalls++;throw Error('Device position must never be requested')}})})
  await context.route('**/*',r=>{
   const u=new URL(r.request().url());calls.push({url:u,headers:r.request().headers()})
   if(u.origin===base)return u.pathname.startsWith('/api/v1/')?r.fulfill({json:{site_name:'Harness',public_interactions_enabled:false,blocked:false,items:[],total:0}}):r.continue()
   if(u.hostname==='ipwho.is')return options.noIP?r.abort():undefined // Hold the primary; secondary must run without waiting for it.
   if(u.hostname==='api.ip.sb')return options.noIP?r.abort():r.fulfill({json:{country:'中国',region:'江苏省',city:'南京市',district:'江宁区',latitude:32.061231,longitude:118.796789}})
   if(u.hostname==='api.open-meteo.com')return options.weatherFail?r.abort():r.fulfill({json:forecast})
   if(u.hostname==='air-quality-api.open-meteo.com'){if(options.airFail)return r.abort();if(options.holdAir){pendingAir.push(r);return}return r.fulfill({json:air})}
   if(u.hostname==='geocoding-api.open-meteo.com')return options.searchFail?r.abort():r.fulfill({json:{results:options.emptyCities?[]:[{id:1,name:'苏州市',country:'中国',admin1:'江苏省',latitude:31.30012,longitude:120.60017}]}})
   return r.abort()
  })
  const page=await context.newPage();page.on('pageerror',e=>errors.push(e.message));await page.goto(base);await page.locator('.home-welcome').waitFor();await page.locator('.home-welcome').hover()
  return {context,page,calls,pendingAir,options}
 }
 try{
  const f=await fixture({holdAir:true}),p=f.page
  await p.locator('.welcome-location').filter({hasText:'江宁区'}).waitFor()
  check('Secondary IP source starts while primary is pending',f.calls.some(c=>c.url.hostname==='ipwho.is')&&f.calls.some(c=>c.url.hostname==='api.ip.sb'))
  check('Greeting uses only supplied district',(await p.locator('.welcome-hello').innerText()).includes('中国江苏省南京市江宁区'))
  check('Welcome is a compact two-line greeting',await p.locator('.home-welcome .welcome-weather,.home-welcome .welcome-device,.welcome-locate').count()===0)
  check('Weather is a separate bottom card',await p.locator('.home-weather-section .home-weather').count()===1)
  check('Offscreen forecast is not fetched',!f.calls.some(c=>c.url.hostname==='api.open-meteo.com'))
  await p.locator('.home-weather').scrollIntoViewIfNeeded();await p.locator('.weather-now strong').waitFor()
  check('Forecast renders without waiting for air quality',f.pendingAir.length===1&&await p.locator('.weather-now strong').innerText()==='0°')
  check('Forecast handles zero and negative temperatures',(await p.locator('.weather-extremes').innerText()).includes('0°')&&(await p.locator('.weather-extremes').innerText()).includes('-5°'))
  check('Three forecast days are displayed',await p.locator('.weather-days>div').count()===3)
  await p.getByRole('button',{name:'展开详情',exact:true}).click()
  check('Hourly details use the forecast location hour',(await p.locator('.weather-details').innerText()).includes('3.4 km')&&(await p.locator('.weather-details').innerText()).includes('指数 0'))
  await f.pendingAir[0].fulfill({json:air});await p.getByText('AQI 70',{exact:false}).waitFor()
  check('Air quality is labelled with its actual scale',(await p.locator('.weather-data-note').innerText()).includes('美标 AQI')&&(await p.locator('.weather-details').innerText()).includes('中等'))
  check('Zero pollutant readings are preserved',(await p.locator('.weather-pollutants').innerText()).includes('SO₂ 0'))
  check('External calls omit credentials and source',f.calls.filter(c=>c.url.origin!==base).every(c=>!c.headers.authorization&&!c.headers.cookie&&!c.headers.referer))
  const weatherCall=f.calls.find(c=>c.url.hostname==='api.open-meteo.com')
  check('Weather uses rounded IP coordinates',weatherCall.url.searchParams.get('latitude')==='32.06'&&weatherCall.url.searchParams.get('longitude')==='118.80')
  for(const theme of ['light','dark'])for(const width of [320,390,1440]){
   await p.setViewportSize({width,height:900});await p.getByRole('radio',{name:theme==='light'?'浅色':'深色',exact:true}).click();await p.waitForFunction(()=>!document.documentElement.classList.contains('theme-transition'));await p.locator('.home-weather').scrollIntoViewIfNeeded()
   check('Expanded weather fits '+width+' '+theme,await p.locator('.home-weather').evaluate(el=>{const r=el.getBoundingClientRect();return r.left>=0&&r.right<=innerWidth+1&&el.scrollWidth<=el.clientWidth+1&&document.documentElement.scrollWidth<=innerWidth+1}))
   await p.screenshot({path:path.join(out,`${width}-${theme}.png`)})
  }
  await p.setViewportSize({width:390,height:1300});await p.keyboard.press('Escape');await p.locator('.home-weather').evaluate(el=>window.scrollTo({top:el.getBoundingClientRect().top+scrollY-120,behavior:'instant'}));await p.waitForTimeout(200);await p.screenshot({path:path.join(out,'390-dark-full-card.png')})
  const ipCalls=f.calls.filter(c=>['ipwho.is','api.ip.sb'].includes(c.url.hostname)).length
  await p.getByRole('button',{name:'访客问候',exact:true}).click()
  check('Reopening shares the existing IP result',f.calls.filter(c=>['ipwho.is','api.ip.sb'].includes(c.url.hostname)).length===ipCalls)
  await p.getByRole('button',{name:'关闭问候',exact:true}).click()
  await p.getByRole('button',{name:'切换城市',exact:true}).click();await p.getByLabel('城市或区县名称').fill('苏州');await p.getByRole('button',{name:'搜索',exact:true}).click();await p.locator('.weather-city-results button').click();await p.locator('.weather-place h3').filter({hasText:'苏州市'}).waitFor();await p.locator('.weather-now strong').waitFor()
  check('City can be corrected without GPS',(await p.locator('.weather-location-note').innerText()).includes('已选城市')&&await p.evaluate(()=>window.__gpsCalls===0))
  await p.getByRole('button',{name:'访客问候',exact:true}).click()
  check('Manual weather city does not alter IP greeting',(await p.locator('.welcome-location').innerText()).includes('江宁区'))
  await p.getByRole('button',{name:'关闭问候',exact:true}).click()
  check('City choice is not persisted',await p.evaluate(()=>[localStorage,sessionStorage].every(s=>Object.keys(s).every(k=>!s.getItem(k).includes('苏州')&&!s.getItem(k).includes('江宁')))))
  f.options.weatherFail=true;await p.getByRole('button',{name:'刷新天气',exact:true}).click();await p.getByText('刷新失败，保留上次天气。',{exact:true}).waitFor()
  check('Failed refresh preserves prior weather and time',await p.locator('.weather-now strong').count()===1&&!(await p.locator('.weather-footer').innerText()).includes('尚未更新'))
  check('No device or reverse geocoder request occurred',await p.evaluate(()=>window.__gpsCalls===0)&&!f.calls.some(c=>c.url.hostname.includes('bigdatacloud')))
  await p.getByRole('link',{name:'网站说明',exact:true}).first().click();await p.waitForURL('**/docs')
  check('Leaving removes both cards and reserved spacing',await p.locator('.home-weather,.home-welcome').count()===0&&await p.evaluate(()=>!document.documentElement.style.getPropertyValue('--home-welcome-offset')))
  await p.getByRole('link',{name:'首页',exact:true}).first().click();await p.locator('.landing-page').waitFor()
  check('IP memory cache avoids requery on return',f.calls.filter(c=>['ipwho.is','api.ip.sb'].includes(c.url.hostname)).length===ipCalls)
  await f.context.close()
  for(const options of [{noIP:true},{airFail:true},{weatherFail:true}]){
   const g=await fixture(options);await g.page.locator('.home-weather').scrollIntoViewIfNeeded()
   if(options.noIP){await g.page.getByText('未能确认城市，请切换城市或重新加载。',{exact:true}).waitFor();check('IP failure offers manual city correction',await g.page.getByRole('button',{name:'切换城市',exact:true}).count()===1);await g.page.getByRole('button',{name:'切换城市',exact:true}).click();await g.page.getByLabel('城市或区县名称').fill('苏州');await g.page.getByRole('button',{name:'搜索',exact:true}).click();await g.page.locator('.weather-city-results button').click();await g.page.locator('.weather-now strong').waitFor();check('Manual weather works when IP providers fail',true)}
   if(options.airFail){await g.page.locator('.weather-now strong').waitFor();await g.page.getByRole('button',{name:'展开详情',exact:true}).click();await g.page.getByText('空气质量暂不可用，天气仍可查看。',{exact:true}).waitFor();check('Air failure does not hide forecast',true)}
   if(options.weatherFail){await g.page.getByText('天气暂不可用，请稍后重试或切换城市。',{exact:true}).waitFor();check('Weather failure is explicit',await g.page.locator('.weather-now strong').count()===0)}
   check('No device permission in failure flow',await g.page.evaluate(()=>window.__gpsCalls===0));await g.context.close()
  }
  check('No runtime exceptions',errors.length===0);fs.writeFileSync(path.join(out,'results.json'),JSON.stringify({checks,errors},null,2));console.log('Completed '+checks.length+' home weather checks')
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
