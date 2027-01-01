"use strict";
function selectGroup(id, k, val) {
  for (const b of $(id).querySelectorAll("button"))
    b.classList.toggle("on", b.dataset[k] === val);
}
function group(id, k, fn) {
  $(id).onclick = (e) => {
    const b = e.target.closest("button");
    if (b) {
      fn(b.dataset[k]);
      selectGroup(id, k, b.dataset[k]);
    }
  };
}
function stop() {
  clearInterval(timer);
  timer = null;
  $("play").textContent = "Scan";
}
function errorNotice(text) {
  $("note").textContent = text;
}
function resetContrast() {
  const [l, h] = study.window;
  $("win").value = h - l;
  $("lev").value = (l + h) / 2;
  drawMRI();
}
let retryIndex = 0;
async function loadStudy(key, idx = 0) {
  retryIndex = idx;
  const keep = study && study.study === key;
  const restore = keep
    ? {
        route: checked("route3d"),
        view: viewMode,
        zoom: $("zoom").value,
        orientation: angle,
        style,
        opacity: $("opacity").value,
      }
    : null;
  const token = ++seq;
  if (controller) controller.abort();
  controller = new AbortController();
  stop();
  loading = true;
  $("scenario").disabled = true;
  $("study").value = key;
  $("busy").hidden = false;
  $("busyLabel").textContent = "Opening study " + key + " in Slicer…";
  $("busyDetail").textContent =
    "Reconstructing 23 VSD scenarios and testing 288 designs on each. The first build can take a few minutes.";
  $("retry").hidden = true;
  $("engine").textContent = "Slicer · local worker";
  const read = async (name) => {
    const r = await fetch("/api/slicer/" + key + "/" + name + "/" + idx, {
      signal: controller.signal,
    });
    if (!r.ok) throw Error((await r.json()).error || "Unable to load " + name);
    return name === "study" ? r.json() : r.arrayBuffer();
  };
  try {
    const s = await read("study");
    if (token !== seq) return;
    const [volume, anatomy, catalog] = await Promise.all([
      keep ? study.vol.buffer : read("volume"),
      read("anatomy"),
      read("catalog"),
    ]);
    if (token !== seq) return;
    const count = s.shape.reduce((x, y) => x * y);
    if (
      s.index !== idx ||
      s.uncertainty.scenarios.length !== 23 ||
      s.study !== key ||
      volume.byteLength !== 5 * count ||
      catalog.byteLength !== s.rows.length * 49 * (65 * 12 + 64)
    )
      throw Error("Incomplete study. Reload to retry.");
    s.vol = new Float32Array(volume, 0, count);
    s.mask = new Uint8Array(volume, count * 4);
    s.catalog = catalog;
    const signal = keep ? study.signal : new Uint8Array(count);
    if (!keep) {
      for (let i = 0; i < count; i++)
        signal[i] = clamp(
          ((s.vol[i] - s.window[0]) * 255) / (s.window[1] - s.window[0]),
          0,
          255,
        );
    }
    // The volume shader reads an R8 opacity mask, not class indices 1..8.
    const scan = keep
      ? study.scanPixels
      : scanPixels(
          signal,
          s.mask.map((id) => (id ? 255 : 0)),
          s.shape,
        );
    s.signal = signal;
    s.scanPixels = scan;
    const meta = {
      ...s,
      layers: Array.from({ length: 10 }, (_, k) => ({ id: k + 1 })),
    };
    painters.forEach((p, j) => {
      p.mapping = null;
      p.load(
        { geometry: anatomy, occupancy: s.mask, signal, scan: j ? null : scan },
        meta,
      );
    });
    $("ray").disabled = !painters[0].gl;
    study = s;
    cursor = [...s.start];
    $("engine").textContent = s.engine;
    $("scanInfo").textContent =
      "Cardiac MRI   ·   " +
      s.shape.join(" × ") +
      "   ·   " +
      s.spacing.map((x) => fixed(x, 2)).join(" × ") +
      " mm";
    $("rimFacts").innerHTML =
      '<b class="warning">Predicted VSD</b><br>' +
      fixed(s.span) +
      " mm maximum span · " +
      fixed(s.area) +
      " mm²";
    if (!keep) {
      $("family").innerHTML =
        "<option>All shapes</option>" +
        [...new Set(s.rows.map((x) => x.family))]
          .map((f) => "<option>" + f + "</option>")
          .join("");
      $("query").value = "";
      $("sort").selectedIndex = 7;
      frontOnly = onlySaved = false;
      visible = [1, 2, 3, 4, 5, 6, 7, 8];
      stars = new Set();
      try {
        stars = new Set(
          JSON.parse(
            localStorage.getItem("slicer.uncertainty.stars." + key) || "[]",
          ),
        );
      } catch {}
    }
    const vals = (fn) => s.rows.map(fn),
      loss = vals((r) => r.pressure[0]),
      vol = vals((r) => r.volume);
    const norm = (a, v) =>
      (v - Math.min(...a)) / (Math.max(...a) - Math.min(...a) || 1);
    for (let r of s.rows) {
      r.risk = s.uncertainty.designs[r.id - 1];
      r.min = Math.min(...r.area);
      r.cost = (norm(loss, r.pressure[0]) + norm(vol, r.volume)) / 2;
      r.front = !s.rows.some(
        (t) =>
          t.volume <= r.volume &&
          t.pressure[0] <= r.pressure[0] &&
          (t.volume < r.volume || t.pressure[0] < r.pressure[0]),
      );
    }
    setScenarios();
    if (!keep) {
      const sorted = [...s.rows].sort((a, b) => a.risk.robust - b.risk.robust);
      slots = {
        A: sorted[0].id,
        B: (
          sorted.find((t) => t.risk.primary === 1 && t.id !== sorted[0].id) ||
          sorted.find((t) => t.family !== sorted[0].family) ||
          sorted[1]
        ).id,
      };
      active = "A";
      station = 15;
      pair = false;
      cam = null;
      part = "Joined";
      $("showRim").checked = true;
      $("overlay").checked = true;
    }
    $("status").textContent =
      "The ZIP contains both active designs, all 23 sensitivity tests, a comparison and paper outlines.";
    loading = false;
    if (!keep) resetContrast();
    setPage(page);
    if (keep) {
      if (page === "mri") {
        $("route3d").checked = restore.route;
        style = restore.style;
        viewMode = restore.view;
        $("zoom").value = restore.zoom;
        selectGroup("orient", "view", viewMode);
        selectGroup("heartModes", "style", style);
        $("opacity").value = restore.opacity;
        $("overlay").disabled = style === "volume";
      }
      fit(restore.orientation);
      update(true);
    }
    $("busy").hidden = true;
    $("scenario").disabled = false;
  } catch (e) {
    if (token !== seq) return;
    loading = true;
    $("scenario").disabled = false;
    $("busyLabel").textContent = "Study could not open";
    $("busyDetail").textContent = e.message;
    $("retry").hidden = false;
  }
}
function setPage(next) {
  if (next === "search") {
    location.assign("/search.html?study=" + $("study").value);
    return;
  }
  if (loading) return;
  stop();
  restoreSlices();
  document.body.classList.remove("expanded");
  $("full").textContent = "Expand";
  const change = (page === "mri") !== (next === "mri");
  page = next;
  $("route3d").checked = false;
  $("right").scrollTop = 0;
  history.replaceState(
    null,
    "",
    "?study=" + study.study + "&scenario=" + study.index + "#" + page,
  );
  $("overlay").disabled = false;
  document.body.dataset.page = page;
  selectGroup("nav", "page", next);
  if (page === "mri") {
    cursor = [...study.start];
    viewMode = "rim";
    style = "cut";
    $("zoom").value = 135;
    $("opacity").value = 100;
    $("windowed").checked = false;
    selectGroup("orient", "view", viewMode);
    selectGroup("heartModes", "style", style);
  } else if (change || !cam) {
    $("opacity").value = 18;
    $("windowed").checked = false;
  }
  fit();
  update(true);
}
function renderList(scroll) {
  const search = $("query").value.trim().toLowerCase().replace("#", "");
  const family = $("family").value,
    sort = $("sort").selectedIndex;
  const choices = [
    [
      "Outside RV",
      (r) => r.outside,
      (r) => fixed((r.outside / study.nSamples) * 100, 1) + "%",
    ],
    ["Volume", (r) => r.id, (r) => fixed(r.volume, 2) + " mL"],
    ["Path", (r) => r.path, (r) => fixed(r.path) + " mm"],
    ["Min. area", (r) => -r.min, (r) => fixed(r.min) + " mm²"],
    ["Volume", (r) => r.volume, (r) => fixed(r.volume, 2) + " mL"],
    ["Loss", (r) => r.pressure[0], (r) => fixed(rate * r.pressure[0], 3)],
    ["Score ↓", (r) => r.cost, (r) => fixed(r.cost, 3)],
    ["Robust rank", (r) => r.risk.robust, (r) => r.risk.robust],
    ["Primary rank", (r) => r.risk.primary, (r) => r.risk.primary],
    ["Worst RV", (r) => r.risk.high[0], (r) => fixed(r.risk.high[0]) + "%"],
  ];
  const [label, key, format] = choices[sort];
  sorted = study.rows
    .filter(
      (r) =>
        (family === "All shapes" || r.family === family) &&
        (!frontOnly || r.front) &&
        (!onlySaved || stars.has(r.id)) &&
        (num(r.id) + " " + r.family).toLowerCase().includes(search),
    )
    .sort((a, b) => key(a) - key(b) || a.id - b.id);
  $("sortLabel").textContent = label;
  $("count").textContent = sorted.length + " / " + study.rows.length;
  const prev = $("designs").scrollTop;
  $("designs").innerHTML =
    sorted
      .map(
        (r) =>
          '<button data-id="' +
          r.id +
          '" class="' +
          (r.id === slots[active] ? "on" : "") +
          '"><b class="' +
          (r.id === slots.A ? "slotA" : r.id === slots.B ? "slotB" : "") +
          '">' +
          num(r.id) +
          "</b><span>" +
          r.family +
          (stars.has(r.id) ? " ★" : "") +
          "</span><span>" +
          format(r) +
          "</span></button>",
      )
      .join("") || "<p>No matching designs. Change a filter to see more.</p>";
  $("designs").scrollTop = prev;
  $("saved").classList.toggle("on", onlySaved);
  $("frontier").checked = frontOnly;
  if (scroll) {
    const box = $("designs"),
      node = box.querySelector(".on");
    if (node) {
      const r = node.getBoundingClientRect(),
        b = box.getBoundingClientRect();
      if (r.top < b.top || r.bottom > b.bottom)
        box.scrollTop += r.top - b.top - box.clientHeight * 0.25;
    } else box.scrollTop = 0;
  }
}
function info() {
  const a = record("A"),
    b = record("B"),
    r = record();
  $("name").textContent = active + "  " + num(r.id) + " · " + r.family;
  $("star").textContent = stars.has(r.id) ? "★ Saved" : "☆ Save";
  showSensitivity(r);
  const data = [
    ["Robust rank", (r) => r.risk.robust],
    ["Primary rank", (r) => r.risk.primary],
    ["Path · mm", (r) => fixed(r.path)],
    ["Min. area · mm²", (r) => fixed(r.min)],
    ["Patch · mm²", (r) => fixed(r.patch, 0)],
    ["Volume · mL", (r) => fixed(r.volume, 2)],
    ["Outside RV", (r) => fixed((100 * r.outside) / study.nSamples, 1) + "%"],
  ];
  if (page === "flow")
    data.push(
      ["Loss · mmHg", (r) => fixed(rate * r.pressure[0], 3)],
      ["Peak mean · m/s", (r) => fixed(rate / r.min, 3)],
    );
  $("pair").innerHTML =
    '<table><tr><th>Geometry</th><th class="slotA">A ' +
    num(a.id) +
    '</th><th class="slotB">B ' +
    num(b.id) +
    "</th></tr>" +
    data
      .map(
        ([t, fn]) =>
          "<tr><td>" +
          t +
          "</td><td>" +
          fn(a) +
          "</td><td>" +
          fn(b) +
          "</td></tr>",
      )
      .join("") +
    "</table>";
  $("quality").innerHTML =
    '<b>64 / 64 inlet points matched</b><br>Two open ends · No extra mesh edges<br><span class="warning">' +
    r.outside +
    " / " +
    study.nSamples +
    " samples outside RV label</span><br>Support is modeled. Tissue and surgical fit are unverified.";
  $("note").textContent =
    page === "mri"
      ? "Solid pink marks the active rim. Dashed pink is a projected guide."
      : "Study " +
        study.study +
        " · " +
        active +
        " " +
        num(r.id) +
        " · " +
        (page === "flow"
          ? "Viscous estimate, not CFD"
          : "Legacy geometry · 23 refits");
}
function update(scroll = false) {
  if (loading) return;
  $("sceneB").hidden = !isPair();
  $("compare").textContent = pair ? "Single view" : "Compare A / B";
  $("compare").classList.toggle("on", pair);
  for (let btn of $("slots").children)
    btn.textContent = btn.dataset.slot + "  " + num(slots[btn.dataset.slot]);
  selectGroup("slots", "slot", active);
  selectGroup("parts", "part", part);
  selectGroup("maps", "field", field);
  const legend = [];
  $("fill").disabled = page === "mri" && checked("route3d");
  $("layers").disabled = page === "mri" && style === "volume";
  $("routeLabel").textContent =
    "Show " + active + " " + num(record().id) + " in 3D";
  if (page === "mri" && checked("route3d"))
    legend.push(
      [active === "A" ? gold : mint, "Patch " + active],
      [slate, "Support"],
      [coral, "Aortic side"],
    );
  if (page !== "mri" && checked("conflict"))
    legend.push([[255, 67, 48], "Outside RV"]);
  if (checked("showRim"))
    legend.push([pink, study.index ? "Active test" : "Primary VSD"]);
  if (bandVisible()) legend.push([[74, 208, 251], "Primary 5–95% range"]);
  if (page !== "mri") {
    if (page === "design" && part === "Patch")
      legend.push([active === "A" ? gold : mint, "Patch only"]);
    if (page === "design" && part === "Support")
      legend.push([slate, "Modeled support only"]);
    if (page === "design" && part === "Joined") {
      if (pair || active === "A") legend.push([gold, "Patch A"]);
      if (pair || active === "B") legend.push([mint, "Patch B"]);
      legend.push([slate, "Support"]);
    }
    legend.push([coral, "Aortic side"]);
  }
  $("legend").innerHTML = legend
    .map(([c, t]) => '<i style="--c:' + css(c) + '"></i>' + t)
    .join("");
  $("legend").hidden = !legend.length;
  info();
  renderList(scroll);
  slide();
  if (page === "flow") requestAnimationFrame(scatter);
}
function slide() {
  if (loading) return;
  const r = record();
  $("station").value = station;
  $("stationVal").textContent = station + 1 + " / 49";
  $("localVal").textContent =
    active +
    " · " +
    fixed(r.area[station]) +
    " mm²  /  " +
    fixed(rate / r.area[station], 2) +
    " m/s  /  " +
    fixed(rate * r.pressure[station], 3) +
    " mmHg";
  $("hint").textContent =
    page === "flow"
      ? "Section " +
        (station + 1) +
        " / 49    ·    " +
        $("localVal").textContent
      : "Drag to rotate  ·  Scroll to zoom  ·  Shift-drag to pan";
  redraw(true);
  drawMRI();
}
function scatter() {
  if (loading || page !== "flow") return;
  const c = $("scatter"),
    w = c.clientWidth,
    h = c.clientHeight;
  if (!w) return;
  c.width = 2 * w;
  c.height = 2 * h;
  const ctx = c.getContext("2d");
  ctx.scale(2, 2);
  const x = study.rows.map((r) => r.volume),
    y = study.rows.map((r) => r.pressure[0] * rate);
  const min = Math.min(...x),
    max = Math.max(...x),
    top = Math.max(...y);
  ctx.fillStyle = "#a2adbc";
  ctx.font = "11px Plex";
  ctx.fillText(fixed(top, 2), 3, 13);
  ctx.fillText(fixed(min, 2), 34, h - 3);
  ctx.fillText(fixed(max, 2), w - 36, h - 3);
  ctx.beginPath();
  ctx.strokeStyle = "#576270";
  ctx.moveTo(32, 10);
  ctx.lineTo(32, h - 18);
  ctx.lineTo(w - 8, h - 18);
  ctx.stroke();
  c.dots = study.rows.map((r, i) => [
    36 + ((x[i] - min) / (max - min)) * (w - 48),
    h - 21 - (y[i] / top) * (h - 32),
  ]);
  for (let r of [...study.rows, record("A"), record("B")]) {
    const sel = [slots.A, slots.B].includes(r.id);
    ctx.fillStyle =
      r.id === slots.A
        ? css(gold)
        : r.id === slots.B
          ? "#e8b8ff"
          : r.front
            ? "#41cfbd"
            : "#7d8c9c";
    ctx.beginPath();
    ctx.arc(...c.dots[r.id - 1], sel ? 4.3 : 1.65, 0, Math.PI * 2);
    ctx.fill();
  }
}
function selectId(id) {
  if (!study.rows[id - 1]) return;
  if (slots[active === "A" ? "B" : "A"] === id)
    active = active === "A" ? "B" : "A";
  else slots[active] = id;
  update(true);
}
function modal(title, html) {
  $("details").innerHTML = "<h2>" + title + "</h2>" + html;
  $("info").showModal();
}
function download(url, name) {
  let a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.click();
}
on("csv", () => {
  const header =
    "study,id,family,inflow_ml_s,loss_mmHg,peak_mean_m_s,volume_ml,patch_mm2,path_mm,min_section_mm2,outside_rv,sample_count,frontier,weighted_50_50,scenario,robust_rank,primary_rank,worst_score,worst_scenario,min_loss_mmHg,max_loss_mmHg,max_outside_percent,min_area_all_mm2,calibrated";
  const rows = study.rows.map((r) =>
    [
      study.study,
      r.id,
      r.family,
      rate,
      r.pressure[0] * rate,
      rate / r.min,
      r.volume,
      r.patch,
      r.path,
      r.min,
      r.outside,
      study.nSamples,
      +r.front,
      r.cost,
      study.name,
      r.risk.robust,
      r.risk.primary,
      r.risk.maxScore,
      study.uncertainty.scenarios[r.risk.worst].name,
      r.risk.low[1] * rate,
      r.risk.high[1] * rate,
      r.risk.high[0],
      r.risk.low[3],
      false,
    ].join(","),
  );
  const url = URL.createObjectURL(
    new Blob([[header, ...rows].join("\n")], { type: "text/csv" }),
  );
  download(url, "Study-" + study.study + "-S" + study.index + "-designs.csv");
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});
on("export", async () => {
  const key = study.study,
    a = slots.A,
    b = slots.B,
    q = rate,
    idx = study.index;
  $("export").disabled = true;
  $("status").textContent = "Building comparison and surfaces…";
  try {
    const res = await fetch("/api/review/" + [key, a, b, q, idx].join("/"));
    if (!res.ok) throw Error("Export failed. Check the launcher and retry.");
    const url = URL.createObjectURL(await res.blob());
    download(url, "Study-" + key + "-S" + idx + "-A" + a + "-B" + b + ".zip");
    setTimeout(() => URL.revokeObjectURL(url), 3000);
    $("status").textContent =
      "Exported study " +
      key +
      " · S" +
      idx +
      " · A " +
      num(a) +
      " and B " +
      num(b) +
      " at " +
      q +
      " mL/s.";
  } catch (e) {
    $("status").textContent = e.message;
  } finally {
    $("export").disabled = false;
  }
});
on("layers", () => {
  modal(
    "3D anatomy",
    study.layers
      .map(
        (l, i) =>
          '<label><input type="checkbox" value="' +
          (i + 1) +
          '" ' +
          (visible.includes(i + 1) ? "checked" : "") +
          '><i style="--c:' +
          css(colors[i + 1]) +
          '"></i>' +
          l +
          "</label>",
      )
      .join("") +
      "<p>Controls the reconstructed surfaces. MRI volume mode uses all reference labels.</p>",
  );
  for (let el of $("details").querySelectorAll("input"))
    el.onchange = () => {
      visible = Array.from(
        $("details").querySelectorAll("input:checked"),
        (x) => +x.value,
      );
      redraw();
    };
});
on("about", () =>
  modal(
    "Study " + study.study + " · Cardiac MRI",
    "<p>HVSMR-2.0, Pace et al. (2024), CC BY 4.0. The local Slicer worker loads the MRI crop and eight reference blood-pool labels. Slicer computes the surfaces. Chrome draws the interactive views.</p><p>The pink VSD is a RimNet training-case estimate or the selected stress test. Its size, location and attachment are unverified. The shape range is conditional on the estimated center and plane. The cutaway is an illustration. Overlay keeps the rim and passage visible through the heart. Switch it off to check depth. Fill VSD shades the estimated opening. Structures shows the original uncut surfaces.</p><p>288 refitted designs share the active VSD and a fitted outlet ellipse. IDs refer to this version only. An assumed support wall completes the patch. Mask flags mark radial directions where one of three interior samples is outside the RV label. Mismatches can occur at the ends.</p><p>Flow uses a steady section approximation and an assumed viscosity of 3.5 mPa·s. Balanced sorting averages normalized loss and volume. No measured flow, full CFD or clinical validation. The old viewer and 3D examples are separate illustrations.</p>",
  ),
);
$("route3d").onchange = () => {
  $("opacity").value = checked("route3d") ? 24 : 100;
  if (checked("route3d")) {
    $("mriPass").checked = true;
    $("overlay").checked = true;
  }
  fit();
  update();
};
on("retry", () => loadStudy($("study").value, retryIndex));
$("study").onchange = (e) => loadStudy(e.target.value);
group("nav", "page", setPage);
group("angles", "angle", fit);
group("parts", "part", (v) => {
  part = v;
  update();
});
group("maps", "field", (v) => {
  field = v;
  update();
});
group("slots", "slot", (k) => {
  active = k;
  update(true);
});
group("heartModes", "style", (k) => {
  style = k;
  $("route3d").checked = false;
  $("overlay").disabled = k === "volume";
  if (k === "volume") $("overlay").checked = true;
  $("windowed").checked = false;
  $("opacity").value = 100;
  fit(k === "cut" ? "fit" : "whole");
  update();
});
group("orient", "view", (v) => {
  viewMode = v;
  cursor = [...study.start];
  drawMRI();
});
on("full", () => {
  const full = document.body.classList.toggle("expanded");
  $("full").textContent = full ? "Restore" : "Expand";
  redraw();
});
on("reset", () => fit());
on("original", resetContrast);
on("recenter", () => {
  viewMode = "rim";
  selectGroup("orient", "view", viewMode);
  cursor = [...study.start];
  $("zoom").value = 135;
  $("vOverlay").checked = true;
  $("route3d").checked = false;
  $("opacity").value = 100;
  $("showRim").checked = true;
  $("windowed").checked = false;
  fit("in");
  update();
});
on("compare", () => {
  pair = !pair;
  update();
});
on("swap", () => {
  [slots.A, slots.B] = [slots.B, slots.A];
  update(true);
});
on("seeMRI", () => {
  $("mriPass").checked = true;
  setPage("mri");
});
on("star", () => {
  const id = slots[active];
  if (stars.has(id)) stars.delete(id);
  else stars.add(id);
  try {
    localStorage.setItem(
      "slicer.uncertainty.stars." + study.study,
      JSON.stringify([...stars]),
    );
  } catch {}
  update();
});
on("saved", () => {
  onlySaved = !onlySaved;
  renderList(true);
});
on("designs", (e) => {
  let btn = e.target.closest("button");
  if (btn) selectId(+btn.dataset.id);
});
on("scatter", (e) => {
  const dots = $("scatter").dots;
  if (!dots) return;
  const d = dots.map(([x, y]) => Math.hypot(e.offsetX - x, e.offsetY - y));
  selectId(d.indexOf(Math.min(...d)) + 1);
});
$("frontier").onchange = () => {
  frontOnly = checked("frontier");
  renderList(true);
};
for (let k of ["family", "sort", "query"])
  $(k).oninput = () => renderList(true);
for (let k of [
  "showRim",
  "planBand",
  "seams",
  "conflict",
  "windowed",
  "fill",
  "mark",
  "overlay",
])
  $(k).onchange = () => update();
for (let k of [
  "zoom",
  "win",
  "lev",
  "crosshair",
  "project",
  "vOverlay",
  "mriPass",
  "reference",
])
  $(k).oninput = drawMRI;
$("rate").oninput = () => {
  rate = +$("rate").value;
  $("qval").textContent = rate + " mL/s";
  update();
};
$("qval").textContent = rate + " mL/s";
$("opacity").oninput = () => redraw();
$("station").oninput = () => {
  stop();
  station = +$("station").value;
  $("mark").checked = true;
  slide();
};
on("tight", () => {
  stop();
  station = record().section;
  $("mark").checked = true;
  slide();
});
on("play", () => {
  if (timer) {
    stop();
    return;
  }
  $("mark").checked = true;
  $("play").textContent = "Pause";
  timer = setInterval(() => {
    station = (station + 1) % 49;
    slide();
  }, 135);
});
window.addEventListener("keydown", (e) => {
  if (loading || $("info").open || $("riskWindow").open) return;
  if (e.key === "Escape") {
    restoreSlices();
    document.body.classList.remove("expanded");
    $("full").textContent = "Expand";
  }
  if (page === "mri" || /INPUT|SELECT/.test(e.target.tagName)) return;
  if (["ArrowDown", "ArrowUp"].includes(e.key) && sorted.length) {
    e.preventDefault();
    let i = sorted.findIndex((r) => r.id === slots[active]);
    let j = clamp(i + (e.key === "ArrowDown" ? 1 : -1), 0, sorted.length - 1);
    if (sorted[j].id === slots[active === "A" ? "B" : "A"])
      j = clamp(j + (e.key === "ArrowDown" ? 1 : -1), 0, sorted.length - 1);
    selectId(sorted[j].id);
  }
});
new ResizeObserver(() => {
  if (!loading) {
    redraw();
    drawMRI();
    scatter();
  }
}).observe($("viewport"));
window.addEventListener("resize", () => {
  redraw();
  drawMRI();
  scatter();
});
page =
  location.hash === "#mri"
    ? "mri"
    : location.hash === "#flow"
      ? "flow"
      : "design";
const initial = new URLSearchParams(location.search).get("study");
const openingIndex = Number(
  new URLSearchParams(location.search).get("scenario"),
);
loadStudy(
  ["034", "000", "025", "035"].includes(initial) ? initial : "034",
  Number.isInteger(openingIndex) && openingIndex >= 0 && openingIndex <= 22
    ? openingIndex
    : 0,
);
