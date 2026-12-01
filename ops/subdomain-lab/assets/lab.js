/* 特效实验室 · Sandbox Lab —— 纯本地计算，零依赖 */
(function () {
  'use strict';

  var docEl = document.documentElement;
  var $ = function (id) { return document.getElementById(id); };
  var reduceMotion = !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);

  /* ---------------- theme ---------------- */
  var THEME_KEY = 'ph-lab-theme';
  var themeBtn = $('themeBtn'), themeIcon = $('themeIcon'), themeLabel = $('themeLabel');
  function applyTheme(t) {
    docEl.setAttribute('data-theme', t);
    var dark = t !== 'light';
    if (themeIcon) themeIcon.textContent = dark ? '\u263e' : '\u2600';
    if (themeLabel) themeLabel.textContent = dark ? '深色' : '浅色';
    if (themeBtn) themeBtn.setAttribute('aria-pressed', dark ? 'true' : 'false');
  }
  (function () {
    var saved = '';
    try { saved = localStorage.getItem(THEME_KEY) || ''; } catch (e) {}
    applyTheme(saved === 'light' ? 'light' : 'dark');
  })();
  if (themeBtn) themeBtn.addEventListener('click', function () {
    var next = docEl.getAttribute('data-theme') === 'light' ? 'dark' : 'light';
    applyTheme(next);
    try { localStorage.setItem(THEME_KEY, next); } catch (e) {}
  });

  /* ---------------- toast + copy ---------------- */
  var toastEl = $('toast'), toastTimer = 0;
  function toast(msg) {
    if (!toastEl) return;
    toastEl.textContent = msg;
    toastEl.classList.add('show');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { toastEl.classList.remove('show'); }, 1900);
  }
  function selectNode(el) {
    if (!el) return;
    try {
      var range = document.createRange();
      range.selectNodeContents(el);
      var sel = window.getSelection();
      sel.removeAllRanges();
      sel.addRange(range);
    } catch (e) {}
  }
  function copyText(text, btn, targetEl) {
    if (!text) { toast('没有可复制的内容'); return; }
    var done = function () {
      toast('已复制到剪贴板');
      if (btn) {
        var old = btn.textContent;
        btn.textContent = '已复制';
        setTimeout(function () { btn.textContent = old; }, 1100);
      }
    };
    var fallback = function () {
      try {
        var ta = document.createElement('textarea');
        ta.value = text; ta.setAttribute('readonly', '');
        ta.style.position = 'fixed'; ta.style.top = '-1000px';
        document.body.appendChild(ta); ta.select();
        var ok = document.execCommand && document.execCommand('copy');
        document.body.removeChild(ta);
        if (ok) done();
        else { selectNode(targetEl); toast('已选中代码，按 Ctrl/⌘ + C 复制'); }
      } catch (e) { selectNode(targetEl); toast('已选中代码，按 Ctrl/⌘ + C 复制'); }
    };
    if (navigator.clipboard && navigator.clipboard.writeText && window.isSecureContext) {
      navigator.clipboard.writeText(text).then(done, fallback);
    } else { fallback(); }
  }
  [].slice.call(document.querySelectorAll('[data-copy]')).forEach(function (b) {
    b.addEventListener('click', function () {
      var el = $(b.getAttribute('data-copy'));
      copyText(el ? el.textContent : '', b, el);
    });
  });

  /* ---------------- 01 毛玻璃 ---------------- */
  (function glassModule() {
    var card = $('gCard');
    if (!card) return;
    var inputs = { blur: $('gBlur'), alpha: $('gAlpha'), sat: $('gSat'), radius: $('gRadius'), border: $('gBorder') };
    var outs = { blur: $('gBlurV'), alpha: $('gAlphaV'), sat: $('gSatV'), radius: $('gRadiusV'), border: $('gBorderV') };
    var codeEl = $('gCode');
    var presets = {
      ios: { blur: 16, alpha: 14, sat: 165, radius: 20, border: 26 },
      geek: { blur: 24, alpha: 8, sat: 120, radius: 14, border: 38 },
      milk: { blur: 10, alpha: 34, sat: 180, radius: 28, border: 50 }
    };
    var state = { blur: 16, alpha: 14, sat: 165, radius: 20, border: 26 };

    function code() {
      return '.glass-card {\n'
        + '  backdrop-filter: blur(' + state.blur + 'px) saturate(' + state.sat + '%);\n'
        + '  -webkit-backdrop-filter: blur(' + state.blur + 'px) saturate(' + state.sat + '%);\n'
        + '  background: rgba(255, 255, 255, ' + (state.alpha / 100).toFixed(2) + ');\n'
        + '  border: 1px solid rgba(255, 255, 255, ' + (state.border / 100).toFixed(2) + ');\n'
        + '  border-radius: ' + state.radius + 'px;\n'
        + '  box-shadow: 0 18px 40px -22px rgba(0, 0, 0, .7),\n'
        + '              inset 0 1px 0 rgba(255, 255, 255, .35);\n'
        + '}';
    }

    function render() {
      card.style.setProperty('--g-blur', state.blur + 'px');
      card.style.setProperty('--g-alpha', (state.alpha / 100).toFixed(3));
      card.style.setProperty('--g-sat', state.sat + '%');
      card.style.setProperty('--g-radius', state.radius + 'px');
      card.style.setProperty('--g-border', (state.border / 100).toFixed(3));
      outs.blur.textContent = state.blur + 'px';
      outs.alpha.textContent = state.alpha + '%';
      outs.sat.textContent = state.sat + '%';
      outs.radius.textContent = state.radius + 'px';
      outs.border.textContent = state.border + '%';
      if (codeEl) codeEl.textContent = code();
    }

    function syncInputs() {
      inputs.blur.value = state.blur;
      inputs.alpha.value = state.alpha;
      inputs.sat.value = state.sat;
      inputs.radius.value = state.radius;
      inputs.border.value = state.border;
    }

    ['blur', 'alpha', 'sat', 'radius', 'border'].forEach(function (k) {
      if (!inputs[k]) return;
      inputs[k].addEventListener('input', function () {
        state[k] = parseInt(inputs[k].value, 10) || 0;
        render();
      });
    });

    var presetBtns = [].slice.call(document.querySelectorAll('[data-preset]'));
    presetBtns.forEach(function (b) {
      b.addEventListener('click', function () {
        var name = b.getAttribute('data-preset');
        if (!presets[name]) return;
        state = Object.assign({}, presets[name]);
        presetBtns.forEach(function (x) { x.classList.toggle('is-on', x === b); });
        syncInputs();
        render();
      });
    });

    var resetBtn = $('gReset');
    if (resetBtn) resetBtn.addEventListener('click', function () {
      state = Object.assign({}, presets.ios);
      presetBtns.forEach(function (x) { x.classList.toggle('is-on', x.getAttribute('data-preset') === 'ios'); });
      syncInputs();
      render();
      toast('已重置为 iOS 风');
    });

    render();
  })();

  /* ---------------- 02 3D 倾斜 ---------------- */
  (function tiltModule() {
    var stage = $('tStage'), card = $('tCard');
    if (!stage || !card) return;
    var angleIn = $('tAngle'), scaleIn = $('tScale'), smoothIn = $('tSmooth');
    var angleOut = $('tAngleV'), scaleOut = $('tScaleV'), smoothOut = $('tSmoothV');
    var glareIn = $('tGlare'), shadowIn = $('tShadow');
    var readout = $('tReadout'), codeEl = $('tCode');

    var target = { rx: 0, ry: 0 };
    var current = { rx: 0, ry: 0 };
    var rafId = 0;

    function opts() {
      return {
        angle: parseInt(angleIn.value, 10) || 0,
        scale: (parseInt(scaleIn.value, 10) || 100) / 100,
        smooth: parseInt(smoothIn.value, 10) || 14,
        glare: !!(glareIn && glareIn.checked),
        shadow: !!(shadowIn && shadowIn.checked)
      };
    }

    function code() {
      var o = opts();
      return "const card = document.querySelector('.tilt-card');\n"
        + 'const MAX = ' + o.angle + ';  // 最大角度\n'
        + "card.addEventListener('pointermove', function (e) {\n"
        + '  var r = card.getBoundingClientRect();\n'
        + '  var px = (e.clientX - r.left) / r.width - 0.5;\n'
        + '  var py = (e.clientY - r.top) / r.height - 0.5;\n'
        + "  card.style.transform = 'perspective(900px) scale(" + o.scale.toFixed(2) + ") '\n"
        + "    + 'rotateY(' + (px * MAX * 2).toFixed(1) + 'deg) rotateX(' + (-py * MAX * 2).toFixed(1) + 'deg)';\n"
        + "  card.style.setProperty('--tx', ((px + 0.5) * 100) + '%');\n"
        + "  card.style.setProperty('--ty', ((py + 0.5) * 100) + '%');\n"
        + '});';
    }

    function updateReadout() {
      if (readout) readout.textContent = current.rx.toFixed(1) + '\u00b0 / ' + current.ry.toFixed(1) + '\u00b0';
    }

    function tick() {
      var o = opts();
      var k = 0.5 - (Math.min(30, Math.max(6, o.smooth)) - 6) / 24 * 0.4;
      current.rx += (target.rx - current.rx) * k;
      current.ry += (target.ry - current.ry) * k;
      card.style.transform = 'perspective(900px) scale(' + o.scale + ') rotateY(' + current.ry.toFixed(2) + 'deg) rotateX(' + current.rx.toFixed(2) + 'deg)';
      card.style.boxShadow = o.shadow
        ? '0 26px 56px -24px rgba(0,0,0,.85), inset 0 1px 0 rgba(255,255,255,.32)'
        : '0 14px 30px -18px rgba(0,0,0,.5), inset 0 1px 0 rgba(255,255,255,.24)';
      updateReadout();
      if (Math.abs(target.rx - current.rx) > 0.05 || Math.abs(target.ry - current.ry) > 0.05) {
        rafId = requestAnimationFrame(tick);
      } else {
        rafId = 0;
      }
    }
    function kick() { if (!rafId) rafId = requestAnimationFrame(tick); }

    stage.addEventListener('pointermove', function (e) {
      var r = stage.getBoundingClientRect();
      var px = Math.min(1, Math.max(0, (e.clientX - r.left) / r.width));
      var py = Math.min(1, Math.max(0, (e.clientY - r.top) / r.height));
      var o = opts();
      target.ry = (px - 0.5) * 2 * o.angle;
      target.rx = -(py - 0.5) * 2 * o.angle;
      card.classList.add('is-hover');
      card.style.setProperty('--tx', (px * 100).toFixed(1) + '%');
      card.style.setProperty('--ty', (py * 100).toFixed(1) + '%');
      kick();
    });
    stage.addEventListener('pointerleave', function () {
      target.rx = 0; target.ry = 0;
      card.classList.remove('is-hover');
      card.style.setProperty('--tx', '50%');
      card.style.setProperty('--ty', '50%');
      kick();
    });

    [angleIn, scaleIn, smoothIn].forEach(function (el) {
      if (el) el.addEventListener('input', function () {
        angleOut.textContent = angleIn.value + '\u00b0';
        scaleOut.textContent = ((parseInt(scaleIn.value, 10) || 100) / 100).toFixed(2);
        smoothOut.textContent = smoothIn.value;
        if (codeEl) codeEl.textContent = code();
        kick();
      });
    });
    [glareIn, shadowIn].forEach(function (el) {
      if (el) el.addEventListener('change', function () {
        var on = !glareIn || glareIn.checked;
        card.classList.toggle('no-glare', !on);
        if (!on) card.classList.remove('is-hover');
        if (codeEl) codeEl.textContent = code();
        kick();
      });
    });

    angleOut.textContent = angleIn.value + '\u00b0';
    scaleOut.textContent = ((parseInt(scaleIn.value, 10) || 100) / 100).toFixed(2);
    smoothOut.textContent = smoothIn.value;
    if (codeEl) codeEl.textContent = code();
    updateReadout();
  })();

  /* ---------------- 03 故障文字 / 打字机 ---------------- */
  (function glitchModule() {
    var demo = $('gDemo'), line = $('glitchLine'), typeOut = $('typeOut'), caret = $('typeCaret');
    if (!demo || !line || !typeOut) return;
    var textIn = $('gText'), ampIn = $('gAmp'), speedIn = $('gSpeed');
    var ampOut = $('gAmpV'), speedOut = $('gSpeedV');
    var modeLabel = $('glitchMode'), stat = $('glitchStat'), codeEl = $('glitchCode');
    var replayBtn = $('gReplay');
    var modeBtns = [].slice.call(document.querySelectorAll('[data-mode]'));
    var mode = 'both', typeTimer = 0;

    function text() {
      var v = (textIn && textIn.value ? textIn.value : '').trim();
      return v || 'SIGNAL LOST';
    }
    function amp() { return (parseInt(ampIn.value, 10) || 0) / 10 * 8; }

    function code() {
      return '.glitch {\n'
        + '  position: relative;\n'
        + '  color: #fff;\n'
        + '}\n'
        + '.glitch::before,\n'
        + '.glitch::after {\n'
        + '  content: attr(data-text);\n'
        + '  position: absolute;\n'
        + '  inset: 0;\n'
        + '  pointer-events: none;\n'
        + '}\n'
        + '.glitch::before {\n'
        + '  color: #5eead4;\n'
        + '  clip-path: inset(0 0 55% 0);\n'
        + '  animation: glitch-a 2.6s infinite steps(2, end);\n'
        + '}\n'
        + '.glitch::after {\n'
        + '  color: #f472b6;\n'
        + '  clip-path: inset(45% 0 0 0);\n'
        + '  animation: glitch-b 2.2s infinite steps(2, end);\n'
        + '}\n'
        + '/* 位移幅度 ' + amp().toFixed(2) + 'px；打字间隔 ' + (parseInt(speedIn.value, 10) || 70) + 'ms */';
    }

    function syncStat() {
      if (stat) stat.textContent = text().length + ' 字';
      if (modeLabel) modeLabel.textContent = mode === 'both' ? '故障 + 打字机' : (mode === 'glitch' ? '只要故障' : '只要打字');
    }

    function typeOnce() {
      clearTimeout(typeTimer);
      var str = text(), i = 0;
      typeOut.textContent = '';
      if (caret) caret.classList.remove('is-hidden');
      var step = parseInt(speedIn && speedIn.value, 10) || 70;
      (function next() {
        if (i >= str.length) { typeTimer = 0; return; }
        typeOut.textContent += str.charAt(i++);
        typeTimer = setTimeout(next, step);
      })();
    }

    function renderText() {
      var str = text();
      line.textContent = str;
      line.setAttribute('data-text', str);
      demo.style.setProperty('--amp', amp().toFixed(2) + 'px');
      if (codeEl) codeEl.textContent = code();
      syncStat();
    }

    function applyMode() {
      demo.classList.remove('mode-both', 'mode-glitch', 'mode-type');
      demo.classList.add('mode-' + mode);
      syncStat();
      if (mode === 'type' || mode === 'both') typeOnce();
      else clearTimeout(typeTimer);
    }

    modeBtns.forEach(function (b) {
      b.addEventListener('click', function () {
        mode = b.getAttribute('data-mode');
        modeBtns.forEach(function (x) { x.classList.toggle('is-on', x === b); });
        applyMode();
      });
    });

    if (textIn) textIn.addEventListener('input', function () { renderText(); if (mode !== 'glitch') typeOnce(); });
    if (ampIn) ampIn.addEventListener('input', function () {
      ampOut.textContent = ampIn.value;
      demo.style.setProperty('--amp', amp().toFixed(2) + 'px');
      if (codeEl) codeEl.textContent = code();
    });
    if (speedIn) speedIn.addEventListener('input', function () {
      speedOut.textContent = speedIn.value + 'ms';
      if (codeEl) codeEl.textContent = code();
    });
    if (replayBtn) replayBtn.addEventListener('click', function () { applyMode(); typeOnce(); });

    renderText();
    applyMode();
  })();

  /* ---------------- 04 Canvas 粒子 ---------------- */
  (function particlesModule() {
    var canvas = $('pCanvas');
    if (!canvas || !canvas.getContext) return;
    var ctx = canvas.getContext('2d');
    var countIn = $('pCount'), speedIn = $('pSpeed'), linkIn = $('pLink');
    var countOut = $('pCountV'), speedOut = $('pSpeedV'), linkOut = $('pLinkV');
    var linksIn = $('pLinks'), pauseBtn = $('pPause'), fpsEl = $('pFps'), codeEl = $('pCode');
    var paletteBtns = [].slice.call(document.querySelectorAll('[data-palette]'));

    var PALETTES = { teal: ['#5eead4', '#7bd3ff'], violet: ['#a78bfa', '#7bd3ff'], amber: ['#fbbf24', '#fb7185'] };
    var W = 0, H = 0, dpr = 1;
    var particles = [];
    var pointer = { x: -999, y: -999 };
    var rafId = 0, paused = reduceMotion, visible = true;
    var fpsFrames = 0, fpsLast = 0;
    var palette = 'teal';

    function opts() {
      return {
        count: parseInt(countIn && countIn.value, 10) || 90,
        speed: (parseInt(speedIn && speedIn.value, 10) || 6) / 10,
        link: parseInt(linkIn && linkIn.value, 10) || 0,
        links: !linksIn || linksIn.checked
      };
    }

    function code() {
      var o = opts();
      return 'const canvas = document.querySelector("#pCanvas");\n'
        + 'const ctx = canvas.getContext("2d");\n'
        + 'const N = ' + o.count + ', SPEED = ' + o.speed.toFixed(1) + ', LINK = ' + o.link + ';\n'
        + '// 每帧：移动 + 边缘回卷 + 距离小于 LINK 的粒子连线\n'
        + '// 指针 90px 内轻微推开；密度越高越吃 CPU\n'
        + '// 低端机建议 N <= 60、LINK <= 100';
    }

    function size() {
      var rect = canvas.getBoundingClientRect();
      dpr = Math.min(2, window.devicePixelRatio || 1);
      W = Math.max(1, Math.round(rect.width));
      H = Math.max(1, Math.round(rect.height));
      canvas.width = Math.round(W * dpr);
      canvas.height = Math.round(H * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    }

    function pickColor() {
      var p = PALETTES[palette] || PALETTES.teal;
      return p[Math.random() < 0.5 ? 0 : 1];
    }

    function build() {
      var n = opts().count;
      particles = [];
      for (var i = 0; i < n; i++) {
        particles.push({
          x: Math.random() * W, y: Math.random() * H,
          vx: (Math.random() - 0.5) * 2, vy: (Math.random() - 0.5) * 2,
          r: 1 + Math.random() * 1.8, c: pickColor()
        });
      }
    }

    function paint(animateLinks) {
      ctx.clearRect(0, 0, W, H);
      var o = opts(), i, j, p, q, dx, dy, d2;
      for (i = 0; i < particles.length; i++) {
        p = particles[i];
        ctx.beginPath();
        ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2);
        ctx.fillStyle = p.c;
        ctx.globalAlpha = 0.85;
        ctx.fill();
      }
      if (animateLinks && o.links && o.link > 0) {
        for (i = 0; i < particles.length; i++) {
          p = particles[i];
          for (j = i + 1; j < particles.length; j++) {
            q = particles[j];
            dx = p.x - q.x; dy = p.y - q.y; d2 = dx * dx + dy * dy;
            if (d2 < o.link * o.link) {
              ctx.strokeStyle = p.c;
              ctx.globalAlpha = (1 - Math.sqrt(d2) / o.link) * 0.5;
              ctx.lineWidth = 0.7;
              ctx.beginPath(); ctx.moveTo(p.x, p.y); ctx.lineTo(q.x, q.y); ctx.stroke();
            }
          }
        }
      }
      ctx.globalAlpha = 1;
    }

    function frame(now) {
      rafId = 0;
      if (paused || !visible) return;
      var o = opts(), i, p, dx, dy, dist;
      ctx.clearRect(0, 0, W, H);
      for (i = 0; i < particles.length; i++) {
        p = particles[i];
        p.x += p.vx * o.speed;
        p.y += p.vy * o.speed;
        dx = p.x - pointer.x; dy = p.y - pointer.y;
        dist = Math.sqrt(dx * dx + dy * dy);
        if (dist < 90 && dist > 0.01) {
          p.x += (dx / dist) * (90 - dist) * 0.035;
          p.y += (dy / dist) * (90 - dist) * 0.035;
        }
        if (p.x < -20) p.x = W + 20; else if (p.x > W + 20) p.x = -20;
        if (p.y < -20) p.y = H + 20; else if (p.y > H + 20) p.y = -20;
      }
      paint(true);
      fpsFrames++;
      if (now - fpsLast > 480) {
        var fps = Math.round(fpsFrames * 1000 / (now - fpsLast));
        fpsFrames = 0; fpsLast = now;
        if (fpsEl) fpsEl.textContent = String(fps);
      }
      rafId = requestAnimationFrame(frame);
    }

    function start() {
      if (!rafId && !paused && visible) { fpsLast = performance.now(); fpsFrames = 0; rafId = requestAnimationFrame(frame); }
    }
    function stop() { if (rafId) { cancelAnimationFrame(rafId); rafId = 0; } }
    function setPaused(v) {
      paused = v;
      if (pauseBtn) pauseBtn.textContent = paused ? '继续' : '暂停';
      if (paused) { stop(); paint(true); } else start();
    }
    function rebuild() {
      size();
      build();
      if (codeEl) codeEl.textContent = code();
      if (paused) paint(true); else start();
    }

    canvas.addEventListener('pointermove', function (e) {
      var r = canvas.getBoundingClientRect();
      pointer.x = e.clientX - r.left;
      pointer.y = e.clientY - r.top;
    });
    canvas.addEventListener('pointerleave', function () { pointer.x = -999; pointer.y = -999; });

    [countIn, speedIn, linkIn].forEach(function (el) {
      if (el) el.addEventListener('input', function () {
        countOut.textContent = countIn.value;
        speedOut.textContent = ((parseInt(speedIn.value, 10) || 0) / 10).toFixed(1);
        linkOut.textContent = linkIn.value;
        rebuild();
      });
    });
    if (linksIn) linksIn.addEventListener('change', function () {
      if (codeEl) codeEl.textContent = code();
      if (paused) paint(true);
    });
    paletteBtns.forEach(function (b) {
      b.addEventListener('click', function () {
        palette = b.getAttribute('data-palette');
        paletteBtns.forEach(function (x) { x.classList.toggle('is-on', x === b); });
        for (var i = 0; i < particles.length; i++) particles[i].c = pickColor();
        if (paused) paint(true);
      });
    });
    if (pauseBtn) pauseBtn.addEventListener('click', function () { setPaused(!paused); });

    if ('ResizeObserver' in window) {
      new ResizeObserver(function () { rebuild(); }).observe(canvas);
    } else {
      window.addEventListener('resize', rebuild);
    }
    if ('IntersectionObserver' in window) {
      new IntersectionObserver(function (entries) {
        entries.forEach(function (en) {
          visible = en.isIntersecting;
          if (visible) start(); else stop();
        });
      }, { threshold: 0.05 }).observe(canvas);
    }
    document.addEventListener('visibilitychange', function () {
      if (document.hidden) stop(); else if (!paused && visible) start();
    });

    countOut.textContent = countIn.value;
    speedOut.textContent = ((parseInt(speedIn.value, 10) || 0) / 10).toFixed(1);
    linkOut.textContent = linkIn.value;
    if (codeEl) codeEl.textContent = code();
    rebuild();
    if (pauseBtn) pauseBtn.textContent = paused ? '继续' : '暂停';
    if (paused) paint(true);
  })();
})();
