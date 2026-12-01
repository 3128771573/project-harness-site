/* 交互效果演示 · 脚本 */
(function () {
  "use strict";

  var $ = function (sel, root) { return (root || document).querySelector(sel); };
  var $$ = function (sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); };
  var clamp = function (v, min, max) { return v < min ? min : (v > max ? max : v); };
  var reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* ---------- 主题 ---------- */
  var root = document.documentElement;
  var themeBtn = $("#themeToggle");
  var themeIcon = $("#themeIcon");
  var themeLabel = $("#themeLabel");

  function applyTheme(theme) {
    root.setAttribute("data-theme", theme);
    var dark = theme === "dark";
    if (themeIcon) themeIcon.textContent = dark ? "☾" : "☀";
    if (themeLabel) themeLabel.textContent = dark ? "深色" : "浅色";
    if (themeBtn) themeBtn.setAttribute("aria-pressed", dark ? "true" : "false");
    try { localStorage.setItem("demo-theme", theme); } catch (err) {}
  }

  var savedTheme = null;
  try { savedTheme = localStorage.getItem("demo-theme"); } catch (err) {}
  var themeParam = "";
  try { themeParam = new URLSearchParams(window.location.search).get("theme") || ""; } catch (err) {}
  if (themeParam === "dark" || themeParam === "light") applyTheme(themeParam);
  else applyTheme(savedTheme || (window.matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark"));

  if (themeBtn) {
    themeBtn.addEventListener("click", function () {
      applyTheme(root.getAttribute("data-theme") === "dark" ? "light" : "dark");
    });
  }

  /* ---------- 搜索筛选 ---------- */
  var search = $("#demoSearch");
  var searchMeta = $("#searchMeta");
  var searchClear = $("#searchClear");
  var emptyNote = $("#emptyNote");
  var cards = $$(".card");
  var META_DEFAULT = "输入关键词可筛选，例如「玻璃」「旋钮」「按钮」";

  function setMeta(text) { if (searchMeta) searchMeta.textContent = text; }

  function runSearch() {
    if (!search) return;
    var term = search.value.trim().toLowerCase();
    var hits = 0;
    cards.forEach(function (card) {
      var keys = (card.getAttribute("data-keys") || "").toLowerCase();
      var title = (card.querySelector("h2") || {}).textContent || "";
      var blob = keys + " " + title.toLowerCase() + " " + (card.textContent || "").toLowerCase();
      var ok = !term || blob.indexOf(term) !== -1;
      card.classList.toggle("is-hidden", !ok);
      if (ok) hits += 1;
    });
    if (searchClear) searchClear.hidden = !term;
    if (emptyNote) emptyNote.hidden = hits > 0;
    setMeta(term ? "找到 " + hits + " 个效果 · 关键词「" + search.value.trim() + "」" : META_DEFAULT);
  }

  if (search) {
    search.addEventListener("input", runSearch);
    search.addEventListener("keydown", function (e) {
      if (e.key === "Enter") {
        e.preventDefault();
        var first = cards.filter(function (c) { return !c.classList.contains("is-hidden"); })[0];
        if (first) first.scrollIntoView({ behavior: reduced ? "auto" : "smooth", block: "start" });
      }
    });
  }

  if (searchClear) {
    searchClear.addEventListener("click", function () {
      if (!search) return;
      search.value = "";
      runSearch();
      search.focus();
    });
  }

  var searchGo = $("#searchGo");
  if (searchGo && search) searchGo.addEventListener("click", function () { search.focus(); });

  /* ---------- 通用：滑块填充 ---------- */
  function fillRange(input) {
    if (!input) return;
    var min = parseFloat(input.min || "0");
    var max = parseFloat(input.max || "100");
    var val = parseFloat(input.value || "0");
    var pct = max === min ? 0 : ((val - min) / (max - min)) * 100;
    input.style.setProperty("--fill", pct + "%");
  }

  /* ---------- 01 液态玻璃 ---------- */
  (function glass() {
    var stage = $("#glassStage");
    var card = $("#glassCard");
    var blur = $("#glassBlur");
    var alpha = $("#glassAlpha");
    var blurOut = $("#glassBlurOut");
    var alphaOut = $("#glassAlphaOut");
    var reset = $("#glassReset");
    var btn = $("#glassBtn");
    if (!stage || !card) return;

    var DEFAULT = { blur: 12, alpha: 12 };
    var pos = { x: 0, y: 0 };

    function apply() {
      var b = parseFloat(blur.value);
      var a = parseFloat(alpha.value);
      card.style.setProperty("--g-blur", b + "px");
      card.style.setProperty("--g-alpha", (a / 100).toFixed(2));
      if (blurOut) blurOut.textContent = b + "px";
      if (alphaOut) alphaOut.textContent = a + "%";
      fillRange(blur);
      fillRange(alpha);
      sync();
    }

    function sync() { card.style.transform = "translate3d(" + pos.x + "px," + pos.y + "px,0)"; }

    function limits() {
      var cw = card.offsetWidth, ch = card.offsetHeight;
      return {
        x: Math.max(0, (stage.clientWidth - cw) / 2 - 10),
        y: Math.max(0, (stage.clientHeight - ch) / 2 - 10)
      };
    }

    var dragging = false, startX = 0, startY = 0, baseX = 0, baseY = 0;

    card.addEventListener("pointerdown", function (e) {
      if (e.target.closest("button")) return;
      dragging = true;
      startX = e.clientX; startY = e.clientY; baseX = pos.x; baseY = pos.y;
      try { card.setPointerCapture(e.pointerId); } catch (err) {}
      e.preventDefault();
    });

    card.addEventListener("pointermove", function (e) {
      if (!dragging) return;
      var lim = limits();
      pos.x = clamp(baseX + (e.clientX - startX), -lim.x, lim.x);
      pos.y = clamp(baseY + (e.clientY - startY), -lim.y, lim.y);
      sync();
    });

    function endDrag() { dragging = false; }
    card.addEventListener("pointerup", endDrag);
    card.addEventListener("pointercancel", endDrag);

    card.addEventListener("keydown", function (e) {
      var step = e.shiftKey ? 24 : 10;
      var lim = limits();
      if (e.key === "ArrowLeft") pos.x = clamp(pos.x - step, -lim.x, lim.x);
      else if (e.key === "ArrowRight") pos.x = clamp(pos.x + step, -lim.x, lim.x);
      else if (e.key === "ArrowUp") pos.y = clamp(pos.y - step, -lim.y, lim.y);
      else if (e.key === "ArrowDown") pos.y = clamp(pos.y + step, -lim.y, lim.y);
      else return;
      e.preventDefault();
      sync();
    });

    if (blur) blur.addEventListener("input", apply);
    if (alpha) alpha.addEventListener("input", apply);

    if (reset) {
      reset.addEventListener("click", function () {
        blur.value = DEFAULT.blur;
        alpha.value = DEFAULT.alpha;
        pos.x = 0; pos.y = 0;
        apply();
      });
    }

    if (btn) {
      btn.addEventListener("click", function () {
        card.animate(
          [{ transform: "scale(1)" }, { transform: "scale(1.02)" }, { transform: "scale(1)" }],
          { duration: 320, easing: "ease-out" }
        );
      });
    }

    window.addEventListener("resize", function () {
      var lim = limits();
      pos.x = clamp(pos.x, -lim.x, lim.x);
      pos.y = clamp(pos.y, -lim.y, lim.y);
      sync();
    });

    apply();
  })();

  /* ---------- 02 机械旋钮 ---------- */
  (function metalKnob() {
    var knob = $("#metalKnob");
    var ring = $("#lampRing");
    var face = $("#knobFace");
    var pointer = $("#knobPointer");
    var out = $("#knobValue");
    if (!knob || !ring || !face) return;

    var MIN = -112.5, MAX = 112.5, LAMPS = 19;
    var lamps = [];

    for (var i = 1; i <= LAMPS; i++) {
      var wrap = document.createElement("div");
      wrap.style.setProperty("--i", String(i));
      var dot = document.createElement("span");
      wrap.appendChild(dot);
      ring.appendChild(wrap);
      lamps.push(dot);
    }

    var angle = 0;

    function render(a) {
      angle = clamp(a, MIN, MAX);
      var p = (angle - MIN) / (MAX - MIN);
      face.style.rotate = angle.toFixed(2) + "deg";
      var lit = Math.round(p * LAMPS);
      lamps.forEach(function (dot, idx) { dot.classList.toggle("on", idx < lit); });
      if (pointer) pointer.classList.toggle("off", angle <= MIN + 0.6);
      var value = Math.round(p * 100);
      if (out) out.textContent = String(value);
      knob.setAttribute("aria-valuenow", String(value));
      knob.setAttribute("aria-valuetext", "音量 " + value);
    }

    var dragging = false, startY = 0, startAngle = 0;

    knob.addEventListener("pointerdown", function (e) {
      dragging = true;
      startY = e.clientY;
      startAngle = angle;
      try { knob.setPointerCapture(e.pointerId); } catch (err) {}
      e.preventDefault();
    });

    knob.addEventListener("pointermove", function (e) {
      if (!dragging) return;
      render(startAngle + (startY - e.clientY) / 2);
    });

    function stop() { dragging = false; }
    knob.addEventListener("pointerup", stop);
    knob.addEventListener("pointercancel", stop);

    knob.addEventListener("wheel", function (e) {
      e.preventDefault();
      render(angle + (e.deltaY > 0 ? -5 : 5));
    }, { passive: false });

    knob.addEventListener("keydown", function (e) {
      var step = e.shiftKey ? 10 : 4;
      if (e.key === "ArrowUp" || e.key === "ArrowRight") render(angle + step);
      else if (e.key === "ArrowDown" || e.key === "ArrowLeft") render(angle - step);
      else if (e.key === "Home") render(MAX);
      else if (e.key === "End") render(MIN);
      else return;
      e.preventDefault();
    });

    render(0);
  })();

  /* ---------- 03 拟态控件 ---------- */
  (function neumorphic() {
    var knob = $("#neuKnob");
    var around = $(".neu-around", knob || document);
    var inside = $("#neuInside");
    var wrap = $(".neu-btnwrap", knob || document);
    var out = $("#neuValue");
    if (!knob || !inside || !wrap) return;

    var value = 34;
    var angle = -135 + (value / 100) * 270;

    function render(next) {
      value = clamp(next, 0, 100);
      angle = -135 + (value / 100) * 270;
      inside.style.rotate = angle.toFixed(1) + "deg";
      if (out) out.textContent = String(Math.round(value));
      knob.setAttribute("aria-valuenow", String(Math.round(value)));
    }

    var dragging = false, startX = 0, startValue = 0;

    knob.addEventListener("pointerdown", function (e) {
      dragging = true;
      startX = e.clientX;
      startValue = value;
      try { knob.setPointerCapture(e.pointerId); } catch (err) {}
      e.preventDefault();
    });

    knob.addEventListener("pointermove", function (e) {
      if (!dragging) return;
      render(startValue + (e.clientX - startX) / 1.6);
    });

    function stop() { dragging = false; }
    knob.addEventListener("pointerup", stop);
    knob.addEventListener("pointercancel", stop);

    knob.addEventListener("keydown", function (e) {
      var step = e.shiftKey ? 10 : 5;
      if (e.key === "ArrowRight" || e.key === "ArrowUp") render(value + step);
      else if (e.key === "ArrowLeft" || e.key === "ArrowDown") render(value - step);
      else if (e.key === "Home") render(0);
      else if (e.key === "End") render(100);
      else return;
      e.preventDefault();
    });

    if (around && wrap) {
      around.addEventListener("pointermove", function (e) {
        if (dragging) return;
        var r = around.getBoundingClientRect();
        var dx = (e.clientX - r.left) / r.width - 0.5;
        var dy = (e.clientY - r.top) / r.height - 0.5;
        wrap.style.transform = "translate(" + (dx * 7).toFixed(1) + "px," + (dy * 7).toFixed(1) + "px) rotateX(" + (-dy * 9).toFixed(1) + "deg) rotateY(" + (dx * 9).toFixed(1) + "deg)";
      });
      around.addEventListener("pointerleave", function () {
        if (dragging) return;
        wrap.style.transform = "";
      });
    }

    $$(".neu-key").forEach(function (key) {
      key.addEventListener("pointerdown", function () {
        wrap.style.transform = "scale(.96)";
      });
      key.addEventListener("pointerup", function () { wrap.style.transform = ""; });
      key.addEventListener("pointerleave", function () { wrap.style.transform = ""; });
    });

    var light = $("#neuLight");
    if (light) {
      light.addEventListener("click", function () {
        var on = inside.classList.toggle("is-lit");
        light.classList.toggle("is-on", on);
      });
    }

    render(value);
  })();

  /* ---------- 04 按钮 ---------- */
  (function buttons() {
    var pro = $("#proBtn");
    var note = $("#btnNote");
    if (pro) {
      var done = false;
      pro.addEventListener("click", function () {
        done = !done;
        pro.classList.toggle("is-done", done);
        pro.setAttribute("aria-pressed", done ? "true" : "false");
        var label = $(".pro-label", pro);
        if (label) label.textContent = done ? "已升级 ✓" : "升级 Pro";
        if (note) note.textContent = done ? "升级状态：已完成（再点一次可撤销）" : "升级状态：未升级";
      });
    }

    var sheen = $("#sheenBtn");
    if (sheen) {
      var count = 0;
      sheen.addEventListener("click", function () {
        count += 1;
        sheen.classList.remove("is-pop");
        void sheen.offsetWidth;
        sheen.classList.add("is-pop");
        if (note) note.textContent = "已提交 " + count + " 次";
      });
      sheen.addEventListener("animationend", function () { sheen.classList.remove("is-pop"); });
    }
  })();

  /* ---------- 05 启动按钮 ---------- */
  (function launch() {
    var btn = $("#launchBtn");
    var status = $("#launchStatus");
    var note = $("#launchNote");
    if (!btn) return;

    var on = false;
    btn.addEventListener("click", function () {
      on = !on;
      btn.classList.toggle("is-on", on);
      btn.setAttribute("aria-pressed", on ? "true" : "false");
      if (status) status.textContent = on ? "RUNNING" : "START";
      if (note) note.textContent = on ? "灯亮 · 旋转中，再点熄灭" : "灯灭 · 点击启动";
    });
  })();

  /* ---------- 06 水滴 ---------- */
  (function drops() {
    var stage = $("#dropStage");
    var drop = $("#dropRoot");
    if (!stage || !drop) return;

    function rippleAt(x, y) {
      var r = document.createElement("span");
      r.className = "ripple";
      r.style.left = x + "px";
      r.style.top = y + "px";
      stage.appendChild(r);
      setTimeout(function () { r.remove(); }, 1000);
    }

    function poke() {
      var box = drop.getBoundingClientRect();
      var host = stage.getBoundingClientRect();
      rippleAt(box.left - host.left + box.width / 2, box.top - host.top + box.height / 2);
      drop.classList.remove("is-poke");
      void drop.offsetWidth;
      drop.classList.add("is-poke");
    }

    drop.addEventListener("animationend", function (e) {
      if (e.animationName === "poke") drop.classList.remove("is-poke");
    });

    drop.addEventListener("click", function (e) {
      e.stopPropagation();
      poke();
    });

    drop.addEventListener("keydown", function (e) {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        poke();
      }
    });

    stage.addEventListener("click", function (e) {
      if (e.target.closest(".drop")) return;
      var host = stage.getBoundingClientRect();
      var x = e.clientX - host.left;
      var y = e.clientY - host.top;

      var size = 16 + Math.round(Math.random() * 18);
      var mini = document.createElement("span");
      mini.className = "mini-drop";
      mini.style.width = size + "px";
      mini.style.height = size + "px";
      mini.style.left = clamp(x - size / 2, 8, host.width - size - 8) + "px";
      mini.style.top = clamp(y - size / 2, 8, host.height - size - 8) + "px";
      mini.style.animationDelay = "0s, " + (0.4 + Math.random() * 0.3).toFixed(2) + "s";
      stage.appendChild(mini);
      rippleAt(x, y);
      setTimeout(function () { mini.remove(); }, 4200);

      var all = $$(".mini-drop", stage);
      if (all.length > 14) all[0].remove();
    });
  })();

  /* ---------- 07 导航栏 ---------- */
  (function navbar() {
    var nav = $("#pvNav");
    var segs = $$(".seg");
    var dropBtn = $("#pvDropBtn");
    var drop = $("#pvDrop");
    if (!nav) return;

    segs.forEach(function (seg) {
      seg.addEventListener("click", function () {
        segs.forEach(function (s) { s.classList.remove("is-on"); });
        seg.classList.add("is-on");
        nav.className = "pv-nav nav-" + seg.getAttribute("data-variant");
        if (drop) { drop.hidden = true; }
        if (dropBtn) dropBtn.setAttribute("aria-expanded", "false");
      });
    });

    $$(".pv-link", nav).forEach(function (link) {
      if (link === dropBtn) return;
      link.addEventListener("click", function () {
        $$(".pv-link", nav).forEach(function (l) { l.classList.remove("is-on"); });
        link.classList.add("is-on");
      });
    });

    if (dropBtn && drop) {
      dropBtn.addEventListener("click", function (e) {
        e.stopPropagation();
        var open = drop.hidden;
        drop.hidden = !open;
        dropBtn.setAttribute("aria-expanded", open ? "true" : "false");
      });

      document.addEventListener("click", function (e) {
        if (!drop.hidden && !e.target.closest("#pvNav")) {
          drop.hidden = true;
          dropBtn.setAttribute("aria-expanded", "false");
        }
      });

      $$(".pv-drop-link", drop).forEach(function (link) {
        link.addEventListener("click", function () {
          drop.hidden = true;
          dropBtn.setAttribute("aria-expanded", "false");
        });
      });
    }
  })();

  /* ---------- 08 发光输入框 ---------- */
  (function glow() {
    var form = $("#glowForm");
    var input = $("#glowInput");
    var out = $("#glowOut");
    if (!form || !input || !out) return;

    var placeholders = ["描述你想要的界面…", "比如：一个能拖动的玻璃卡片", "试试输入：转一下旋钮", "回车发送看看"];
    var index = 0;

    if (!reduced) {
      setInterval(function () {
        if (input.value || document.activeElement === input) return;
        index = (index + 1) % placeholders.length;
        input.setAttribute("placeholder", placeholders[index]);
      }, 3800);
    }

    form.addEventListener("submit", function (e) {
      e.preventDefault();
      var text = input.value.trim();
      if (!text) { input.focus(); return; }
      var bubble = document.createElement("div");
      bubble.className = "glow-bubble";
      bubble.textContent = text;
      out.appendChild(bubble);
      input.value = "";
      while (out.children.length > 4) out.removeChild(out.firstElementChild);
    });
  })();

  /* ---------- 目录高亮 ---------- */
  (function spy() {
    var links = $$(".rail-link");
    var sections = $$(".card");
    if (!links.length || !("IntersectionObserver" in window)) return;

    var map = {};
    links.forEach(function (link) { map[link.getAttribute("data-spy")] = link; });

    var observer = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (!entry.isIntersecting) return;
        var id = entry.target.id;
        links.forEach(function (l) { l.classList.remove("is-active"); });
        if (map[id]) map[id].classList.add("is-active");
      });
    }, { rootMargin: "-45% 0px -50% 0px", threshold: 0 });

    sections.forEach(function (section) { observer.observe(section); });
  })();

  /* ---------- 深链定位（?jump=section） ---------- */
  (function jumpTo() {
    var target = "";
    try { target = new URLSearchParams(window.location.search).get("jump") || ""; } catch (err) {}
    if (!target) return;
    var el = document.getElementById(target);
    if (el) el.scrollIntoView({ behavior: "auto", block: "start" });
  })();

  /* ---------- 初始化滑块外观 ---------- */
  $$(".range").forEach(fillRange);
})();
