/* Pixel art with stroke-level history, flood fill and validated portable JSON. */
(() => {
  "use strict";
  const canvas = document.querySelector("#canvas"),
    $ = (id) => document.getElementById(id),
    N = 32;
  let ctx,
    w,
    h,
    cells = Array(N * N).fill(null),
    undo = [],
    redo = [],
    tool = "pen",
    drawing = false,
    lastCell = null;
  const palette = [
    "#ffca8b",
    "#f47780",
    "#c8b8ff",
    "#8fd8d1",
    "#f0e9df",
    "#344756",
    "#182531",
    "#71ad8d",
  ];
  function checkpoint() {
    undo.push(cells.slice());
    if (undo.length > 40) undo.shift();
    redo = [];
    buttons();
  }
  function buttons() {
    $("undo").disabled = !undo.length;
    $("redo").disabled = !redo.length;
  }
  function draw() {
    ctx.fillStyle = "#0e1720";
    ctx.fillRect(0, 0, w, h);
    const size = Math.floor(Math.min(w - 32, h - 32) / N),
      ox = (w - size * N) / 2,
      oy = (h - size * N) / 2;
    for (let y = 0; y < N; y++)
      for (let x = 0; x < N; x++) {
        ctx.fillStyle =
          cells[y * N + x] || ((x + y) % 2 ? "#1b2a37" : "#213240");
        ctx.fillRect(ox + x * size, oy + y * size, size, size);
      }
    ctx.strokeStyle = "#ffffff0a";
    ctx.lineWidth = 0.5;
    for (let i = 0; i <= N; i++) {
      ctx.beginPath();
      ctx.moveTo(ox + i * size, oy);
      ctx.lineTo(ox + i * size, oy + N * size);
      ctx.moveTo(ox, oy + i * size);
      ctx.lineTo(ox + N * size, oy + i * size);
      ctx.stroke();
    }
    buttons();
  }
  function locate(e) {
    const r = canvas.getBoundingClientRect(),
      size = Math.floor(Math.min(w - 32, h - 32) / N),
      x = Math.floor((e.clientX - r.left - (w - N * size) / 2) / size),
      y = Math.floor((e.clientY - r.top - (h - N * size) / 2) / size);
    return x < 0 || x >= N || y < 0 || y >= N ? null : [x, y];
  }
  function fill(x, y, color) {
    const target = cells[y * N + x];
    if (target === color) return;
    const queue = [y * N + x];
    cells[queue[0]] = color;
    for (let i = 0; i < queue.length; i++) {
      const p = queue[i],
        px = p % N,
        py = Math.floor(p / N);
      for (const [nx, ny] of [
        [px + 1, py],
        [px - 1, py],
        [px, py + 1],
        [px, py - 1],
      ])
        if (
          nx >= 0 &&
          ny >= 0 &&
          nx < N &&
          ny < N &&
          cells[ny * N + nx] === target
        ) {
          cells[ny * N + nx] = color;
          queue.push(ny * N + nx);
        }
    }
  }
  function paint(x, y) {
    const color = tool === "erase" ? null : $("color").value;
    if (tool === "fill") fill(x, y, color);
    else cells[y * N + x] = color;
    if ($("mirror").checked) {
      if (tool === "fill") fill(N - 1 - x, y, color);
      else cells[y * N + N - 1 - x] = color;
    }
  }
  function line(a, b) {
    const steps = Math.max(Math.abs(b[0] - a[0]), Math.abs(b[1] - a[1]));
    for (let i = 0; i <= steps; i++)
      paint(
        Math.round(a[0] + (b[0] - a[0]) * (steps ? i / steps : 0)),
        Math.round(a[1] + (b[1] - a[1]) * (steps ? i / steps : 0)),
      );
  }
  canvas.onpointerdown = (e) => {
    const p = locate(e);
    if (!p) return;
    checkpoint();
    canvas.setPointerCapture(e.pointerId);
    drawing = true;
    lastCell = p;
    paint(...p);
    draw();
  };
  canvas.onpointermove = (e) => {
    if (!drawing || tool === "fill") return;
    const p = locate(e);
    if (!p) {
      lastCell = null;
      return;
    }
    line(lastCell || p, p);
    lastCell = p;
    draw();
  };
  canvas.onpointerup = canvas.onpointercancel = () => {
    drawing = false;
    lastCell = null;
    Lab.status("画布已更新 · 可撤销当前笔画");
  };
  palette.forEach((color) => {
    const b = document.createElement("button");
    b.style.background = color;
    b.setAttribute("aria-label", "选择颜色 " + color);
    b.onclick = () => {
      $("color").value = color;
      document
        .querySelectorAll("#colors button")
        .forEach((x) => x.classList.toggle("active", x === b));
    };
    $("colors").append(b);
  });
  document.querySelectorAll("[data-tool]").forEach(
    (b) =>
      (b.onclick = () => {
        tool = b.dataset.tool;
        document
          .querySelectorAll("[data-tool]")
          .forEach((x) => x.classList.toggle("active", x === b));
      }),
  );
  $("undo").onclick = () => {
    if (undo.length) {
      redo.push(cells.slice());
      cells = undo.pop();
      draw();
    }
  };
  $("redo").onclick = () => {
    if (redo.length) {
      undo.push(cells.slice());
      cells = redo.pop();
      draw();
    }
  };
  $("clear").onclick = () => {
    checkpoint();
    cells.fill(null);
    draw();
    Lab.status("已清空，可撤销");
  };
  function sample() {
    checkpoint();
    cells.fill(null);
    const rect = (x, y, a, b, c) => {
      for (let j = y; j < y + b; j++)
        for (let i = x; i < x + a; i++) cells[j * N + i] = c;
    };
    rect(15, 5, 2, 3, "#8fd8d1");
    rect(14, 4, 4, 2, "#f47780");
    rect(7, 9, 18, 13, "#ffca8b");
    rect(6, 12, 2, 6, "#f47780");
    rect(24, 12, 2, 6, "#f47780");
    rect(10, 12, 12, 6, "#344756");
    rect(12, 13, 2, 3, "#8fd8d1");
    rect(18, 13, 2, 3, "#8fd8d1");
    rect(12, 20, 8, 1, "#344756");
    rect(10, 23, 4, 4, "#8fd8d1");
    rect(18, 23, 4, 4, "#8fd8d1");
    draw();
    Lab.status("小机器人已就位 · 试着换个表情");
  }
  $("sample").onclick = sample;
  $("export").onclick = () => {
    const c = document.createElement("canvas");
    c.width = c.height = 512;
    const g = c.getContext("2d");
    cells.forEach((color, i) => {
      if (color) {
        g.fillStyle = color;
        g.fillRect((i % N) * 16, Math.floor(i / N) * 16, 16, 16);
      }
    });
    Lab.png(c, "pocket-pixel.png");
  };
  $("json").onclick = () =>
    Lab.download(
      new Blob(
        [JSON.stringify({ format: "pocket-pixel-v1", size: N, cells })],
        { type: "application/json" },
      ),
      "pocket-pixel.json",
    );
  $("import").onclick = () => $("file").click();
  $("file").onchange = async (e) => {
    const file = e.target.files[0];
    if (!file) return;
    try {
      if (file.size > 20000) throw Error("工程过大");
      const d = JSON.parse(await file.text());
      if (
        d.format !== "pocket-pixel-v1" ||
        d.size !== N ||
        !Array.isArray(d.cells) ||
        d.cells.length !== N * N ||
        !d.cells.every((c) => c === null || /^#[0-9a-f]{6}$/i.test(c))
      )
        throw Error("工程格式不正确");
      checkpoint();
      cells = d.cells.slice();
      draw();
      Lab.status("已打开工程，可撤销导入");
    } catch (err) {
      Lab.status(err.message);
    }
    e.target.value = "";
  };
  new ResizeObserver(() => {
    ({ ctx, w, h } = Lab.fit(canvas));
    draw();
  }).observe(canvas);
  ({ ctx, w, h } = Lab.fit(canvas));
  sample();
  undo = [];
  buttons();
})();
