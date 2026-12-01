/* Four-connected unweighted grid. A* uses a consistent Manhattan heuristic. */
(() => {
  "use strict";
  const canvas = document.querySelector("#canvas"),
    $ = (id) => document.getElementById(id),
    C = 39,
    R = 25,
    L = C * R;
  let ctx,
    w,
    h,
    walls = new Uint8Array(L),
    start = C + 1,
    end = (R - 2) * C + C - 2,
    seen = new Set(),
    front = [],
    closed = new Set(),
    path = [],
    parent,
    dist,
    running = false,
    frame = 0,
    tool = "wall",
    dragging = false;
  function neighbors(p) {
    const x = p % C,
      y = Math.floor(p / C);
    return [
      [x + 1, y],
      [x - 1, y],
      [x, y + 1],
      [x, y - 1],
    ]
      .filter(([x, y]) => x >= 0 && y >= 0 && x < C && y < R)
      .map(([x, y]) => y * C + x);
  }
  function stop() {
    running = false;
    cancelAnimationFrame(frame);
    frame = 0;
    $("pause").textContent = "继续";
  }
  function resetSearch() {
    stop();
    front = [];
    seen.clear();
    closed.clear();
    path = [];
    $("visited").textContent = "0";
    $("distance").textContent = "—";
  }
  function draw() {
    ctx.fillStyle = "#0b1520";
    ctx.fillRect(0, 0, w, h);
    const size = Math.min((w - 24) / C, (h - 24) / R),
      ox = (w - size * C) / 2,
      oy = (h - size * R) / 2,
      route = new Set(path);
    for (let p = 0; p < L; p++) {
      ctx.fillStyle =
        p === start
          ? "#a5e8cd"
          : p === end
            ? "#ff9294"
            : route.has(p)
              ? "#ffda8a"
              : walls[p]
                ? "#34475a"
                : closed.has(p)
                  ? "#386d91"
                  : seen.has(p)
                    ? "#274558"
                    : "#142330";
      ctx.fillRect(
        ox + (p % C) * size + 0.6,
        oy + Math.floor(p / C) * size + 0.6,
        size - 1.2,
        size - 1.2,
      );
    }
  }
  function generate() {
    resetSearch();
    walls.fill(1);
    start = C + 1;
    end = (R - 2) * C + C - 2;
    const seed = Math.max(1, Math.min(999999, +$("seed").value || 73));
    $("seed").value = seed;
    const random = Lab.rng(seed),
      stack = [start];
    walls[start] = 0;
    while (stack.length) {
      const p = stack[stack.length - 1],
        x = p % C,
        y = Math.floor(p / C),
        next = [
          [x + 2, y],
          [x - 2, y],
          [x, y + 2],
          [x, y - 2],
        ].filter(
          ([x, y]) =>
            x > 0 && y > 0 && x < C - 1 && y < R - 1 && walls[y * C + x],
        );
      if (!next.length) {
        stack.pop();
        continue;
      }
      const [nx, ny] = next[Math.floor(random() * next.length)],
        q = ny * C + nx;
      walls[q] = 0;
      walls[(p + q) / 2] = 0;
      stack.push(q);
    }
    draw();
    Lab.status("种子 " + seed + " · 迷宫已生成，起终点互通");
  }
  function begin() {
    resetSearch();
    dist = Array(L).fill(Infinity);
    parent = Array(L).fill(-1);
    dist[start] = 0;
    front = [start];
    seen.add(start);
    running = true;
    $("pause").textContent = "暂停";
    Lab.status("搜索中…");
    tick();
  }
  function heuristic(p) {
    return (
      Math.abs((p % C) - (end % C)) +
      Math.abs(Math.floor(p / C) - Math.floor(end / C))
    );
  }
  function advance() {
    if (!front.length) {
      stop();
      Lab.status("没有可达路径：请擦除墙壁或移动端点");
      return;
    }
    let i = 0;
    if ($("algorithm").value === "astar") {
      for (let j = 1; j < front.length; j++)
        if (
          dist[front[j]] + heuristic(front[j]) <
          dist[front[i]] + heuristic(front[i])
        )
          i = j;
    }
    const p = front.splice(i, 1)[0];
    closed.add(p);
    if (p === end) {
      let q = end;
      while (q !== -1) {
        path.push(q);
        q = parent[q];
      }
      $("distance").textContent = dist[end];
      stop();
      front = [];
      Lab.status("找到最短路径 · " + dist[end] + " 步");
      return;
    }
    for (const q of neighbors(p)) {
      if (walls[q] || closed.has(q)) continue;
      const d = dist[p] + 1;
      if (d < dist[q]) {
        dist[q] = d;
        parent[q] = p;
        if (!seen.has(q)) {
          seen.add(q);
          front.push(q);
        }
      }
    }
  }
  function tick() {
    frame = 0;
    if (!running || document.hidden) return;
    for (let i = 0; i < +$("speed").value && running; i++) advance();
    $("visited").textContent = closed.size;
    draw();
    if (running) frame = requestAnimationFrame(tick);
  }
  function edit(e) {
    const r = canvas.getBoundingClientRect(),
      size = Math.min((w - 24) / C, (h - 24) / R),
      x = Math.floor((e.clientX - r.left - (w - size * C) / 2) / size),
      y = Math.floor((e.clientY - r.top - (h - size * R) / 2) / size);
    if (x < 0 || y < 0 || x >= C || y >= R) return;
    resetSearch();
    const p = y * C + x;
    if (tool === "start") {
      if (p !== end) {
        start = p;
        walls[p] = 0;
      }
    } else if (tool === "end") {
      if (p !== start) {
        end = p;
        walls[p] = 0;
      }
    } else if (p !== start && p !== end) walls[p] = tool === "wall" ? 1 : 0;
    draw();
    Lab.status("地图已修改，点击开始寻路");
  }
  canvas.onpointerdown = (e) => {
    canvas.setPointerCapture(e.pointerId);
    dragging = true;
    edit(e);
  };
  canvas.onpointermove = (e) => {
    if (dragging) edit(e);
  };
  canvas.onpointerup = canvas.onpointercancel = () => (dragging = false);
  document.querySelectorAll("[data-tool]").forEach(
    (b) =>
      (b.onclick = () => {
        tool = b.dataset.tool;
        document
          .querySelectorAll("[data-tool]")
          .forEach((x) => x.classList.toggle("active", x === b));
      }),
  );
  $("solve").onclick = begin;
  $("pause").onclick = () => {
    if (running) stop();
    else if (front.length) {
      running = true;
      $("pause").textContent = "暂停";
      tick();
    }
  };
  $("maze").onclick = generate;
  $("clear").onclick = () => {
    resetSearch();
    walls.fill(0);
    draw();
    Lab.status("空白地图 · 拖动可以画墙");
  };
  $("algorithm").onchange = () => {
    resetSearch();
    draw();
  };
  $("export").onclick = () => Lab.png(canvas, "pathfinding.png");
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) {
      cancelAnimationFrame(frame);
      frame = 0;
    } else if (running && !frame) tick();
  });
  new ResizeObserver(() => {
    ({ ctx, w, h } = Lab.fit(canvas));
    draw();
  }).observe(canvas);
  ({ ctx, w, h } = Lab.fit(canvas));
  generate();
})();
