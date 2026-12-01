/* Sandbox Toolkit · 小工具台（全部本地计算） */
(function () {
  'use strict';

  var docEl = document.documentElement;
  var $ = function (id) { return document.getElementById(id); };
  var reduce = !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);

  /* ---------- theme ---------- */
  var THEME_KEY = 'ph-toolkit-theme';
  var themeBtn = $('themeBtn'), themeIcon = $('themeIcon'), themeLabel = $('themeLabel');
  function applyTheme(t) {
    docEl.setAttribute('data-theme', t);
    var dark = t !== 'light';
    if (themeIcon) themeIcon.textContent = dark ? '\u263e' : '\u2600';
    if (themeLabel) themeLabel.textContent = dark ? '深色' : '浅色';
    if (themeBtn) themeBtn.setAttribute('aria-pressed', dark ? 'true' : 'false');
  }
  function initTheme() {
    var saved = '';
    try { saved = localStorage.getItem(THEME_KEY) || ''; } catch (e) {}
    if (saved === 'light' || saved === 'dark') { applyTheme(saved); return; }
    applyTheme('dark');
  }
  initTheme();
  if (themeBtn) themeBtn.addEventListener('click', function () {
    var next = docEl.getAttribute('data-theme') === 'light' ? 'dark' : 'light';
    applyTheme(next);
    try { localStorage.setItem(THEME_KEY, next); } catch (e) {}
  });

  /* ---------- toast ---------- */
  var toastEl = $('toast'), toastTimer = 0;
  function toast(msg) {
    if (!toastEl) return;
    toastEl.textContent = msg;
    toastEl.classList.add('show');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { toastEl.classList.remove('show'); }, 2000);
  }

  function copyText(text, btn, okMsg) {
    if (!text || text === '\u2014' || !text.trim()) { toast('没有可复制的内容'); return; }
    var done = function () {
      toast(okMsg || '已复制到剪贴板');
      if (btn) {
        var old = btn.textContent;
        btn.textContent = '已复制';
        setTimeout(function () { btn.textContent = old; }, 1100);
      }
    };
    var fallback = function () {
      try {
        var ta = document.createElement('textarea');
        ta.value = text;
        ta.setAttribute('readonly', '');
        ta.style.position = 'fixed';
        ta.style.top = '-1000px';
        document.body.appendChild(ta);
        ta.select();
        var ok = document.execCommand && document.execCommand('copy');
        document.body.removeChild(ta);
        if (ok) done(); else toast('复制失败，请手动选中');
      } catch (e) { toast('复制失败，请手动选中'); }
    };
    if (navigator.clipboard && navigator.clipboard.writeText && window.isSecureContext) {
      navigator.clipboard.writeText(text).then(done, fallback);
    } else { fallback(); }
  }
  [].slice.call(document.querySelectorAll('[data-copy]')).forEach(function (b) {
    b.addEventListener('click', function () {
      var el = $(b.getAttribute('data-copy'));
      copyText(el ? el.textContent : '', b);
    });
  });

  /* ---------- base64 + hashes ---------- */
  var b64In = $('b64In'), b64Out = $('b64Out'), b64InCount = $('b64InCount');
  var b64Status = $('b64Status'), b64Copy = $('b64Copy'), b64Url = $('b64Url');
  var h1El = $('h1'), h256El = $('h256'), h512El = $('h512');

  function byteLen(str) { return new TextEncoder().encode(str).length; }

  function b64Encode(str, urlSafe) {
    var bytes = new TextEncoder().encode(str);
    var bin = '', CH = 0x8000, i;
    for (i = 0; i < bytes.length; i += CH) {
      bin += String.fromCharCode.apply(null, bytes.subarray(i, i + CH));
    }
    var out = btoa(bin);
    if (urlSafe) out = out.replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
    return out;
  }

  function b64Decode(input) {
    var s = String(input).replace(/[\s\r\n\t]+/g, '').replace(/-/g, '+').replace(/_/g, '/');
    if (!s) return '';
    if (s.length % 4 === 1) throw new Error('bad-length');
    var pad = s.length % 4 ? 4 - (s.length % 4) : 0;
    for (var i = 0; i < pad; i++) s += '=';
    var bin = atob(s);
    var bytes = new Uint8Array(bin.length);
    for (var k = 0; k < bin.length; k++) bytes[k] = bin.charCodeAt(k);
    var dec = new TextDecoder('utf-8', { fatal: true });
    return dec.decode(bytes);
  }

  function setStatus(text, tone) {
    if (!b64Status) return;
    b64Status.textContent = text;
    b64Status.className = 'status' + (tone ? ' t-' + tone : '');
  }

  function updateCount() {
    if (!b64InCount || !b64In) return;
    var v = b64In.value;
    var bytes = v ? byteLen(v) : 0;
    b64InCount.textContent = v.length + ' 字符 · ' + bytes + ' 字节';
  }

  function writeOut(text) { if (b64Out) b64Out.textContent = text || '（空）'; }
  function readOut() { return b64Out ? b64Out.textContent : ''; }

  function clearHashes() {
    [h1El, h256El, h512El].forEach(function (el) { if (el) el.textContent = '\u2014'; });
  }

  function toHex(buf) {
    var b = new Uint8Array(buf), out = '', i;
    for (i = 0; i < b.length; i++) out += (b[i] < 16 ? '0' : '') + b[i].toString(16);
    return out;
  }

  var hashToken = 0;
  function computeHashes(text) {
    if (!text) { clearHashes(); return; }
    if (!(window.crypto && window.crypto.subtle)) {
      if (h1El) h1El.textContent = '需要 HTTPS 环境';
      if (h256El) h256El.textContent = '\u2014';
      if (h512El) h512El.textContent = '\u2014';
      return;
    }
    var token = ++hashToken;
    var bytes = new TextEncoder().encode(text);
    var list = [['SHA-1', h1El], ['SHA-256', h256El], ['SHA-512', h512El]];
    list.forEach(function (pair) {
      window.crypto.subtle.digest(pair[0], bytes).then(function (buf) {
        if (token !== hashToken) return;
        if (pair[1]) pair[1].textContent = toHex(buf);
      }, function () {
        if (token !== hashToken) return;
        if (pair[1]) pair[1].textContent = '计算失败';
      });
    });
  }

  function runEncode(silent) {
    if (!b64In) return;
    var v = b64In.value;
    updateCount();
    if (!v) {
      writeOut('');
      if (!silent) setStatus('输入为空，先粘贴点内容。', 'high');
      clearHashes();
      return;
    }
    try {
      writeOut(b64Encode(v, !!(b64Url && b64Url.checked)));
      if (!silent) setStatus('已编码为 Base64（UTF-8）。', 'ok');
    } catch (e) {
      setStatus('编码失败：内容过大或浏览器不支持。', 'bad');
    }
    computeHashes(v);
  }

  function runDecode() {
    if (!b64In) return;
    var v = b64In.value;
    updateCount();
    if (!v) { writeOut(''); setStatus('输入为空，先粘贴 Base64。', 'high'); clearHashes(); return; }
    try {
      var text = b64Decode(v);
      writeOut(text);
      setStatus('已解码 ' + text.length + ' 字符（UTF-8）。', 'ok');
      computeHashes(text);
    } catch (e) {
      writeOut('');
      setStatus('解码失败：不是合法的 Base64，或内容不是 UTF-8 文本。', 'bad');
    }
  }

  var b64Timer = 0;
  if (b64In) {
    b64In.addEventListener('input', function () {
      updateCount();
      clearTimeout(b64Timer);
      b64Timer = setTimeout(function () { runEncode(true); }, 110);
    });
    b64In.addEventListener('keydown', function (ev) {
      if ((ev.ctrlKey || ev.metaKey) && ev.key === 'Enter') {
        ev.preventDefault();
        runEncode(false);
      }
    });
  }
  if (b64Url) b64Url.addEventListener('change', function () { runEncode(true); });
  var encBtn = $('b64Encode'), decBtn = $('b64Decode'), swapBtn = $('b64Swap'), clearBtn = $('b64Clear');
  if (encBtn) encBtn.addEventListener('click', function () { runEncode(false); });
  if (decBtn) decBtn.addEventListener('click', function () { runDecode(); });
  if (swapBtn) swapBtn.addEventListener('click', function () {
    if (!b64In) return;
    var a = b64In.value, b = readOut();
    if (b === '（空）' || b === '等待输入…') b = '';
    b64In.value = b;
    writeOut(a);
    runEncode(true);
    toast('已互换输入与输出');
  });
  if (clearBtn) clearBtn.addEventListener('click', function () {
    if (b64In) { b64In.value = ''; b64In.focus(); }
    writeOut('');
    clearHashes();
    updateCount();
    setStatus('已清空。', '');
  });
  if (b64Copy) b64Copy.addEventListener('click', function () { copyText(readOut(), b64Copy); });

  /* ---------- terminal ---------- */
  var termLog = $('termLog'), termInput = $('termInput'), termForm = $('termForm');
  var termHistory = [], termPos = -1;

  var FILES = {
    'README.md': [
      '# Platform Harness · Sandbox',
      '',
      '这是一个假终端，运行在你自己浏览器里。',
      '命令不会真的执行，也不会连到服务器。',
      '',
      '可用命令见 help。'
    ],
    'notes.txt': [
      '1. 别在这里放真实密码。',
      '2. 这个终端写死了一份假文件系统。',
      '3. 真正的工具在上面三个分区里。'
    ],
    '.plan': [
      'TODO：',
      '  - 把粒子背景做出来',
      '  - 给统计卡加个折线图',
      '  - 少写点 TODO'
    ]
  };

  function termPrint(text, cls) {
    if (!termLog) return;
    var line = document.createElement('div');
    line.className = 'term-line' + (cls ? ' ' + cls : '');
    line.textContent = text;
    termLog.appendChild(line);
    termLog.scrollTop = termLog.scrollHeight;
  }
  function termClear() { if (termLog) termLog.replaceChildren(); }
  function termFocus() { if (termInput) setTimeout(function () { termInput.focus(); }, 10); }

  function themeCmd(arg) {
    var want = String(arg || '').toLowerCase();
    if (want !== 'dark' && want !== 'light') return '用法：theme dark | theme light';
    applyTheme(want);
    try { localStorage.setItem(THEME_KEY, want); } catch (e) {}
    return '已切换到' + (want === 'dark' ? '深色' : '浅色') + '主题。';
  }

  function statsCmd() {
    var nums = ['stViews', 'stVisits', 'stVisitors'].map(function (id) {
      var el = $(id);
      return el ? (el.textContent || '').trim() : '';
    });
    if (!nums[0] || nums[0] === '\u2014') return '首页统计卡还不可用（或本页没有加载统计）。';
    return '总浏览量 ' + nums[0] + ' · 访问数 ' + nums[1] + ' · 游客数 ' + nums[2];
  }

  function jumpTo(id) {
    var el = $(id);
    if (!el) return false;
    el.scrollIntoView({ behavior: reduce ? 'auto' : 'smooth', block: 'start' });
    return true;
  }

  function runCommand(raw) {
    var input = String(raw || '').trim();
    termPrint('guest@sandbox:~$ ' + input, 't-cmd');
    if (!input) return;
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
      termPrint('  theme dark|light  切换本站主题', 't-dim');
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
        ? 'Sandbox 6.1.0-ph #1 SMP PREEMPT x86_64 GNU/Linux（全是编的）'
        : 'Sandbox', '');
      return;
    }
    if (cmd === 'echo') { termPrint(rest, ''); return; }
    if (cmd === 'stats') { termPrint(statsCmd(), ''); return; }
    if (cmd === 'theme') { termPrint(themeCmd(rest.split(/\s+/)[0] || ''), ''); return; }
    if (cmd === 'open') {
      var target = rest.toLowerCase();
      if (target === 'b64' || target === 'base64') { jumpTo('b64'); termPrint('正在跳到 Base64 / 哈希…', 't-dim'); return; }
      if (target === 'pass' || target === 'password') { jumpTo('pass'); termPrint('正在跳到密码生成…', 't-dim'); return; }
      if (target === 'term' || target === 'terminal') { jumpTo('term'); return; }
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
    if (cmd === 'exit') { termPrint('back to sandbox…', 't-dim'); setTimeout(function () { window.location.href = '../'; }, 420); return; }
    if (cmd === 'sudo') { termPrint('guest is not in the sudoers file. This incident has been ignored.（玩笑）', 't-high'); return; }
    if (cmd === 'rm') { termPrint('rm: 这是个假终端，删不掉任何东西，也不打算真的执行。', 't-high'); return; }
    if (cmd === 'ping') {
      termPrint('PING sandbox (10.0.0.2): 56 data bytes', 't-dim');
      for (var k = 0; k < 3; k++) {
        (function (i) {
          setTimeout(function () {
            termPrint('64 bytes from 127.0.0.1: icmp_seq=' + i + ' ttl=64 time=0.0' + (i + 1) + ' ms', '');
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
        var cmds = ['help', 'ls', 'cat', 'pwd', 'whoami', 'date', 'uptime', 'uname', 'echo', 'stats',
          'theme', 'open', 'banner', 'clear', 'exit', 'ping'];
        var v = termInput.value.trim();
        var hit = cmds.filter(function (c) { return c.indexOf(v) === 0; });
        if (hit.length === 1) termInput.value = hit[0] + ' ';
        else if (hit.length > 1) termPrint(hit.join('   '), 't-dim');
      } else if (ev.key === 'Escape') {
        termInput.value = '';
      }
    });
  }
  var termClearBtn = $('termClearBtn');
  if (termClearBtn) termClearBtn.addEventListener('click', function () { termClear(); termFocus(); });
  if (termLog) termLog.addEventListener('click', termFocus);
  [].slice.call(document.querySelectorAll('[data-cmd]')).forEach(function (b) {
    b.addEventListener('click', function () {
      runCommand(b.getAttribute('data-cmd'));
      termFocus();
    });
  });

  /* ---------- password ---------- */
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
      pwValue.textContent = '\u2014';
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
    if (pwFill) {
      pwFill.className = 'pw-fill ' + cls;
      pwFill.style.width = Math.min(100, Math.round(bits / 128 * 100)) + '%';
    }
    if (pwGrade) { pwGrade.textContent = grade + ' · ' + bits + ' bit'; pwGrade.className = 'pw-grade ' + cls; }
    if (pwEntropy) pwEntropy.textContent = '字符池 ' + pool.length + ' 个 · ' + len + ' 位 · 约 ' + bits + ' bit 熵（本地加密随机数）';
  }

  if (pwLen) pwLen.addEventListener('input', genPassword);
  ['pwUpper', 'pwLower', 'pwDigit', 'pwSymbol', 'pwNoAmbig'].forEach(function (id) {
    var el = $(id);
    if (el) el.addEventListener('change', genPassword);
  });
  if (pwRegen) pwRegen.addEventListener('click', genPassword);
  if (pwCopyBtn) pwCopyBtn.addEventListener('click', function () {
    var v = pwValue ? pwValue.textContent : '';
    copyText(v, pwCopyBtn, '密码已复制');
  });

  /* ---------- utf-8 encoder ---------- */
  var u8In = $('u8In'), u8Out = $('u8Out'), u8Count = $('u8InCount');
  var u8Status = $('u8Status'), u8Cps = $('u8Cps'), u8Copy = $('u8Copy');
  var u8Fmts = [].slice.call(document.querySelectorAll('input[name="u8fmt"]'));

  function u8Fmt() {
    var v = 'hex';
    u8Fmts.forEach(function (r) { if (r.checked) v = r.value; });
    return v;
  }
  function u8Byte(b) { return (b < 16 ? '0' : '') + b.toString(16); }
  function u8Write(t) { if (u8Out) u8Out.textContent = t || '（空）'; }
  function u8Read() { return u8Out ? u8Out.textContent : ''; }
  function u8Say(text, tone) {
    if (!u8Status) return;
    u8Status.textContent = text;
    u8Status.className = 'status' + (tone ? ' t-' + tone : '');
  }
  function u8CountLine(str) {
    if (!u8Count) return;
    var bytes = str ? new TextEncoder().encode(str).length : 0;
    u8Count.textContent = str.length + ' 字符 · ' + bytes + ' 字节';
  }
  function u8CodePoints(str) {
    if (!u8Cps) return;
    if (!str) { u8Cps.textContent = '码点：—'; return; }
    var chars = Array.from(str), list = [], i;
    for (i = 0; i < chars.length && i < 24; i++) {
      var cp = chars[i].codePointAt(0).toString(16).toUpperCase();
      while (cp.length < 4) cp = '0' + cp;
      list.push('U+' + cp);
    }
    u8Cps.textContent = '码点：' + list.join(' ') + (chars.length > 24 ? ' … 共 ' + chars.length + ' 个' : '');
  }
  function u8Encode(str, fmt) {
    var bytes = new TextEncoder().encode(str), parts = [], i;
    for (i = 0; i < bytes.length; i++) parts.push(fmt === 'decimal' ? String(bytes[i]) : u8Byte(bytes[i]));
    return fmt === 'plain' ? parts.join('') : parts.join(' ');
  }
  function u8ParseBytes(input) {
    var s = String(input).trim();
    if (!s) return [];
    s = s.replace(/0x/gi, ' ').replace(/[,，、;；\r\n\t]+/g, ' ').replace(/\s+/g, ' ').trim();
    var tokens = s.split(' ').filter(Boolean);
    if (tokens.length === 1 && /^[0-9a-fA-F]+$/.test(tokens[0]) && tokens[0].length >= 4 && tokens[0].length % 2 === 0) {
      tokens = tokens[0].match(/../g) || [];
    }
    var decimal = tokens.some(function (t) { return !/^[0-9a-fA-F]+$/.test(t) || t.length > 2; });
    var out = [], i, v;
    for (i = 0; i < tokens.length; i++) {
      var t = tokens[i];
      v = decimal ? parseInt(t, 10) : parseInt(t, 16);
      if (!isFinite(v) || v < 0 || v > 255) throw new Error('bad-byte:' + t);
      out.push(v);
    }
    return out;
  }
  function u8BytesToText(list) {
    var bytes = new Uint8Array(list);
    var dec = new TextDecoder('utf-8', { fatal: true });
    return dec.decode(bytes);
  }

  function u8RunEncode(silent) {
    if (!u8In) return;
    var v = u8In.value;
    u8CountLine(v);
    if (!v) {
      u8Write('');
      u8CodePoints('');
      if (!silent) u8Say('输入为空，先打点字。', 'high');
      return;
    }
    u8Write(u8Encode(v, u8Fmt()));
    u8CodePoints(v);
    if (!silent) u8Say('已编码 ' + new TextEncoder().encode(v).length + ' 个字节（UTF-8）。', 'ok');
  }

  function u8RunDecode() {
    if (!u8In) return;
    var v = u8In.value;
    u8CountLine(v);
    if (!v) { u8Write(''); u8CodePoints(''); u8Say('输入为空，先粘贴字节串。', 'high'); return; }
    try {
      var list = u8ParseBytes(v);
      var text = u8BytesToText(list);
      u8Write(text);
      u8CodePoints(text);
      u8Say('已按 UTF-8 解码 ' + list.length + ' 个字节 → ' + Array.from(text).length + ' 个字符。', 'ok');
    } catch (e) {
      u8Write('');
      u8CodePoints('');
      var msg = String(e && e.message || '');
      u8Say(msg.indexOf('bad-byte') === 0
        ? '解码失败：' + msg.slice(9) + ' 不是 0–255 的合法字节。'
        : '解码失败：这串字节不是合法的 UTF-8（可能是 GBK 或已损坏）。', 'bad');
    }
  }

  var u8Timer = 0;
  if (u8In) {
    u8In.addEventListener('input', function () {
      u8CountLine(u8In.value);
      clearTimeout(u8Timer);
      u8Timer = setTimeout(function () { u8RunEncode(true); }, 110);
    });
    u8In.addEventListener('keydown', function (ev) {
      if ((ev.ctrlKey || ev.metaKey) && ev.key === 'Enter') { ev.preventDefault(); u8RunEncode(false); }
    });
  }
  u8Fmts.forEach(function (r) { r.addEventListener('change', function () { u8RunEncode(true); }); });
  var u8EncBtn = $('u8Encode'), u8DecBtn = $('u8Decode'), u8SwapBtn = $('u8Swap'), u8ClearBtn = $('u8Clear');
  if (u8EncBtn) u8EncBtn.addEventListener('click', function () { u8RunEncode(false); });
  if (u8DecBtn) u8DecBtn.addEventListener('click', function () { u8RunDecode(); });
  if (u8SwapBtn) u8SwapBtn.addEventListener('click', function () {
    if (!u8In) return;
    var a = u8In.value, b = u8Read();
    if (b === '（空）' || b === '等待输入…') b = '';
    u8In.value = b;
    u8Write(a);
    u8CountLine(b);
    u8RunEncode(true);
    toast('已互换输入与输出');
  });
  if (u8ClearBtn) u8ClearBtn.addEventListener('click', function () {
    if (u8In) { u8In.value = ''; u8In.focus(); }
    u8Write(''); u8CodePoints(''); u8CountLine('');
    u8Say('已清空。', '');
  });
  if (u8Copy) u8Copy.addEventListener('click', function () { copyText(u8Read(), u8Copy); });

  /* ---------- scroll spy ---------- */
  var links = [].slice.call(document.querySelectorAll('.rail-link[data-spy]'));
  var sections = links.map(function (a) { return $(a.getAttribute('data-spy')); }).filter(Boolean);
  function setActive(id) {
    links.forEach(function (a) { a.classList.toggle('is-on', a.getAttribute('data-spy') === id); });
  }
  if (sections.length && 'IntersectionObserver' in window) {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) { if (en.isIntersecting) setActive(en.target.id); });
    }, { rootMargin: '-30% 0px -55% 0px', threshold: 0 });
    sections.forEach(function (s) { io.observe(s); });
  }
  links.forEach(function (a) {
    a.addEventListener('click', function () { setActive(a.getAttribute('data-spy')); });
  });

  /* ---------- init ---------- */
  u8CountLine('');
  u8CodePoints('');
  updateCount();
  genPassword();
  runCommand('help');
  runEncode(true);
})();
