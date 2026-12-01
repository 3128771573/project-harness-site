/* Platform Harness Sandbox v1.0 — landing behaviour */
(function () {
  'use strict';

  var root = document.documentElement;
  var reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  /* ---------- theme ---------- */
  var themeBtn = document.getElementById('themeBtn');
  var themeIcon = document.getElementById('themeIcon');
  var stored = null;
  try { stored = localStorage.getItem('ph-sandbox-theme'); } catch (e) { stored = null; }
  var initial = stored === 'light' || stored === 'dark'
    ? stored
    : (window.matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark');

  function applyTheme(mode) {
    root.setAttribute('data-theme', mode);
    themeIcon.textContent = mode === 'dark' ? '\u263E' : '\u2600';
    themeBtn.setAttribute('aria-pressed', mode === 'dark' ? 'true' : 'false');
    themeBtn.setAttribute('title', mode === 'dark' ? '切换到浅色' : '切换到深色');
  }
  applyTheme(initial);

  themeBtn.addEventListener('click', function () {
    var next = root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
    applyTheme(next);
    try { localStorage.setItem('ph-sandbox-theme', next); } catch (e) {}
  });

  /* ---------- card tilt + pointer highlight ---------- */
  var cards = [].slice.call(document.querySelectorAll('.card'));
  if (!reduce) {
    cards.forEach(function (card) {
      var raf = 0;
      card.addEventListener('pointermove', function (ev) {
        var rect = card.getBoundingClientRect();
        var px = (ev.clientX - rect.left) / rect.width;
        var py = (ev.clientY - rect.top) / rect.height;
        if (raf) return;
        raf = requestAnimationFrame(function () {
          raf = 0;
          card.style.setProperty('--mx', (px * 100).toFixed(2) + '%');
          card.style.setProperty('--my', (py * 100).toFixed(2) + '%');
          if (card.tagName !== 'A') {
            var ry = (px - 0.5) * 5.2;
            var rx = (0.5 - py) * 4.2;
            card.style.transform = 'perspective(900px) rotateX(' + rx.toFixed(2) + 'deg) rotateY(' + ry.toFixed(2) + 'deg) translateY(-3px)';
          }
        });
      });
      card.addEventListener('pointerleave', function () {
        if (raf) { cancelAnimationFrame(raf); raf = 0; }
        card.style.transform = '';
        card.style.removeProperty('--mx');
        card.style.removeProperty('--my');
      });
    });
  }

  /* ---------- toast ---------- */
  var toast = document.getElementById('toast');
  var toastTimer = 0;
  function showToast(text) {
    toast.innerHTML = '<span class="t-ico">[i]</span><span>' + text + '</span>';
    toast.classList.add('show');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { toast.classList.remove('show'); }, 2400);
  }

  cards.forEach(function (card) {
    if (card.tagName === 'A' || card.hasAttribute('data-tool')) return;
    if (card.id === 'shortCard' || card.querySelector('input, select, textarea, button, form')) return;
    var soon = card.getAttribute('data-soon') || '该模块';
    function poke() {
      showToast(soon + ' 尚未接入，先占个位置 \u00B7 功能后续再加');
    }
    card.addEventListener('click', poke);
    card.addEventListener('keydown', function (ev) {
      if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); poke(); }
    });
  });

  /* ---------- scroll spy ---------- */
  var links = [].slice.call(document.querySelectorAll('.nav a[data-spy]'));
  var byId = {};
  links.forEach(function (a) { byId[a.getAttribute('data-spy')] = a; });
  var sections = links.map(function (a) { return document.getElementById(a.getAttribute('data-spy')); })
    .filter(Boolean);

  function setActive(id) {
    links.forEach(function (a) { a.classList.toggle('on', a.getAttribute('data-spy') === id); });
  }

  if ('IntersectionObserver' in window && sections.length) {
    var visible = {};
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        visible[en.target.id] = en.isIntersecting ? en.intersectionRatio : 0;
      });
      var bestId = '', bestVal = 0;
      Object.keys(visible).forEach(function (id) {
        if (visible[id] > bestVal) { bestVal = visible[id]; bestId = id; }
      });
      if (bestId) setActive(bestId);
    }, { rootMargin: '-20% 0px -55% 0px', threshold: [0, 0.15, 0.4, 0.75, 1] });
    sections.forEach(function (s) { io.observe(s); });
  }

  /* keep the nav label clickable even though hashes are smooth-scrolled natively */
  links.forEach(function (a) {
    a.addEventListener('click', function () { setActive(a.getAttribute('data-spy')); });
  });

  /* ---------- footer year ---------- */
  var yearEl = document.getElementById('year');
  if (yearEl) yearEl.textContent = String(new Date().getFullYear());

  /* ---------- 今日一言（本地语录库，按自然日轮换，零网络请求） ---------- */
  var QUOTES = Array.isArray(window.PH_QUOTES) ? window.PH_QUOTES : [];
  var qCard = document.getElementById('quoteCard');
  var qBody = document.getElementById('qBody');
  var qText = document.getElementById('qText');
  var qTr = document.getElementById('qTr');
  var qBy = document.getElementById('qBy');
  var qTag = document.getElementById('qTag');
  var qDateEl = document.getElementById('qDate');
  var qNext = document.getElementById('qNext');
  var qPrev = document.getElementById('qPrev');
  var QWEEK = ['周日', '周一', '周二', '周三', '周四', '周五', '周六'];
  var quoteIdx = 0;
  var quoteSwapTimer = 0;
  var quoteHistory = [];

  function quoteDayStamp(d) {
    return d.getFullYear() * 10000 + (d.getMonth() + 1) * 100 + d.getDate();
  }
  /* 以 2026-01-01 为起点按自然日取模：同一天进来看到的都是同一句 */
  function quoteDailyIndex(len) {
    var now = new Date();
    var days = Math.floor((Date.UTC(now.getFullYear(), now.getMonth(), now.getDate()) -
      Date.UTC(2026, 0, 1)) / 86400000);
    return ((days % len) + len) % len;
  }
  function paintQuote(i) {
    var q = QUOTES[i];
    if (!q) return;
    quoteIdx = i;
    if (qCard) qCard.setAttribute('data-lang', q.tr ? 'en' : 'zh');
    if (qText) qText.textContent = q.t || '';
    if (qTr) {
      qTr.textContent = q.tr || '';
      qTr.hidden = !q.tr;
    }
    if (qBy) qBy.textContent = (q.a || '佚名') + (q.s ? ' \u00B7 ' + q.s : '');
    if (qTag) {
      qTag.textContent = q.k || '';
      qTag.hidden = !q.k;
    }
  }
  function swapQuote(i) {
    quoteIdx = i;
    if (qPrev) qPrev.disabled = quoteHistory.length === 0;
    if (!qBody || reduce) { paintQuote(i); return; }
    qBody.classList.add('is-out');
    clearTimeout(quoteSwapTimer);
    quoteSwapTimer = setTimeout(function () {
      paintQuote(i);
      qBody.classList.remove('is-out');
    }, 160);
  }
  function nextQuote() {
    if (QUOTES.length < 2) return;
    var i = Math.floor(Math.random() * (QUOTES.length - 1));
    if (i >= quoteIdx) i++;
    quoteHistory.push(quoteIdx);
    if (quoteHistory.length > 30) quoteHistory.shift();
    swapQuote(i);
  }
  function previousQuote() {
    if (quoteHistory.length) swapQuote(quoteHistory.pop());
  }
  function paintQuoteDate(d) {
    if (qDateEl) qDateEl.textContent = (d.getMonth() + 1) + ' \u6708 ' + d.getDate() + ' \u65E5 \u00B7 ' + QWEEK[d.getDay()];
  }
  if (QUOTES.length) {
    paintQuote(quoteDailyIndex(QUOTES.length));
    paintQuoteDate(new Date());
    if (qNext) qNext.addEventListener('click', nextQuote);
    if (qPrev) qPrev.addEventListener('click', previousQuote);
    /* 页面常开跨过零点时，自动切到新一天的那句 */
    var quoteDay = quoteDayStamp(new Date());
    setInterval(function () {
      var d = new Date();
      var stamp = quoteDayStamp(d);
      if (stamp === quoteDay) return;
      quoteDay = stamp;
      paintQuoteDate(d);
      quoteHistory = [];
      swapQuote(quoteDailyIndex(QUOTES.length));
    }, 60000);
  }

  /* ---------- visitor welcome popup ---------- */
  var WELCOME_KEY = 'ph-sandbox-welcomed';
  var welcomeEl = document.getElementById('welcome');
  var welcomeHello = document.getElementById('welcomeHello');
  var welcomeWx = document.getElementById('welcomeWx');
  var wxIcon = document.getElementById('wxIcon');
  var wxTemp = document.getElementById('wxTemp');
  var wxDesc = document.getElementById('wxDesc');
  var wxRange = document.getElementById('wxRange');
  var welcomeDevice = document.getElementById('welcomeDevice');
  var welcomeClose = document.getElementById('welcomeClose');
  var welcomeBar = document.getElementById('welcomeBar');
  var welcomeLife = 13000;
  var welcomeClosed = false;

  function welcomedAlready() {
    try { return sessionStorage.getItem(WELCOME_KEY) === '1'; } catch (e) { return false; }
  }
  function rememberWelcome() {
    try { sessionStorage.setItem(WELCOME_KEY, '1'); } catch (e) {}
  }

  /* ---------- device info (computed locally, never sent) ---------- */
  function detectOs() {
    var ua = navigator.userAgent || '';
    var uad = navigator.userAgentData;
    var plat = uad && uad.platform ? uad.platform : '';
    if (/iPhone|iPod/.test(ua)) return 'iOS';
    if (/iPad/.test(ua) || (plat === 'macOS' && navigator.maxTouchPoints > 1)) return 'iPadOS';
    if (/Android/.test(ua) || plat === 'Android') return 'Android';
    if (/Windows NT/.test(ua) || plat === 'Windows') {
      var major = parseInt(String((plat === 'Windows' && uad.platformVersion) || '').split('.')[0], 10);
      return major >= 13 ? 'Windows 11' : 'Windows';
    }
    if (/CrOS/.test(ua) || plat === 'Chrome OS') return 'ChromeOS';
    if (/Mac OS X/.test(ua) || plat === 'macOS') return 'macOS';
    if (/Linux/.test(ua) || plat === 'Linux') return 'Linux';
    return '未知系统';
  }
  function detectBrowser() {
    var ua = navigator.userAgent || '';
    var uad = navigator.userAgentData;
    if (uad && uad.brands && uad.brands.length) {
      var order = ['Microsoft Edge', 'Brave', 'Opera', 'Google Chrome', 'Chromium'];
      var brands = uad.brands.filter(function (b) { return b && !/Not.?A.?Brand/i.test(String(b.brand)); });
      for (var i = 0; i < order.length; i++) {
        for (var j = 0; j < brands.length; j++) {
          if (brands[j].brand === order[i]) {
            var v = String(brands[j].version || '').split('.')[0];
            return order[i].replace('Microsoft ', '').replace('Google ', '') + (v ? ' ' + v : '');
          }
        }
      }
    }
    var m;
    if ((m = /Edg\/(\d+)/.exec(ua))) return 'Edge ' + m[1];
    if ((m = /OPR\/(\d+)/.exec(ua))) return 'Opera ' + m[1];
    if ((m = /Firefox\/(\d+)/.exec(ua))) return 'Firefox ' + m[1];
    if ((m = /Version\/(\d+)[\d.]*.*Safari/.exec(ua))) return 'Safari ' + m[1];
    if ((m = /Chrome\/(\d+)/.exec(ua))) return 'Chrome ' + m[1];
    return '未知浏览器';
  }
  function renderDeviceInfo() {
    if (!welcomeDevice) return;
    welcomeDevice.textContent = [detectOs(), detectBrowser()].filter(Boolean).join(' \u00b7 ');
  }

  var PROV_RE = /(省|市|自治区|特别行政区)$/;
  var CITY_RE = /(市|区|县|州|盟|旗|林区|特区)$/;
  function tidyProvince(v) {
    var s = String(v || '').trim();
    if (!s) return '';
    if (/^(北京|上海|天津|重庆)$/.test(s)) return s + '市';
    if (!/[\u4e00-\u9fff]/.test(s) || PROV_RE.test(s)) return s;
    if (/^(内蒙古|广西|西藏|宁夏|新疆)/.test(s)) return s + '自治区';
    return s + '省';
  }
  function tidyCity(v) {
    var s = String(v || '').trim();
    if (!s) return '';
    return !/[\u4e00-\u9fff]/.test(s) || CITY_RE.test(s) ? s : s + '市';
  }
  function isChina(g) {
    var cc = String(g.country_code || '').toUpperCase();
    return cc === 'CN' || g.country === '中国' || g.country === 'China';
  }
  function prettyPlace(g) {
    if (!isChina(g)) {
      var cname = String(g.country || '').trim();
      var ccity = String(g.city || g.region || '').trim();
      if (cname && ccity && ccity !== cname) return cname + ' · ' + ccity;
      return cname || ccity || '';
    }
    var parts = ['中国'];
    var prov = tidyProvince(g.region);
    var city = tidyCity(g.city);
    var dist = String(g.district || '').trim();
    if (prov) parts.push(prov);
    if (city && city !== prov) parts.push(city);
    if (dist && dist !== city) parts.push(dist);
    return parts.join('');
  }

  function parseIpwho(j) {
    if (!j || j.success === false) return null;
    return { country: j.country, country_code: j.country_code, region: j.region,
             city: j.city, district: j.district,
             latitude: j.latitude, longitude: j.longitude };
  }
  function parseIpSb(j) {
    if (!j || !j.country) return null;
    return { country: j.country, country_code: j.country_code, region: j.region,
             city: j.city, district: '',
             latitude: j.latitude, longitude: j.longitude };
  }
  function parseIpip(j) {
    if (!j || j.ret !== 'ok' || !j.data) return null;
    var loc = Array.isArray(j.data.location) ? j.data.location : [];
    return { country: loc[0] || '', country_code: loc[0] === '中国' ? 'CN' : '',
             region: loc[1] || '', city: loc[2] || '', district: loc[3] || '',
             latitude: null, longitude: null };
  }
  var GEO_SOURCES = [
    { url: 'https://myip.ipip.net/json', parse: parseIpip },
    { url: 'https://ipwho.is/?lang=zh-CN', parse: parseIpwho },
    { url: 'https://api.ip.sb/geoip', parse: parseIpSb }
  ];

  // Start backup providers only if the earlier one is slow; stop the rest on success.
  function lookupGeo() {
    return new Promise(function (resolve, reject) {
      var finished = false, remaining = GEO_SOURCES.length, coarse = null;
      var timers = [], controllers = [];
      function cleanup() {
        timers.forEach(clearTimeout);
        controllers.forEach(function (ctrl) { if (ctrl) ctrl.abort(); });
      }
      function fail() {
        remaining--;
        if (!finished && remaining === 0) {
          finished = true;
          cleanup();
          if (coarse) resolve(coarse);
          else reject(new Error('geo-unavailable'));
        }
      }
      GEO_SOURCES.forEach(function (src, index) {
        timers.push(setTimeout(function () {
          if (finished) return;
          var ctrl = window.AbortController ? new AbortController() : null;
          controllers.push(ctrl);
          var timeout = setTimeout(function () {
            if (ctrl) ctrl.abort();
            onFail();
          }, 2800);
          var settled = false;
          function onFail() {
            if (settled) return;
            settled = true;
            clearTimeout(timeout);
            fail();
          }
          fetch(src.url, {
            mode: 'cors', credentials: 'omit', cache: 'no-store',
            headers: { accept: 'application/json' },
            signal: ctrl ? ctrl.signal : undefined
          }).then(function (res) {
            if (!res.ok) throw new Error('http-' + res.status);
            return res.json();
          }).then(function (data) {
            var g = src.parse(data);
            if (!g || (!g.country && !g.city)) throw new Error('empty');
            if (settled || finished) return;
            if (!g.city) { coarse = coarse || g; onFail(); return; }
            settled = true;
            clearTimeout(timeout);
            finished = true;
            cleanup();
            resolve(g);
          }).catch(onFail);
        }, index * 700));
      });
    });
  }

  /* ---------- shared location / weather cache ---------- */
  var geoCache = null;
  var geoPending = null;
  var locationRevision = 0;
  function getGeo() {
    if (geoCache) return Promise.resolve(geoCache);
    if (geoPending) return geoPending;
    var revision = locationRevision;
    geoPending = lookupGeo().then(function (g) {
      if (revision !== locationRevision) return geoCache;
      geoCache = g;
      return g;
    }, function (err) {
      if (revision !== locationRevision) return geoCache;
      geoPending = null;
      throw err;
    });
    return geoPending;
  }

  function coordsFor(g) {
    var lat = g && g.latitude, lon = g && g.longitude;
    if (validCoords(g)) {
      return Promise.resolve({ latitude: lat, longitude: lon });
    }
    return geocodePlace(g);
  }

  function shortPlace(g) {
    if (!g) return '';
    if (isChina(g)) {
      var dist = String(g.district || '').trim();
      if (dist) return dist;
      return tidyCity(g.city) || tidyProvince(g.region) || '中国';
    }
    return String(g.city || g.region || g.country || '').trim();
  }

  /* ---------- weather (open-meteo, WMO codes) ---------- */
  var WMO_TEXT = {
    0: '晴', 1: '晴间多云', 2: '多云', 3: '阴', 45: '雾', 48: '雾凇',
    51: '毛毛雨', 53: '毛毛雨', 55: '毛毛雨', 56: '冻雨', 57: '冻雨',
    61: '小雨', 63: '中雨', 65: '大雨', 66: '冻雨', 67: '冻雨',
    71: '小雪', 73: '中雪', 75: '大雪', 77: '米雪', 80: '阵雨', 81: '阵雨',
    82: '强阵雨', 85: '阵雪', 86: '强阵雪', 95: '雷阵雨', 96: '雷阵雨伴冰雹', 99: '雷阵雨伴冰雹'
  };

  function weatherEmoji(code, isDay) {
    if (code === 0) return isDay ? '☀️' : '🌙';
    if (code === 1) return isDay ? '🌤️' : '🌙';
    if (code === 2) return isDay ? '⛅' : '☁️';
    if (code === 3) return '☁️';
    if (code === 45 || code === 48) return '🌫️';
    if (code >= 51 && code <= 57) return '🌦️';
    if (code === 61 || code === 80) return '🌦️';
    if (code === 63 || code === 65 || code === 66 || code === 67 || code === 81 || code === 82) return '🌧️';
    if (code >= 71 && code <= 77) return '🌨️';
    if (code === 85 || code === 86) return '🌨️';
    if (code >= 95) return '⛈️';
    return '☁️';
  }

  function weatherArt(code, day) {
    var rainy = code >= 51 && code < 71 || code >= 80;
    var snowy = code >= 71 && code <= 77 || code === 85 || code === 86;
    var clear = code <= 1;
    var sun = '<g stroke="var(--wx-sun,#f0bb59)" stroke-width="2.6" fill="none"><circle cx="32" cy="30" r="12" fill="var(--wx-sun,#f0bb59)" fill-opacity=".22"/><path d="M32 9v-4m0 50v-4M11 30H7m50 0h-4M17 15l-3-3m36 36-3-3M17 45l-3 3m36-36-3 3"/></g>';
    var moon = '<path d="M40 9a21 21 0 1 0 15 33A22 22 0 0 1 40 9Z" fill="var(--wx-sun,#e1cb86)" fill-opacity=".3" stroke="var(--wx-sun,#e1cb86)" stroke-width="2.3"/>';
    var cloud = '<path d="M17 46a10 10 0 0 1-1-20 15 15 0 0 1 28-3 12 12 0 1 1 5 23Z" fill="var(--panel-2)" stroke="currentColor" stroke-width="2.3"/>';
    var drops = snowy ? '<path d="M22 53v8m-4-4h8m18-4v8m-4-4h8"/>' : '<path d="m22 52-3 7m14-7-3 7m14-7-3 7"/>';
    return '<svg viewBox="0 0 64 68" fill="none" aria-hidden="true" stroke-linecap="round" stroke-linejoin="round">' +
      (clear ? (day ? sun : moon) : (code === 2 ? sun : '') + cloud) +
      (!clear && (rainy || snowy) ? '<g stroke="currentColor" stroke-width="2.3">' + drops + '</g>' : '') + '</svg>';
  }

  function num(v) {
    return typeof v === 'number' && isFinite(v) ? v : null;
  }

  function fetchJson(url, timeoutMs) {
    var ctrl = window.AbortController ? new AbortController() : null;
    var timer;
    var timeout = new Promise(function (_, reject) {
      timer = setTimeout(function () {
        if (ctrl) ctrl.abort();
        reject(new Error('timeout'));
      }, timeoutMs);
    });
    var request = fetch(url, {
      mode: 'cors', credentials: 'omit', cache: 'no-store',
      headers: { accept: 'application/json' },
      signal: ctrl ? ctrl.signal : undefined
    }).then(function (res) {
      if (!res.ok) throw new Error('http-' + res.status);
      return res.json();
    });
    return Promise.race([request, timeout]).then(function (data) {
      clearTimeout(timer);
      return data;
    }, function (err) {
      clearTimeout(timer);
      throw err;
    });
  }

  function validCoords(g) {
    return g && typeof g.latitude === 'number' && typeof g.longitude === 'number' &&
      isFinite(g.latitude) && isFinite(g.longitude) && Math.abs(g.latitude) <= 90 && Math.abs(g.longitude) <= 180;
  }
  function placeKey(value) {
    return String(value || '').trim().toLowerCase().replace(/(省|市|自治区|特别行政区)$/, '');
  }
  function searchCities(query, country) {
    var url = 'https://geocoding-api.open-meteo.com/v1/search?name=' + encodeURIComponent(query) +
      '&count=10&language=zh&format=json' + (country ? '&countryCode=' + encodeURIComponent(country) : '');
    return fetchJson(url, 4500).then(function (j) {
      return ((j && j.results) || []).filter(validCoords);
    });
  }
  function geocodePlace(g) {
    // A country/province centre is not the visitor's city. Do not guess one.
    var query = placeKey(g && g.city);
    if (!query) return Promise.reject(new Error('city-unavailable'));
    var country = String(g.country_code || (isChina(g) ? 'CN' : '')).toUpperCase();
    return searchCities(query, country).then(function (results) {
      var matches = results.filter(function (r) {
        return (!country || r.country_code === country) && placeKey(r.name) === query;
      });
      var region = placeKey(g.region);
      var regional = matches.filter(function (r) { return placeKey(r.admin1) === region; });
      var r = regional[0] || (matches.length === 1 ? matches[0] : null);
      if (!r) throw new Error('ambiguous-city');
      return { latitude: r.latitude, longitude: r.longitude };
    });
  }

  var WEEK_LABEL = ['周日', '周一', '周二', '周三', '周四', '周五', '周六'];
  function weekdayOf(iso) {
    if (!iso) return '';
    var d = new Date(String(iso) + 'T00:00:00');
    return isNaN(d.getTime()) ? '' : WEEK_LABEL[d.getDay()];
  }

  function hourIndex(j) {
    var key = j && j.current && j.current.time ? String(j.current.time).slice(0, 13) : '';
    var arr = j && j.hourly && j.hourly.time;
    if (!key || !arr || !arr.length) return -1;
    for (var i = 0; i < arr.length; i++) {
      if (String(arr[i]).slice(0, 13) === key) return i;
    }
    return -1;
  }

  function uvLevel(uv) {
    if (uv === null) return null;
    if (uv < 3) return { label: '低', tone: 'ok' };
    if (uv < 6) return { label: '中等', tone: 'mid' };
    if (uv < 8) return { label: '高', tone: 'high' };
    if (uv < 11) return { label: '很高', tone: 'bad' };
    return { label: '极高', tone: 'bad' };
  }

  function aqiLevel(aqi) {
    if (aqi === null) return null;
    if (aqi <= 50) return { label: '优', tone: 'ok' };
    if (aqi <= 100) return { label: '良', tone: 'mid' };
    if (aqi <= 150) return { label: '轻度污染', tone: 'high' };
    if (aqi <= 200) return { label: '中度污染', tone: 'bad' };
    if (aqi <= 300) return { label: '重度污染', tone: 'bad' };
    return { label: '严重污染', tone: 'bad' };
  }

  function normalizeWeather(g, j, aq) {
    var c = (j && j.current) || {};
    var d = (j && j.daily) || {};
    var hv = (j && j.hourly) || {};
    var hi = hourIndex(j);

    var temp = num(c.temperature_2m);
    if (temp === null) throw new Error('bad-weather');

    var visibility = hi >= 0 && hv.visibility ? num(hv.visibility[hi]) : null;
    var uv = hi >= 0 && hv.uv_index ? num(hv.uv_index[hi]) : null;

    var days = [];
    if (d.time && d.temperature_2m_max && d.temperature_2m_min) {
      for (var i = 0; i < d.time.length && i < 3; i++) {
        var mx = num(d.temperature_2m_max[i]);
        var mn = num(d.temperature_2m_min[i]);
        if (mx === null || mn === null) continue;
        days.push({
          label: i === 0 ? '今天' : (i === 1 ? '明天' : weekdayOf(d.time[i])),
          code: num(d.weather_code ? d.weather_code[i] : null) || 0,
          max: Math.round(mx),
          min: Math.round(mn)
        });
      }
    }

    var aqc = (aq && aq.current) || null;
    var aqi = aqc ? num(aqc.us_aqi) : null;
    var pollutants = aqc ? {
      'PM2.5': num(aqc.pm2_5),
      'PM10': num(aqc.pm10),
      'O₃': num(aqc.ozone),
      'NO₂': num(aqc.nitrogen_dioxide),
      'SO₂': num(aqc.sulphur_dioxide)
    } : null;

    var feels = num(c.apparent_temperature);

    return {
      place: shortPlace(g),
      placeFull: prettyPlace(g) || shortPlace(g),
      temp: Math.round(temp),
      feels: feels === null ? null : Math.round(feels),
      code: num(c.weather_code) === null ? 0 : c.weather_code,
      day: c.is_day !== 0,
      max: days.length ? days[0].max : null,
      min: days.length ? days[0].min : null,
      cloud: num(c.cloud_cover),
      pressure: num(c.surface_pressure),
      precip: num(c.precipitation),
      humidity: num(c.relative_humidity_2m),
      visibility: visibility,
      uv: uv,
      days: days,
      aqi: aqi,
      pollutants: pollutants,
      at: Date.now()
    };
  }

  var WX_TTL = 10 * 60 * 1000;
  var wxCache = null;
  var wxPending = null;

  function getWeather(force) {
    if (!force && wxCache && Date.now() - wxCache.at < WX_TTL) return Promise.resolve(wxCache.data);
    if (wxPending) return wxPending;
    var revision = locationRevision;
    wxPending = getGeo().then(function (g) {
      return coordsFor(g).then(function (c) {
        var lat = c.latitude.toFixed(3);
        var lon = c.longitude.toFixed(3);
        var fx = 'https://api.open-meteo.com/v1/forecast?latitude=' + lat + '&longitude=' + lon +
          '&current=temperature_2m,apparent_temperature,weather_code,is_day,cloud_cover,' +
          'surface_pressure,precipitation,relative_humidity_2m' +
          '&hourly=visibility,uv_index' +
          '&daily=temperature_2m_max,temperature_2m_min,weather_code' +
          '&timezone=auto&forecast_days=3';
        var aq = 'https://air-quality-api.open-meteo.com/v1/air-quality?latitude=' + lat +
          '&longitude=' + lon +
          '&current=us_aqi,pm2_5,pm10,nitrogen_dioxide,ozone,sulphur_dioxide&timezone=auto';
        // The forecast is useful on its own. Do not block it on air quality.
        var airPending = fetchJson(aq, 6000).catch(function () { return null; });
        return fetchJson(fx, 6000).then(function (forecast) {
          return { data: normalizeWeather(g, forecast, null), air: airPending, forecast: forecast, geo: g };
        });
      });
    }).then(function (result) {
      if (revision !== locationRevision) return getWeather(false);
      var data = result.data;
      wxCache = { at: data.at, data: data };
      result.air.then(function (air) {
        if (!air || !wxCache || wxCache.data !== data) return;
        var enriched = normalizeWeather(result.geo, result.forecast, air);
        enriched.at = data.at;
        data.aqi = enriched.aqi;
        data.pollutants = enriched.pollutants;
        renderCard(data);
      });
      wxPending = null;
      return data;
    }, function (err) {
      if (revision !== locationRevision) return getWeather(false);
      wxPending = null;
      throw err;
    });
    return wxPending;
  }

  /* ---------- weather card (home page) ---------- */
  var weatherCard = document.getElementById('weatherCard');
  var wxPlaceC = document.getElementById('wxPlaceC');
  var wxEmojiC = document.getElementById('wxEmojiC');
  var wxDegC = document.getElementById('wxDegC');
  var wxLineC = document.getElementById('wxLineC');
  var wxHiloC = document.getElementById('wxHiloC');
  var wxDaysC = document.getElementById('wxDaysC');
  var wxToggle = document.getElementById('wxToggle');
  var wxToggleText = document.getElementById('wxToggleText');
  var wxDetail = document.getElementById('wxDetail');
  var wxRefresh = document.getElementById('wxRefresh');
  var wxVisC = document.getElementById('wxVisC');
  var wxVisBar = document.getElementById('wxVisBar');
  var wxCloudC = document.getElementById('wxCloudC');
  var wxCloudBar = document.getElementById('wxCloudBar');
  var wxUvC = document.getElementById('wxUvC');
  var wxUvBadge = document.getElementById('wxUvBadge');
  var wxAqiC = document.getElementById('wxAqiC');
  var wxAqiBadge = document.getElementById('wxAqiBadge');
  var wxPressC = document.getElementById('wxPressC');
  var wxFeelsC = document.getElementById('wxFeelsC');
  var wxPrecipC = document.getElementById('wxPrecipC');
  var wxPolsC = document.getElementById('wxPolsC');
  var wxUpdC = document.getElementById('wxUpdC');

  function setText(el, v) { if (el) el.textContent = v == null ? '' : String(v); }
  function setBar(el, ratio) {
    if (el) el.style.width = (Math.max(0, Math.min(1, ratio)) * 100).toFixed(1) + '%';
  }
  function setBadge(el, info) {
    if (!el) return;
    el.textContent = info ? info.label : '';
    el.className = 'wx-badge' + (info ? ' t-' + info.tone : '');
  }
  function descLine(w) {
    var t = WMO_TEXT[w.code] || '天气';
    return w.feels === null ? t : t + ' · 体感 ' + w.feels + '°';
  }
  function round1(v) {
    return Math.round(v * 10) / 10;
  }
  function dayCell(ds) {
    return '<div class="wx-day"><span class="wx-day-l">' + ds.label + '</span>' +
      '<span class="wx-day-e" aria-hidden="true">' + weatherEmoji(ds.code, true) + '</span>' +
      '<span class="wx-day-t">' + ds.min + '°/' + ds.max + '°</span></div>';
  }
  function pollutantChips(p) {
    if (!p) return '';
    var out = '';
    Object.keys(p).forEach(function (k) {
      var v = p[k];
      if (v === null) return;
      out += '<span class="wx-pol">' + k + ' ' + Math.round(v) + '</span>';
    });
    return out;
  }

  function updateWxUpdated() {
    if (!wxUpdC) return;
    if (!wxCache) { wxUpdC.textContent = ''; return; }
    var m = Math.floor((Date.now() - wxCache.at) / 60000);
    wxUpdC.textContent = (m <= 0 ? '刚刚更新' : m + ' 分钟前更新') + ' · Open-Meteo';
  }

  function renderCard(w) {
    if (!weatherCard) return;
    weatherCard.classList.remove('is-loading', 'is-fail');
    weatherCard.setAttribute('aria-busy', 'false');
    setText(wxPlaceC, w.place);
    setText(document.getElementById('wxLocationNote'), geoCache && geoCache.manual ? '已设置城市 · 仅本页有效' : 'IP 估算城市 · 可手动校正');
    if (wxPlaceC && w.placeFull) wxPlaceC.setAttribute('title', w.placeFull);
    if (wxEmojiC) wxEmojiC.innerHTML = weatherArt(w.code, w.day);
    if (wxDegC) wxDegC.innerHTML = w.temp + '<i>\u00b0</i>';
    setText(wxLineC, descLine(w));
    setText(wxHiloC, (w.max !== null && w.min !== null)
      ? '最高 ' + w.max + '\u00b0 / 最低 ' + w.min + '\u00b0' : '');
    if (wxDaysC) wxDaysC.innerHTML = w.days.map(dayCell).join('');
    setText(wxVisC, w.visibility === null ? '--' : round1(w.visibility / 1000) + 'km');
    setBar(wxVisBar, w.visibility === null ? 0 : w.visibility / 20000);
    setText(wxCloudC, w.cloud === null ? '--' : Math.round(w.cloud) + '%');
    setBar(wxCloudBar, w.cloud === null ? 0 : w.cloud / 100);
    setText(wxUvC, w.uv === null ? '--' : '指数 ' + round1(w.uv));
    setBadge(wxUvBadge, uvLevel(w.uv));
    setText(wxAqiC, w.aqi === null ? '--' : 'AQI ' + Math.round(w.aqi));
    setBadge(wxAqiBadge, aqiLevel(w.aqi));
    setText(wxPressC, w.pressure === null ? '--' : Math.round(w.pressure) + 'hPa');
    setText(wxFeelsC, w.feels === null ? '--' : w.feels + '\u00b0');
    setText(wxPrecipC, w.precip === null ? '--' : (w.precip === 0 ? '0mm' : w.precip.toFixed(1) + 'mm'));
    if (wxPolsC) wxPolsC.innerHTML = pollutantChips(w.pollutants);
    updateWxUpdated();
  }

  function renderCardFail() {
    if (!weatherCard) return;
    weatherCard.classList.remove('is-loading');
    weatherCard.classList.add('is-fail');
    weatherCard.setAttribute('aria-busy', 'false');
    setText(wxPlaceC, geoCache ? shortPlace(geoCache) : '定位暂不可用');
    if (wxEmojiC) wxEmojiC.textContent = '🌫️';
    if (wxDegC) wxDegC.innerHTML = '--<i>\u00b0</i>';
    setText(wxLineC, '天气暂不可用');
    setText(document.getElementById('wxLocationNote'), '可设置城市后重试');
    setText(wxHiloC, '');
    if (wxDaysC) wxDaysC.innerHTML = '';
    setText(wxVisC, '--'); setBar(wxVisBar, 0);
    setText(wxCloudC, '--'); setBar(wxCloudBar, 0);
    setText(wxUvC, '--'); setBadge(wxUvBadge, null);
    setText(wxAqiC, '--'); setBadge(wxAqiBadge, null);
    setText(wxPressC, '--');
    setText(wxFeelsC, '--');
    setText(wxPrecipC, '--');
    if (wxPolsC) wxPolsC.innerHTML = '';
    setText(wxUpdC, '');
  }

  /* ---------- popup weather (condensed) ---------- */
  function renderPopupWeather(w) {
    if (!welcomeWx) return;
    welcomeWx.classList.remove('wx-empty');
    if (wxIcon) wxIcon.innerHTML = weatherArt(w.code, w.day);
    if (wxTemp) wxTemp.innerHTML = w.temp + '<i>\u00b0</i>';
    if (wxDesc) wxDesc.textContent = descLine(w);
    if (wxRange) {
      wxRange.innerHTML = (w.max !== null && w.min !== null)
        ? '<span>最高 <b>' + w.max + '\u00b0</b></span><span>最低 <b>' + w.min + '\u00b0</b></span>'
        : '';
    }
  }

  function renderPopupWeatherFail() {
    if (!welcomeWx) return;
    welcomeWx.classList.add('wx-empty');
    if (wxIcon) wxIcon.textContent = '';
    if (wxTemp) wxTemp.textContent = '\u2014';
    if (wxDesc) wxDesc.textContent = '天气暂不可用';
    if (wxRange) wxRange.textContent = '';
  }

  function syncWeatherCard(force) {
    if (!weatherCard) return;
    if (!wxCache) {
      weatherCard.classList.add('is-loading');
      weatherCard.setAttribute('aria-busy', 'true');
    }
    if (wxRefresh) { wxRefresh.classList.add('spin'); wxRefresh.disabled = true; }
    getWeather(force).then(function (w) {
      renderCard(w);
      if (welcomeWx && welcomeEl && !welcomeEl.hidden && !welcomeEl.classList.contains('skeleton')) {
        renderPopupWeather(w);
      }
    }, function () {
      if (wxCache) {
        renderCard(wxCache.data);
        setText(wxLineC, descLine(wxCache.data) + ' · 更新失败');
      } else {
        renderCardFail();
      }
    }).then(function () {
      if (wxRefresh) { wxRefresh.classList.remove('spin'); wxRefresh.disabled = false; }
    });
  }

  if (wxToggle && wxDetail) {
    wxToggle.addEventListener('click', function () {
      var open = wxToggle.getAttribute('aria-expanded') !== 'false';
      wxToggle.setAttribute('aria-expanded', open ? 'false' : 'true');
      wxDetail.hidden = open;
      if (wxToggleText) wxToggleText.textContent = open ? '展开详情' : '收起详情';
    });
  }
  if (wxRefresh) {
    wxRefresh.addEventListener('click', function () { syncWeatherCard(true); });
  }
  updateWxUpdated();
  setInterval(function () {
    updateWxUpdated();
    if (!document.hidden && wxCache && Date.now() - wxCache.at >= WX_TTL) syncWeatherCard(false);
  }, 60000);
  if (weatherCard) syncWeatherCard(false);

  var cityPanel = document.getElementById('wxCityPanel');
  var cityToggle = document.getElementById('wxCityToggle');
  var cityForm = document.getElementById('wxCityForm');
  var cityInput = document.getElementById('wxCityInput');
  var cityResults = document.getElementById('wxCityResults');
  var cityStatus = document.getElementById('wxCityStatus');
  var citySearchId = 0;
  if (cityToggle && cityPanel) cityToggle.addEventListener('click', function () {
    cityPanel.hidden = !cityPanel.hidden;
    cityToggle.setAttribute('aria-expanded', String(!cityPanel.hidden));
    if (!cityPanel.hidden) cityInput.focus();
  });
  if (cityForm) cityForm.addEventListener('submit', function (ev) {
    ev.preventDefault();
    var query = cityInput.value.trim();
    if (query.length < 2) { setText(cityStatus, '请输入至少两个字，例如南京。'); return; }
    var searchId = ++citySearchId;
    cityResults.replaceChildren();
    setText(cityStatus, '正在搜索城市…');
    searchCities(query).then(function (results) {
      if (searchId !== citySearchId) return;
      setText(cityStatus, results.length ? '请选择所在城市' : '未找到城市，请换一个名称。');
      results.slice(0, 5).forEach(function (r) {
        var button = document.createElement('button');
        button.type = 'button';
        button.textContent = [r.name, r.admin1, r.country].filter(function (v, i, all) { return v && all.indexOf(v) === i; }).join(' · ');
        button.addEventListener('click', function () {
          locationRevision++;
          geoCache = { country: r.country, country_code: r.country_code, region: r.admin1, city: r.name,
            latitude: r.latitude, longitude: r.longitude, manual: true };
          geoPending = null; wxPending = null; wxCache = null;
          renderCardFail();
          renderPopupWeatherFail();
          renderWelcome(prettyPlace(geoCache));
          cityPanel.hidden = true;
          cityToggle.setAttribute('aria-expanded', 'false');
          cityToggle.focus();
          syncWeatherCard(true);
        });
        cityResults.appendChild(button);
      });
    }).catch(function () {
      if (searchId === citySearchId) setText(cityStatus, '城市搜索暂不可用，请稍后重试。');
    });
  });

  function renderWelcome(place) {
    if (!welcomeHello) return;
    welcomeHello.textContent = '你好，来自';
    var loc = document.createElement('span');
    loc.className = 'loc';
    loc.textContent = place || '远方';
    welcomeHello.appendChild(loc);
    welcomeHello.appendChild(document.createTextNode('的朋友'));
    welcomeEl.classList.remove('skeleton');
  }

  /* ---------- auto-dismiss countdown (pausable) ---------- */
  var welcomeElapsed = 0;
  var welcomePaused = false;
  var welcomeTick = 0;
  var welcomeLast = 0;
  var hideTimer = 0;

  function updateWelcomeBar() {
    if (!welcomeBar || reduce) return;
    var left = Math.max(0, Math.min(1, 1 - welcomeElapsed / welcomeLife));
    welcomeBar.style.transform = 'scaleX(' + left.toFixed(4) + ')';
  }

  function stopWelcomeCountdown() {
    if (welcomeTick) { clearInterval(welcomeTick); welcomeTick = 0; }
  }

  function startWelcomeCountdown() {
    stopWelcomeCountdown();
    welcomeElapsed = 0;
    welcomePaused = false;
    welcomeLast = Date.now();
    welcomeEl.classList.remove('paused');
    if (welcomeBar && !reduce) {
      welcomeBar.style.transition = 'none';
      welcomeBar.style.transform = 'scaleX(1)';
      void welcomeBar.offsetWidth;
      welcomeBar.style.transition = 'transform .12s linear';
    }
    welcomeTick = setInterval(function () {
      var now = Date.now();
      var dt = now - welcomeLast;
      welcomeLast = now;
      if (welcomePaused) return;
      welcomeElapsed += dt;
      updateWelcomeBar();
      if (welcomeElapsed >= welcomeLife) {
        stopWelcomeCountdown();
        closeWelcome();
      }
    }, 100);
  }

  function pauseWelcome() {
    if (!welcomeTick || welcomePaused) return;
    welcomePaused = true;
    welcomeEl.classList.add('paused');
  }

  function resumeWelcome() {
    if (!welcomePaused) return;
    welcomePaused = false;
    welcomeLast = Date.now();
    welcomeEl.classList.remove('paused');
  }

  function resetWelcomeContent() {
    welcomeEl.classList.add('skeleton');
    welcomeHello.innerHTML = '你好，来自<span class="loc">定位中…</span>的朋友';
    if (welcomeWx) welcomeWx.classList.remove('wx-empty');
    if (wxIcon) wxIcon.textContent = '';
    if (wxTemp) wxTemp.innerHTML = '--<i>\u00b0</i>';
    if (wxDesc) wxDesc.textContent = '正在获取天气';
    if (wxRange) wxRange.textContent = '';
    if (welcomeDevice) welcomeDevice.textContent = '';
    welcomeEl.classList.remove('paused');
  }

  function openWelcome() {
    welcomeClosed = false;
    clearTimeout(hideTimer);
    welcomeEl.hidden = false;
    document.body.classList.add('has-welcome');
    renderDeviceInfo();
    requestAnimationFrame(function () {
      requestAnimationFrame(function () { welcomeEl.classList.add('in'); });
    });
    startWelcomeCountdown();
    document.addEventListener('keydown', onWelcomeKey);
  }

  function closeWelcome() {
    if (welcomeClosed) return;
    welcomeClosed = true;
    rememberWelcome();
    stopWelcomeCountdown();
    document.removeEventListener('keydown', onWelcomeKey);
    welcomeEl.classList.remove('in');
    document.body.classList.remove('has-welcome');
    hideTimer = setTimeout(function () {
      if (!welcomeClosed) return;
      welcomeEl.hidden = true;
    }, reduce ? 0 : 400);
  }

  function onWelcomeKey(ev) {
    if (ev.key === 'Escape') closeWelcome();
  }

  function loadWelcomeData() {
    getGeo().then(function (g) {
      if (!welcomeClosed) renderWelcome(prettyPlace(g));
      return getWeather(false).then(function (w) {
        if (!welcomeClosed) renderPopupWeather(w);
      }, function () {
        if (!welcomeClosed) renderPopupWeatherFail();
      });
    }, function () {
      if (!welcomeClosed) {
        renderWelcome('');
        renderPopupWeatherFail();
      }
    });
  }

  function showWelcome() {
    resetWelcomeContent();
    openWelcome();
    loadWelcomeData();
  }

  /* ---------- site stats card（真实统计：POST /api/stats/hit，由 nginx 反代到 harness-subdomain-stats） ---------- */
  var VID_KEY = 'ph-sandbox-vid';

  /* 计数展示：< 100 万用千分位精确数字（如 19,243），这样自动更新时每次 +1 都看得见；
     ≥ 100 万才压缩成 1.2M，避免数字过长 */
  function fmtCount(n) {
    n = Math.max(0, Math.round(Number(n) || 0));
    if (n >= 1000000) {
      var m = n / 1000000;
      return (m >= 100 ? String(Math.round(m)) : String(Math.round(m * 10) / 10)) + 'M';
    }
    return String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ',');
  }

  /* 数字滚动：easeOutExpo（末段极慢、落位自然）+ 从当前值续滚 + 落位微回弹，
     避免旧版 linear-ish 缓动那种「前快后卡」的机械感；三个数字错开 100ms 起跑。 */
  function easeOutExpo(p) {
    return p >= 1 ? 1 : 1 - Math.pow(2, -9 * p);
  }

  function numFrom(el) {
    var v = parseFloat(el.getAttribute('data-val'));
    return isFinite(v) ? v : 0;
  }

  function settleNum(el) {
    if (!el || reduce) return;
    el.classList.remove('is-rolling');
    el.classList.add('is-settled');
    clearTimeout(el._settleTimer);
    el._settleTimer = setTimeout(function () {
      el.classList.remove('is-settled');
    }, 620);
  }

  function animateNum(el, target, delay, dur) {
    if (!el) return;
    var to = Math.max(0, Number(target) || 0);
    var from = numFrom(el);
    el.setAttribute('data-val', String(to));
    delay = delay || 0;
    dur = dur || 1500;
    if (reduce || typeof requestAnimationFrame !== 'function' || from === to) {
      el.textContent = fmtCount(to);
      if (from !== to) settleNum(el);
      return;
    }
    var t0 = 0;
    el.classList.add('is-rolling');
    function step(ts) {
      if (!t0) t0 = ts + delay;
      var p = (ts - t0) / dur;
      if (p < 0) {
        requestAnimationFrame(step);
        return;
      }
      if (p >= 1) {
        el.textContent = fmtCount(to);
        settleNum(el);
        return;
      }
      el.textContent = fmtCount(Math.round(from + (to - from) * easeOutExpo(p)));
      requestAnimationFrame(step);
    }
    requestAnimationFrame(step);
  }

  function visitorId() {
    try {
      var v = localStorage.getItem(VID_KEY);
      if (v && /^[A-Za-z0-9_-]{6,64}$/.test(v)) return v;
      var id = '';
      if (window.crypto && typeof window.crypto.randomUUID === 'function') {
        id = window.crypto.randomUUID().replace(/-/g, '');
      } else {
        for (var i = 0; i < 4; i++) id += Math.random().toString(36).slice(2, 10);
      }
      id = String(id).slice(0, 32);
      localStorage.setItem(VID_KEY, id);
      return id;
    } catch (e) {
      return '';
    }
  }

  function renderStats(d) {
    if (!d) return;
    animateNum(document.getElementById('stViews'), Number(d.views) || 0, 0, 1500);
    animateNum(document.getElementById('stVisits'), Number(d.visits) || 0, 130, 1350);
    animateNum(document.getElementById('stVisitors'), Number(d.visitors) || 0, 230, 1350);
    var note = document.getElementById('stNote');
    if (note) {
      note.textContent = '本测试域累计 · 不记录 IP · 实时统计';
      note.classList.add('is-live');
    }
    var box = document.getElementById('statsCard');
    if (box) box.classList.add('is-live');
  }

  function renderStatsFail() {
    var box = document.getElementById('statsCard');
    if (box) box.classList.remove('is-live');
    var v = document.getElementById('stViews');
    var a = document.getElementById('stVisits');
    var b = document.getElementById('stVisitors');
    [v, a, b].forEach(function (el) {
      if (!el) return;
      el.textContent = '—';
      el.setAttribute('data-val', '0');
      el.classList.remove('is-rolling', 'is-settled');
    });
    var note = document.getElementById('stNote');
    if (note) note.textContent = '统计服务暂不可用';
  }

  /* 自动更新：页面打开期间每 15~19 秒静默 GET 一次（只读、不重复计数），
     数字变化时沿用 animateNum 从当前值滚到新值；切到后台标签页暂停，切回来立即补一次。 */
  var STATS_POLL_MS = 15000;
  var statsTimer = null;
  var statsBusy = false;

  function stopStatsPolling() {
    if (statsTimer) {
      clearInterval(statsTimer);
      statsTimer = null;
    }
  }

  function startStatsPolling() {
    stopStatsPolling();
    if (document.hidden) return;
    statsTimer = setInterval(function () {
      if (document.hidden) {
        stopStatsPolling();
        return;
      }
      refreshStats();
    }, STATS_POLL_MS + Math.round(Math.random() * 4000));
  }

  function refreshStats() {
    if (statsBusy || document.hidden) return;
    if (!document.getElementById('statsCard') || typeof fetch !== 'function') return;
    statsBusy = true;
    fetch('/api/stats', { cache: 'no-store', headers: { Accept: 'application/json' } })
      .then(function (r) {
        if (!r.ok) throw new Error('stats-http-' + r.status);
        return r.json();
      })
      .then(function (d) {
        statsBusy = false;
        renderStats(d);
      }, function () {
        statsBusy = false; /* 轮询失败保持上一次数字，不清空 */
      });
  }

  function initStatsCard() {
    var box = document.getElementById('statsCard');
    if (!box || typeof fetch !== 'function') return;
    var vid = visitorId();
    var url = vid ? '/api/stats/hit' : '/api/stats';
    var opts = { cache: 'no-store', headers: { Accept: 'application/json' } };
    if (vid) {
      opts.method = 'POST';
      opts.headers['Content-Type'] = 'application/json';
      opts.body = JSON.stringify({ vid: vid });
    }
    fetch(url, opts).then(function (r) {
      if (!r.ok) throw new Error('stats-http-' + r.status);
      return r.json();
    }).then(function (d) {
      renderStats(d);
      startStatsPolling();
    }, function () {
      renderStatsFail();
      startStatsPolling();
    });
  }
  initStatsCard();

  document.addEventListener('visibilitychange', function () {
    if (document.hidden) {
      stopStatsPolling();
      return;
    }
    refreshStats();
    startStatsPolling();
  });
  if (window && typeof window.addEventListener === 'function') {
    window.addEventListener('focus', refreshStats);
  }

  if (welcomeEl) {
    welcomeClose.addEventListener('click', closeWelcome);
    var welcomeTestBtn = document.getElementById('welcomeTestBtn');
    if (welcomeTestBtn) {
      welcomeTestBtn.addEventListener('click', showWelcome);
    }
    welcomeEl.addEventListener('mouseenter', pauseWelcome);
    welcomeEl.addEventListener('mouseleave', function () {
      if (!welcomeEl.contains(document.activeElement) && !document.hidden) resumeWelcome();
    });
    welcomeEl.addEventListener('focusin', pauseWelcome);
    welcomeEl.addEventListener('focusout', function (ev) {
      if (!welcomeEl.contains(ev.relatedTarget) && !welcomeEl.matches(':hover') && !document.hidden) resumeWelcome();
    });
    document.addEventListener('visibilitychange', function () {
      if (document.hidden) pauseWelcome();
      else if (!welcomeEl.matches(':hover') && !welcomeEl.contains(document.activeElement)) resumeWelcome();
    });
    if (!welcomedAlready()) {
      loadWelcomeData();
      setTimeout(openWelcome, 700);
    }
  }
})();
