/* Platform Harness Sandbox - toolkit: Base64/hash, fake terminal, password generator */
(function () {
  'use strict';

  var modal = document.getElementById('toolModal');
  if (!modal) return;

  function $(id) { return document.getElementById(id); }
  var docEl = document.documentElement;
  var lastTrigger = null;

  /* ---------- modal shell ---------- */
  var tabs = [].slice.call(modal.querySelectorAll('[data-tm-tab]'));
  var pages = [].slice.call(modal.querySelectorAll('[data-tm-page]'));

  function activateTab(name, focusTab) {
    tabs.forEach(function (t) {
      var on = t.getAttribute('data-tm-tab') === name;
      t.classList.toggle('on', on);
      t.setAttribute('aria-selected', on ? 'true' : 'false');
      t.tabIndex = on ? 0 : -1;
      if (on && focusTab) t.focus();
    });
    pages.forEach(function (p) {
      var on = p.getAttribute('data-tm-page') === name;
      p.classList.toggle('on', on);
      p.hidden = !on;
    });
    if (name === 'term') {
      var ti = $('termInput');
      if (ti) setTimeout(function () { ti.focus(); }, 30);
    } else if (name === 'base64') {
      var bi = $('tmB64In');
      if (bi && !bi.value) setTimeout(function () { bi.focus(); }, 30);
    }
  }

  function openTool(name, trigger) {
    lastTrigger = trigger || null;
    modal.hidden = false;
    docEl.classList.add('tm-lock');
    activateTab(name || 'base64');
    var closeBtn = $('tmClose');
    if (closeBtn) setTimeout(function () { closeBtn.focus(); }, 30);
    if (name === 'base64') refreshB64();
    if (name === 'pass') genPassword();
    if (name === 'term') {
      setTimeout(function () {
        var log = $('termLog');
        if (log) log.scrollTop = log.scrollHeight;
      }, 40);
    }
  }

  function closeTool() {
    modal.hidden = true;
    docEl.classList.remove('tm-lock');
    if (lastTrigger && lastTrigger.focus) lastTrigger.focus();
    lastTrigger = null;
  }

  modal.addEventListener('click', function (ev) {
    var t = ev.target;
    if (t && t.getAttribute && t.getAttribute('data-tm-close') !== null) closeTool();
  });
  var closeBtn = $('tmClose');
  if (closeBtn) closeBtn.addEventListener('click', closeTool);
  document.addEventListener('keydown', function (ev) {
    if (modal.hidden) return;
    if (ev.key === 'Escape') { ev.preventDefault(); closeTool(); return; }
    if (ev.key === 'Tab') {
      var focusables = [].slice.call(modal.querySelectorAll('button, [href], input, textarea, select, [tabindex]'))
        .filter(function (el) { return !el.disabled && el.tabIndex >= 0 && el.offsetParent !== null; });
      if (!focusables.length) return;
      var first = focusables[0], last = focusables[focusables.length - 1];
      if (ev.shiftKey && document.activeElement === first) { ev.preventDefault(); last.focus(); }
      else if (!ev.shiftKey && document.activeElement === last) { ev.preventDefault(); first.focus(); }
    }
  });

  tabs.forEach(function (t) {
    t.addEventListener('click', function () { activateTab(t.getAttribute('data-tm-tab')); });
    t.addEventListener('keydown', function (ev) {
      var i = tabs.indexOf(t), next = -1;
      if (ev.key === 'ArrowRight') next = (i + 1) % tabs.length;
      else if (ev.key === 'ArrowLeft') next = (i - 1 + tabs.length) % tabs.length;
      else if (ev.key === 'Home') next = 0;
      else if (ev.key === 'End') next = tabs.length - 1;
      if (next < 0) return;
      ev.preventDefault();
      activateTab(tabs[next].getAttribute('data-tm-tab'), true);
    });
  });

  [].slice.call(document.querySelectorAll('[data-tool]')).forEach(function (card) {
    card.addEventListener('click', function () {
      var name = card.getAttribute('data-tool');
      openTool(name === 'terminal' ? 'term' : name, card);
    });
  });

  /* ---------- shared helpers ---------- */
  function flash(btn, text) {
    if (!btn) return;
    if (btn.getAttribute('data-label') === null) btn.setAttribute('data-label', btn.textContent);
    btn.textContent = text;
    clearTimeout(btn.__t);
    btn.__t = setTimeout(function () { btn.textContent = btn.getAttribute('data-label'); }, 1300);
  }

  function copyText(text, btn) {
    if (!text) return;
    function ok() { flash(btn, '已复制'); }
    function legacy() {
      var ta = document.createElement('textarea');
      ta.value = text;
      ta.setAttribute('readonly', '');
      ta.style.cssText = 'position:fixed;left:-9999px;top:0;opacity:0';
      document.body.appendChild(ta);
      ta.select();
      try { document.execCommand('copy'); ok(); } catch (e) { flash(btn, '复制失败'); }
      ta.parentNode.removeChild(ta);
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(ok, legacy);
    } else legacy();
  }

  /* ---------- Base64 + hashes ---------- */
  var b64In = $('tmB64In'), b64Out = $('tmB64Out'), b64Count = $('tmB64InCount');
  var b64State = $('tmB64State'), b64Url = $('tmB64Url'), b64OutTitle = $('tmB64OutTitle');
  var b64Mode = 'encode';
  var hashToken = 0;

  function b64Encode(str, urlSafe) {
    var bytes = new TextEncoder().encode(str);
    var bin = '', i, chunk = 0x8000;
    for (i = 0; i < bytes.length; i += chunk) {
      bin += String.fromCharCode.apply(null, bytes.subarray(i, i + chunk));
    }
    var out = btoa(bin);
    if (urlSafe) out = out.replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
    return out;
  }

  function b64Decode(str, urlSafe) {
    var s = String(str).replace(/\s+/g, '');
    if (urlSafe || /[-_]/.test(s)) s = s.replace(/-/g, '+').replace(/_/g, '/');
    var rem = s.length % 4;
    if (rem === 1) throw new Error('长度不完整，可能少了字符');
    if (rem) s += rem === 2 ? '==' : '=';
    var bin;
    try { bin = atob(s); } catch (e) { throw new Error('不是合法的 Base64 文本'); }
    var bytes = new Uint8Array(bin.length);
    for (var i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    try {
      return new TextDecoder('utf-8', { fatal: true }).decode(bytes);
    } catch (e2) {
      return { warn: true, text: new TextDecoder('utf-8').decode(bytes) };
    }
  }

  function toHex(buf) {
    var b = new Uint8Array(buf), out = '', i;
    for (i = 0; i < b.length; i++) out += ('0' + b[i].toString(16)).slice(-2);
    return out;
  }

  function setHash(id, value) {
    var el = $(id);
    if (el) el.textContent = value || '—';
  }

  function refreshHashes(text) {
    var token = ++hashToken;
    var c = window.crypto || window.msCrypto;
    if (!c || !c.subtle) {
      setHash('tmHash1', '当前环境不支持');
      setHash('tmHash256', 'Web Crypto（需 HTTPS）');
      setHash('tmHash512', '当前环境不支持');
      return;
    }
    if (!text) {
      setHash('tmHash1', '—'); setHash('tmHash256', '—'); setHash('tmHash512', '—');
      return;
    }
    var data = new TextEncoder().encode(text);
    [['SHA-1', 'tmHash1'], ['SHA-256', 'tmHash256'], ['SHA-512', 'tmHash512']].forEach(function (pair) {
      c.subtle.digest(pair[0], data).then(function (buf) {
        if (token === hashToken) setHash(pair[1], toHex(buf));
      }, function () {
        if (token === hashToken) setHash(pair[1], '计算失败');
      });
    });
  }

  function refreshB64() {
    if (!b64In) return;
    var raw = b64In.value;
    if (b64Count) b64Count.textContent = raw.length + ' 字符';
    if (!raw) {
      if (b64Out) b64Out.textContent = '';
      if (b64State) { b64State.textContent = '等待输入'; b64State.className = 'tm-hint'; }
      if (b64OutTitle) b64OutTitle.textContent = b64Mode === 'encode' ? 'Base64 输出' : '解码结果';
      refreshHashes('');
      return;
    }
    var urlSafe = !!(b64Url && b64Url.checked);
    try {
      if (b64Mode === 'encode') {
        var enc = b64Encode(raw, urlSafe);
        if (b64Out) b64Out.textContent = enc;
        if (b64OutTitle) b64OutTitle.textContent = 'Base64 输出';
        if (b64State) {
          b64State.textContent = '已编码 · ' + new TextEncoder().encode(raw).length + ' 字节 → ' + enc.length + ' 字符';
          b64State.className = 'tm-hint t-ok';
        }
      } else {
        var dec = b64Decode(raw, urlSafe);
        var text = typeof dec === 'string' ? dec : dec.text;
        if (b64Out) b64Out.textContent = text;
        if (b64OutTitle) b64OutTitle.textContent = '解码结果';
        if (b64State) {
          b64State.textContent = (dec && dec.warn ? '解码完成（含无法识别字节，已替换） · ' : '已解码 · ')
            + new TextEncoder().encode(text).length + ' 字节';
          b64State.className = 'tm-hint ' + (dec && dec.warn ? 't-high' : 't-ok');
        }
      }
    } catch (err) {
      if (b64Out) b64Out.textContent = '';
      if (b64State) { b64State.textContent = (err && err.message) || '无法转换这段内容'; b64State.className = 'tm-hint t-bad'; }
    }
    refreshHashes(raw);
  }

  var b64Timer = 0;
  if (b64In) {
    b64In.addEventListener('input', function () {
      if (b64Timer) clearTimeout(b64Timer);
      b64Timer = setTimeout(refreshB64, 110);
    });
  }
  [].slice.call(modal.querySelectorAll('[data-b64-mode]')).forEach(function (btn) {
    btn.addEventListener('click', function () {
      b64Mode = btn.getAttribute('data-b64-mode');
      [].slice.call(modal.querySelectorAll('[data-b64-mode]')).forEach(function (b) {
        var on = b === btn;
        b.classList.toggle('on', on);
        b.setAttribute('aria-pressed', on ? 'true' : 'false');
      });
      refreshB64();
    });
  });
  if (b64Url) b64Url.addEventListener('change', refreshB64);
  var b64Copy = $('tmB64Copy');
  if (b64Copy) b64Copy.addEventListener('click', function () {
    var v = b64Out ? b64Out.textContent : '';
    if (v) copyText(v, b64Copy); else flash(b64Copy, '没有内容');
  });
  var b64Swap = $('tmB64Swap');
  if (b64Swap) b64Swap.addEventListener('click', function () {
    var v = b64Out ? b64Out.textContent : '';
    if (!v || !b64In) return;
    b64In.value = v;
    b64Mode = b64Mode === 'encode' ? 'decode' : 'encode';
    [].slice.call(modal.querySelectorAll('[data-b64-mode]')).forEach(function (b) {
      var on = b.getAttribute('data-b64-mode') === b64Mode;
      b.classList.toggle('on', on);
      b.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
    refreshB64();
  });
  var b64Clear = $('tmB64Clear');
  if (b64Clear) b64Clear.addEventListener('click', function () {
    if (b64In) { b64In.value = ''; b64In.focus(); }
    refreshB64();
  });
  [].slice.call(modal.querySelectorAll('[data-copy]')).forEach(function (b) {
    b.addEventListener('click', function () {
      var src = $(b.getAttribute('data-copy'));
      var v = src ? src.textContent : '';
      if (v && v !== '—') copyText(v, b); else flash(b, '暂无结果');
    });
  });

  /* ---------- fake terminal ---------- */
  var termLog = $('termLog'), termForm = $('termForm'), termInput = $('termInput');
  var termHistory = [], termPos = -1, termHintTimer = 0;
  var FILES = {
    'README.md': [
      '# Platform Harness Sandbox',
      '',
      '这是一个纯前端沙盒站点，用来先把东西跑通，再决定要不要搬回主站。',
      '当前这台“终端”只是浏览器里的模拟器：命令不会真的执行。',
      '',
      '- 工具箱：Base64 / 哈希、密码生成',
      '- 效果演示：/effects/',
      '- 主站：https://www.platformharness.ltd'
    ],
    'notes.txt': [
      '2026-10-27  二级域名与证书自动续期跑通',
      '2026-10-28  接手手册写好，下一个 agent 可以直接开工',
      '2026-10-29  把小工具区的三个模块从占位换成真的',
      '待办：天气卡的三日预报再做得轻一点'
    ],
    '.plan': [
      '功能优先级（从高到低）：',
      '1. 保持页面轻，别为了彩蛋加载几百 KB',
      '2. 能在本地算的，就不要发请求',
      '3. 所有“假”的东西都要写在明面上',
      '',
      '还没想好：GitHub 看板、WebSocket 聊天室、电池与 Ping。'
    ]
  };

  function termFocus() { if (termInput) termInput.focus(); }

  function termPrint(text, cls) {
    if (!termLog) return;
    String(text).split('\n').forEach(function (line) {
      var div = document.createElement('div');
      div.className = 'term-line' + (cls ? ' ' + cls : '');
      if (line === '') div.innerHTML = '&nbsp;';
      else div.textContent = line;
      termLog.appendChild(div);
    });
    termLog.scrollTop = termLog.scrollHeight;
  }

  function termClear() { if (termLog) termLog.replaceChildren(); }
  function stopTermHint() { if (termHintTimer) { clearTimeout(termHintTimer); termHintTimer = 0; } }

  function themeCmd(arg) {
    var btn = document.getElementById('themeBtn');
    var cur = docEl.getAttribute('data-theme') === 'dark' ? 'dark' : 'light';
    if (!arg) return '当前主题：' + cur + '（用法：theme dark | theme light）';
    if (arg !== 'dark' && arg !== 'light') return 'theme: 只接受 dark 或 light';
    if (!btn) return '主题切换不可用';
    if (arg !== cur) btn.click();
    return '已切换到 ' + arg;
  }

  function statsCmd() {
    var v = document.getElementById('stViews');
    var vi = document.getElementById('stVisits');
    var vu = document.getElementById('stVisitors');
    if (!v) return '统计卡不可用';
    return '总浏览量  ' + (v.textContent || '-') + '\n'
      + '访问数    ' + (vi ? vi.textContent : '-') + '\n'
      + '游客数    ' + (vu ? vu.textContent : '-') + '\n'
      + '数据来自本站自建计数服务，不记录 IP。';
  }

  function runCommand(raw) {
    var input = raw.trim();
    if (!input) return;
    termPrint('guest@sandbox:~$ ' + input, 't-cmd');
    termHistory.push(input);
    if (termHistory.length > 40) termHistory.shift();
    termPos = -1;
    var parts = input.split(/\s+/);
    var cmd = parts[0].toLowerCase();
    var rest = input.slice(parts[0].length).trim();
    if (cmd === 'help') {
      termPrint('可用命令：', 't-dim');
      termPrint('  help              这份说明', 't-dim');
      termPrint('  ls / cat FILE     看看沙盒里有什么', 't-dim');
      termPrint('  pwd / whoami      当前目录与身份', 't-dim');
      termPrint('  date / uptime     时间与运行时长', 't-dim');
      termPrint('  uname -a          系统信息（都是编的）', 't-dim');
      termPrint('  echo TEXT         原样打印', 't-dim');
      termPrint('  stats             读首页统计卡的数字', 't-dim');
      termPrint('  theme dark|light  切换站点主题', 't-dim');
      termPrint('  open b64|pass|term  跳到对应工具', 't-dim');
      termPrint('  ping / banner / clear / exit', 't-dim');
      termPrint('提示：↑ ↓ 翻历史，Tab 补全命令。', 't-dim');
      return;
    }
    if (cmd === 'ls') {
      termPrint('README.md   notes.txt   .plan', '');
      termPrint('（.plan 是隐藏文件，直接 cat 也能看）', 't-dim');
      return;
    }
    if (cmd === 'cat') {
      var name = rest.replace(/^["']|["']$/g, '');
      if (!name) { termPrint('用法：cat README.md', 't-dim'); return; }
      if (FILES[name]) { termPrint(FILES[name].join('\n'), ''); return; }
      termPrint('cat: ' + name + ': No such file or directory', 't-bad');
      return;
    }
    if (cmd === 'pwd') { termPrint('/home/guest/sandbox', ''); return; }
    if (cmd === 'whoami') { termPrint('guest', ''); return; }
    if (cmd === 'date') { termPrint(new Date().toLocaleString('zh-CN', { hour12: false }), ''); return; }
    if (cmd === 'uptime') {
      var mins = Math.max(1, Math.round(performance.now() / 60000));
      termPrint('up ' + mins + ' min, 1 user, load average: 0.00, 0.01, 0.03', '');
      return;
    }
    if (cmd === 'uname') {
      termPrint(rest.indexOf('-a') >= 0
        ? 'Sandbox 6.1.0-ph #1 SMP PREEMPT x86_64 GNU/Linux（假的）'
        : 'Sandbox', '');
      return;
    }
    if (cmd === 'echo') { termPrint(rest, ''); return; }
    if (cmd === 'stats') { termPrint(statsCmd(), ''); return; }
    if (cmd === 'theme') { termPrint(themeCmd(rest.split(/\s+/)[0] || ''), ''); return; }
    if (cmd === 'open') {
      var target = rest.toLowerCase();
      if (target === 'b64' || target === 'base64') { activateTab('base64'); return; }
      if (target === 'pass' || target === 'password') { activateTab('pass'); return; }
      if (target === 'term' || target === 'terminal') { activateTab('term'); return; }
      termPrint('open: 可用 b64 | pass | term', 't-dim');
      return;
    }
    if (cmd === 'banner') {
      termPrint('+----------------------------------+\n'
        + '|  Platform Harness . Sandbox v1.0 |\n'
        + '|  build it here, ship it later    |\n'
        + '+----------------------------------+', 't-ok');
      return;
    }
    if (cmd === 'clear') { termClear(); return; }
    if (cmd === 'exit') { closeTool(); return; }
    if (cmd === 'sudo') { termPrint('guest is not in the sudoers file. This incident has been ignored.（玩笑）', 't-high'); return; }
    if (cmd === 'rm') { termPrint('rm: 这是个假终端，删不掉任何东西，也不打算真的执行。', 't-high'); return; }
    if (cmd === 'ping') {
      termPrint('PING sandbox (10.0.0.2): 56 data bytes', 't-dim');
      for (var k = 0; k < 3; k++) {
        (function (i) {
          setTimeout(function () {
            termPrint('64 bytes from 127.0.0.1: icmp_seq=' + i + ' ttl=64 time=0.0' + (1 + i) + ' ms', '');
          }, 240 * (i + 1));
        })(k);
      }
      return;
    }
    termPrint('command not found: ' + parts[0] + '　输入 help 查看可用命令', 't-bad');
  }

  if (termForm) {
    termForm.addEventListener('submit', function (ev) {
      ev.preventDefault();
      var v = termInput ? termInput.value : '';
      if (termInput) termInput.value = '';
      runCommand(v);
      termFocus();
    });
  }
  if (termInput) {
    termInput.addEventListener('keydown', function (ev) {
      if (ev.key === 'ArrowUp') {
        if (!termHistory.length) return;
        ev.preventDefault();
        termPos = termPos < 0 ? termHistory.length - 1 : Math.max(0, termPos - 1);
        termInput.value = termHistory[termPos];
        setTimeout(function () { termInput.setSelectionRange(termInput.value.length, termInput.value.length); }, 0);
      } else if (ev.key === 'ArrowDown') {
        if (termPos < 0) return;
        ev.preventDefault();
        termPos++;
        if (termPos >= termHistory.length) { termPos = -1; termInput.value = ''; return; }
        termInput.value = termHistory[termPos];
      } else if (ev.key === 'Tab') {
        ev.preventDefault();
        var cmds = ['help', 'ls', 'cat', 'pwd', 'whoami', 'date', 'uptime', 'uname', 'echo', 'stats', 'theme', 'open', 'banner', 'clear', 'exit', 'ping'];
        var v = termInput.value.trim();
        var hit = cmds.filter(function (c) { return c.indexOf(v) === 0; });
        if (hit.length === 1) termInput.value = hit[0] + ' ';
        else if (hit.length > 1) termPrint(hit.join('   '), 't-dim');
      }
    });
  }
  var termClearBtn = $('termClear');
  if (termClearBtn) termClearBtn.addEventListener('click', function () { termClear(); termFocus(); });
  if (termLog) termLog.addEventListener('click', termFocus);

  /* ---------- password generator ---------- */
  var POOLS = {
    upper: 'ABCDEFGHIJKLMNOPQRSTUVWXYZ',
    lower: 'abcdefghijklmnopqrstuvwxyz',
    digit: '0123456789',
    symbol: '!@#$%^&*()-_=+[]{};:,.?/'
  };
  var AMBIGUOUS = '0O1lI|';
  var pwValue = $('pwValue'), pwFill = $('pwFill'), pwGrade = $('pwGrade'), pwEntropy = $('pwEntropy');
  var pwLen = $('pwLen'), pwLenVal = $('pwLenVal');
  var pwCopyBtn = $('pwCopy'), pwRegen = $('pwRegen');

  function randInt(n) {
    var c = window.crypto || window.msCrypto;
    if (c && c.getRandomValues) {
      var lim = Math.floor(4294967296 / n) * n;
      var a = new Uint32Array(1);
      for (;;) { c.getRandomValues(a); if (a[0] < lim) return a[0] % n; }
    }
    return Math.floor(Math.random() * n);
  }

  function currentPools() {
    var noAmbig = $('pwNoAmbig') && $('pwNoAmbig').checked;
    var list = [];
    [['upper', 'pwUpper'], ['lower', 'pwLower'], ['digit', 'pwDigit'], ['symbol', 'pwSymbol']].forEach(function (pair) {
      var cb = $(pair[1]);
      if (!cb || !cb.checked) return;
      var chars = POOLS[pair[0]].split('').filter(function (ch) { return !noAmbig || AMBIGUOUS.indexOf(ch) < 0; });
      if (chars.length) list.push(chars);
    });
    return list;
  }

  function shuffle(arr) {
    for (var i = arr.length - 1; i > 0; i--) {
      var j = randInt(i + 1);
      var t = arr[i]; arr[i] = arr[j]; arr[j] = t;
    }
    return arr;
  }

  function genPassword() {
    if (!pwValue) return;
    var sets = currentPools();
    var len = pwLen ? (parseInt(pwLen.value, 10) || 20) : 20;
    if (pwLenVal) pwLenVal.textContent = len;
    if (!sets.length) {
      pwValue.textContent = '—';
      if (pwFill) { pwFill.style.width = '0%'; pwFill.className = 'pw-fill'; }
      if (pwGrade) { pwGrade.textContent = '未选择字符集'; pwGrade.className = 'pw-grade'; }
      if (pwEntropy) pwEntropy.textContent = '至少勾选一类字符才能生成。';
      return;
    }
    var pool = [].concat.apply([], sets);
    var chars = [];
    sets.forEach(function (set) { chars.push(set[randInt(set.length)]); });
    while (chars.length < len) chars.push(pool[randInt(pool.length)]);
    var pwd = shuffle(chars).slice(0, len).join('');
    pwValue.textContent = pwd;
    var bits = Math.round(len * Math.log(pool.length) / Math.LN2);
    var grade = '弱', cls = 'g1';
    if (bits >= 100) { grade = '极强'; cls = 'g4'; }
    else if (bits >= 78) { grade = '很强'; cls = 'g3'; }
    else if (bits >= 56) { grade = '强'; cls = 'g3'; }
    else if (bits >= 40) { grade = '一般'; cls = 'g2'; }
    if (pwFill) { pwFill.className = 'pw-fill ' + cls; pwFill.style.width = Math.min(100, Math.round(bits / 128 * 100)) + '%'; }
    if (pwGrade) { pwGrade.textContent = grade + ' · ' + bits + ' bit'; pwGrade.className = 'pw-grade ' + cls; }
    if (pwEntropy) pwEntropy.textContent = '字符池 ' + pool.length + ' 个 · ' + len + ' 位 · 约 ' + bits + ' bit 熵（本地随机数）';
  }

  if (pwLen) pwLen.addEventListener('input', genPassword);
  ['pwUpper', 'pwLower', 'pwDigit', 'pwSymbol', 'pwNoAmbig'].forEach(function (id) {
    var el = $(id);
    if (el) el.addEventListener('change', genPassword);
  });
  if (pwRegen) pwRegen.addEventListener('click', genPassword);
  if (pwCopyBtn) pwCopyBtn.addEventListener('click', function () {
    var v = pwValue ? pwValue.textContent : '';
    if (v && v !== '—') copyText(v, pwCopyBtn); else flash(pwCopyBtn, '还没有密码');
  });

  if ($('pwValue')) genPassword();
})();
