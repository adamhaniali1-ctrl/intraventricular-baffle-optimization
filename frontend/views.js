Object.assign(ic, {
  tube: "M3 16c4-9 10 0 13-13l5 2c-1 13-11 6-13 16zM3 16l5 5",
  cross: "M2 12h7m6 0h7M12 2v7m0 6v7M19 12a7 7 0 1 1-14 0 7 7 0 0 1 14 0",
  level: "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 3v18M16 5v14m3-11v8",
  zoom: "M16 16l5 5M18 10.5a7.5 7.5 0 1 0-15 0 7.5 7.5 0 0 0 15 0M7 10.5h7m-3.5-3.5v7",
  panel: "M3 4h18v16H3zM9 4v16",
  pan: "M12 2v20M2 12h20M9 5l3-3 3 3m-6 14 3 3 3-3M5 9l-3 3 3 3m14-6 3 3-3 3",
  fit: "M3 3h5m-5 0v5m18-5h-5m5 0v5M3 21h5m-5 0v-5m18 5h-5m5 0v-5M7 8h10v8H7z",
  shrink: "M3 8h5V3M16 3v5h5M3 16h5v5m8 0v-5h5",
  flow: "M2 6h4c5 0 5 6 10 6h6M2 11h3c5 0 5 6 10 6h7M2 16h3c4 0 4 5 9 5M9 2c4 0 4 5 9 5h4",
  star: "m12 2 3 6 7 1-5 5 1 7-6-3-6 3 1-7-5-5 7-1z",
  swap: "M3 8h17l-4-4m5 12H4l4 4",
  next: "m9 6 6 6-6 6",
  up: "m6 15 6-6 6 6",
  back: "m15 6-6 6 6 6",
  lock: "M5 10h14v11H5zM8 10V7a4 4 0 0 1 8 0v3",
  undo: "M9 4 3 10l6 6M4 10h11a6 6 0 0 1 0 12",
});
const $ = (id) => document.getElementById(id);
const names = ["Segmentation", "Anatomy", "Tunnels", "Flow analysis"];

const source = (n) => (["047", "132", "Ref"].includes(n) ? "CFD" : "ML");
const nameOf = (n) => (n === "Ref" ? "Reference" : "Design " + n);
const create = () => ({
  ...JSON.parse(JSON.stringify(defaults)),
  rail: innerWidth > 820,
  mode: "pan",
  focus: "",
  active: "B",
  camera: {},
  sort: 0,
  order: 1,
  collapsed: {},
  marked: 0,
});
let st;
const controls = [
  [214, 132],
  [246, 120],
  [281, 117],
  [325, 134],
  [340, 156],
];
const ok = (n, idx = 4) => examples[n][idx] >= st.limit;
const firsts = () => [
  ...new Set([st.sel, st.comp, ...st.saved, "Ref", ...all]),
];
function shape(icon) {
  return icon
    ? `<svg aria-hidden="true" class="ico ${icon}" viewBox="0 0 24 24"><path d="${ic[icon]}"/></svg>`
    : "";
}
function btn(action, lbl, icon = "", cls = "", title = "", attr = "") {
  const label = title || lbl || action;
  return `<button type="button" data-act="${action}" class="${cls}" title="${label}" aria-label="${label}" ${attr}>${shape(icon)}${lbl ? `<span>${lbl}</span>` : ""}</button>`;
}
const toggle = (a, l, i, b, cls = "", tip = "") =>
  btn(a, l, i, cls + (b ? " on" : ""), tip, `aria-pressed="${b}"`);
const kv = (l, v, c = "") =>
  `<div class="row"><span>${l}</span><span class="val ${c}">${v}</span></div>`;
const hint = (l) => `<p class="hint">${l}</p>`;
const sec = (name, body) =>
  `<details data-sec="${name}" ${st.collapsed[name] ? "" : "open"}><summary>${shape("down")}${name}</summary><div class="section">${body}</div></details>`;
const range = (l, k, min, max, unit = "", step = 1) =>
  `<label class="range"><div class="row"><span>${l}</span><output>${st[k]}${unit}</output></div><input aria-label="${l}" type="range" min="${min}" max="${max}" step="${step}" value="${st[k]}" data-key="${k}" data-unit="${unit}" style="--pct:${(100 * (st[k] - min)) / (max - min)}%"></label>`;
const check = (l, k) =>
  `<label class="check"><input type="checkbox" data-key="${k}" ${st[k] ? "checked" : ""}>${l}</label>`;
const num = (l, k, min, max, step) =>
  `<label class="row"><span>${l}</span><input type="number" aria-label="${l}" value="${st[k]}" min="${min}" max="${max}" step="${step}" data-key="${k}"></label>`;
const notice = (l, icon = "warn", c = "warn") =>
  `<div class="prompt ${c}">${shape(icon)}${l}</div>`;
const logo = `<svg aria-hidden="true" viewBox="0 0 36 36" fill="none" stroke-width="2.4" stroke-linejoin="round" stroke-linecap="round"><path stroke="#f0f4fa" d="M11 31C0 22 2 7 13 6c6-1 6 4 7 8q0 4 4 5c6 2 7 6 4 10q-4 5-12 2"/><path stroke="#7bbaff" d="M7 25C4 17 9 12 12 12c4 0 1 11 9 12M15 26C9 22 20 2 25 4q5 2 6 11"/></svg>`;
function header() {
  const tool = (a, l, i, tip) =>
    toggle("mode:" + a, l, i, st.mode === a, "", tip);
  const sep = '<span class="sep"></span>';
  return `<header><div class="brand">${logo}<span>Baffle Planner</span></div><nav aria-label="Workspaces" class="stageTabs">${names.map((l, i) => btn("stage:" + i, l, ["scan", "cube", "tube", "flow"][i], st.p === i ? "active" : "", l + " (" + (i + 1) + ")", st.p === i ? 'aria-current="page"' : "")).join("")}</nav>
 <div class="utils"><a class="synth" href="/" style="color:#94c7ff">MRI viewer</a>${btn("project-save", "Saved", "check", "saveState", "Save case now", 'id="sync"')}${sep}${btn("reset", "", "reset", "", "Reset example")}${btn("help", "", "help", "", "Help and keyboard shortcuts")}</div></header>
 <div class="tools"><div class="case">${btn("project-list", html(current.name), "open", "currentFile", "Open cases")}${btn("rail", "", "panel", "", "Show or hide inspector")}</div>
 ${tool("pan", "Pan", "pan", "Pan (P)")}${tool("zoom", "Zoom", "zoom", "Drag vertically to zoom (Z)")}${tool("level", "Window", "level", "Drag to adjust contrast and brightness (W)")}${sep}
 ${btn("out", "", "minus", "", "Zoom out")}<span id="zoom" class="zoom">100%</span>${btn("in", "", "plus", "", "Zoom in")}${btn("fit", "Fit", "fit", "", "Reset view (F)")}${sep}
 ${toggle("link", "Link views", "link", st.link, "", "Link pan and zoom between views (L)")}<span class="spacer"></span>
 ${st.focus ? btn("exitview", "Restore layout", "shrink") : btn(["edit", "measure", "manual", "report"][st.p], ["Edit contour", "Measurements", "Manual design", "Export report"][st.p], ["pen", "scan", "pen", "save"][st.p], "short")}
 </div>`;
}
function footer() {
  let desc =
    st.p === 0
      ? st.review
        ? "Rim reviewed"
        : "Superior rim awaiting review"
      : st.p === 1
        ? st.verified
          ? "Anatomy reviewed"
          : "Anatomy awaiting review"
        : st.p === 2
          ? st.saved.length + " saved designs"
          : "Illustrative results";
  return `<footer><span>DORV-014 · Synthetic demo</span><i class="line"></i><span>${desc}</span><i class="line remove-small"></i><span class="remove-small" id="toolhint">Scroll to zoom. Double-click a view to enlarge.</span><span class="rightnote">Demo only. No clinical use.</span></footer>`;
}
function rail(body, next) {
  return `<aside><div class="railbody">${body}</div><div class="railfoot">${next}</div></aside>`;
}
function forward(l) {
  return `<button type="button" data-act="next" class="primary block">${l}${shape(st.p === 3 ? "save" : "next")}</button>`;
}
function contour() {
  const fill = (d, c) =>
    `<path d="${d}" fill="${c}" stroke="${c}" stroke-width="1.35" fill-opacity="${st.opacity / 165}"/>`;
  return `<g id="axialOverlay">${st.mask[0] ? fill("M231 168Q229 146 220 141Q206 126 224 114Q242 107 255 84L275 59Q288 47 310 59Q337 68 337 100Q337 131 302 158Q276 183 252 181Z", "#ff8c81") : ""}
 ${st.mask[1] ? fill("M153 137Q139 117 157 82Q184 31 228 43Q263 42 261 77Q253 101 229 110Q205 122 219 139L179 139Q162 152 153 137Z", "#73b2ff") : ""}
 ${st.mask[2] ? '<path d="M230 169 Q240 183 258 181" stroke="#ffcb53" stroke-width="3" fill="none"/>' : ""}</g>`;
}
function guide(offsets, editable = false) {
  let pts = controls.map(([x, y], i) => [x, y + offsets[i]]);
  return `<g class="guide"><polyline points="${pts.map((p) => p.join(",")).join(" ")}" stroke="#7fd3ff" stroke-width="2.3" fill="none"/>${pts.map(([x, y], i) => `<circle cx="${x}" cy="${y}" r="${editable ? 5 : 3}" fill="#fff" stroke="#13629e" stroke-width="1.5"/>${editable ? `<circle class="anchor" cx="${x}" cy="${y}" r="12" data-i="${i}" fill="transparent"/>` : ""}`).join("")}</g>`;
}
function frame(artName, ov = "", className = "") {
  let [w, h] = geom[artName] || [210, 136],
    block = "";
  if (artName === "outer" || artName === "inner")
    block = '<path d="M0 ' + (h - 24) + 'h17v24H0z"/>';
  if (artName === "inner") block += '<path d="M369 476h36v36h-36z"/>';
  if (artName.startsWith("flow")) block = '<path d="M0 0h43v24H0z"/>';
  return `<svg class="${className}" viewBox="0 0 ${w} ${h}" xmlns="http://www.w3.org/2000/svg" aria-hidden="true"><image width="${w}" height="${h}" href="${art[artName]}" preserveAspectRatio="none"/>${block}${ov}</svg>`;
}
function vp(k, label, artName, sub = "", foot = "", ov = "", orient = "") {
  if (st.focus && k !== st.focus) return "";
  let selected = st.active === k;
  return `<section class="viewport ${artName} ${selected ? "selected" : ""} ${st.mode}tool" data-view="${k}" aria-label="${label}">
 <div class="plane">${frame(artName, ov)}</div>
 <div class="viewName"><span class="letter">${k}</span><b>${label}</b><span class="spacer"></span><span class="note">${sub}</span>${btn("expand:" + k, "", st.focus ? "shrink" : "expand", "", st.focus ? "Restore view" : "Enlarge " + label)}</div>
 ${orient ? `<span class="orient l">${orient[0]}</span><span class="orient r">${orient[1]}</span>` : ""}
 <div class="viewFoot">${foot}</div></section>`;
}
function workspace(cls, body) {
  return `<section class="workspace ${cls} ${st.focus ? "single" : ""}">${body}</section>`;
}
function mri() {
  const lines = ["Left ventricle", "Right ventricle", "VSD rim"]
    .map(
      (l, i) =>
        `<button data-act="mask:${i}" aria-pressed="${st.mask[i]}" class="layer ${st.mask[i] ? "" : "off"}" title="${st.mask[i] ? "Hide" : "Show"} ${l}"><i style="--swatch:${["#ff887e", "#75b2ff", "#ffcb53"][i]}"></i><span>${l}</span>${shape(st.mask[i] ? "eye" : "hide")}</button>`,
    )
    .join("");
  const detail =
    (!st.review
      ? '<path d="M312 111l29-39h60" fill="none" stroke="#ffd297" stroke-width="1.5"/><text x="346" y="63" fill="#ffcd7c" font-weight="bold" font-size="14" stroke="#131313" stroke-width="2.7" paint-order="stroke">Superior rim</text>'
      : "") + (st.edit.some(Boolean) ? guide(st.edit) : "");
  return [
    rail(
      sec(
        "Image series",
        `<div class="series">${frame("axial")}<div>Whole-heart MRI<br><span class="muted">3D volume</span></div></div>` +
          btn("case", "Study information…", "open", "control"),
      ) +
        sec(
          "Axial segmentation",
          lines +
            range("Mask opacity", "opacity", 0, 100, "%", 5) +
            btn("seg", "Segmentation details", "", "control"),
        ) +
        sec(
          "Rim review",
          (st.review
            ? notice("Contour reviewed", "check", "accent")
            : notice("Check superior rim")) +
            btn("edit", "Edit contour…", "pen", "control") +
            btn("expand:D", "Inspect detail", "expand", "control"),
        ),
      forward("Review anatomy"),
    ),
    workspace(
      "mri",
      vp("A", "Axial", "axial", "86 / 160", "<span>Original</span>", "", "RL") +
        vp(
          "B",
          "Axial",
          "axial",
          "86 / 160",
          "<span>Segmentation</span>",
          contour(),
          "RL",
        ) +
        vp(
          "C",
          "Oblique",
          "oblique",
          "42 / 96",
          "<span>Segmentation</span>",
          "",
          "AP",
        ) +
        vp(
          "D",
          "VSD rim",
          "detail",
          "Detail",
          `<span class="legend"><i style="--swatch:#ffcb53"></i>Rim</span>${st.edit.some(Boolean) ? '<span class="legend"><i style="--swatch:#7fd3ff"></i>Edited guide</span>' : ""}${btn("edit", "Edit", "pen")}`,
          detail,
        ),
    ),
  ];
}
function anatomy() {
  let mark =
    st.mark && st.marked === 0
      ? '<circle cx="178" cy="361" r="32" stroke="#ffc472" stroke-width="1.6" fill="none"/>'
      : "";
  const lands = ["VSD opening", "Aortic annulus", "Tricuspid attachments"]
    .map(
      (l, i) =>
        `<button class="landmark" data-act="mark:${i}"><span>${l}</span><strong>${["94 mm²", "13.1 mm", "Protected"][i]}</strong>${shape("next")}</button>`,
    )
    .join("");
  let body =
    sec(
      "Surface display",
      `<div class="layout">${["Both", "Exterior", "Cutaway"].map((l) => toggle("layout:" + l, l, "", st.layout === l, "", "Show " + l)).join("")}</div>` +
        range("Surface opacity", "wall", 10, 100, "%", 5) +
        check("Highlight VSD rim", "mark") +
        btn("surface", "Mesh details", "", "control"),
    ) +
    sec("Landmarks", lands + btn("edit", "Review rim…", "pen", "control")) +
    sec(
      "Anatomy review",
      (st.review
        ? notice("Contour reviewed", "check", "accent")
        : notice("Contour review due")) +
        btn(
          "approve",
          st.verified ? "Review complete" : "Check anatomy…",
          "check",
          "control",
        ),
    );
  return [
    rail(body, forward("Plan tunnels")),
    workspace(
      "anatomy " + (st.layout === "Both" ? "" : "solo"),
      (st.layout === "Cutaway"
        ? ""
        : vp(
            "A",
            "External anatomy",
            "outer",
            "Surface",
            "<span>Anterior view</span>",
          )) +
        (st.layout === "Exterior"
          ? ""
          : vp(
              "B",
              "Oblique cutaway",
              "inner",
              "Section",
              `<span class="legend"><i style="--swatch:#ffc04d"></i>VSD rim</span>${btn("edit", "Review", "pen")}`,
              mark,
            )),
    ),
  ];
}
function areaSetting() {
  return num("Min. RVOT area (mm²)", "limit", 75, 135, 5);
}
function designs() {
  let id = st.sel,
    d = examples[id],
    fav = st.saved.includes(id),
    arr = st.only ? st.saved : ids;
  const body =
    sec(
      "Tunnel generation",
      kv("Route", "VSD to aorta") +
        num("Designs requested", "gen", 50, 1000, 50) +
        check("Vary attachment line", "move") +
        check("Vary VSD rim", "variation") +
        btn("generate", "Review run settings…", "tune", "control"),
    ) +
    sec(
      "Screening limits",
      areaSetting() +
        kv("Valve attachments", "Protected") +
        btn("limits", "Inspect limits", "", "control"),
    ) +
    sec(
      "Manual design",
      btn(
        "manual",
        st.sketched ? "Open sketch…" : "Sketch patch…",
        "pen",
        "control",
      ) + (st.sketched ? hint("Sketch saved without measurements.") : ""),
    ) +
    sec(
      "Selection",
      btn(
        "save",
        fav ? "Remove bookmark" : "Bookmark design",
        "star",
        fav ? "on" : "control",
      ),
    );
  let details = [
    "Tunnel length",
    "Min. diameter",
    "Suture length",
    "Patch area",
    "Min. RVOT area",
  ]
    .map((l, i) =>
      kv(
        l,
        (i < 3 ? d[i].toFixed(1) : d[i]) + (i > 2 ? " mm²" : " mm"),
        i === 4 && !ok(id) ? "warn" : "",
      ),
    )
    .join("");
  let a = vp(
    "A",
    nameOf(id),
    id === "047" ? "full" : "t" + Number(id),
    id === "047" ? "Cutaway" : "Detail",
    `<span class="legend"><i style="--swatch:#eee3cd"></i>Suture line</span>${btn("save", fav ? "Bookmarked" : "Bookmark", "star", fav ? "on" : "")}`,
  );
  let b = vp(
    "B",
    id === "047" ? "Isolated patch" : "Compare with 047",
    id === "047" ? "patch" : "t47",
    "",
  );
  if (st.focus)
    return [rail(body, forward("Compare designs")), workspace("design", a + b)];
  const film = `<section class="gallery"><div class="bar"><strong>Designs</strong>${toggle("all", "All six", "", !st.only)}${toggle("saved", "Saved (" + st.saved.length + ")", "", st.only)}<span class="spacer"></span><span class="muted">Use [ and ] to browse</span>${btn("prev", "", "back", "", "Previous design")}${btn("nextid", "", "next", "", "Next design")}</div>${arr.length ? `<div class="film">${arr.map((n) => `<button data-act="choose:${n}" class="${n === id ? "current" : ""}" aria-label="Design ${n}" aria-pressed="${n === id}"><img src="${art["t" + Number(n)]}" alt=""><span class="caption">${n}${st.saved.includes(n) ? shape("star") : ""}${ok(n) ? "" : '<span class="warn">Below limit</span>'}</span></button>`).join("")}</div>` : '<div class="noitems">No saved designs. Select a design and choose Bookmark.</div>'}</section>`;
  return [
    rail(body, forward("Compare designs")),
    workspace(
      "design",
      a +
        `<div class="spec">${b}<div class="section">${details}${ok(id) ? notice("Meets area limit", "check", "plain") : notice("Below area limit")}</div></div>` +
        film,
    ),
  ];
}
function plot() {
  const X = (n) => 80 + (examples[n][5] - 1.6) * 312,
    Y = (v) => 176 - (v - 73) * 2.45;
  const order = all
    .filter((n) => ok(n))
    .sort((a, b) => examples[a][5] - examples[b][5]);
  let mx = 0,
    front = [];
  for (let n of order)
    if (examples[n][4] > mx) {
      mx = examples[n][4];
      front.push(n);
    }
  const g = [85, 100, 115, 130]
    .map(
      (q) =>
        `<path d="M77 ${Y(q)}h681" stroke="#43474c"/><text x="66" text-anchor="end" y="${Y(q) + 5}">${q}</text>`,
    )
    .join("");
  const marks = all
    .map(
      (n) =>
        `<g role="button" tabindex="0" aria-label="${nameOf(n)}" data-act="pick:${n}" transform="translate(${X(n)} ${Y(examples[n][4])})"><title>${nameOf(n)}, ${examples[n][5]} mmHg, ${examples[n][4]} mm²</title><circle r="${[st.sel, st.comp].includes(n) ? 7 : 5}" fill="${ok(n) ? "#83bcfa" : "#ffc073"}" stroke="${[st.sel, st.comp].includes(n) ? "#fff" : "#222"}" stroke-width="1.7"/><text x="${n === "047" || n === "049" || n === "132" ? -11 : 10}" text-anchor="${n === "047" || n === "049" || n === "132" ? "end" : "start"}" y="${n === "049" ? 14 : -6}" stroke="#1e2024" stroke-width="3" paint-order="stroke">${n}</text></g>`,
    )
    .join("");
  return `<svg id="plot" viewBox="0 0 1000 215" font-size="14" fill="#d1d7df">
 ${g}<path d="M77 13V177H758" stroke="#90979e" fill="none"/>
 <text transform="translate(22 100) rotate(-90)" text-anchor="middle">RVOT area (mm²)</text>
 ${[2, 2.5, 3, 3.5].map((n) => `<text x="${80 + (n - 1.6) * 312}" text-anchor="middle" y="195">${n}</text>`).join("")}
 <text x="412" y="212" text-anchor="middle">Pressure drop (mmHg)</text>
 <path d="M78 ${Y(st.limit)}H758" stroke="#ffa95a" stroke-dasharray="5 4"/>
 ${front.length > 1 ? `<polyline points="${front.map((n) => [X(n), Y(examples[n][4])].join(",")).join(" ")}" fill="none" stroke="#83bcfa" stroke-width="2"/>` : ""}${marks}
 <text x="792" y="46" fill="#fff" font-weight="700">Area limit ${st.limit} mm²</text>
 <path stroke="#83bcfa" stroke-width="2" d="M792 75h28"/><text x="830" y="80">Pareto frontier</text>
 <circle cx="805" cy="106" r="5" fill="#ffc073"/><text x="830" y="111">Below limit</text>
 <text x="792" y="152">Select a design to</text><text x="792" y="172">open it in view A.</text></svg>`;
}
function table() {
  const stress = st.tab === 2;
  let headings = stress
    ? [
        "Design",
        "Baseline (mm²)",
        "Perturbed (mm²)",
        "Change (mm²)",
        "Area check",
      ]
    : ["Design", "Source", "Drop (mmHg)", "RVOT area (mm²)", "Area check"];
  const row = (n) => {
    let d = examples[n];
    return stress
      ? [n, d[4], d[6], d[6] - d[4], ok(n, 6)]
      : [n, source(n), d[5], d[4], ok(n)];
  };
  let rows = firsts();
  if (st.sort) {
    let j = st.sort - 1;
    rows.sort(
      (a, b) =>
        st.order *
        (typeof row(a)[j] === "number"
          ? row(a)[j] - row(b)[j]
          : String(row(a)[j]).localeCompare(String(row(b)[j]), "en", {
              numeric: true,
            })),
    );
  }
  return `<table><thead><tr>${headings.map((l, i) => `<th class="${i > 0 && i < 4 && (i > 1 || stress) ? "n" : ""}">${btn("sort:" + i, l, st.sort === i + 1 ? (st.order === 1 ? "up" : "down") : "", "", "Sort by " + l)}</th>`).join("")}<th>View</th></tr></thead><tbody>${rows
    .map((n) => {
      let [id, a, b, c, pass] = row(n);
      return `<tr class="${id === st.sel ? "selected" : id === st.comp ? "second" : ""}"><td>${btn("pick:" + id, id, st.saved.includes(id) ? "star" : "", "", "Show " + nameOf(id) + " in A")}</td><td class="${stress ? "n" : ""}">${a}</td><td class="n">${stress ? b : b.toFixed(1)}</td><td class="n">${c}</td><td class="${pass ? "" : "warn"}">${pass ? "Pass" : "Below limit"}</td><td>${toggle("pick:" + n, "A", "", st.sel === n, "", "Show " + id + " in view A")} ${toggle("compare:" + n, "B", "", st.comp === n, "", "Show " + id + " in view B")}</td></tr>`;
    })
    .join("")}</tbody></table>`;
}
function flowPane(n, k) {
  const isFlow = st.flow && ["047", "132"].includes(n);
  const a = isFlow
    ? n === "047"
      ? "flow"
      : "flowb"
    : n === "047"
      ? "full"
      : ids.includes(n)
        ? "t" + Number(n)
        : "";
  const idx = st.tab === 2 ? 6 : 4,
    d = examples[n];
  let status = `<span class="${ok(n, idx) ? "" : "warn"}">${d[idx]} mm²${ok(n, idx) ? "" : " below limit"}</span>`;
  const footer = `${isFlow ? '<span class="keyscale"><i></i><span>0<b></b>1.5 m/s</span></span>' : "<span></span>"}<span class="chipline">${status}<b>${d[5].toFixed(1)} mmHg</b></span>`;
  if (!a) {
    if (st.focus && st.focus !== k) return "";
    return `<section class="viewport empty" data-view="${k}"><div class="viewName"><span>${k}</span><b>${nameOf(n)}</b></div><div class="noitems">${n === "132" ? "Enable the flow illustration to see this design." : "Reference measurements only. No image is available."}</div><div class="viewFoot">${footer}</div></section>`;
  }
  return vp(
    k,
    nameOf(n),
    a,
    isFlow ? "Velocity illustration" : "Geometry",
    footer,
  );
}
function analysisPage() {
  const total = all.filter((n) => ok(n, st.tab === 2 ? 6 : 4)).length;
  let railHtml =
    sec(
      "Comparison",
      `<label class="row">View A ${picker("sel")}</label><label class="row">View B ${picker("comp")}</label>` +
        btn("swap", "Swap views", "swap", "control") +
        check("Show flow where available", "flow"),
    ) +
    sec(
      "Area screening",
      areaSetting() +
        kv("Above or at limit", total + " of 8") +
        (total
          ? hint("RVOT is the right ventricular outflow tract.")
          : notice("No designs qualify.")),
    ) +
    sec(
      "Optimization",
      num("CFD run budget", "budget", 5, 100, 5) +
        check("Vary VSD rim", "variation") +
        btn("opt", "Study settings…", "tune", "control"),
    );
  const panel = `<div class="results"><div class="bar">${["Comparison", "Trade-offs", "Robustness"].map((l, i) => btn("tab:" + i, l, "", "tab " + (st.tab === i ? "current" : ""))).join("")}<div class="spacer"></div><span class="muted">Illustrative values</span>${btn("info", "", "info", "", "Result definitions")}</div><div class="tablebox">${st.tab === 1 ? plot() : table()}</div></div>`;
  return [
    rail(railHtml, forward("Export report")),
    workspace(
      "flow",
      flowPane(st.sel, "A") + flowPane(st.comp, "B") + (st.focus ? "" : panel),
    ),
  ];
}
function picker(k) {
  return `<select aria-label="${k === "sel" ? "Design A" : "Design B"}" data-key="${k}">${all.map((n) => `<option ${st[k] === n ? "selected" : ""} value="${n}">${nameOf(n)}</option>`).join("")}</select>`;
}
function draw(keep = false) {
  const oldFocus = document.activeElement?.dataset?.act;
  const scrollables = [
    ".film",
    ".tools",
    ".stageTabs",
    ".tablebox",
    ".workspace",
    ".railbody",
    ".spec",
    "aside",
  ];
  const savedScroll = keep
    ? scrollables.map((selector) => {
        let el = document.querySelector(selector);
        return [selector, el?.scrollLeft || 0, el?.scrollTop || 0];
      })
    : [];
  const [a, w] = [mri, anatomy, designs, analysisPage][st.p]();
  $("app").innerHTML =
    header() +
    `<main class="${st.rail && !st.focus ? "" : "wide"}">${st.rail && !st.focus ? a : ""}${w}</main>` +
    footer();
  for (let [selector, left, top] of savedScroll) {
    const el = document.querySelector(selector);
    if (el) {
      el.scrollLeft = left;
      el.scrollTop = top;
    }
  }
  if (st.p === 2) {
    const film = document.querySelector(".film"),
      cur = film?.querySelector(".current");
    if (cur && film.scrollWidth > film.clientWidth) {
      const f = film.getBoundingClientRect(),
        r = cur.getBoundingClientRect();
      if (r.left < f.left || r.right > f.right)
        film.scrollLeft += r.left - f.left - (f.width - r.width) / 2;
    }
  }
  if (keep && oldFocus)
    document
      .querySelector('#app [data-act="' + oldFocus + '"]')
      ?.focus({ preventScroll: true });
  if (!document.querySelector('[data-view="' + st.active + '"]'))
    st.active = document.querySelector("[data-view]")?.dataset?.view || "A";
  document.querySelectorAll("details").forEach(
    (el) =>
      (el.ontoggle = () => {
        if (el.isConnected) st.collapsed[el.dataset.sec] = !el.open;
      }),
  );
  applyCamera();
  queueSave();
}
