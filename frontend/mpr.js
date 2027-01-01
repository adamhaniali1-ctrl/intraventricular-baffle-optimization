"use strict";
// All views use the same millimetre coordinates relative to the MRI origin.
let viewMode = "rim",
  cursor,
  zoom = 1.35,
  mprFrame = 0;
const axes = [
  [1, 0, 0],
  [0, 1, 0],
  [0, 0, 1],
];
const slices = Array.from({ length: 3 }, (_, i) => {
  const box = document.createElement("div");
  box.className = "slice";
  box.innerHTML =
    '<canvas></canvas><div class="split"><b></b><button>Enlarge</button></div><span class="sliceHint" hidden></span><div class="rail"><button class="zero">0 mm</button><input type="range" step=".1"><output></output></div>';
  $("images").append(box);
  const c = box.querySelector("canvas"),
    btn = box.querySelector("button"),
    slider = box.querySelector("input");
  const v = {
    box,
    c,
    hint: box.querySelector(".sliceHint"),
    txt: box.querySelector("b"),
    slider,
    out: box.querySelector("output"),
    btn,
  };
  slider.setAttribute("aria-label", "MRI plane " + (i + 1));
  function offset(d) {
    if (loading || !study || !v.n) return;
    cursor = plus(
      cursor,
      v.n,
      clamp(d, +slider.min, +slider.max) - dot(sub(cursor, study.start), v.n),
    );
    drawMRI();
  }
  const zero = box.querySelector(".zero");
  zero.title = "Return this plane to the VSD center";
  zero.setAttribute("aria-label", "Zero MRI plane " + (i + 1));
  zero.onclick = () => offset(0);
  slider.oninput = () => offset(+slider.value);
  c.onwheel = (e) => {
    e.preventDefault();
    if (e.ctrlKey || e.shiftKey) {
      $("zoom").value = clamp(
        +$("zoom").value - Math.sign(e.deltaY) * 10,
        50,
        440,
      );
      drawMRI();
    } else offset(+slider.value + Math.sign(e.deltaY) * 0.5);
  };
  c.onpointerdown = (e) => {
    if (!v.scale) return;
    const rect = c.getBoundingClientRect();
    const dx = (e.clientX - rect.left - rect.width / 2) / v.scale,
      dy = (e.clientY - rect.top - rect.height / 2) / v.scale;
    cursor = plus(plus(v.p, v.u, dx), v.v, dy);
    if (viewMode === "rim") {
      const normal = study.basis[2],
        z = dot(sub(cursor, study.start), normal);
      if (Math.abs(z) < 0.05) cursor = plus(cursor, normal, -z);
    }
    drawMRI();
  };
  btn.onclick = () => {
    const opening = !box.classList.contains("large");
    restoreSlices();
    if (opening) {
      box.classList.add("large");
      document.body.classList.add("sliceLarge");
      btn.textContent = "Restore";
    }
    drawMRI();
  };
  return v;
});
function restoreSlices() {
  document.body.classList.remove("sliceLarge");
  for (let s of slices) {
    s.box.classList.remove("large");
    s.btn.textContent = "Enlarge";
  }
}
function drawMRI() {
  if (!mprFrame)
    mprFrame = requestAnimationFrame(() => {
      mprFrame = 0;
      if (!loading && study) drawPlanes();
    });
}
function drawPlanes() {
  const s = study;
  if (page !== "mri") {
    if (page !== "design") return;
    const r = geometry(record()),
      p = r.centers[station],
      loop = r.grid[station];
    const u = unit(sub(loop[0], p)),
      n = unit(cross(u, sub(loop[16], p))),
      v = unit(cross(n, u));
    const width = Math.max(...loop.map((q) => Math.hypot(...sub(q, p)))) * 2.75;
    reslice({ c: $("stationCanvas"), p, u, v, n }, width, loop);
    return;
  }
  const [u, v, n] = viewMode === "rim" ? s.basis : axes;
  const frames =
    viewMode === "rim"
      ? [
          [u, mul(v, -1), n, "VSD plane"],
          [u, n, v, "Across VSD"],
          [v, n, u, "Along VSD"],
        ]
      : [
          [mul(u, -1), mul(v, -1), n, "Axial"],
          [mul(u, -1), mul(n, -1), v, "Coronal"],
          [v, mul(n, -1), u, "Sagittal"],
        ];
  $("zoomVal").textContent = fixed((zoom = +$("zoom").value / 100), 2) + "×";
  $("winVal").textContent = $("win").value;
  $("levVal").textContent = $("lev").value;
  for (let i = 0; i < 3; i++) {
    const a = slices[i];
    if (!a.c.clientWidth) continue;
    [a.u, a.v, a.n] = frames[i];
    const d = dot(sub(cursor, s.start), a.n);
    a.p = plus(s.start, a.n, d);
    a.txt.textContent = frames[i][3];
    const lo = a.n.map(
      (x, k) =>
        x * ((x < 0 ? (s.shape[k] - 1) * s.spacing[k] : 0) - s.start[k]),
    );
    const hi = a.n.map(
      (x, k) =>
        x * ((x > 0 ? (s.shape[k] - 1) * s.spacing[k] : 0) - s.start[k]),
    );
    a.slider.min = lo.reduce((x, y) => x + y).toFixed(1);
    a.slider.max = hi.reduce((x, y) => x + y).toFixed(1);
    const d1 = Math.abs(d) < 0.00001 ? 0 : d;
    a.slider.value = d1;
    a.out.textContent =
      (d1 > 0 ? "+" : "") +
      (d1 && Math.abs(d1) < 0.05 ? (d1 < 0 ? "−" : "") + "<0.05" : fixed(d1)) +
      " mm";
    a.hint.hidden = true;
    if (
      i === 0 &&
      viewMode === "rim" &&
      Math.abs(d1) > 0.00001 &&
      checked("vOverlay")
    ) {
      a.hint.hidden = false;
      a.hint.textContent = checked("project")
        ? "Projected guide · off plane"
        : "Off plane · press 0 mm";
    }
    reslice(
      a,
      (viewMode === "rim"
        ? Math.max(s.span * 3.05, 30)
        : Math.max(...s.shape.map((x, k) => x * s.spacing[k])) * 0.89) / zoom,
    );
  }
}
function reslice(o, width, section = null) {
  const { c, p, u, v, n } = o,
    s = study;
  const w = c.clientWidth,
    h = c.clientHeight;
  if (!w || !h) return;
  const ratio = Math.min(devicePixelRatio, 2, 1300 / Math.max(w, h));
  const W = (c.width = Math.floor(w * ratio)),
    H = (c.height = Math.floor(h * ratio));
  const ctx = c.getContext("2d"),
    img = ctx.createImageData(W, H),
    out = img.data;
  o.scale = Math.min(w, h) / width;
  const scale = ratio * o.scale,
    vol = s.vol,
    [nx, ny, nz] = s.shape,
    zoff = nx * ny;
  const du = u.map((x, k) => x / s.spacing[k] / scale),
    dv = v.map((x, k) => x / s.spacing[k] / scale);
  const start = p.map(
    (x, k) => x / s.spacing[k] - (du[k] * (W - 1)) / 2 - (dv[k] * (H - 1)) / 2,
  );
  const range = +$("win").value,
    low = +$("lev").value - range / 2;
  const contours = !section && checked("reference"),
    ids = contours ? new Uint8Array(W * H) : null;
  for (let j = 0, d = 0; j < H; j++) {
    let x = start[0] + j * dv[0],
      y = start[1] + j * dv[1],
      z = start[2] + j * dv[2];
    for (let i = 0; i < W; i++, d += 4, x += du[0], y += du[1], z += du[2]) {
      out[d + 3] = 255;
      if (x < 0 || y < 0 || z < 0 || x >= nx - 1 || y >= ny - 1 || z >= nz - 1)
        continue;
      const X = x | 0,
        Y = y | 0,
        Z = z | 0,
        a = x - X,
        b = y - Y,
        t = z - Z,
        k = X + nx * Y + zoff * Z,
        r = k + zoff;
      const front =
        (1 - b) * ((1 - a) * vol[k] + a * vol[k + 1]) +
        b * ((1 - a) * vol[k + nx] + a * vol[k + nx + 1]);
      const back =
        (1 - b) * ((1 - a) * vol[r] + a * vol[r + 1]) +
        b * ((1 - a) * vol[r + nx] + a * vol[r + nx + 1]);
      const val = (((1 - t) * front + t * back - low) * 255) / range;
      out[d] = out[d + 1] = out[d + 2] = val;
      if (contours)
        ids[d / 4] =
          s.mask[Math.round(x) + nx * Math.round(y) + zoff * Math.round(z)];
    }
  }
  if (contours)
    for (let i = W; i < ids.length - W; i++) {
      const label = ids[i];
      if (!label || i % W === 0 || i % W === W - 1) continue;
      if (
        label !== ids[i - 1] ||
        label !== ids[i + 1] ||
        label !== ids[i - W] ||
        label !== ids[i + W]
      ) {
        out.set(colors[label], i * 4);
        if (ratio > 1.3 && i % W < W - 2) out.set(colors[label], (i + 1) * 4);
      }
    }
  ctx.putImageData(img, 0, 0);
  const project = (q) => [
    W / 2 + dot(sub(q, p), u) * scale,
    H / 2 + dot(sub(q, p), v) * scale,
  ];
  const polygon = (points, color, fill, closed = true, thickness = 1.7) => {
    if (!points.length) return;
    ctx.beginPath();
    for (let q of points) ctx.lineTo(...project(q));
    if (closed) ctx.closePath();
    if (fill) {
      ctx.fillStyle = fill;
      ctx.fill();
    }
    ctx.strokeStyle = color;
    ctx.lineWidth = ratio * thickness;
    ctx.stroke();
  };
  if (section) {
    polygon(
      section.slice(0, 33),
      active === "A" ? css(gold) : css(mint),
      null,
      false,
      2.5,
    );
    polygon([...section.slice(32), section[0]], "#afcbec", null, false, 2.5);
  }
  const dist = (q) => dot(sub(q, p), n);
  function hits(loop) {
    const arr = [];
    for (let k = 0; k < loop.length; k++) {
      const a = loop[k],
        b = loop[(k + 1) % loop.length],
        x = dist(a),
        y = dist(b);
      if (x >= 0 !== y >= 0) arr.push(plus(a, sub(b, a), x / (x - y)));
    }
    return arr;
  }
  if (!section && checked("mriPass")) {
    const row = geometry(record());
    ctx.lineWidth = 1.5 * ratio;
    ctx.strokeStyle = active === "A" ? css(gold) : css(mint);
    ctx.beginPath();
    for (let i = 0; i < 48; i++)
      for (let k = 0; k < 64; k++) {
        const j = (k + 1) % 64,
          a = row.grid[i],
          b = row.grid[i + 1];
        for (let tri of [
          [a[k], a[j], b[j]],
          [a[k], b[j], b[k]],
        ]) {
          const z = hits(tri);
          if (z.length === 2) {
            ctx.moveTo(...project(z[0]));
            ctx.lineTo(...project(z[1]));
          }
        }
      }
    ctx.stroke();
  }
  if (
    (section && station === 0 && checked("showRim")) ||
    (!section && checked("vOverlay"))
  ) {
    const color = "#ff68aa",
      face = Math.abs(dot(n, s.basis[2])) > 0.9999999;
    const onPlane = Math.abs(dist(s.start)) < 0.00001;
    function drawCut(loop, normal, tint, size, dots = false) {
      const h = hits(loop),
        along = cross(normal, n);
      h.sort((a, b) => dot(sub(a, b), along));
      for (let i = 1; i < h.length; i += 2)
        polygon([h[i - 1], h[i]], tint, null, false, size);
      if (dots)
        for (let q of h) {
          ctx.fillStyle = tint;
          ctx.beginPath();
          ctx.arc(...project(q), 3 * ratio, 0, Math.PI * 2);
          ctx.fill();
        }
    }
    if (!section && checked("band")) {
      const [inner, outer] = [0, 1].map((k) => s.spread.map((b) => b[k]));
      const base = s.uncertainty.scenarios[0],
        bn = base.basis[2];
      if (Math.abs(dot(n, bn)) > 0.9999999) {
        if (Math.abs(dist(base.start)) < 0.00001) {
          // Even-odd fill produces two independent closed boundaries without a radial join.
          ctx.beginPath();
          for (const loop of [inner, outer]) {
            ctx.moveTo(...project(loop[0]));
            for (let q of loop.slice(1)) ctx.lineTo(...project(q));
            ctx.closePath();
          }
          ctx.fillStyle = "#1aaaf55e";
          ctx.fill("evenodd");
          ctx.strokeStyle = "#63dbff";
          ctx.lineWidth = 1.5 * ratio;
          ctx.stroke();
        }
      } else {
        // Exact intersections of the primary range triangles, even for a tilted test plane.
        ctx.beginPath();
        ctx.strokeStyle = "#52d8ff";
        ctx.lineWidth = 4 * ratio;
        for (let i = 0; i < 64; i++) {
          const j = (i + 1) % 64;
          for (const tri of [
            [inner[i], inner[j], outer[j]],
            [inner[i], outer[j], outer[i]],
          ]) {
            const h = hits(tri);
            if (h.length === 2) {
              ctx.moveTo(...project(h[0]));
              ctx.lineTo(...project(h[1]));
            }
          }
        }
        ctx.stroke();
      }
    }
    if (face && (onPlane || section))
      polygon(s.rim, color, "#ff4f9c32", true, 2.1);
    else if (face && viewMode === "rim" && checked("project")) {
      ctx.save();
      ctx.setLineDash([5 * ratio, 4 * ratio]);
      polygon(s.rim, "#501530", null, true, 3.3);
      polygon(s.rim, "#ff93bd", null, true, 1.8);
      ctx.restore();
    } else if (!face) drawCut(s.rim, s.basis[2], color, 2.5, true);
  }
  if (!section && checked("crosshair")) {
    const [x, y] = project(cursor);
    ctx.beginPath();
    ctx.strokeStyle = "#98e2ffb0";
    ctx.lineWidth = ratio;
    for (let sign of [-1, 1]) {
      ctx.moveTo(x + sign * 7 * ratio, y);
      ctx.lineTo(x + sign * W, y);
      ctx.moveTo(x, y + sign * 7 * ratio);
      ctx.lineTo(x, y + sign * H);
    }
    ctx.stroke();
  }
  const tick =
    [1, 2, 5, 10, 20, 50].filter((d) => d * scale < 0.24 * W).pop() || 1;
  const y = H - (section ? 14 : 36) * ratio;
  ctx.lineWidth = ratio * 1.4;
  ctx.strokeStyle = "#fff";
  ctx.fillStyle = "#fff";
  ctx.font = 11 * ratio + "px Plex";
  ctx.beginPath();
  ctx.moveTo(10 * ratio, y);
  ctx.lineTo(10 * ratio + tick * scale, y);
  ctx.stroke();
  ctx.fillText(tick + " mm", 10 * ratio, y - 5 * ratio);
}
