/* A5 短链生成器（test 页）· 依赖 s.platformharness.ltd 的 /api/page/* 与 /static/qrcode.js */
(function () {
  'use strict';
  var API = window.PH_SHORT_API || 'https://s.platformharness.ltd';
  var form = document.getElementById('shortForm');
  if (!form) return;
  var input = document.getElementById('shortUrl');
  var go = document.getElementById('shortGo');
  var hint = document.getElementById('shortHint');
  var result = document.getElementById('shortResult');
  var qrBox = document.getElementById('shortQr');
  var linkEl = document.getElementById('shortLink');
  var copyBtn = document.getElementById('shortCopy');
  var byEl = document.getElementById('shortBy');
  var expEl = document.getElementById('shortExp');
  var secret = document.getElementById('shortSecret');
  var busy = false;
  var current = '';

  function toast(text) {
    var el = document.getElementById('toast');
    if (!el) return;
    el.innerHTML = '<span class="t-ico">[i]</span><span>' + text + '</span>';
    el.classList.add('show');
    clearTimeout(toast._t);
    toast._t = setTimeout(function () { el.classList.remove('show'); }, 2600);
  }

  function setHint(text, isError) {
    hint.textContent = text;
    hint.classList.toggle('is-error', !!isError);
  }

  /* ---- 二维码：按需加载 s. 的 qrcode.js，不阻塞首屏 ---- */
  var qrState = 0;
  var qrQueue = [];
  function flushQrQueue() {
    var queued = qrQueue;
    qrQueue = [];
    var ok = qrState === 2 && typeof window.qrcode === 'function';
    queued.forEach(function (cb) { cb(ok); });
  }
  function loadQr(cb) {
    if (typeof window.qrcode === 'function') return cb(true);
    qrQueue.push(cb);
    if (qrState === 1 || qrState === 3) return;
    qrState = 1;
    var script = document.createElement('script');
    script.src = API + '/static/qrcode.js';
    script.async = true;
    script.onload = function () { qrState = 2; flushQrQueue(); };
    script.onerror = function () { qrState = 3; flushQrQueue(); };
    document.head.appendChild(script);
  }

  function renderQr(url) {
    qrBox.innerHTML = '';
    loadQr(function (ok) {
      if (!ok) { qrBox.innerHTML = '<span class="short-by">二维码加载失败</span>'; return; }
      try {
        var qr = window.qrcode(0, 'M');
        qr.addData(url);
        qr.make();
        var n = qr.getModuleCount();
        var quiet = 3;
        var scale = Math.max(3, Math.floor(150 / (n + quiet * 2)));
        var size = (n + quiet * 2) * scale;
        var canvas = document.createElement('canvas');
        canvas.width = size;
        canvas.height = size;
        var ctx = canvas.getContext('2d');
        ctx.fillStyle = '#ffffff';
        ctx.fillRect(0, 0, size, size);
        ctx.fillStyle = '#0b1220';
        for (var r = 0; r < n; r++) {
          for (var c = 0; c < n; c++) {
            if (qr.isDark(r, c)) ctx.fillRect((c + quiet) * scale, (r + quiet) * scale, scale, scale);
          }
        }
        qrBox.appendChild(canvas);
      } catch (err) {
        qrBox.innerHTML = '<span class="short-by">二维码生成失败</span>';
      }
    });
  }

  /* ---- 隐藏开关：连点神秘符号 5 次解锁外链（判定在服务端） ---- */
  function markUnlocked(remaining) {
    if (secret) secret.classList.add('is-unlocked');
    var mins = Math.max(1, Math.round((remaining || 1800) / 60));
    setHint('外链模式已开启 · 约 ' + mins + ' 分钟内可生成站外地址的短链', false);
    toast('外链模式已开启 · ' + mins + ' 分钟');
  }

  if (secret) {
    secret.addEventListener('click', function () {
      fetch(API + '/api/page/poke', { method: 'POST', mode: 'cors', credentials: 'omit' })
        .then(function (res) { return res.json().catch(function () { return {}; }); })
        .then(function (data) {
          if (!data || !data.unlocked) return;
          secret.dataset.unlocked = '1';
          secret.classList.add('is-unlocked');
          markUnlocked(data.remaining);
        })
        .catch(function () {});
    });
  }

  function statusSilent() {
    fetch(API + '/api/page/status', { mode: 'cors', credentials: 'omit' })
      .then(function (res) { return res.json().catch(function () { return {}; }); })
      .then(function (data) {
        if (data && data.unlocked) {
          if (secret) { secret.dataset.unlocked = '1'; secret.classList.add('is-unlocked'); }
          setHint('外链模式已开启 · 约 ' + Math.max(1, Math.round((data.remaining || 0) / 60)) + ' 分钟', false);
        }
      })
      .catch(function () {});
  }

  function finish() {
    busy = false;
    go.disabled = false;
    go.textContent = '生成短链';
  }

  function localExpiry(iso) {
    var dt = new Date(iso);
    if (!iso || isNaN(dt.getTime())) return '';
    return String(dt.getMonth() + 1).padStart(2, '0') + '-' + String(dt.getDate()).padStart(2, '0') + ' ' +
      String(dt.getHours()).padStart(2, '0') + ':' + String(dt.getMinutes()).padStart(2, '0');
  }

  function expiryText(data) {
    var when = localExpiry(data.expires_at);
    return when ? '已生成 · 有效期至 ' + when + '（本机时间），过期后可在后台删除' : '已生成 · 短链永久有效，可在详情页删除';
  }

  function showResult(data) {
    current = data.short;
    linkEl.href = data.short;
    linkEl.textContent = data.short;
    byEl.textContent = '由 ' + (data.ip_masked || '你的 IP') + ' 创建 · 后台可见完整来源 IP';
    result.hidden = false;
    renderQr(data.short);
  }

  function fail(res) {
    var data = res.data || {};
    if (res.status === 403 && data.error === 'host_not_allowed') {
      setHint(data.message || '测试页只收 platformharness.ltd 站内地址', true);
    } else if (res.status === 429) {
      setHint(data.message || '操作太频繁，稍后再试', true);
    } else if (res.status === 503) {
      setHint(data.message || '短链服务暂时不可用', true);
    } else {
      setHint(data.message || data.error || '生成失败，请稍后再试', true);
    }
    result.hidden = true;
  }

  form.addEventListener('submit', function (event) {
    event.preventDefault();
    if (busy) return;
    var url = String(input.value || '').trim();
    if (!url) { setHint('先粘贴一个要缩短的地址', true); input.focus(); return; }
    if (!/^https?:\/\//i.test(url)) url = 'https://' + url;
    busy = true;
    go.disabled = true;
    go.textContent = '生成中…';
    setHint('正在生成…', false);
    fetch(API + '/api/page/create', {
      method: 'POST',
      mode: 'cors',
      credentials: 'omit',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ url: url, expires_in: (expEl && expEl.value) || 'never' })
    })
      .then(function (res) {
        return res.json().catch(function () { return {}; }).then(function (data) {
          return { ok: res.ok, status: res.status, data: data };
        });
      })
      .then(function (res) {
        if (!res.ok) { fail(res); return; }
        showResult(res.data || {});
        setHint(expiryText(res.data || {}), false);
        toast('短链已生成');
      })
      .catch(function () {
        setHint('网络不通：请确认 s.platformharness.ltd 可访问', true);
        result.hidden = true;
      })
      .then(finish);
  });

  copyBtn.addEventListener('click', function () {
    if (!current) return;
    var done = function () {
      copyBtn.textContent = '已复制';
      setTimeout(function () { copyBtn.textContent = '复制'; }, 1500);
    };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(current).then(done, done);
      return;
    }
    var temp = document.createElement('textarea');
    temp.value = current;
    document.body.appendChild(temp);
    temp.select();
    try { document.execCommand('copy'); } catch (err) {}
    temp.remove();
    done();
  });

  statusSilent();
})();
