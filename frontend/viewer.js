"use strict";
const el = (id) => document.getElementById(id),
  cl = (n, l, h) => Math.min(h, Math.max(l, n));
const icon = (k) =>
  `<svg class="ico" viewBox="0 0 24 24" aria-hidden="true"><path d="${ic[k]}"/></svg>`;
const action = (id, fn) => (el(id).onclick = fn);
const palette = [
  "",
  "f18378",
  "628fdf",
  "d66a92",
  "55b7bc",
  "ffb472",
  "b291e4",
  "85c8f8",
  "7ed0aa",
  "d9cb88",
  "e6a6bf",
  "49d2bf",
  "8193ff",
  "ef9b57",
  "b3df80",
  "c494e6",
  "dfe5eb",
];
const color = (k) => palette[((k - 1) % 16) + 1],
  rgb = (k) =>
    color(k)
      .match(/../g)
      .map((x) => parseInt(x, 16));
const views = [
  { name: "Axial", axes: [0, 1, 2], dirs: "RLAP", tint: "#83c1fc" },
  { name: "Coronal", axes: [0, 2, 1], dirs: "RLSI", tint: "#6ed4ad" },
  { name: "Sagittal", axes: [1, 2, 0], dirs: "APSI", tint: "#f4b775" },
];
const presets = {
  free: [-0.3, 0.14],
  front: [0, 0],
  back: [Math.PI, 0],
  left: [Math.PI / 2, 0],
  right: [-Math.PI / 2, 0],
  top: [0, Math.PI / 2],
};
const home = () => ({ yaw: -0.3, pitch: 0.14, mag: 1, dx: 0, dy: 0 });
const camera = new Heart(el("model").querySelector("canvas"));
let meta,
  vol,
  mask,
  state,
  focus = "",
  active = 0,
  mode = "point",
  loading = false,
  drag = null,
  frame = 0,
  toast,
  saveWait;
const say = (s) => {
  el("live").textContent = s;
  clearTimeout(toast);
  toast = setTimeout(() => (el("live").textContent = ""), 3800);
};
function dialog(title, body, buttons = "") {
  el("modal").innerHTML =
    `<div class="pophead"><h2 id="popTitle">${title}</h2><button aria-label="Close" id="dismiss">${icon("x")}</button></div><div class="popbody">${body}</div>${buttons ? `<div class="popfoot">${buttons}</div>` : ""}`;
  el("modal").setAttribute("aria-labelledby", "popTitle");
  action("dismiss", () => el("modal").close());
  if (!el("modal").open) el("modal").showModal();
}
async function request(path, bin = false, opts = {}) {
  const r = await fetch("/api/studies" + path, opts);
  if (!r.ok) throw Error((await r.json()).error);
  return bin ? r.arrayBuffer() : r.json();
}
let lastMRI = "hv34";
const activeScan = () =>
  camera.gl &&
  meta &&
  meta.shape.every(
    (n) => n <= camera.gl.getParameter(camera.gl.MAX_3D_TEXTURE_SIZE),
  );
function update46() {
  const ct = meta.cta;
  el("level46").value = state.threshold;
  el("density46").value = state.absorption;
  el("light46").value = state.light;
  el("levelValue46").value = ct
    ? Math.round(state.threshold * 10 - 200) + " HU"
    : state.threshold + "%";
  el("densityValue46").value = state.absorption + "%";
  el("lightValue46").value = state.light + "%";
  el("mono46").checked = state.mono;
  el("isolate46").checked = state.isolate;
  el("isolateRow").hidden = !meta.known && !ct;
}
function preset46(which) {
  const p = {
    standard: meta.detail65
      ? [47, 78, 92]
      : meta.cta
        ? [27, 78, 92]
        : [46, 93, 92],
    contrast: meta.detail65
      ? [61, 106, 104]
      : meta.cta
        ? [48, 96, 116]
        : [70, 95, 118],
    soft: meta.detail65
      ? [36, 55, 100]
      : meta.cta
        ? [23.5, 58, 106]
        : [42, 52, 105],
  }[which];
  [state.threshold, state.absorption, state.light] = p;
  el("look46").value = which;
  update46();
  refresh();
}
function localKey() {
  return "baffle.mri.v1." + meta.id;
}
function write() {
  if (!meta) return;
  try {
    localStorage.setItem(
      localKey(),
      JSON.stringify(plans ? { ...state, camera: lastCamera } : state),
    );
    localStorage.setItem("baffle.last5", meta.id);
  } catch {
    say("View state unavailable in this browser.");
  }
}
function refresh() {
  if (!meta) return;
  if (!frame) frame = requestAnimationFrame(paint);
  clearTimeout(saveWait);
  saveWait = setTimeout(write, 300);
}
function defaults(m) {
  const [a, b] = m.window;
  return {
    point: [...m.center],
    width: b - a,
    level: (a + b) / 2,
    alpha: 37,
    visible: m.layers.map((l) => l.id),
    hair: true,
    overlay: true,
    cut: -1,
    reverse: false,
    camera: m.cta ? { ...home(), yaw: 0.04, pitch: 0.09 } : home(),
    zooms: [1, 1, 1],
    pan: [
      [0, 0],
      [0, 0],
      [0, 0],
    ],
    lines: [null, null, null],
  };
}
function restore(m) {
  let s = defaults(m);
  try {
    const v = JSON.parse(localStorage.getItem(localKey()));
    if (
      v &&
      v.point.length === 3 &&
      v.point.every(
        (x, i) => Number.isInteger(x) && x >= 0 && x < m.shape[i],
      ) &&
      v.width > 0 &&
      Array.isArray(v.visible)
    )
      s = { ...s, ...v };
  } catch {}
  return s;
}
async function openStudy(key, route = "") {
  const keepFlow = Flow5.active || Plan6.active;
  if (loading) return;
  write();
  loading = true;
  document.body.classList.add("busy");
  el("modal").close();
  el("status").textContent = "Loading scan…";
  try {
    const path = "/" + key + "/";
    const m =
      key === "pda"
        ? PDA65
        : key === "cta"
          ? CTA46
          : await request(path + "info");
    const count = m.shape.reduce((a, b) => a * b, 1);
    const raw = await request(path + (m.cta ? "scan" : "pixels"), true);
    if (raw.byteLength !== count * (m.cta ? 3 : m.layers.length ? 5 : 4))
      throw Error("Incomplete volume.");
    Plan6.close();
    Flow5.close();
    leavePlans();
    archiveData = null;
    anatomyBuffer = null;
    el("planTab6").disabled =
      el("analysisTab5").disabled =
      el("tunnels").disabled =
        true;
    el("vtk65").hidden = true;
    meta = m;
    vol = m.cta
      ? new Int16Array(raw, 0, count)
      : new Float32Array(raw, 0, count);
    mask = m.layers.length ? new Uint8Array(raw, count * 4) : null;
    state = {
      ...restore(m),
      wall: true,
      display: "labels",
      heartOpacity: 1,
      reveal: false,
    };
    camera.clear();
    active = 0;
    mode = "point";
    const canShow = !!(activeScan() || mask);
    if (m.known) lastMRI = m.id;
    el("swap46").textContent = m.cta
      ? "Open DORV MRI  →"
      : "View Slicer CT sample  →";
    el("swap46").disabled = !camera.gl && !m.cta;
    el("case46").textContent = m.detail65
      ? "SlicerHeart · 0.30 × 0.30 × 0.50 mm · separate CT reference"
      : m.cta
        ? "Separate CT reference. No tunnel designs."
        : m.known
          ? "DORV study · MRI with reference labels"
          : "Local MRI";
    el("mpr").lastChild.textContent = m.cta
      ? "CT slices"
      : "MRI & segmentation";
    el("overlay").disabled = !mask;
    state.isolate = !!(m.cta || m.known);
    state.mono = false;
    Compare65.setup(m);
    preset46("standard");
    for (const v of views) v.canvas.style.cursor = "crosshair";
    document.title = m.title + " | Baffle Planner";
    el("cases").innerHTML =
      icon("open") + "<span>" + m.title + "</span>" + icon("down");
    el("info").innerHTML =
      `<strong>${m.source}</strong><div>${m.shape.join(" × ")} voxels</div><div>${m.spacing.map((n) => n.toFixed(2)).join(" × ")} mm</div>`;
    el("list").innerHTML = m.layers
      .map(
        (l) => `<div class="structure" id="row${l.id}">
   <button class="locate" data-locate="${l.id}" title="Center slices on ${l.name}"><i style="background:#${color(l.id)}"></i>${l.name}</button>
   <button data-solo="${l.id}" aria-label="Isolate ${l.name}" title="Isolate or restore">${icon("scan")}</button>
   <button data-eye="${l.id}" aria-label="Toggle ${l.name}" title="Show or hide"></button></div>`,
      )
      .join("");
    el("layers").hidden = !mask;
    el("section").hidden = !canShow;
    el("anatomy").disabled = !canShow;
    el("modelInfo").textContent = canShow
      ? "Loading 3D view…"
      : "Enable WebGL 2 for volume rendering or import an MRI with aligned labels.";
    el("angle").value =
      Object.keys(presets).find(
        (k) =>
          presets[k][0] === state.camera.yaw &&
          presets[k][1] === state.camera.pitch,
      ) || "free";
    el("angle").disabled =
      el("enlarge").disabled =
      el("resetCam").disabled =
        !canShow;
    for (const [i, v] of views.entries()) {
      v.canvas.setAttribute(
        "aria-label",
        v.name + (m.cta ? " CT slice" : " MRI slice"),
      );
      v.buffer = document.createElement("canvas");
      v.buffer.width = m.shape[v.axes[0]];
      v.buffer.height = m.shape[v.axes[1]];
      v.pixels = v.buffer
        .getContext("2d")
        .createImageData(v.buffer.width, v.buffer.height);
      v.range.max = m.shape[v.axes[2]];
      v.cache = null;
    }
    camera.canvas.hidden = !canShow;
    el("modelStat").textContent = mask ? "Reference surface" : "Image only";
    setFocus("");
    sync();
    if (canShow) {
      const geometry = mask
        ? await request(path + "mesh", true)
        : new ArrayBuffer(0);
      let data = { geometry, occupancy: mask };
      if (m.known) {
        const wall = await request(path + "wall", true);
        const bytes = wall.byteLength - count;
        const all = new Uint8Array(geometry.byteLength + bytes);
        all.set(new Uint8Array(geometry));
        all.set(new Uint8Array(wall, 0, bytes), geometry.byteLength);
        data = {
          geometry: all.buffer,
          occupancy: new Uint8Array(wall, bytes, count),
        };
      }
      const [lo, hi] = m.cta ? [-200, 800] : m.window;
      const signal = new Uint8Array(count);
      for (let i = 0; i < count; i++)
        signal[i] = cl(Math.round((255 * (vol[i] - lo)) / (hi - lo)), 0, 255);
      data.signal = signal;
      if (activeScan()) {
        const weight = m.cta
          ? new Uint8Array(raw, count * 2)
          : m.known
            ? new Uint8Array(await request(path + "scan", true))
            : null;
        if (weight && weight.length !== count)
          throw Error("Incomplete cropping mask.");
        data.scan = scanPixels(signal, weight, m.shape);
      }
      camera.load(data, m);
      anatomyBuffer = data;
      el("planTab6").disabled =
        el("analysisTab5").disabled =
        el("tunnels").disabled =
          !m.known;
      if (m.known && route === "#plan") setTimeout(Plan6.open, 0);
      else if (m.known && ((keepFlow && !route) || route === "#flow")) {
        setTimeout(Flow5.open, 0);
      } else if (
        m.known &&
        (route === "#tunnels" ||
          route === "#complex" ||
          (!route && m.id === "hv34"))
      )
        setTimeout(enterPlans, 0);
      else if ((m.known || m.cta) && route !== "#mri") setFocus("model");
      el("modelInfo").textContent = "";
      el("modelStat").textContent = "Drag to rotate · scroll to zoom";
      if (!focus) setFocus("");
    }
    refresh();
  } catch (e) {
    el("modelInfo").textContent = camera.pieces.length
      ? ""
      : "3D model unavailable.";
    dialog(
      "Cannot open study",
      `<p id="problem"></p><button class="control" id="again">Choose study</button>`,
    );
    el("problem").textContent = e.message;
    action("again", library);
  } finally {
    loading = false;
    document.body.classList.remove("busy");
  }
}
function setFocus(id, keepPlan = false) {
  if (Flow5.active) Flow5.close();
  if (plans && !keepPlan) leavePlans();
  el("surfaceTools").hidden = id !== "model" || plans;
  el("anatomyAlpha").value = (state.heartOpacity ?? 1) * 100;
  el("anatomyValue").value = el("anatomyAlpha").value + "%";
  focus = id;
  if (!plans)
    display45(
      camera.hasScan && (id === "model" || !mask)
        ? "volume"
        : id === "model" && meta.known
          ? "tissue"
          : "labels",
    );
  else display45("planning");
  el("grid").classList.toggle("full", !!id);
  for (const pane of document.querySelectorAll(".pane")) {
    pane.classList.toggle("large", pane.id === id);
    pane.querySelector(".viewName button").innerHTML = icon(
      id ? "shrink" : "expand",
    );
  }
  const model = id === "model";
  if (id && innerWidth <= 820)
    document.querySelector("main").classList.add("wide");
  el("mpr").classList.toggle("active", !model);
  el("anatomy").classList.toggle("active", model);
  el("toggleView").textContent =
    !mask && !activeScan()
      ? "Import MRI with labels"
      : model
        ? meta.cta
          ? "Return to CT slices"
          : "Return to MRI views"
        : "Inspect 3D anatomy";
  el("levels").hidden = model;
  el("hairs").hidden = model;
  el("overlay").hidden = model || !mask;
  el("section").open = model || state.cut >= 0;
  el("info").parentElement.open = !model;
  el("alpha").parentElement.hidden = model;
  el("modes").hidden = model;
  el("viewTools").hidden = !model;
  el("hint").textContent = model
    ? "Shift-drag to pan · ← → to rotate · ↑ ↓ for clip or zoom"
    : "Scroll for slices · click to locate · double-click to expand";
  el("enlarge").title = model ? "Restore layout" : "Maximize 3D anatomy";
  refresh();
}
function display45(which) {
  if (which === "planning" && !plans) {
    enterPlans();
    return;
  }
  state.display = which;
  const tissue = which === "tissue",
    transparent = which === "planning";
  const ray = which === "volume";
  el("engineWrap65").hidden =
    el("targetWrap65").hidden =
    el("bench65").hidden =
      plans;
  el("targetWrap65").hidden = plans || !meta.known;
  el("bench65").hidden = plans || !Reference65[meta.id];
  el("vtkHint65").hidden = el("shade65").hidden =
    plans || state.engine65 !== "vtk";
  el("slabRow65").hidden = !ray || state.cut < 0;
  el("volume45").hidden = !camera.hasScan;
  el("labels45").hidden = el("tissue45").hidden = !mask;
  el("layers").hidden = !mask || ray;
  el("surfaceTools").hidden = ray || plans || focus !== "model";
  el("transfer46").hidden = !ray || focus !== "model";
  el("transfer46").open = !plans;
  el("volTitle").textContent = ray
    ? meta.cta
      ? "CTA · Volume"
      : "MRI · Volume"
    : "3D anatomy";
  state.reveal = plans && (ray || tissue);
  const opacity = transparent ? 30 : 100;
  state.heartOpacity = opacity / 100;
  el("anatomyValue").value = el("contextValue").value = opacity + "%";
  el("anatomyAlpha").value = el("context3").value = opacity;
  el("through3").checked = transparent;
  el("planning45").hidden = !meta.known;
  el("reveal45").hidden = !plans;
  el("source45").textContent = meta.known
    ? tissue
      ? "Wall estimated from MRI and ventricle labels. No coronary labels."
      : "Reference blood pools only."
    : meta.cardiac
      ? "Supplied cardiac labels."
      : "Supplied segments.";
  el("wallRow").hidden = !tissue || !meta.known;
  el("planWallRow").hidden = !tissue || !plans;
  for (const id of ["volume", "tissue", "labels", "planning"])
    el(id + "45").setAttribute("aria-pressed", String(id === which));
  refresh();
}
function status45() {
  const preview = state.display === "tissue" && meta.known;
  const can = state.visible.includes(1) && state.visible.includes(2);
  for (const id of ["wall45", "planWall45"]) {
    el(id).checked = state.wall && can;
    el(id).disabled = !can;
  }
  el("aperture45").hidden = !(plans && state.reveal);
  el("reveal45").setAttribute("aria-pressed", String(state.reveal));
  if (plans)
    el("mm45").value =
      ((archiveData.length * el("size45").value) / 100).toFixed(1) + " mm";
  const wall = preview && can && state.wall;
  if (state.display === "volume") {
    el("modelStat").textContent = meta.detail65
      ? "SlicerHeart · PDA CT · reference only"
      : meta.cta
        ? "3D Slicer · CTA Cardio · reference only"
        : plans
          ? "MRI volume · illustrative patch"
          : state.isolate
            ? "MRI volume · focused crop"
            : "MRI volume · full field";
    return;
  }
  if (camera.pieces.length)
    el("modelStat").textContent =
      (wall ? "Estimated wall · " : "") +
      (plans
        ? el("through3").checked
          ? "Patch overlay"
          : "Illustrative patch"
        : wall
          ? "visualization only"
          : "Drag to rotate · scroll to zoom");
}
function sync() {
  const s = state;
  el("alpha").value = s.alpha;
  el("alphaRead").value = s.alpha + "%";
  el("width").value = +s.width.toPrecision(5);
  el("level").value = +s.level.toPrecision(5);
  el("hairs").classList.toggle("on", s.hair);
  el("overlay").classList.toggle("on", s.overlay && !!mask);
  el("slabRow65").hidden = s.display !== "volume" || s.cut < 0;
  el("cut").value = s.cut;
  el("reverse").checked = s.reverse;
  el("depthBox").hidden = el("reverse").parentElement.hidden = s.cut < 0;
  if (s.cut >= 0) el("depth").max = meta.shape[s.cut];
  el("alpha").style.setProperty("--pct", ((s.alpha - 5) * 100) / 85 + "%");
  el("count").textContent = s.visible.length + " / " + meta.layers.length;
  for (const layer of meta.layers) {
    const row = el("row" + layer.id),
      shown = s.visible.includes(layer.id);
    row.classList.toggle("dim", !shown);
    row.querySelector("[data-eye]").innerHTML = icon(shown ? "eye" : "hide");
    row
      .querySelector("[data-solo]")
      .classList.toggle("on", shown && s.visible.length === 1);
  }
  document
    .querySelectorAll("[data-tool]")
    .forEach((b) => b.classList.toggle("on", b.dataset.tool === mode));
  refresh();
}
function address(pt) {
  return pt[0] + meta.shape[0] * (pt[1] + meta.shape[1] * pt[2]);
}
function paint() {
  frame = 0;
  if (Flow5.active || Plan6.active) return;
  const s = state,
    m = meta;
  if (!m) return;
  for (const [i, v] of views.entries())
    if (!focus || v.pane.id === focus) plane(v, i);
  if ((mask || camera.hasScan) && (!focus || focus === "model")) {
    status45();
    if (!Compare65.paint())
      camera.draw(s, m, rgb, !!drag, plans ? planSettings(0) : null);
    if (plans && dual && !overlay7)
      compareCamera.draw(s, m, rgb, !!drag, planSettings(1));
    if (camera.pieces.length || camera.hasScan)
      el("modelInfo").textContent =
        plans || s.visible.length || s.display === "volume"
          ? ""
          : "All structures hidden. Choose Show all.";
  }
  if (s.cut >= 0) {
    el("depthRead").value = el("depth").value = s.point[s.cut] + 1;
    el("depth").style.setProperty(
      "--pct",
      (100 * s.point[s.cut]) / (m.shape[s.cut] - 1) + "%",
    );
  }
  const idx = address(s.point),
    label = mask ? m.layers.find((l) => l.id === mask[idx]) : null;
  const ras = s.point.map((x, k) =>
    (m.affine[k][3] + x * m.spacing[k]).toFixed(1),
  );
  el("coords").textContent = plans
    ? m.id === "hv34"
      ? "034 · geometry study"
      : "DPBS · research only"
    : "RAS  " + ras.join("   /   ") + " mm";
  el("status").textContent = plans
    ? "Estimated endpoints · attachment unverified"
    : (m.cta ? vol[idx] + " HU" : "Signal " + Number(vol[idx].toPrecision(5))) +
      (label ? "  ·  " + label.name : "");
  for (const l of m.layers)
    el("row" + l.id).classList.toggle("current", label?.id === l.id);
}
function plane(v, i) {
  const [u, w, k] = v.axes,
    s = state,
    m = meta,
    pt = s.point,
    cn = v.canvas;
  const W = v.buffer.width,
    H = v.buffer.height,
    shape = m.shape;
  const slice = pt[k];
  const key = [slice, s.width, s.level, s.overlay, s.alpha, ...s.visible].join(
    ":",
  );
  if (v.cache !== key) {
    const stride = [1, shape[0], shape[0] * shape[1]];
    let data = v.pixels.data,
      n = 0,
      base = slice * stride[k] + (W - 1) * stride[u] + (H - 1) * stride[w];
    const table = [];
    if (mask && s.overlay) for (const id of s.visible) table[id] = rgb(id);
    const a = s.alpha / 100,
      low = s.level - s.width / 2,
      scale = 255 / s.width;
    for (let y = 0; y < H; y++) {
      let index = base - y * stride[w];
      for (let x = 0; x < W; x++, index -= stride[u]) {
        const val = cl((vol[index] - low) * scale, 0, 255),
          c = mask && table[mask[index]];
        if (c) {
          for (let j = 0; j < 3; j++) data[n++] = val * (1 - a) + c[j] * a;
        } else {
          data[n++] = val;
          data[n++] = val;
          data[n++] = val;
        }
        data[n++] = 255;
      }
    }
    v.buffer.getContext("2d").putImageData(v.pixels, 0, 0);
    v.cache = key;
  }
  const ww = cn.clientWidth,
    hh = cn.clientHeight,
    ratio = Math.min(devicePixelRatio, 2);
  if (!ww || !hh) return;
  if (
    cn.width !== Math.round(ww * ratio) ||
    cn.height !== Math.round(hh * ratio)
  ) {
    cn.width = Math.round(ww * ratio);
    cn.height = Math.round(hh * ratio);
  }
  const c = cn.getContext("2d");
  c.setTransform(ratio, 0, 0, ratio, 0, 0);
  c.clearRect(0, 0, ww, hh);
  const fit =
    Math.min((ww - 20) / (W * m.spacing[u]), (hh - 14) / (H * m.spacing[w])) *
    s.zooms[i];
  const dx = fit * m.spacing[u],
    dy = fit * m.spacing[w];
  const x = (ww - W * dx) / 2 + s.pan[i][0],
    y = (hh - H * dy) / 2 + s.pan[i][1];
  v.mapping = { dx, dy, x, y, W, H };
  c.drawImage(v.buffer, x, y, W * dx, H * dy);
  const sx = (q) => x + (W - 0.5 - q) * dx,
    sy = (q) => y + (H - 0.5 - q) * dy;
  if (s.hair) {
    const X = sx(pt[u]),
      Y = sy(pt[w]);
    c.globalAlpha = 0.78;
    c.lineWidth = 1;
    c.strokeStyle = views[2 - u].tint;
    c.beginPath();
    c.moveTo(X, y);
    c.lineTo(X, Y - 5);
    c.moveTo(X, Y + 5);
    c.lineTo(X, y + H * dy);
    c.stroke();
    c.strokeStyle = views[2 - w].tint;
    c.beginPath();
    c.moveTo(x, Y);
    c.lineTo(X - 5, Y);
    c.moveTo(X + 5, Y);
    c.lineTo(x + W * dx, Y);
    c.stroke();
    c.globalAlpha = 1;
  }
  const line = s.lines[i];
  if (line && line.slice === slice) {
    const [a, b, e, f] = line.coords;
    c.strokeStyle = "#ffd879";
    c.fillStyle = "#ffd879";
    c.lineWidth = 2;
    c.beginPath();
    c.moveTo(sx(a), sy(b));
    c.lineTo(sx(e), sy(f));
    c.stroke();
    for (const [j, l] of [
      [a, b],
      [e, f],
    ]) {
      c.beginPath();
      c.arc(sx(j), sy(l), 3, 0, Math.PI * 2);
      c.fill();
    }
    const dist = Math.hypot((a - e) * m.spacing[u], (b - f) * m.spacing[w]);
    c.font = "bold 13px Plex, sans-serif";
    const xx = cl(sx(e) + 9, 4, ww - 81),
      yy = cl(sy(f) - 6, 50, hh - 40);
    c.fillStyle = "#151719e6";
    c.fillRect(xx - 3, yy - 14, 76, 20);
    c.fillStyle = "#ffdb84";
    c.fillText(dist.toFixed(1) + " mm", xx, yy);
  }
  c.font = "bold 12px Plex, sans-serif";
  c.textAlign = "center";
  c.fillStyle = "#e4e9f0";
  c.shadowColor = "black";
  c.shadowBlur = 4;
  [
    [15, hh / 2],
    [ww - 15, hh / 2],
    [ww / 2, 22],
    [ww / 2, hh - 37],
  ].forEach(([a, b], j) => c.fillText(v.dirs[j], a, b));
  c.shadowBlur = 0;
  c.textAlign = "left";
  v.range.value = slice + 1;
  v.read.value = slice + 1 + " / " + shape[k];
  v.scale.textContent = Math.round(s.zooms[i] * 100) + "%";
  v.pane.classList.toggle("focused", i === active);
}
function step(k, value) {
  state.point[k] = cl(Math.round(value), 0, meta.shape[k] - 1);
  refresh();
}
function panelTools() {
  ic.panel = "M3 4h18v16H3zM9 4v16";
  ic.shrink = "M3 8h5V3M16 3v5h5M3 16h5v5m8 0v-5h5";
  for (const [id, k] of Object.entries({
    mpr: "scan",
    anatomy: "cube",
    dock: "panel",
    fit: "expand",
    import: "open",
    overlay: "layers",
  }))
    el(id).insertAdjacentHTML("afterbegin", icon(k));
  Object.assign(ic, {
    cross: "M12 2v7m0 6v7M2 12h7m6 0h7M15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0",
    pan: "M3 12h18M12 3v18M9 6l3-3 3 3M6 15l-3-3 3-3M9 18l3 3 3-3M18 9l3 3-3 3",
    wl: "M12 3a9 9 0 1 0 0 18 9 9 0 1 0 0-18M12 3v18M16 5v14m3-11v8",
    ruler: "M2 17L17 2l5 5L7 22zM7 12l3 3m0-6 2 2m1-5 3 3",
  });
  for (const [key, label, k] of [
    ["point", "Locate", "cross"],
    ["pan", "Pan", "pan"],
    ["zoom", "Zoom", "plus"],
    ["wl", "Window", "wl"],
    ["ruler", "Ruler", "ruler"],
  ]) {
    el("modes").insertAdjacentHTML(
      "beforeend",
      `<button data-tool="${key}">${icon(k)}${label}</button>`,
    );
  }
  el("modes").onclick = (e) => {
    const b = e.target.closest("button");
    if (!b) return;
    mode = b.dataset.tool;
    for (const v of views)
      v.canvas.style.cursor =
        { pan: "grab", zoom: "zoom-in", wl: "move" }[mode] || "crosshair";
    if (mode === "ruler")
      say("Drag between two points. Escape clears the active ruler.");
    sync();
  };
  for (const [i, v] of views.entries()) {
    const p = document.createElement("section");
    p.className = "pane";
    p.id = "view" + i;
    p.innerHTML = `<canvas aria-label="${v.name} MRI slice"></canvas><div class="viewName"><b style="color:${v.tint}">${v.name}</b><span class="spacer"></span><span class="note"></span><button title="Expand or restore ${v.name}">${icon("expand")}</button></div>
  <div class="viewFoot"><button title="Previous ${v.name} slice">${icon("left")}</button><input aria-label="${v.name} slice" type="range" min="1"><button title="Next ${v.name} slice">${icon("right")}</button><output></output></div>`;
    el("grid").insertBefore(p, el("model"));
    Object.assign(v, {
      pane: p,
      canvas: p.querySelector("canvas"),
      range: p.querySelector("input"),
      read: p.querySelector("output"),
      scale: p.querySelector(".note"),
    });
    const [expand, prev, next] = p.querySelectorAll("button");
    const k = v.axes[2];
    prev.onclick = () => {
      active = i;
      step(k, state.point[k] - 1);
    };
    next.onclick = () => {
      active = i;
      step(k, state.point[k] + 1);
    };
    v.range.oninput = () => {
      active = i;
      step(k, +v.range.value - 1);
    };
    expand.onclick = () => {
      active = i;
      setFocus(focus ? "" : p.id);
    };
    v.canvas.ondblclick = expand.onclick;
    v.canvas.onwheel = (e) => {
      if (!state) return;
      e.preventDefault();
      active = i;
      if (e.ctrlKey || e.shiftKey)
        state.zooms[i] = cl(
          state.zooms[i] * Math.exp(-e.deltaY * 0.002),
          0.5,
          10,
        );
      else step(k, state.point[k] + Math.sign(e.deltaY));
      refresh();
    };
    bind(v.canvas, i);
  }
  const canvas = camera.canvas;
  bind(canvas, 3);
  canvas.onwheel = (e) => {
    e.preventDefault();
    state.camera.mag = cl(
      state.camera.mag * Math.exp(-0.0025 * e.deltaY),
      0.3,
      8,
    );
    refresh();
  };
  canvas.ondblclick = () => el(plans ? "detail3" : "enlarge").click();
}
function bind(canvas, i) {
  const model = i === 3;
  canvas.onpointerdown = (e) => {
    if (!meta || e.button !== 0 || loading) return;
    if (innerWidth <= 820) document.querySelector("main").classList.add("wide");
    if (!model) active = i;
    canvas.setPointerCapture(e.pointerId);
    drag = {
      id: e.pointerId,
      x: e.clientX,
      y: e.clientY,
      i,
      tool: model ? (e.shiftKey ? "slide" : "orbit") : mode,
      cam: { ...state.camera },
      pan: state.pan[i],
      zoom: state.zooms[i],
      width: state.width,
      level: state.level,
    };
    canvas.onpointermove(e);
  };
  canvas.onpointermove = (e) => {
    const d = drag;
    if (!d || d.id !== e.pointerId || d.i !== i) return;
    const dx = e.clientX - d.x,
      dy = e.clientY - d.y,
      C = state.camera;
    if (model) {
      if (d.tool === "slide") {
        C.dx = d.cam.dx + dx;
        C.dy = d.cam.dy + dy;
      } else {
        C.yaw = d.cam.yaw + dx * 0.009;
        C.pitch = cl(d.cam.pitch + dy * 0.009, -Math.PI / 2, Math.PI / 2);
        el("angle").value = "free";
      }
    } else if (d.tool === "pan") state.pan[i] = [d.pan[0] + dx, d.pan[1] + dy];
    else if (d.tool === "zoom")
      state.zooms[i] = cl(d.zoom * Math.exp(-dy * 0.011), 0.5, 10);
    else if (d.tool === "wl") {
      state.width = Math.max(0.001, d.width * Math.exp(dx * 0.006));
      state.level = d.level + (dy * d.width) / 270;
      el("width").value = +state.width.toPrecision(5);
      el("level").value = +state.level.toPrecision(5);
    } else {
      const v = views[i],
        r = canvas.getBoundingClientRect(),
        m = v.mapping,
        [u, w, k] = v.axes;
      if (!m) return;
      const a = cl(m.W - 0.5 - (e.clientX - r.left - m.x) / m.dx, 0, m.W - 1);
      const b = cl(m.H - 0.5 - (e.clientY - r.top - m.y) / m.dy, 0, m.H - 1);
      if (d.tool === "ruler") {
        if (!d.origin) d.origin = [a, b];
        state.lines[i] = { slice: state.point[k], coords: [...d.origin, a, b] };
      } else {
        state.point[u] = Math.round(a);
        state.point[w] = Math.round(b);
      }
    }
    refresh();
  };
  canvas.onlostpointercapture = canvas.onpointercancel = () => {
    drag = null;
    refresh();
  };
}
function resetCam(view = "free") {
  const [yaw, pitch] =
    meta.cta && view === "free" ? [0.04, 0.09] : presets[view];
  state.camera = { ...home(), yaw, pitch };
  el("angle").value = view;
  refresh();
}
function fit() {
  state.zooms = [1, 1, 1];
  state.pan = [
    [0, 0],
    [0, 0],
    [0, 0],
  ];
  state.point = [...meta.center];
  resetCam();
}
const idsOf = () => meta.layers.map((l) => l.id);
async function library() {
  try {
    const rows = [...(await request("")), ...(camera.gl ? [PDA65, CTA46] : [])];
    dialog(
      "Imaging studies",
      `<div class="caseList">${rows.map((r) => `<button class="caseItem" data-load="${r.id}"><span><b>${r.title}</b><small>${r.source}</small></span>${meta?.id === r.id ? "<strong>Open</strong>" : icon("right")}</button>`).join("")}</div><p class="hint">Four DORV MRI studies and two separate reference CT scans. Imported studies stay in the local application folder.</p>`,
      '<button class="primary" id="addScan">Import MRI…</button>',
    );
    document
      .querySelectorAll("[data-load]")
      .forEach((b) => (b.onclick = () => openStudy(b.dataset.load)));
    action("addScan", importForm);
  } catch (e) {
    say(e.message);
  }
}
function importForm() {
  dialog(
    "Import a local MRI",
    `<p>Use de-identified research data only. The planner saves the pixel volume and grid locally. Check the images for identifying text first.</p>
 <label>Image format<select id="format"><option value="nifti">NIfTI-1</option><option value="dicom">DICOM series</option></select></label>
 <label id="scanInput">MRI volume<input id="files" type="file" accept=".nii,.gz"></label>
 <label>Optional aligned segmentation · NIfTI-1<input type="file" id="maskFile" accept=".nii,.gz"></label>
 <label class="check"><input type="checkbox" id="cardiac45">Use cardiac label IDs</label>
 <p class="hint">1 LV, 2 RV, 3 LA, 4 RA, 5 aorta, 6 pulmonary artery, 7 SVC, 8 IVC, 9 myocardium, 10 coronary arteries. Include only the structures you have labeled.</p>
 <p id="rules" class="hint"></p><p id="problem" role="alert"></p>`,
    '<button class="primary" id="openFile">Import study</button>',
  );
  const setFormat = () => {
    const dic = el("format").value === "dicom";
    el("scanInput").innerHTML = dic
      ? 'Select all slices of one MR series<input id="files" type="file" multiple>'
      : 'MRI volume<input id="files" type="file" accept=".nii,.gz">';
    el("rules").textContent =
      (dic
        ? "Uncompressed single-frame MR, one phase. "
        : "3D .nii or .nii.gz with a millimetre affine. ") +
      "Up to 256 MiB. Volume mode works without labels on WebGL 2. Import aligned labels for segmentation surfaces.";
  };
  el("format").onchange = setFormat;
  setFormat();
  action("openFile", async () => {
    const parts = [...el("files").files],
      label = el("maskFile").files[0];
    if (!parts.length) {
      el("problem").textContent = "Choose the MRI file or series first.";
      return;
    }
    if (label) parts.push(label);
    const header = new TextEncoder().encode(
      JSON.stringify({
        format: el("format").value,
        sizes: parts.map((f) => f.size),
        mask: !!label,
        cardiac: el("cardiac45").checked,
      }),
    );
    const body = new Blob(
      [new Uint32Array([header.length]), header, ...parts],
      { type: "application/octet-stream" },
    );
    if (body.size > 256 * 1024 ** 2) {
      el("problem").textContent = "Choose a study smaller than 256 MiB.";
      return;
    }
    const modal = el("modal");
    modal.oncancel = (e) => e.preventDefault();
    modal
      .querySelectorAll("input,button,select")
      .forEach((b) => (b.disabled = true));
    el("openFile").textContent = "Checking image grid…";
    try {
      const study = await request("", false, {
        method: "POST",
        headers: { "X-Planner": "2" },
        body,
      });
      await openStudy(study.id);
    } catch (e) {
      el("problem").textContent = e.message;
      el("openFile").textContent = "Import study";
    } finally {
      modal.oncancel = null;
      modal
        .querySelectorAll("input,button,select")
        .forEach((b) => (b.disabled = false));
    }
  });
}
function connect() {
  action("swap46", () => openStudy(meta.cta ? lastMRI : "cta"));
  el("look46").onchange = (e) => preset46(e.target.value);
  for (const [id, k] of [
    ["level46", "threshold"],
    ["density46", "absorption"],
    ["light46", "light"],
  ]) {
    el(id).oninput = (e) => {
      state[k] = +e.target.value;
      el("look46").value = "custom";
      update46();
      refresh();
    };
  }
  for (const k of ["isolate", "mono"])
    el(k + "46").onchange = (e) => {
      state[k] = e.target.checked;
      refresh();
    };
  for (const which of ["volume", "tissue", "labels", "planning"])
    action(which + "45", () => display45(which));
  for (const id of ["wall45", "planWall45"])
    el(id).onchange = (e) => {
      state.wall = e.target.checked;
      refresh();
    };
  action("reveal45", () => {
    if (!plans) return;
    if (state.display === "planning")
      display45(camera.hasScan ? "volume" : "tissue");
    else state.reveal = !state.reveal;
    refresh();
  });
  el("size45").oninput = refresh;
  Flow5.connect();
  Plan6.connect();
  connectPlans();
  panelTools();
  Compare65.connect();
  action("cases", library);
  action("import", importForm);
  action("demo", () => {
    dialog(
      "Open planning demo?",
      `<p>The tunnel and flow workspaces use a separate fictional case. No results will be calculated from ${meta.title}.</p>`,
      '<button class="primary" id="proceed">Open demo</button>',
    );
    action("proceed", () => {
      write();
      location.href = "/planning";
    });
  });
  action("about", () =>
    dialog(
      meta.title,
      `<p>${meta.source}</p><p>${meta.shape.join(" × ")} voxels · ${meta.spacing.map((x) => x.toFixed(3)).join(" × ")} mm</p>
  <p>Right, anterior, superior (RAS) coordinates. ${meta.resampled ? "Oblique source resampled onto an orthogonal grid." : "Axes reordered without interpolation."}</p>
  ${meta.known ? '<p>HVSMR-2.0, Pace et al. (2024), cropped MRI and provided blood-pool labels. The dataset flags DORV and VSD. No rim trace or coronary segmentation is supplied. Tissue mode adds an estimated ventricular envelope based on image brightness, distance and a size prior. The illustrative shading combines local MRI intensity and procedural texture. It does not show measured muscle fibers. The envelope is excluded from all MRI labels and patch checks.</p><p><a href="https://doi.org/10.1038/s41597-024-03469-9" target="_blank" rel="noopener">Study</a> · <a href="https://creativecommons.org/licenses/by/4.0/" target="_blank" rel="noopener">CC BY 4.0</a></p>' : ""}
  ${meta.detail65 ? "<p>PDA CT from SlicerHeart testing data. The anterior display crop was derived from signal and connectivity. It can miss vessels and include other structures. This separate scan has no tunnel designs or verified coronary labels.</p>" : meta.cta ? "<p>CTA Cardio from 3D Slicer Sample Data. Cropped and reoriented from the original. The optional focus mask clips the chest wall and spine. This separate CT does not correspond to any MRI or tunnel.</p><details><summary>3D Slicer license</summary>" + el("slicerTerms").innerHTML + "</details>" : ""}
  <details><summary>SlicerHeart and visualization libraries</summary>${el("notices65").innerHTML}</details>
  <p>Volume mode accumulates scan intensity along each viewing ray. Color and opacity depend on the display settings. MRI focus uses a soft margin around reference labels where available.</p>
  <p class="hint">Surfaces are smoothed label boundaries. Rulers measure image-plane distances only. Research demonstration, no clinical use.</p>`,
    ),
  );
  action("dock", () => document.querySelector("main").classList.toggle("wide"));
  action("mpr", () => setFocus(""));
  action("anatomy", () => setFocus("model"));
  action("enlarge", () => setFocus(focus ? "" : "model"));
  action("toggleView", () =>
    mask || activeScan()
      ? setFocus(focus === "model" ? "" : "model")
      : importForm(),
  );
  action("resetCam", () => (plans ? resetPlanCamera() : resetCam()));
  action("fit", () => (plans ? resetPlanCamera() : fit()));
  action("spinL", () => {
    state.camera.yaw -= Math.PI / 8;
    el("angle").value = "free";
    refresh();
  });
  action("spinR", () => {
    state.camera.yaw += Math.PI / 8;
    el("angle").value = "free";
    refresh();
  });
  action("bigger", () => {
    state.camera.mag = cl(state.camera.mag * 1.2, 0.3, 8);
    refresh();
  });
  action("smaller", () => {
    state.camera.mag = cl(state.camera.mag / 1.2, 0.3, 8);
    refresh();
  });
  el("angle").onchange = (e) => resetCam(e.target.value);
  action("auto", () => {
    const d = defaults(meta);
    state.width = d.width;
    state.level = d.level;
    sync();
  });
  action("hairs", () => {
    state.hair = !state.hair;
    sync();
  });
  action("overlay", () => {
    state.overlay = !state.overlay;
    sync();
  });
  action("showAll", () => {
    state.visible = idsOf();
    state.overlay = true;
    sync();
  });
  action("hideAll", () => {
    state.visible = [];
    sync();
  });
  el("alpha").oninput = (e) => {
    state.alpha = +e.target.value;
    state.overlay = true;
    sync();
  };
  el("cut").onchange = (e) => {
    state.cut = +e.target.value;
    sync();
  };
  el("reverse").onchange = (e) => {
    state.reverse = e.target.checked;
    sync();
  };
  el("depth").oninput = (e) => step(state.cut, e.target.value - 1);
  for (const key of ["width", "level"])
    el(key).onchange = (e) => {
      const x = e.target.valueAsNumber;
      if (
        Number.isFinite(x) &&
        Math.abs(x) < 1e12 &&
        (key !== "width" || x > 0)
      )
        state[key] = x;
      sync();
    };
  el("list").onclick = (e) => {
    const b = e.target.closest("button");
    if (!b) return;
    const d = b.dataset,
      id = +(d.eye || d.solo || d.locate),
      shown = state.visible.includes(id);
    if (d.solo)
      state.visible = shown && state.visible.length === 1 ? idsOf() : [id];
    else if (d.eye)
      state.visible = shown
        ? state.visible.filter((x) => x !== id)
        : [...state.visible, id];
    else {
      state.point = [...meta.layers.find((l) => l.id === id).center];
      state.pan = [
        [0, 0],
        [0, 0],
        [0, 0],
      ];
      if (!shown) state.visible.push(id);
      if (focus === "model") state.visible = [id];
    }
    state.overlay = true;
    sync();
  };
  document.onkeydown = (e) => {
    if (Cases.open) return;
    if (
      el("modal").open ||
      loading ||
      !meta ||
      e.target.matches("input,select") ||
      e.ctrlKey ||
      e.metaKey
    )
      return;
    const k = views[active].axes[2];
    if (Plan6.active) {
      if (e.key === "Escape") Plan6.back();
      return;
    }
    if (Flow5.active) {
      if (e.key === "Escape") Flow5.close();
      return;
    }
    if (e.key === "Escape") {
      if (focus) setFocus("");
      else {
        state.lines[active] = null;
        refresh();
      }
    }
    if (e.key.toLowerCase() === "f") plans ? resetPlanCamera() : fit();
    if (focus === "model" && ["ArrowRight", "ArrowLeft"].includes(e.key)) {
      e.preventDefault();
      el(e.key === "ArrowRight" ? "spinR" : "spinL").click();
    }
    if (e.key === "ArrowUp" || e.key === "ArrowDown") {
      e.preventDefault();
      const axis = focus === "model" ? state.cut : k;
      if (axis >= 0)
        step(axis, state.point[axis] + (e.key === "ArrowUp" ? 1 : -1));
      else el(e.key === "ArrowUp" ? "bigger" : "smaller").click();
    }
  };
  const compact = matchMedia("(max-width:820px)");
  const matchWidth = () =>
    document.querySelector("main").classList.toggle("wide", compact.matches);
  compact.addEventListener("change", matchWidth);
  matchWidth();
  const layoutWatch = new ResizeObserver(refresh);
  layoutWatch.observe(el("grid"));
  for (const p of document.querySelectorAll(".pane")) layoutWatch.observe(p);
  addEventListener("pagehide", write);
  let last;
  try {
    last = localStorage.getItem("baffle.last5");
  } catch {}
  action("openExamples", () => Cases.show());
  const launch65 = () => {
    const route = location.hash || "#patches";
    const example = ["#patches", "#outflows", "#switch"].indexOf(route);
    if (example >= 0) {
      Cases.show(example);
      return;
    }
    Cases.hide();
    const key =
      route === "#complex"
        ? "hv34"
        : route === "#ct" && camera.gl
          ? "pda"
          : route === "#cta" && camera.gl
            ? "cta"
            : ["#plan", "#tunnels", "#flow", "#mri", "#anatomy"].includes(route)
              ? "hv0"
              : last && /^(hv34|hv0|hv25|hv35|cta|pda|[a-f0-9]{32})$/.test(last)
                ? last
                : "hv0";
    openStudy(key, route);
  };
  addEventListener("hashchange", launch65);
  launch65();
}
connect();
