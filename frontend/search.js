"use strict";
const $ = (id) => document.getElementById(id),
  sheet = new Sheet($("scene"), $("paper"));
const opts = new URLSearchParams(location.search);
$("study").value = ["000", "025", "034", "035"].includes(opts.get("study"))
  ? opts.get("study")
  : "025";
let study,
  token = 0,
  selection = 0,
  state,
  data,
  wall,
  selected,
  patch,
  sortBy = "tested",
  asc = true,
  timer,
  cache;
const fixed = (n, d = 3) => Number(n).toFixed(d);
const dl = (rows) =>
  "<dl>" +
  rows.map(([a, b]) => "<dt>" + a + "</dt><dd>" + b + "</dd>").join("") +
  "</dl>";
const src = () => "/api/pipeline/" + study;
const resource = (name) => src() + "/" + state.run + "/" + name;
const openPage = (page, i = 0) =>
  location.assign("/?study=" + study + "&scenario=" + i + "#" + page);
$("mri").onclick = () => openPage("mri");
$("old").onclick = () => openPage("design");
$("oldFlow").onclick = () => openPage("flow");
$("details").onclick = () => $("method").showModal();
$("settings").onclick = () => {
  $("cap").value = state.cap;
  $("default").textContent =
    "Current limit " + fixed(state.cap, 5) + " · Benchmark units";
  $("limitDialog").showModal();
};
$("cancel").onclick = () => $("limitDialog").close();
$("restore").onclick = () => {
  $("limitDialog").close();
  load({});
};
$("change").onsubmit = (e) => {
  e.preventDefault();
  $("limitDialog").close();
  load({ cap: Number($("cap").value) });
};
$("run").onclick = () => load({ cap: state.cap });
$("study").onchange = () => load();
async function read(url, body) {
  const r = await fetch(
    url,
    body
      ? {
          method: "POST",
          headers: { "Content-Type": "application/json", "X-Planner": "2" },
          body: JSON.stringify(body),
        }
      : {},
  );
  const o = await r.json();
  if (!r.ok) throw Error(o.error || "Request failed");
  return o;
}
function progress(stage, texts) {
  document.querySelectorAll("#progress>div").forEach((el, i) => {
    el.className = stage > i + 1 ? "done" : stage === i + 1 ? "active" : "";
    el.querySelector("span").textContent = texts[i];
  });
}
function message(title, sub, busy = false) {
  $("empty").hidden = false;
  $("results").hidden = true;
  $("emptyTitle").textContent = title;
  $("explain").textContent = sub;
  $("wait").hidden = !busy;
  $("issues").replaceChildren();
}
async function load(body) {
  clearTimeout(timer);
  const id = ++token;
  selection++;
  data = wall = patch = selected = null;
  cache = new Map();
  study = $("study").value;
  history.replaceState(null, "", "?study=" + study);
  sheet.clear();
  sheet.reset();
  $("alpha").value = 84;
  sheet.alpha = 0.84;
  $("slice").value = 56;
  $("distance").textContent = "50%";
  $("run").disabled = $("settings").disabled = $("download").disabled = true;
  $("status").textContent = "Opening study " + study;
  message("Opening study " + study, "Checking for a completed run…", true);
  progress(0, ["Full MRI", "Fixed wall", "Paired simulations"]);
  async function refresh(arg) {
    try {
      const job = await read(src(), arg);
      if (id !== token) return;
      state = job;
      if (job.state === "queued" || job.state === "running") {
        progress(job.stage, [
          job.stage > 1 ? "23 outlines" : "Processing",
          job.stage > 2
            ? "Geometry checked"
            : job.stage === 2
              ? "Fitting patches"
              : "Waiting",
          job.stage === 3 ? "Testing designs" : "Waiting",
        ]);
        $("status").textContent = "Local calculation in progress";
        message(
          "Study " + study + " · " + job.message,
          "You can switch studies while this runs.",
          true,
        );
        timer = setTimeout(() => refresh(), 1000);
        return;
      }
      $("run").disabled = $("settings").disabled = false;
      $("run").textContent =
        job.state === "ready" ? "Run again" : "Run analysis";
      if (job.state !== "ready") {
        $("status").textContent =
          job.state === "failed" ? "Stopped" : "Ready to run";
        message(
          job.state === "failed" ? "Analysis stopped" : "Run the design search",
          job.message ||
            "Run the trained MRI baseline, fit the baffle designs and test the ML selection in a local chamber.",
        );
        return;
      }
      const result = await read(resource("result"));
      if (id !== token) return;
      data = result;
      $("status").textContent =
        (body ? "Completed" : "Saved run") +
        " · " +
        new Date(data.finished * 1000).toLocaleString() +
        " · " +
        Math.round(job.ended - job.started) +
        " s";
      $("download").disabled = false;
      if (!data.rows.length || !data.rows[0].prediction) {
        progress(2, ["23 outlines", "Stopped for review", "Skipped"]);
        $("progress").children[1].className = "flag";
        message(
          data.status,
          data.flags.length
            ? "The opening extends beyond the research chamber in " +
                data.flags.length +
                " of 23 scenarios. No design was selected. Inspect these views in the MRI."
            : "No eligible pool was available for paired testing.",
        );
        for (const i of data.flags) {
          const b = document.createElement("button");
          b.textContent = data.scenarios[i].name + " · Inspect MRI";
          b.onclick = () => openPage("mri", i);
          $("issues").append(b);
        }
        return;
      }
      progress(4, [
        "64 points · 23 outlines",
        data.rows.length + " sheets · fixed wall",
        data.tested.length + " tested" + (data.repeat ? " + 1 repeat" : ""),
      ]);
      const surface = await read(resource("wall"));
      if (id !== token) return;
      wall = surface;
      $("empty").hidden = true;
      $("results").hidden = false;
      $("filter").value = "all";
      sortBy = "tested";
      asc = true;
      setView(sheet.gl ? "Joined" : "Pattern");
      renderResults();
      await choose(
        data.choice || data.tested[0]?.source || data.rows[0].source,
      );
    } catch (e) {
      if (id !== token) return;
      $("status").textContent = "Unavailable";
      message("Could not open this run", e.message);
      const b = document.createElement("button");
      b.textContent = "Reload study";
      b.onclick = () => load();
      $("issues").append(b);
    }
  }
  await refresh(body);
}
function renderResults() {
  const r = data,
    lim = r.cap;
  const tested = r.tested;
  $("decision").innerHTML =
    '<h2>Selection</h2><h3 class="' +
    (r.review ? "flag" : "pass") +
    '">' +
    (r.choice
      ? r.review
        ? "Review " + r.choice
        : r.choice + " · B limit met twice"
      : "No selection") +
    "</h3>" +
    (r.choice
      ? "<p>Lowest simulated A among the tested designs that met B on the primary wall.</p>"
      : "<p>" + r.status + ". No result released.</p>") +
    dl([
      ["B limit", fixed(lim, 5)],
      ["Primary shortlist", r.shortlist.join(", ") || "—"],
      ...(r.repeat
        ? [["B on alternate wall", fixed(r.repeat.B.value, 5)]]
        : []),
    ]) +
    (r.repeat && r.review
      ? '<p><strong class="flag">The alternate wall exceeded the B limit.</strong> The primary pick needs review.</p>'
      : "");
  $("rim").innerHTML =
    "<h2>VSD estimate · Training study " +
    study +
    '</h2><canvas hidden id="rimPreview" width="448" height="220"></canvas><p id="previewInfo">Loading Slicer MRI…</p>' +
    dl([
      ["Estimated area", fixed(r.area, 1) + " mm²"],
      [
        "Largest center shift",
        fixed(Math.max(...r.scenarios.map((x) => x.centroid_shift_mm)), 2) +
          " mm",
      ],
    ]) +
    '<p>Final network checked with random weights. Its contours are withheld.</p><button id="see">Inspect MRI &amp; VSD</button>';
  $("see").onclick = () => openPage("mri");
  previewMRI(token);
  $("tests").replaceChildren();
  for (const t of tested) {
    const tr = document.createElement("tr");
    tr.dataset.id = t.source;
    const ok = t.B.value <= lim;
    tr.innerHTML =
      "<td><button>" +
      t.source +
      "</button></td>" +
      [t.before[0], t.A.value, t.before[1], t.B.value]
        .map((v, i) => "<td>" + fixed(v, i < 2 ? 2 : 4) + "</td>")
        .join("") +
      '<td class="' +
      (ok ? "pass" : "flag") +
      '">' +
      (ok ? "Met" : "Over") +
      "</td>";
    tr.onclick = () => {
      if (!visibleRows().some((x) => x.source === t.source))
        $("filter").value = "all";
      choose(t.source);
    };
    $("tests").append(tr);
  }
}
function visibleRows() {
  const f = $("filter").value;
  const tested = data.tested.map((t) => t.source);
  const order = (r) =>
    sortBy === "id"
      ? r.source
      : sortBy === "tested"
        ? tested.includes(r.source)
          ? tested.indexOf(r.source)
          : 100
        : r.prediction[sortBy === "A" ? 0 : 1];
  return data.rows
    .filter(
      (r) =>
        f === "all" ||
        (f === "tested"
          ? tested.includes(r.source)
          : data.order?.includes(r.source)),
    )
    .sort(
      (a, b) =>
        (asc ? 1 : -1) *
        (order(a) > order(b) ? 1 : order(a) < order(b) ? -1 : 0),
    );
}
function list() {
  const rows = visibleRows();
  $("total").textContent = rows.length + " of " + data.rows.length + " designs";
  $("pool").replaceChildren();
  for (const r of rows) {
    const id = r.source,
      b = document.createElement("button");
    const mark =
      data.choice === id
        ? "★"
        : data.tested.some((t) => t.source === id)
          ? "●"
          : "";
    b.innerHTML =
      "<span>" +
      id +
      " <i>" +
      mark +
      "</i></span><span>" +
      fixed(r.prediction[0], 2) +
      "</span><span>" +
      fixed(r.prediction[1], 4) +
      "</span>";
    b.className = id === selected ? "on" : "";
    b.setAttribute("aria-pressed", String(id === selected));
    b.onclick = () => {
      choose(id);
      if (innerWidth <= 910) $("middle").scrollIntoView();
    };
    $("pool").append(b);
  }
  if (!rows.length) $("pool").textContent = "No matching designs";
  for (const tr of $("tests").children)
    tr.classList.toggle("selected", tr.dataset.id === selected);
  for (const [name, id] of [
    ["ID", "id"],
    ["A", "A"],
    ["B", "B"],
  ])
    $("sort" + (name === "ID" ? "Id" : name)).textContent =
      name + (id === sortBy ? (asc ? " ↑" : " ↓") : "");
}
$("filter").onchange = () => {
  const first = visibleRows()[0];
  if (first && !visibleRows().some((r) => r.source === selected))
    choose(first.source);
  else list();
};
for (const [b, s] of [
  ["sortId", "id"],
  ["sortA", "A"],
  ["sortB", "B"],
])
  $(b).onclick = () => {
    asc = sortBy === s ? !asc : true;
    sortBy = s;
    list();
  };
async function choose(id) {
  const serial = ++selection;
  selected = id;
  patch = null;
  sheet.clear();
  $("saveMesh").disabled = $("saveFlat").disabled = true;
  $("tag").textContent = "Loading " + id + "…";
  list();
  const row = data.rows.find((x) => x.source === id),
    test = data.tested.find((x) => x.source === id);
  $("inspect").innerHTML =
    "<h2>" +
    id +
    " · Sheet checks</h2>" +
    dl([
      ["A bottleneck", fixed(row.areaA, 2)],
      ["B bottleneck", fixed(row.areaB, 2)],
      ["Peak distortion", fixed(row.K, 4)],
      ["Seam length error", fixed(100 * row.seam, 1) + "%"],
    ]) +
    "<p>Area in squared chamber units. Distortion and seam values use the fitted pattern.</p>";
  $("flow").innerHTML =
    "<h2>Pressure loss · " +
    id +
    "</h2>" +
    dl([
      ["Initial ML A", fixed(row.prediction[0])],
      ["Initial ML B", fixed(row.prediction[1], 5)],
    ]) +
    (test
      ? dl([
          ["Simulated A", fixed(test.A.value)],
          ["Simulated B", fixed(test.B.value, 5)],
        ]) +
        "<p>Viscous dissipation by section</p>" +
        ["A", "B"]
          .map((side) => {
            const p = test[side].profile,
              peak = Math.max(...p);
            return (
              '<div class="muted">' +
              side +
              " · Peak at section " +
              (1 + p.indexOf(peak)) +
              ' of 14</div><div class="bars ' +
              side.toLowerCase() +
              '">' +
              p
                .map(
                  (v, i) =>
                    '<i title="Section ' +
                    (i + 1) +
                    " · " +
                    fixed(v * 100, 1) +
                    '%" style="height:' +
                    Math.max(1, (100 * v) / peak) +
                    '%"></i>',
                )
                .join("") +
              "</div>"
            );
          })
          .join("") +
        "<p>ML values in the test table include updates from earlier simulations.</p>"
      : "<p>This design was scored by the network only.</p>");
  try {
    const obj = cache.get(id) || (await read(resource(id)));
    if (serial !== selection) return;
    if (obj.source !== id) throw Error("Wrong design");
    cache.set(id, obj);
    patch = obj;
    sheet.load(wall, patch);
    $("saveMesh").disabled = $("saveFlat").disabled = false;
    caption();
  } catch (e) {
    if (serial === selection)
      $("tag").textContent = "Could not display " + id + " · " + e.message;
  }
}
function caption() {
  $("tag").textContent =
    selected +
    "  /  " +
    (sheet.mode === "Pattern"
      ? "Flattened perimeter · Research only"
      : sheet.mode === "Section"
        ? "Section through the local chamber"
        : "Local chamber · Drag to rotate");
}
function setView(view) {
  sheet.mode = view;
  for (const b of $("views").children) {
    b.classList.toggle("on", b.textContent === view);
    b.disabled = !sheet.gl && !["Section", "Pattern"].includes(b.textContent);
  }
  $("cut").hidden = view !== "Section";
  $("key").hidden = ["Section", "Pattern"].includes(view);
  $("alpha").disabled = ["Wall", "Pattern", "Section"].includes(view);
  if (selected) caption();
  sheet.draw();
}
$("views").onclick = (e) => {
  if (e.target.tagName === "BUTTON") setView(e.target.textContent);
};
$("slice").oninput = () => {
  $("distance").textContent = Math.round((100 * $("slice").value) / 112) + "%";
  sheet.draw();
};
$("alpha").oninput = (e) => {
  sheet.alpha = e.target.value / 100;
  sheet.draw();
};
$("reset").onclick = () => {
  sheet.alpha = 0.84;
  $("alpha").value = 84;
  sheet.reset();
};
function save(name, mime, body) {
  const a = document.createElement("a"),
    url = URL.createObjectURL(new Blob([body], { type: mime }));
  a.href = url;
  a.download = "Study-" + study + "-" + name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 10000);
}
$("saveMesh").onclick = () => {
  if (!patch) return;
  save(
    selected + ".obj",
    "text/plain",
    "# Research patch only. Normalized chamber units. No anatomical registration.\n# Adapted from Pace et al. HVSMR-2.0 CC BY 4.0 doi:10.6084/m9.figshare.c.7074755.v2\n" +
      patch.points.map((v) => "v " + v.join(" ")).join("\n") +
      "\n" +
      patch.faces.map((f) => "f " + f.map((i) => i + 1).join(" ")).join("\n"),
  );
};
$("saveFlat").onclick = () => {
  if (!patch) return;
  const p = patch.flat,
    x = p.map((v) => v[0]),
    y = p.map((v) => v[1]),
    l = Math.min(...x),
    b = Math.min(...y);
  const box = [
    l - 0.5,
    b - 0.5,
    Math.max(...x) - l + 1,
    Math.max(...y) - b + 1,
  ].join(" ");
  save(
    selected + "-research.svg",
    "image/svg+xml",
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="' +
      box +
      '"><title>Research perimeter in normalized units only. Adapted from Pace et al. HVSMR-2.0 CC BY 4.0</title><polygon fill="none" stroke="#233547" stroke-width=".03" points="' +
      p.map((v) => v.join(",")).join(" ") +
      '"/></svg>',
  );
};
$("download").onclick = () =>
  save(
    "research.json",
    "application/json",
    JSON.stringify(
      {
        ...data,
        source:
          "Pace et al. HVSMR-2.0 (2024), CC BY 4.0, doi:10.6084/m9.figshare.c.7074755.v2. Derived contours, profiles and modeled repairs.",
      },
      null,
      2,
    ),
  );
load();

// Project the actual live RimNet coordinates back onto the corresponding Slicer reslice.
async function previewMRI(which) {
  const node = $("rimPreview"),
    label = $("previewInfo");
  try {
    const [s, raw] = await Promise.all([
      read("/api/slicer/" + study + "/study/0"),
      read(resource("rim")),
    ]);
    if (which !== token) return;
    const pred = raw.prediction;
    if (s.study !== study || pred.source_sha256 !== data.hash)
      throw Error("Scan mismatch");
    const pts = pred.loop_ras_mm.map((p) => p.map((v, i) => v - s.origin[i]));
    if (
      pts.some(
        (p) =>
          !s.rim.some((q) => Math.hypot(...p.map((v, i) => v - q[i])) < 0.001),
      )
    )
      throw Error("Reference mismatch");
    const response = await fetch("/api/slicer/" + study + "/volume");
    if (!response.ok) throw Error("MRI unavailable");
    const [nx, ny, nz] = s.shape;
    const v = new Float32Array(await response.arrayBuffer(), 0, nx * ny * nz);
    if (which !== token) return;
    const width = 448,
      height = 220,
      scale = Math.min(
        width / Math.max(s.span * 2.15, 34),
        height / Math.max(s.span * 1.48, 20),
      );
    const ctx = node.getContext("2d"),
      img = ctx.createImageData(width, height);
    const [u, y] = s.basis,
      [lo, hi] = s.window;
    const coord = (j, a, b) =>
      (s.start[j] +
        (u[j] * (a - width / 2)) / scale -
        (y[j] * (b - height / 2)) / scale) /
      s.spacing[j];
    for (let b = 0; b < height; b++)
      for (let a = 0; a < width; a++) {
        const i = coord(0, a, b),
          j = coord(1, a, b),
          k = coord(2, a, b);
        if (
          i < 0 ||
          j < 0 ||
          k < 0 ||
          i >= nx - 1 ||
          j >= ny - 1 ||
          k >= nz - 1
        )
          continue;
        const x = i % 1,
          t = j % 1,
          z = k % 1,
          o = Math.floor(i) + nx * (Math.floor(j) + ny * Math.floor(k));
        const row = (f) => v[f] * (1 - x) + v[f + 1] * x;
        const plane = (f) => row(f) * (1 - t) + row(f + nx) * t;
        const m =
            (((1 - z) * plane(o) + z * plane(o + nx * ny) - lo) * 255) /
            (hi - lo),
          index = (a + b * width) * 4;
        img.data[index] = img.data[index + 1] = img.data[index + 2] = m;
        img.data[index + 3] = 255;
      }
    ctx.putImageData(img, 0, 0);
    ctx.beginPath();
    const dot = (p, ax) =>
      p.reduce((a, b, i) => a + (b - s.start[i]) * ax[i], 0);
    pts.forEach((p) =>
      ctx.lineTo(width / 2 + dot(p, u) * scale, height / 2 - dot(p, y) * scale),
    );
    ctx.closePath();
    ctx.strokeStyle = "#ff64ac";
    ctx.lineWidth = 3;
    ctx.stroke();
    node.hidden = false;
    label.textContent =
      "Pink shows the live estimate on the MRI. The 23 outlines match the saved Slicer views.";
  } catch (e) {
    if (which === token)
      label.textContent = "MRI preview unavailable. " + e.message;
  }
}
