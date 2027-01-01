"use strict";
const $ = (s) => document.getElementById(s),
  on = (id, fn) => ($(id).onclick = fn),
  checked = (id) => $(id).checked;
const plus = (a, b, f = 1) => a.map((x, i) => x + f * b[i]),
  sub = (a, b) => plus(a, b, -1),
  mul = (a, f) => a.map((x) => x * f);
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2],
  unit = (a) => mul(a, 1 / (Math.hypot(...a) || 1));
const cross = ([a, b, c], [x, y, z]) => [
    b * z - c * y,
    c * x - a * z,
    a * y - b * x,
  ],
  clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const avg = (a) =>
  mul(
    a.reduce((s, q) => plus(s, q), [0, 0, 0]),
    1 / a.length,
  );
const GRAD = [
  [49, 86, 184],
  [22, 188, 216],
  [132, 221, 160],
  [255, 202, 70],
  [248, 77, 37],
];
const shade = (t) => {
  let v = clamp(t, 0, 1) * 4,
    k = Math.min(3, Math.floor(v));
  return plus(GRAD[k], sub(GRAD[k + 1], GRAD[k]), v - k);
};
const fixed = (x, n = 1) => Number(x).toFixed(n),
  num = (x) => "#" + String(x).padStart(3, "0");
const colors = [
  [0, 0, 0],
  [210, 97, 95],
  [78, 142, 217],
  [208, 116, 145],
  [77, 174, 170],
  [228, 130, 82],
  [153, 128, 213],
  [139, 199, 241],
  [122, 199, 163],
];
const pink = [255, 93, 162],
  coral = [255, 114, 75],
  gold = [255, 195, 97],
  mint = [70, 217, 192],
  slate = [133, 160, 191],
  white = [239, 247, 255];
const css = (c) => "rgb(" + c.map(Math.round).join(",") + ")";
const painters = [new Heart($("canvasA")), new Heart($("canvasB"))];
let study = null,
  page = "design",
  part = "Joined",
  style = "cut",
  field = "speed",
  active = "A",
  pair = false,
  slots = {},
  stars = new Set(),
  onlySaved = false,
  frontOnly = false,
  visible = [1, 2, 3, 4, 5, 6, 7, 8];
let station = 15,
  rate = 15,
  timer = null,
  loading = true,
  seq = 0,
  controller,
  frame = 0,
  dirty = true,
  cam,
  angle = "fit",
  move = false,
  idle,
  sorted = [];
const record = (slot = active) => study.rows[slots[slot] - 1],
  isPair = () => pair && page !== "mri";
function geometry(row) {
  if (row.grid) return row;
  let start = (row.id - 1) * 49 * 64 * 3;
  let P = new Float32Array(study.catalog, start * 4, 49 * 64 * 3);
  let centers = new Float32Array(
    study.catalog,
    (study.rows.length * 49 * 64 * 3 + (row.id - 1) * 49 * 3) * 4,
    49 * 3,
  );
  row.flags = new Uint8Array(
    study.catalog,
    study.rows.length * 49 * 65 * 3 * 4 + start / 3,
    49 * 64,
  );
  row.grid = Array.from({ length: 49 }, (_, i) =>
    Array.from({ length: 64 }, (_, j) =>
      Array.from(P.subarray(i * 192 + j * 3, i * 192 + j * 3 + 3)),
    ),
  );
  row.centers = Array.from({ length: 49 }, (_, i) =>
    Array.from(centers.subarray(i * 3, i * 3 + 3)),
  );
  return row;
}
function merge(parts) {
  const out = new Uint8Array(parts.reduce((s, p) => s + p.byteLength, 0));
  let k = 0;
  for (const p of parts) {
    out.set(new Uint8Array(p), k);
    k += p.byteLength;
  }
  return out.buffer;
}
function meshData(view, row, slot, hi) {
  const { grid, flags } = geometry(row),
    r = study.length * 0.009;
  const parts = [],
    tints = [],
    mapping = [],
    join = (buf, c, vc = null) => {
      parts.push(buf);
      mapping.push(c);
      tints.push(vc);
    };
  const tube = (points, thickness, c) =>
    join(Shape4.mesh(Shape4.tube(points, thickness, 12)), c);
  const ring = (points, thickness, c) => {
    const L = points.length,
      center = avg(points);
    const n = unit(cross(sub(points[0], center), sub(points[L / 4], center)));
    const loop = points.map((p, i) => {
      const t = unit(sub(points[(i + 1) % L], points[(i + L - 1) % L])),
        u = unit(cross(t, n));
      return Array.from({ length: 13 }, (_, k) =>
        plus(
          plus(p, u, thickness * Math.cos((k * Math.PI) / 6)),
          n,
          thickness * Math.sin((k * Math.PI) / 6),
        ),
      );
    });
    join(Shape4.mesh([...loop, loop[0]]), c);
  };
  view.fillLayer = -1;
  view.bandLayer = -1;
  const flagsOn = page !== "mri" && checked("conflict");
  if (page !== "mri" || checked("route3d")) {
    const display = page === "mri" ? "Joined" : part;
    const surface = grid.map((p) => [...p, p[0]]);
    function skin(rows, color, start = 0, vc = null) {
      if (view.gl && flagsOn) {
        const count = rows[0].length;
        if (!vc) {
          vc = new Float32Array(49 * count * 3);
          const rgb = mul(color, 1 / 255);
          for (let i = 0; i < 49 * count; i++) vc.set(rgb, 3 * i);
        }
        for (let i = 0; i < 49; i++)
          for (let j = 0; j < count; j++) {
            if (flags[64 * i + ((start + j) % 64)])
              vc.set([1, 0.08, 0.055], 3 * (i * count + j));
          }
      }
      join(Shape4.mesh(rows), color, vc);
    }
    if (page === "flow") {
      const values = row.area.map((a, i) =>
        field === "speed" ? rate / a : row.pressure[i] * rate,
      );
      if (view.gl) {
        const vc = new Float32Array(49 * 65 * 3);
        for (let i = 0; i < 49; i++) {
          const rgb = mul(shade(values[i] / hi), 1 / 255);
          for (let j = 0; j < 65; j++) vc.set(rgb, 3 * (i * 65 + j));
        }
        skin(surface, white, 0, vc);
      } else
        for (let i = 0; i < 48; i++)
          join(
            Shape4.mesh(surface.slice(i, i + 2)),
            shade((values[i] + values[i + 1]) / (2 * hi)),
          );
    } else if (display === "Lumen") skin(surface, [94, 193, 236]);
    else {
      if (display !== "Support")
        skin(
          surface.map((p) => p.slice(0, 33)),
          slot === "A" ? gold : mint,
        );
      if (display !== "Patch")
        skin(
          surface.map((p) => p.slice(32)),
          slate,
          32,
        );
    }
    if (page === "mri" || checked("seams"))
      for (let j of [0, 32])
        tube(
          grid.map((p) => p[j]),
          r * 0.76,
          [252, 235, 202],
        );
    if (page !== "mri" && checked("mark")) ring(grid[station], r * 1.16, white);
    if (flagsOn && !view.gl) {
      let stripes = [];
      for (let j = 0; j < 64; j++) {
        let pts = [];
        for (let i = 0; i < 50; i++) {
          if (i < 49 && flags[i * 64 + j]) pts.push(grid[i][j]);
          else if (pts.length) {
            if (pts.length === 1) pts.push(plus(pts[0], study.axis, r));
            stripes.push(Shape4.tube(pts, r * 0.75, 6));
            pts = [];
          }
        }
      }
      if (stripes.length) join(Shape4.mesh(...stripes), [255, 67, 48]);
    }
    ring(study.outlet, r * 1.28, coral);
  } else if (checked("fill") && checked("showRim")) {
    // Display marker only; a separate toggle restores an unobstructed opening.
    const rim = study.rim,
      L = rim.length,
      buf = new ArrayBuffer(8 + (L + 1) * 24 + 12 * L);
    new Uint32Array(buf, 0, 2).set([L + 1, 3 * L]);
    const vertices = new Float32Array(buf, 8),
      idx = new Uint32Array(buf, 8 + 24 * (L + 1));
    [...rim, study.start].forEach((p, k) =>
      vertices.set([...p, ...study.basis[2]], 6 * k),
    );
    for (let k = 0; k < L; k++) idx.set([L, k, (k + 1) % L], 3 * k);
    view.fillLayer = parts.length;
    join(buf, pink);
  }
  if (checked("showRim") && checked(page === "mri" ? "band" : "planBand")) {
    const c = [58, 201, 252],
      strip = study.spread;
    if (view.gl) {
      view.bandLayer = parts.length;
      join(Shape4.mesh([...strip, strip[0]]), c);
    }
    for (const j of [0, 1])
      ring(
        strip.map((t) => t[j]),
        Math.max(0.065, study.uncertainty.scenarios[0].span * 0.006),
        c,
      );
  }
  if (checked("showRim")) ring(study.rim, Math.max(r * 1.42, 0.22), pink);
  view.load(merge(parts), { layers: parts.map((_, id) => ({ id })) }, true);
  if (view.gl)
    tints.forEach((t, i) => {
      if (!t) return;
      const gl = view.gl,
        p = view.patch[i];
      gl.bindVertexArray(p.vao);
      p.tint = gl.createBuffer();
      gl.bindBuffer(gl.ARRAY_BUFFER, p.tint);
      gl.bufferData(gl.ARRAY_BUFFER, t, gl.STATIC_DRAW);
      gl.enableVertexAttribArray(2);
      gl.vertexAttribPointer(2, 3, gl.FLOAT, false, 12, 0);
    });
  view.mapping = mapping;
}
function fit(which = "fit") {
  if (!study) return;
  angle = which;
  const s = study,
    n = s.basis[2],
    axis = s.axis,
    side = unit(sub(s.rim[0], s.start)),
    y = unit(cross(n, side));
  let front = unit(plus(plus(mul(axis, -0.68), side, 0.94), y, 0.12)),
    up = axis,
    mag = 1,
    target = mul(plus(s.start, s.end), 0.5);
  let span = Math.max(s.length * 1.53, s.span * 1.68);
  if (page === "mri" && !checked("route3d")) {
    target = s.start;
    span = s.span * 2.7;
    front = unit(plus(mul(n, -1), s.basis[0], 0.46));
    up = s.basis[1];
  }
  if (which === "in") {
    front = mul(n, -1);
    up = s.basis[1];
    target = s.start;
    span = s.span * 1.83;
  }
  if (which === "out") {
    front = unit(cross(sub(s.outlet[0], s.end), sub(s.outlet[1], s.end)));
    target = s.end;
    up = [0, 0, 1];
    span = Math.max(...s.outlet.map((p) => Math.hypot(...sub(p, s.end)))) * 3.5;
  }
  if (which === "whole") {
    $("windowed").checked = false;
    front = unit([0.3, 1, 0.16]);
    up = [0, 0, 1];
    target = painters[0].center;
    span = painters[0].extent;
    $("opacity").value = page === "mri" ? 100 : 45;
  }
  if (Math.abs(dot(up, front)) > 0.98)
    up = Math.abs(front[2]) < 0.92 ? [0, 0, 1] : [0, 1, 0];
  const right = unit(cross(up, front));
  // Use one camera for the complete family. A design change never zooms
  // independently or loses the opposite port in side-by-side views.
  if (which !== "whole" && (page !== "mri" || checked("route3d"))) {
    s.frames ??= {};
    if (!s.frames[which]) {
      const pts = new Float32Array(s.catalog, 0, s.rows.length * 49 * 64 * 3),
        vertical = cross(front, right);
      let xmin = Infinity,
        xmax = -Infinity,
        ymin = Infinity,
        ymax = -Infinity;
      for (let i = 0; i < pts.length; i += 3) {
        const a = pts[i] - target[0],
          b = pts[i + 1] - target[1],
          c = pts[i + 2] - target[2];
        const x = a * right[0] + b * right[1] + c * right[2],
          y = a * vertical[0] + b * vertical[1] + c * vertical[2];
        xmin = Math.min(x, xmin);
        xmax = Math.max(x, xmax);
        ymin = Math.min(y, ymin);
        ymax = Math.max(y, ymax);
      }
      const span = Math.max((xmax - xmin) * 1.07, (ymax - ymin) * 1.16);
      s.frames[which] = {
        span,
        target: plus(
          plus(target, right, (xmax + xmin) * 0.5),
          vertical,
          (ymax + ymin) * 0.5,
        ),
      };
    }
    ({ span, target } = s.frames[which]);
  }
  cam = {
    yaw: 0,
    pitch: 0,
    mag,
    dx: 0,
    dy: 0,
    target,
    span,
    front,
    right,
    up: cross(front, right),
  };
  selectGroup("angles", "angle", angle);
  redraw();
}
function basis() {
  const { front, right, up, yaw, pitch } = cam;
  let h = plus(mul(front, Math.cos(yaw)), right, Math.sin(yaw));
  let f = plus(mul(h, Math.cos(pitch)), up, Math.sin(pitch));
  let r = unit(cross(up, f));
  return { front: f, right: r, down: cross(r, f) };
}
function redraw(mesh = false) {
  dirty = dirty || mesh;
  if (!frame) frame = requestAnimationFrame(paint);
}
function paint() {
  frame = 0;
  if (!study || loading) return;
  const s = study,
    alpha = +$("opacity").value / 100;
  $("opacityVal").textContent = Math.round(alpha * 100) + "%";
  const hi =
    rate *
    Math.max(
      ...["A", "B"].map((k) =>
        field === "speed"
          ? 1 / Math.min(...record(k).area)
          : record(k).pressure[0],
      ),
    );
  $("maxField").textContent =
    fixed(hi, 3) + (field === "speed" ? " m/s" : " mmHg");
  for (let v = 0; v < 1 + Number(isPair()); v++) {
    const slot = isPair() ? ["A", "B"][v] : active,
      view = painters[v],
      row = record(slot);
    if (dirty || !view.mapping) meshData(view, row, slot, hi);
    const cut = page === "mri" && style === "cut",
      ray = page === "mri" && style === "volume" && view.gl;
    const ids = visible.map((i) => (cut && i <= 2 ? 8 + i : i));
    const label =
      page === "mri"
        ? cut
          ? "Estimated opening · display cutaway"
          : ray
            ? "MRI volume"
            : "Reference surfaces"
        : slot + "  " + num(row.id) + "  ·  " + row.family;
    $("tag" + (v ? "B" : "A")).textContent = label;
    const pane = {
      camera: cam,
      visible: ids,
      cut: -1,
      display: ray ? "volume" : "labels",
      reveal: checked("windowed"),
      threshold: 44,
      absorption: 83,
      light: 94,
      mono: false,
      isolate: true,
    };
    const mid =
      page === "mri" && !checked("route3d")
        ? s.start
        : mul(plus(s.start, s.end), 0.5);
    const plane =
      cut && !checked("route3d") && angle !== "whole"
        ? Math.max(1.7, s.span * 0.24)
        : null;
    const plan = {
      plane,
      target: cam.target,
      span: cam.span,
      mid,
      radius:
        page === "mri" && !checked("route3d") ? s.span * 0.84 : s.length * 0.67,
      alpha,
      through: checked("overlay") || !!ray,
      colors: view.mapping,
      basis: basis(),
    };
    view.draw(pane, s, (id) => colors[id <= 8 ? id : id - 8], move, plan);
  }
  dirty = false;
}
function gesture() {
  move = true;
  clearTimeout(idle);
  idle = setTimeout(() => {
    move = false;
    redraw();
  }, 115);
  redraw();
}
painters.forEach((view) => {
  let drag = null,
    c = view.canvas;
  c.oncontextmenu = (e) => e.preventDefault();
  c.onpointerdown = (e) => {
    if (!cam || loading) return;
    c.setPointerCapture(e.pointerId);
    drag = [e.clientX, e.clientY, e.shiftKey || e.button === 2];
  };
  c.onpointermove = (e) => {
    if (!drag) return;
    let x = e.clientX - drag[0],
      y = e.clientY - drag[1];
    drag[0] = e.clientX;
    drag[1] = e.clientY;
    if (drag[2]) {
      cam.dx += x;
      cam.dy += y;
    } else {
      cam.yaw -= x * 0.009;
      cam.pitch = clamp(cam.pitch + y * 0.009, -1.53, 1.53);
      selectGroup("angles", "angle", "");
    }
    gesture();
  };
  c.onlostpointercapture =
    c.onpointercancel =
    c.onpointerup =
      () => (drag = null);
  c.onwheel = (e) => {
    e.preventDefault();
    if (cam) {
      cam.mag = clamp(cam.mag * Math.exp(-e.deltaY * 0.0015), 0.35, 8);
      gesture();
    }
  };
  c.ondblclick = () => fit();
  c.addEventListener("webglcontextlost", (e) => {
    e.preventDefault();
    $("note").textContent = "Graphics context lost. Waiting to recover…";
  });
  c.addEventListener("webglcontextrestored", () => location.reload());
});
