/* Shared browser helpers. No requests, dependencies or tracking. */
window.Lab = {
  rng(seed) {
    let s = seed >>> 0;
    return () => {
      s += 0x6d2b79f5;
      let t = s;
      t = Math.imul(t ^ (t >>> 15), t | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  },
  download(blob, name) {
    const url = URL.createObjectURL(blob),
      a = document.createElement("a");
    a.href = url;
    a.download = name;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 2000);
  },
  png(canvas, name) {
    canvas.toBlob((blob) => {
      if (blob) Lab.download(blob, name);
    }, "image/png");
  },
  fit(canvas) {
    const dpr = Math.min(devicePixelRatio || 1, 2),
      r = canvas.getBoundingClientRect();
    canvas.width = Math.round(r.width * dpr);
    canvas.height = Math.round(r.height * dpr);
    const ctx = canvas.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    return { ctx, w: r.width, h: r.height };
  },
  point(event, canvas) {
    const r = canvas.getBoundingClientRect();
    return {
      x: (event.clientX - r.left) / r.width,
      y: (event.clientY - r.top) / r.height,
    };
  },
  status(text) {
    document.getElementById("status").textContent = text;
  },
};
document.querySelectorAll("input[type=range]").forEach((el) => {
  const out = document.querySelector('output[for="' + el.id + '"]');
  if (out) {
    const update = () => (out.textContent = el.value);
    el.addEventListener("input", update);
    update();
  }
});
