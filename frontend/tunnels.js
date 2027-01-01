"use strict";
let archiveData = null,
  compareCamera = null,
  anatomyBuffer = null,
  plans = false,
  dual = false,
  closeup = false;
let overlay7 = false;
let shown = [0, 0],
  baseline4 = false,
  lastCamera = null;
const names3 = [
  "Central",
  "Offset −",
  "Offset +",
  "Narrow arch",
  "Wide arch",
  "Variable offset",
];
const origin3 = () => "/" + meta.id + "/patches";
let current4 = 0,
  mark4,
  edits4,
  designs4 = [],
  station = 30,
  savedOnly = false,
  metrics4;
const knobs = [
  ["Width", 55, 155, 1, 100, "%"],
  ["Arch height", 50, 160, 1, 100, "%"],
  ["Side offset", -6, 6, 0.25, 0, " mm"],
  ["Depth offset", -6, 6, 0.25, 0, " mm"],
];
const defaults4 = () => knobs.map((k) => k[4]);
const store4 = () => "baffle.design.v4." + meta.id;
const item4 = (i) => archiveData.items[i];
const active4 = () => shown[current4];
const pct4 = (n) => ((n / 1519) * 100).toFixed(1) + "%";
function save4() {
  try {
    localStorage.setItem(
      store4(),
      JSON.stringify({
        marked: [...mark4],
        edits: edits4,
        shown,
        dual,
        station,
        baseline4,
      }),
    );
  } catch {
    say("Storage unavailable. Changes will last for this session.");
  }
}
function read4() {
  let data = {};
  try {
    data = JSON.parse(localStorage.getItem(store4())) || {};
  } catch {}
  const ok = (i) =>
    Number.isInteger(i) && i >= 0 && i < archiveData.items.length;
  mark4 = new Set(Array.isArray(data.marked) ? data.marked.filter(ok) : []);
  edits4 = {};
  metrics4 = archiveData.items.map(({ area, width, height, bad }) => ({
    area,
    width,
    height,
    bad,
  }));
  for (const [key, arr] of Object.entries(data.edits || {})) {
    if (
      !ok(+key) ||
      !Array.isArray(arr) ||
      arr.length !== 4 ||
      !arr.every(
        (v, i) => Number.isFinite(v) && v >= knobs[i][1] && v <= knobs[i][2],
      )
    )
      continue;
    edits4[key] = arr;
    compute4(+key);
  }
  shown =
    Array.isArray(data.shown) &&
    data.shown.length === 2 &&
    data.shown.every(ok) &&
    data.shown[0] !== data.shown[1]
      ? data.shown
      : [archiveData.picks[0], archiveData.picks[archiveData.advanced ? 1 : 3]];
  station =
    Number.isInteger(data.station) && data.station >= 0 && data.station <= 60
      ? data.station
      : 30;
  current4 = 0;
  savedOnly = false;
  designs4 = [];
  el("find4").value = "";
  el("filter4").value = "all";
  el("sort4").value = "featured";
  baseline4 = !!data.dual && !!data.baseline4;
  return !!data.dual;
}
function compute4(i) {
  const d = Shape4.design(
    archiveData,
    item4(i),
    edits4[i] || defaults4(),
    meta,
    mask,
  );
  Shape4.pack(d);
  metrics4[i] = { area: d.area, width: d.width, height: d.height, bad: d.bad };
  return d;
}
function summary3(side) {
  const idx = shown[side],
    item = item4(idx),
    d = designs4[side];
  if (side === 1 && baseline4)
    return `<b>B &nbsp; #${item4(shown[0]).id}</b> &nbsp; Unedited<small>${d.area.toFixed(1)} mm² patch &nbsp; · &nbsp; ${d.arc.toFixed(1)} mm path &nbsp; · &nbsp; ${d.bad} outside</small>`;
  const name = archiveData.advanced
    ? "Simulated baffle"
    : names3[archiveData.picks.indexOf(idx)] || "Profile";
  return `<b>${side ? "B" : "A"} &nbsp; #${item.id}</b> &nbsp; ${name}${edits4[idx] ? " · Edited" : ""}<small>${d.area.toFixed(1)} mm² patch &nbsp; · &nbsp; ${d.arc.toFixed(1)} mm path &nbsp; · &nbsp; ${d.bad} outside</small>`;
}
function results4(reset = false) {
  const list = el("results4"),
    pos = reset ? 0 : list.scrollTop;
  const filter = el("filter4").value,
    order = el("sort4").value,
    q = el("find4").value.trim().replace(/^#/, "");
  const picks = archiveData.picks;
  const priority = (i) =>
    picks.includes(i) ? picks.indexOf(i) : 10 + item4(i).id;
  const key = order.replace("-", "");
  const value = (i) =>
    key === "featured"
      ? priority(i)
      : key === "id"
        ? item4(i).id
        : metrics4[i][key];
  const rows = archiveData.items
    .map((_, i) => i)
    .filter(
      (i) =>
        (!savedOnly || mark4.has(i)) &&
        String(item4(i).id).includes(q) &&
        (filter === "all" ||
          (filter === "pick" && picks.includes(i)) ||
          (filter === "edit" && edits4[i]) ||
          (filter === "flag" && metrics4[i].bad) ||
          (filter === "clear" && !metrics4[i].bad)),
    );
  rows.sort(
    (i, j) =>
      (value(i) - value(j)) * (order.startsWith("-") ? -1 : 1) ||
      item4(i).id - item4(j).id,
  );
  el("stars4").classList.toggle("on", savedOnly);
  el("stars4").setAttribute("aria-pressed", savedOnly);
  el("stars4").textContent = (savedOnly ? "★ " : "☆ ") + mark4.size;
  el("total3").textContent = rows.length + " / " + archiveData.items.length;
  list.innerHTML =
    rows
      .map((i) => {
        const id = item4(i).id,
          m = metrics4[i],
          book = mark4.has(i);
        return `<div class="result4 ${shown[0] === i ? "chosen" : dual && !baseline4 && shown[1] === i ? "secondChoice" : ""}">
  <button aria-label="Bookmark ${id}" aria-pressed="${book}" class="${book ? "starred" : ""}" data-star="${i}">${book ? "★" : "☆"}</button>
  <button data-show="${i}" aria-label="Load ${id} into ${current4 ? "B" : "A"}" title="Load #${id} into ${current4 ? "B" : "A"}"><b>${id}${edits4[i] ? "*" : ""}</b><span>${m.area.toFixed(1)}</span><span>${m.width.toFixed(1)}</span><span class="${m.bad ? "alert4" : ""}">${m.bad}</span></button></div>`;
      })
      .join("") ||
    '<p>No matching profiles. <button id="clear4">Clear filters</button></p>';
  list.scrollTop = pos;
}
const rings7 = () => (el("contacts7").checked ? archiveData.openings : null);
function extraColors7(i) {
  const colors = archiveData.colors.map((c) => [...c]);
  if (overlay7 && !i) colors.push([72, 224, 255]);
  if (rings7()) colors.push([126, 255, 163], [203, 159, 255]);
  return colors;
}
function reload4(i) {
  const d = designs4[i];
  if (overlay7 && i) {
    el("select1").value = baseline4 ? -1 : shown[1];
    return;
  }
  const other = overlay7 ? designs4[1] : null;
  (i ? compareCamera : camera).load(
    Shape4.render(d, station, other, rings7()),
    { layers: extraColors7(i).map((c, id) => ({ id })) },
    true,
  );
  el("caption" + i).innerHTML = summary3(i);
  el("select" + i).value = i === 1 && baseline4 ? -1 : shown[i];
}
function update4(redraw = true) {
  const i = active4(),
    d = designs4[current4];
  if (!d) return;
  const edit = edits4[i] || defaults4();
  knobs.forEach(([name, min, max, step, init, unit], k) => {
    el("knob" + k).value = edit[k];
    el("val4" + k).textContent = edit[k] + unit;
  });
  el("restore4").disabled = !edits4[i];
  el("edit1").hidden = !dual || baseline4;
  el("before4").classList.toggle("on", baseline4);
  el("before4").textContent = baseline4
    ? "Exit original comparison"
    : "Compare A with original";
  el("edit0").textContent = "A · " + item4(shown[0]).id;
  el("edit1").textContent = "B · " + item4(shown[1]).id;
  for (let k = 0; k < 2; k++)
    el("edit" + k).classList.toggle("on", current4 === k);
  el("station4").value = station;
  el("stationLabel").textContent = `${station + 1} / 61`;
  const s = d.sections[station];
  el("local4").innerHTML = [
    ["Width", 2 * s.w],
    ["Rise", s.h],
    ["Along path", s.arc],
  ]
    .map(([label, n]) => `<span>${label}<b>${n.toFixed(1)} mm</b></span>`)
    .join("");
  el("check4").innerHTML =
    `<b class="${d.bad ? "" : "none4"}">${d.bad} / 1,519</b> outside RV · ${pct4(d.bad)}<small>${archiveData.advanced ? "Generated " + item4(i).bad : "Before fit " + item4(i).before + " · Fitted " + item4(i).bad} &nbsp;·&nbsp; Now ${d.bad}</small>`;
  el("jump4").disabled = !d.bad;
  el("modelStat").textContent =
    d.mix < 1
      ? "Illustrative patch · section tilt adjusted"
      : "Illustrative patch · mask-guided placement";
  el("delta7").hidden = !overlay7;
  if (dual) {
    const [a, b] = designs4;
    const delta = a.spine.map((p, i) =>
      Math.hypot(...p.map((x, k) => x - b.spine[i][k])),
    );
    el("delta7").innerHTML =
      "<b>A · " +
      item4(shown[0]).id +
      "</b> &nbsp; <strong>B · " +
      (baseline4 ? "Original" : item4(shown[1]).id) +
      "</strong><span>Max path gap &nbsp; " +
      Math.max(...delta).toFixed(1) +
      " mm</span>";
    if (overlay7) reload4(0);
  }
  paint4(d);
  if (redraw) results4();
  save4();
  refresh();
}
function edit4(side) {
  current4 = side;
  update4();
}
function baselineDesign() {
  const d = Shape4.design(
    archiveData,
    { ...item4(shown[0]), shift: [0, 0] },
    defaults4(),
    meta,
    mask,
  );
  Shape4.pack(d);
  return d;
}
function selectPatch(i, index) {
  if (index === -1) {
    baseline4 = true;
    current4 = 0;
    setCompare(true);
    return;
  }
  if (i === 1) baseline4 = false;
  current4 = i;
  if (index === shown[1 - i]) shown[1 - i] = shown[i];
  shown[i] = index;
  for (let k = 0; k < (dual ? 2 : 1); k++) {
    designs4[k] = k === 1 && baseline4 ? baselineDesign() : compute4(shown[k]);
    reload4(k);
  }
  update4();
}
function setCompare(enabled, stack = false) {
  const previous = overlay7;
  overlay7 = enabled && stack;
  el("overlay7").setAttribute("aria-pressed", String(overlay7));
  el("overlay7").textContent = overlay7 ? "Separate A / B" : "Overlay A + B";
  dual = enabled;
  if (!dual) {
    current4 = 0;
    baseline4 = false;
  }
  el("grid").classList.toggle("pair", dual && !overlay7);
  el("comparison").hidden = !dual || overlay7;
  el("bControl").hidden = !dual;
  el("compare3").classList.toggle("on", dual);
  el("compare3").textContent = dual ? "Single view" : "Compare A / B";
  if (dual) {
    designs4[1] = baseline4 ? baselineDesign() : compute4(shown[1]);
    reload4(1);
  }
  if (previous && !overlay7) reload4(0);
  update4();
}
function editor4(on) {
  el("editor4").hidden = !on;
  el("open4").classList.toggle("on", on);
  document.querySelector("main").classList.toggle("editing", on);
  refresh();
}
function section4(n) {
  station = n;
  reload4(0);
  if (dual) reload4(1);
  update4(false);
}
function paint4(d) {
  const cn = el("oblique"),
    ctx = cn.getContext("2d"),
    W = cn.width,
    H = cn.height;
  const s = d.sections[station],
    { p, u, v, w, h } = s;
  const im = ctx.createImageData(W, H),
    [nx, ny, nz] = meta.shape,
    [dx, dy, dz] = meta.spacing;
  const pixel = Math.max(archiveData.advanced ? 68 : 44, w * 4.4, h * 4.6) / W;
  const inArch = (a, b) =>
    Math.abs(a) <= w && b >= -0.45 * h && b <= h * (0.55 - (a / w) ** 2);
  const rvAt = (a, b) => {
    const i = Math.round((p[0] + u[0] * a + v[0] * b) / dx),
      j = Math.round((p[1] + u[1] * a + v[1] * b) / dy),
      k = Math.round((p[2] + u[2] * a + v[2] * b) / dz);
    return (
      i >= 0 &&
      i < nx &&
      j >= 0 &&
      j < ny &&
      k >= 0 &&
      k < nz &&
      mask[i + nx * (j + k * ny)] === 2
    );
  };
  const limits = [u, v].map((axis) =>
    Math.ceil(
      2 *
        axis.reduce(
          (a, x, k) =>
            a +
            Math.abs(x) *
              Math.max(p[k], meta.spacing[k] * meta.shape[k] - p[k]),
          0,
        ),
    ),
  );
  let total = 0,
    used = 0;
  for (let j = -limits[1]; j <= limits[1]; j++)
    for (let i = -limits[0]; i <= limits[0]; i++)
      if (rvAt(i * 0.5, j * 0.5)) {
        total++;
        if (inArch(i * 0.5, j * 0.5)) used++;
      }
  el("free7").textContent = total
    ? Math.round((total - used) / 4) + " mm²"
    : "—";
  el("inside7").textContent =
    "Arch overlap " + Math.round(used / 4) + " mm² · 2D estimate only";
  el("space7").querySelector("i").style.width =
    (total ? (100 * used) / total : 0) + "%";
  const low = state.level - state.width / 2;
  for (let j = 0; j < H; j++) {
    const by = (H / 2 - j) * pixel;
    for (let i = 0; i < W; i++) {
      const ax = (i - W / 2) * pixel;
      const x = (p[0] + u[0] * ax + v[0] * by) / dx,
        y = (p[1] + u[1] * ax + v[1] * by) / dy,
        z = (p[2] + u[2] * ax + v[2] * by) / dz;
      const k = (i + j * W) * 4;
      im.data[k + 3] = 255;
      if (x < 0 || y < 0 || z < 0 || x >= nx - 1 || y >= ny - 1 || z >= nz - 1)
        continue;
      const X = Math.floor(x),
        Y = Math.floor(y),
        Z = Math.floor(z),
        off = X + nx * (Y + ny * Z);
      const fx = x - X,
        fy = y - Y,
        fz = z - Z;
      const bilinear = (b) =>
        ((1 - fx) * vol[b] + fx * vol[b + 1]) * (1 - fy) +
        ((1 - fx) * vol[b + nx] + fx * vol[b + nx + 1]) * fy;
      const l = cl(
        (255 *
          ((1 - fz) * bilinear(off) + fz * bilinear(off + nx * ny) - low)) /
          state.width,
        0,
        255,
      );
      const rv =
        mask[Math.round(x) + nx * (Math.round(y) + ny * Math.round(z))] === 2;
      im.data[k] = rv ? l * 0.8 : l;
      im.data[k + 1] = rv ? l * 0.84 + 27 : l;
      im.data[k + 2] = rv ? l * 0.84 + 58 : l;
      if (rv && inArch(ax, by)) {
        im.data[k] = l * 0.55 + 113;
        im.data[k + 1] = l * 0.55 + 77;
        im.data[k + 2] = l * 0.55 + 18;
      }
    }
  }
  ctx.putImageData(im, 0, 0);
  const base = H / 2 + (0.45 * h) / pixel,
    from = W / 2 - w / pixel,
    to = W / 2 + w / pixel;
  ctx.lineWidth = 2;
  ctx.strokeStyle = "#fff";
  ctx.setLineDash([5, 5]);
  ctx.beginPath();
  ctx.moveTo(from, base);
  ctx.lineTo(to, base);
  ctx.moveTo(W / 2, base);
  ctx.lineTo(W / 2, base - h / pixel);
  ctx.stroke();
  ctx.setLineDash([]);
  const pt = (k) => [
    W / 2 + (w * k) / pixel,
    H / 2 - (h * (0.55 - k * k)) / pixel,
  ];
  for (let i = 0; i < 30; i++) {
    const flag = d.flags[station * 31 + i] || d.flags[station * 31 + i + 1];
    ctx.beginPath();
    ctx.moveTo(...pt(i / 15 - 1));
    ctx.lineTo(...pt((i + 1) / 15 - 1));
    ctx.strokeStyle =
      flag && el("red4").checked ? "#ff404d" : current4 ? "#58e7ff" : "#ffd067";
    ctx.lineWidth = 6;
    ctx.lineCap = "round";
    ctx.stroke();
  }
  ctx.font = "bold 20px Arial";
  ctx.fillStyle = "#090c13dd";
  ctx.fillRect(0, 0, W, 31);
  ctx.fillStyle = "#eaf1fe";
  ctx.fillText("MRI   /   RV in blue", 13, 22);
  ctx.textAlign = "right";
  ctx.fillStyle = s.count ? "#ff8991" : "#eaf1fe";
  ctx.fillText(
    station < 6 || station > 54 ? "End zone" : s.count + " outside",
    W - 13,
    22,
  );
  ctx.fillStyle = "#fff";
  ctx.fillRect(W - 20 - 5 / pixel, H - 15, 5 / pixel, 3);
  ctx.font = "18px Arial";
  ctx.fillText("5 mm", W - 18, H - 22);
  ctx.textAlign = "left";
  const strip = el("map4").getContext("2d");
  d.sections.forEach(({ count }, i) => {
    strip.fillStyle =
      i < 6 || i > 54 ? "#474e56" : count ? "#fa6370" : "#5487b3";
    strip.fillRect(i * 10, 0, 10, 28);
  });
}
function resetPlanCamera() {
  state.camera = archiveData?.advanced
    ? { ...home(), yaw: 0.13, pitch: -0.25 }
    : { ...home(), yaw: 0.78, pitch: -0.18 };
  el("angle").value = "free";
  refresh();
}
function leavePlans() {
  if (!plans) return;
  plans = false;
  dual = false;
  overlay7 = false;
  el("delta7").hidden = true;
  editor4(false);
  state.camera = lastCamera;
  el("grid").classList.remove("pair");
  el("comparison").hidden = true;
  document.body.classList.remove("planning");
  el("tunnels").classList.remove("active");
  el("patchBrowser").hidden =
    el("routeBar").hidden =
    el("caption0").hidden =
      true;
  el("modelStat").textContent = "Drag to rotate · scroll to zoom";
  el("layers").open = true;
  baseline4 = false;
}
function planSettings(i) {
  const a = archiveData;
  const target = closeup
    ? a.start.map((x, k) => (x + a.end[k]) / 2)
    : camera.center;
  const colors = extraColors7(i);
  if (i) colors[0] = [64, 212, 239];
  if (!el("red4").checked) colors[5] = colors[0];
  // Use one center for both views so the two cutaways stay registered.

  const mid = a.start.map((x, k) => (x + a.end[k]) / 2);
  const bend = designs4[0].spine[30];
  return {
    mid: mid.map((x, k) => 0.75 * x + 0.25 * bend[k]),
    radius: (a.length * el("size45").value) / 100,
    ring: el("ring4").checked,
    colors,
    target,
    span: closeup
      ? a.length * (a.advanced ? 1.68 : 1.38)
      : Math.max(camera.extent * 1.02, a.length * 2.75),
    through: el("through3").checked,
    line: el("guide3").checked,
    alpha: +el("context3").value / 100,
  };
}
async function enterPlans() {
  if (plans || loading || !meta?.known || !anatomyBuffer) return;
  const study = meta.id;
  try {
    if (!archiveData) {
      const response = await request(origin3());
      if (study !== meta.id || loading || plans) return;
      archiveData = response;
    }
    const a = archiveData;
    if (!compareCamera) {
      const canvas = el("comparison").querySelector("canvas");
      compareCamera = new Heart(canvas);
      bind(canvas, 3);
      canvas.onwheel = camera.canvas.onwheel;
      canvas.ondblclick = () => el("detail3").click();
    }
    if (compareCamera.study !== study) {
      compareCamera.load(anatomyBuffer, meta);
      compareCamera.study = study;
    }
    lastCamera = { ...state.camera };
    plans = true;
    baseline4 = false;
    closeup = false;
    el("detail3").classList.remove("on");
    el("detail3").textContent = "Zoom to patch";
    document.body.classList.add("planning");
    setFocus("model", true);
    resetPlanCamera();
    el("tunnels").classList.add("active");
    el("anatomy").classList.remove("active");
    el("patchBrowser").hidden =
      el("routeBar").hidden =
      el("caption0").hidden =
        false;
    el("info").parentElement.open = false;
    el("layers").open = false;
    el("section").open = false;
    el("hint").textContent = "Drag to rotate · scroll to zoom";
    el("toggleView").textContent = "View MRI slices";
    el("modelStat").textContent = "Projected patch · synthetic geometry";
    document.querySelector(".railbody").scrollTop = 0;
    const options = a.items
      .map((item, i) => ({ id: item.id, i }))
      .sort((x, y) => x.id - y.id);
    for (let side = 0; side < 2; side++) {
      el("select" + side).innerHTML =
        (side ? '<option value="-1">A · Original</option>' : "") +
        options.map((p) => `<option value="${p.i}">#${p.id}</option>`).join("");
    }

    el("context7").hidden = el("case7").hidden = !a.advanced;
    el("contacts7").checked = false;
    el("key7").hidden = true;
    el("pair7").hidden = !a.advanced;
    el("size45").value = a.advanced ? 70 : 78;
    el("ring4").checked = !a.advanced;
    el("guide3").checked = false;
    if (a.advanced) {
      closeup = true;
      el("detail3").classList.add("on");
      el("detail3").textContent = "Whole heart";
      display45("tissue");
    }
    const initDual = read4();
    editor4(innerWidth > 840);
    designs4[0] = compute4(shown[0]);
    reload4(0);
    setCompare(initDual, initDual && a.advanced && !baseline4);
    if (!state.visible.length) state.visible = idsOf();
    sync();
  } catch (e) {
    say("Cannot open 3D candidates. " + e.message);
  }
}
function connectPlans() {
  action("tunnels", () => (Flow5.active ? Flow5.close() : enterPlans()));
  el("contacts7").onchange = () => {
    el("key7").hidden = !el("contacts7").checked;
    reload4(0);
    if (dual) reload4(1);
    refresh();
  };
  action("overlay7", () => setCompare(true, !overlay7));
  action("pair7", () => {
    shown = archiveData.picks.slice(0, 2);
    current4 = 0;
    baseline4 = false;
    designs4[0] = compute4(shown[0]);
    reload4(0);
    setCompare(true, true);
    if (!closeup) el("detail3").click();
    resetPlanCamera();
  });
  action("compare3", () => setCompare(!dual));
  for (let i = 0; i < 2; i++)
    el("select" + i).onchange = (e) => selectPatch(i, +e.target.value);
  action("detail3", () => {
    closeup = !closeup;
    el("detail3").classList.toggle("on", closeup);
    el("detail3").textContent = closeup ? "Whole heart" : "Zoom to patch";
    state.camera.mag = 1;
    state.camera.dx = state.camera.dy = 0;
    refresh();
  });
  for (const [k, name] of [
    ["context3", "contextValue"],
    ["anatomyAlpha", "anatomyValue"],
  ]) {
    el(k).oninput = () => {
      el(name).value = el(k).value + "%";
      if (k === "anatomyAlpha") state.heartOpacity = +el(k).value / 100;
      refresh();
    };
  }
  el("through3").onchange = el("guide3").onchange = refresh;
  el("sliders4").innerHTML = knobs
    .map(
      ([label, min, max, step], k) =>
        `<label>${label}<output id="val4${k}"></output><input type="range" min="${min}" max="${max}" step="${step}" id="knob${k}" aria-label="${label}"></label>`,
    )
    .join("");
  function change4(values) {
    const i = active4();
    if (values.every((v, k) => v === knobs[k][4])) delete edits4[i];
    else edits4[i] = values;
    designs4[current4] = compute4(i);
    reload4(current4);
    update4(false);
    const row = el("results4").querySelector(`[data-show="${i}"]`);
    if (row) {
      const m = metrics4[i];
      row.children[0].textContent = item4(i).id + (edits4[i] ? "*" : "");
      row.children[1].textContent = m.area.toFixed(1);
      row.children[2].textContent = m.width.toFixed(1);
      row.children[3].textContent = m.bad;
      row.children[3].classList.toggle("alert4", m.bad > 0);
    }
  }
  el("sliders4").oninput = () =>
    change4(knobs.map((_, k) => +el("knob" + k).value));
  el("sliders4").onchange = () => results4();
  action("restore4", () => {
    change4(defaults4());
    results4();
  });
  action("before4", () => {
    const prev = baseline4;
    baseline4 = !prev;
    current4 = 0;
    setCompare(!prev);
  });
  action("edit0", () => edit4(0));
  action("edit1", () => edit4(1));
  action("open4", () => editor4(el("editor4").hidden));
  action("stars4", () => {
    savedOnly = !savedOnly;
    results4(true);
  });
  el("find4").oninput =
    el("filter4").onchange =
    el("sort4").onchange =
      () => results4(true);
  el("results4").onclick = (e) => {
    const b = e.target.closest("button");
    if (!b) return;
    if (b.id === "clear4") {
      el("filter4").value = "all";
      savedOnly = false;
      el("find4").value = "";
      results4(true);
    } else if (b.dataset.star !== undefined) {
      const i = +b.dataset.star;
      if (mark4.has(i)) mark4.delete(i);
      else mark4.add(i);
      results4();
      save4();
    } else selectPatch(current4, +b.dataset.show);
  };
  el("ring4").onchange = refresh;
  el("red4").onchange = () => update4(false);
  el("station4").oninput = (e) => section4(+e.target.value);
  action("jump4", () => {
    const flags = designs4[current4].badRows;
    if (flags.length) {
      el("red4").checked = el("ring4").checked = true;
      section4(flags.find((i) => i > station) ?? flags[0]);
    }
  });
  action("why3", () =>
    dialog(
      "Placement and mask checks",
      `
  <p>The MRI and reference labels come from ${meta.title}. ${archiveData.advanced ? "This MRI has severe DORV, VSD, superior–inferior ventricles and a prior Glenn. VSD subtype and suitability for repair are unknown. All baffles are simulations." : "The 334 profiles are from DPBS synthetic case 12."} Stars save designs locally for this study. An asterisk marks your edits. Reset returns to the fitted shape.</p>
  <p>The two anchors approximate the centers of the largest shared label boundaries between the ventricles and between the right ventricle (RV) and aorta. They are not traced valve or rim landmarks.</p>
  <p>${archiveData.advanced ? "We varied bends in two directions, width and height along 24,576 curves. Of " + archiveData.clear + " with no sampled surface or base mismatches in the interior, we selected 320 by repeatedly choosing the most geometrically different surface. End spans use 61% of an estimated label-contact diameter as a modeling assumption." : "For each profile we compare 25 smooth bends around the original route. We keep the bend with the fewest sampled surface points outside the RV blood pool. Ties favor less movement."} Width and height scale the whole arch. Offsets taper to zero at the ends.</p>
  <p>Each mask check samples 31 vertices on each of 49 interior sections, excluding the end zones. Red triangles touch an outside sample. The strip shows flagged sections in red and omitted sections in gray. A zero count does not establish a safe route.</p>
  <p>Green and purple traces approximate the edges of the RV label where it meets the right atrium and pulmonary artery. They are shown through tissue. These regions are not segmented valve leaflets. The path gap compares corresponding points at 61 stations. The cyan wireframe is drawn through anatomy for comparison. The section readout samples the full RV label plane at 0.5 mm intervals and subtracts its overlap with the flat-base arch. It does not measure pulmonary flow or outflow clearance.</p><p>The oblique MRI shows the selected construction plane. To reduce local folding on tight bends, we tilt the planes toward the straight anchor axis if adjacent surface samples double back. This does not exclude self-intersections. The white chord is a reference line across the open patch. The two edges may float or cross tissue. The separate flow model assumes a flat base. Attachment, valve interaction and clinical feasibility remain unverified.</p>`,
    ),
  );
}
