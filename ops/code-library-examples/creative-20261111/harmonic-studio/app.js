/* Damped Lissajous curves: x=A sin(fx*t+phase)e^-dt, y=A sin(fy*t)e^-dt. */
(() => {
  "use strict";
  const canvas = document.querySelector("#canvas"),
    $ = (id) => document.getElementById(id);
  let ctx,
    w,
    h,
    points = [],
    drawn = 0,
    frame = 0,
    last = 0,
    paused = false;
  function compute() {
    const fx = +$("fx").value,
      fy = +$("fy").value,
      phase = (+$("phase").value * Math.PI) / 180,
      decay = +$("decay").value;
    points = Array.from({ length: 9001 }, (_, i) => {
      const t = (i / 9000) * 100,
        a = Math.exp(-decay * t);
      return { x: Math.sin(fx * t + phase) * a, y: Math.sin(fy * t) * a };
    });
  }
  function segment(i) {
    const a = points[i - 1],
      b = points[i],
      scale = Math.min(w, h) * 0.41;
    ctx.strokeStyle = `hsla(${250 + (i / points.length) * 90},82%,76%,.6)`;
    ctx.beginPath();
    ctx.moveTo(w / 2 + a.x * scale, h / 2 + a.y * scale);
    ctx.lineTo(w / 2 + b.x * scale, h / 2 + b.y * scale);
    ctx.stroke();
  }
  function background() {
    ctx.fillStyle = "#0d1020";
    ctx.fillRect(0, 0, w, h);
    ctx.strokeStyle = "#ffffff0b";
    ctx.lineWidth = 1;
    for (let x = 30; x < w; x += 30) {
      ctx.beginPath();
      ctx.moveTo(x, 0);
      ctx.lineTo(x, h);
      ctx.stroke();
    }
    for (let y = 30; y < h; y += 30) {
      ctx.beginPath();
      ctx.moveTo(0, y);
      ctx.lineTo(w, y);
      ctx.stroke();
    }
    ctx.lineWidth = 0.8;
  }
  function render(now) {
    frame = 0;
    if (paused || document.hidden) return;
    const n = Math.min(
      points.length,
      drawn +
        Math.max(1, Math.round((last ? Math.min(now - last, 50) : 16) * 3)),
    );
    last = now;
    for (let i = Math.max(1, drawn); i < n; i++) segment(i);
    drawn = n;
    if (drawn < points.length) frame = requestAnimationFrame(render);
    else Lab.status("绘制完成 · 9,000 段曲线");
  }
  function start() {
    if (!frame && !paused && drawn < points.length && !document.hidden) {
      last = 0;
      frame = requestAnimationFrame(render);
    }
  }
  function reset() {
    cancelAnimationFrame(frame);
    frame = 0;
    compute();
    background();
    drawn = 1;
    paused = false;
    $("toggle").textContent = "暂停";
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) {
      for (let i = 1; i < points.length; i++) segment(i);
      drawn = points.length;
      Lab.status("已按减少动态效果设置直接显示完整曲线");
    } else {
      Lab.status("正在描绘 · 调整参数会重新生成");
      start();
    }
  }
  ["fx", "fy", "phase", "decay"].forEach((id) => ($(id).oninput = reset));
  $("draw").onclick = reset;
  $("toggle").onclick = () => {
    paused = !paused;
    $("toggle").textContent = paused ? "继续" : "暂停";
    if (paused) {
      cancelAnimationFrame(frame);
      frame = 0;
    } else start();
  };
  $("preset").onchange = () => {
    const values = {
      weave: [3, 2, 90, 0.008],
      petal: [2, 3, 0, 0.018],
      orbit: [4.01, 3, 60, 0.003],
    }[$("preset").value];
    ["fx", "fy", "phase", "decay"].forEach((id, i) => {
      $(id).value = values[i];
      document.querySelector(`output[for="${id}"]`).value = values[i];
    });
    reset();
  };
  $("png").onclick = () => Lab.png(canvas, "harmonic.png");
  $("svg").onclick = () => {
    const d = points
      .map(
        (p, i) =>
          (i ? "L" : "M") +
          (500 + p.x * 440).toFixed(2) +
          " " +
          (500 + p.y * 440).toFixed(2),
      )
      .join(" ");
    Lab.download(
      new Blob(
        [
          `<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="1000" viewBox="0 0 1000 1000"><rect width="1000" height="1000" fill="#0d1020"/><path d="${d}" fill="none" stroke="#c8b8ff" stroke-width=".8"/></svg>`,
        ],
        { type: "image/svg+xml" },
      ),
      "harmonic.svg",
    );
  };
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) {
      cancelAnimationFrame(frame);
      frame = 0;
    } else start();
  });
  new ResizeObserver(() => {
    ({ ctx, w, h } = Lab.fit(canvas));
    reset();
  }).observe(canvas);
})();
