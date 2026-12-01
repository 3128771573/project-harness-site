/* A smooth analytic vector field. This is generative art, not fluid dynamics. */
(() => {
  "use strict";
  const canvas = document.querySelector("#canvas"),
    $ = (id) => document.getElementById(id);
  let ctx,
    w,
    h,
    particles = [],
    time = 0,
    last = 0,
    frame = 0,
    pointer = null,
    paused = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const palettes = {
    aurora: [155, 172, 51],
    ember: [8, 24, 335],
    ocean: [195, 225, 275],
  };
  function reset() {
    ({ ctx, w, h } = Lab.fit(canvas));
    ctx.fillStyle = "#090f16";
    ctx.fillRect(0, 0, w, h);
    const seed = Math.max(1, Math.min(999999, Number($("seed").value) || 42));
    $("seed").value = seed;
    const random = Lab.rng(seed);
    particles = Array.from({ length: +$("count").value }, () => ({
      x: random() * w,
      y: random() * h,
      life: random() * 180,
      hue: random(),
    }));
    time = 0;
    last = 0;
    for (let i = 0; i < 32; i++) step(1);
    Lab.status("已播种 " + particles.length + " 个粒子 · 拖动画布试试");
  }
  function step(dt) {
    ctx.fillStyle = "rgba(9,15,22,.018)";
    ctx.fillRect(0, 0, w, h);
    const curl = +$("curl").value,
      speed = +$("speed").value,
      hues = palettes[$("palette").value];
    ctx.lineWidth = 0.85;
    for (const p of particles) {
      let angle =
        Math.sin((p.x / w) * curl * 3 + time * 0.12) +
        Math.cos((p.y / h) * curl * 3 - time * 0.1);
      angle *= Math.PI;
      if (pointer) {
        const dx = pointer.x * w - p.x,
          dy = pointer.y * h - p.y,
          dist = Math.hypot(dx, dy);
        if (dist < 160)
          angle +=
            (Math.atan2(dy, dx) + Math.PI / 2 - angle) *
            (1 - dist / 160) *
            0.65;
      }
      const x = p.x + Math.cos(angle) * speed * dt * 1.5,
        y = p.y + Math.sin(angle) * speed * dt * 1.5;
      ctx.strokeStyle = `hsla(${hues[Math.floor(p.hue * hues.length)]},78%,73%,.85)`;
      ctx.beginPath();
      ctx.moveTo(p.x, p.y);
      ctx.lineTo(x, y);
      ctx.stroke();
      p.x = x;
      p.y = y;
      if (x < 0) p.x = w;
      if (x > w) p.x = 0;
      if (y < 0) p.y = h;
      if (y > h) p.y = 0;
    }
    time += dt / 60;
  }
  function tick(now) {
    frame = 0;
    if (paused || document.hidden) return;
    const dt = last ? Math.min((now - last) / 16.667, 2) : 1;
    last = now;
    step(dt);
    frame = requestAnimationFrame(tick);
  }
  function start() {
    if (!frame && !paused && !document.hidden) {
      last = 0;
      frame = requestAnimationFrame(tick);
    }
  }
  $("toggle").textContent = paused ? "继续" : "暂停";
  $("toggle").onclick = () => {
    paused = !paused;
    $("toggle").textContent = paused ? "继续" : "暂停";
    if (paused) {
      cancelAnimationFrame(frame);
      frame = 0;
    } else start();
  };
  $("reset").onclick = reset;
  $("count").onchange = reset;
  $("palette").onchange = reset;
  $("export").onclick = () => Lab.png(canvas, "aurora-flow.png");
  canvas.onpointerdown = (e) => {
    canvas.setPointerCapture(e.pointerId);
    pointer = Lab.point(e, canvas);
  };
  canvas.onpointermove = (e) => {
    if (pointer) pointer = Lab.point(e, canvas);
  };
  canvas.onpointerup = canvas.onpointercancel = () => (pointer = null);
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) {
      cancelAnimationFrame(frame);
      frame = 0;
    } else start();
  });
  new ResizeObserver(() => {
    reset();
    start();
  }).observe(canvas);
})();
