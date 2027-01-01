"use strict";
const Cases = (() => {
  const doc = document,
    by = (id) => doc.getElementById(id);
  const specs = [
    {
      slug: "patches",
      study: "hv34",
      nav: "Multi-patch",
      title: "One tunnel, three patches",
      kicker: "DORV  /  Remote VSD concept",
      intro:
        "Follow the curved patch from the defect toward the aorta. The three panels meet along two seams and form one passage.",
      detail:
        "HVSMR 034 · DORV with a VSD and prior Glenn. The remote position is hypothetical. Panel boundaries on candidate #7001 are illustrative.",
      parts: [
        ["Inlet patch", "VSD end", "#53d7bc", "Inlet"],
        ["Middle patch", "Follows the bend", "#ffb747", "Bend"],
        ["Outlet patch", "Aortic end", "#ff746d", "Outlet"],
        ["Seams", "Two panel junctions", "#ffedc1", ""],
      ],
      yaw: 0.11,
      pitch: -0.23,
      mid: [74, 60, 71],
      span: 68,
      radius: 28,
    },
    {
      slug: "outflows",
      study: "hv0",
      nav: "Dual outflow",
      title: "Two outflow paths",
      kicker: "DORV  /  Dual outflow",
      intro:
        "One baffle directs blood to the aorta. The blue route shows a path through the space left in the right ventricle toward the lungs.",
      detail:
        "HVSMR 000 · DORV with a VSD. Candidate #829 supplies the dividing patch. The blue route illustrates the existing passage. Only the red route uses a constructed tunnel.",
      parts: [
        ["Aortic route", "Left ventricle → aorta", "#ff6663", "To aorta"],
        [
          "Pulmonary route",
          "Right ventricle → pulmonary artery",
          "#66bcff",
          "To lungs",
        ],
        ["Baffle", "Divider over the aortic route", "#ffca65", "Divider"],
      ],
      yaw: -0.36,
      pitch: 0.07,
      mid: [61, 73, 83],
      span: 94,
      radius: 39,
    },
    {
      slug: "switch",
      study: "hv21",
      nav: "Double switch",
      title: "Four connected routes",
      kicker: "ccTGA  /  Senning–Rastelli concept",
      intro:
        "The atrial switch redirects blood returning from the body and lungs. A ventricular baffle leads to the aorta, and a separate conduit leads to the pulmonary artery.",
      detail:
        "HVSMR 021 · The record confirms an atrial switch and Rastelli repair. It does not confirm ccTGA or the Senning technique. Paths illustrate that repair concept over postoperative MRI anatomy.",
      parts: [
        [
          "Systemic venous return",
          "Body → right ventricle",
          "#55d9da",
          "From body",
        ],
        [
          "Pulmonary venous return",
          "Lungs → left ventricle",
          "#ffa56b",
          "From lungs",
        ],
        [
          "Ventricular baffle route",
          "Left ventricle → aorta",
          "#ff5f72",
          "To aorta",
        ],
        [
          "External conduit",
          "Right ventricle → pulmonary artery",
          "#669dff",
          "To lungs",
        ],
      ],
      yaw: 0.34,
      pitch: 0.13,
      mid: [61, 62, 83],
      span: 129,
      radius: 52,
    },
  ];
  let panel,
    renderer,
    which = -1,
    version = 0,
    caseMeta,
    cam,
    mode,
    active = [],
    groups = [],
    pins = [],
    spread = false,
    moving = false,
    frame,
    drag,
    playing = false,
    prev = 0,
    source = null,
    prior = "";
  const plus = (a, b, w = 1) => a.map((x, i) => x + w * b[i]),
    minus = (a, b) => plus(a, b, -1);
  const dot = (x, y) => x.reduce((z, v, i) => z + v * y[i], 0);
  const color = (h) =>
    h
      .slice(1)
      .match(/../g)
      .map((s) => parseInt(s, 16));
  const tab = () => specs[which];
  function init() {
    panel = doc.createElement("section");
    panel.id = "gallery";
    panel.setAttribute("aria-label", "3D repair examples");
    panel.innerHTML = `<header><div class="brand"><img width="27" height="27" src="${doc.querySelector(".brand img").src}" alt=""><span>Baffle Planner</span></div>
   <nav aria-label="Repair examples">${specs.map((s, k) => `<button data-scene="${k}"><small>0${k + 1}</small> ${s.nav}</button>`).join("")}</nav>
   <button id="back8">Planner ↗</button></header>
   <div id="split8"><div id="info8">
   <div><div class="eyebrow" id="kicker8"></div><h1 id="title8"></h1><p id="intro8"></p></div>
   <div><h2>Model layers <button id="all8">Show all</button></h2><div id="layers8"></div><div id="explode8"><button id="spread8">Separate patches</button></div></div>
   <div class="foot8"><b>Illustrative candidate · Research only</b><p id="detail8"></p><p>Path widths and seams are illustrative. The overlays do not measure flow or establish surgical feasibility.</p><p>Pace et al. · HVSMR-2.0 · <a href="https://doi.org/10.1038/s41597-024-03469-9" target="_blank" rel="noopener">Source</a> · <a href="https://creativecommons.org/licenses/by/4.0/" target="_blank" rel="noopener">CC BY 4.0</a></p></div>
   </div>
   <div id="view8"><canvas id="model8" tabindex="0" aria-label="Interactive 3D example. Drag or use arrow keys to rotate."></canvas><svg id="tags8" aria-hidden="true"></svg>
    <div id="toolbar8"><div id="mode8">${["Cutaway", "Transparent", "Isolate"].map((n, i) => `<button data-mode8="${i}">${n}</button>`).join("")}</div>
    <label><input type="checkbox" id="labels8" checked> Labels</label><button id="fit8">Whole heart</button></div>
    <div id="wait8" role="status"></div>
    <div id="bar8"><button id="auto8" aria-pressed="false">Rotate</button><button id="less8" aria-label="Zoom out">−</button><button id="more8" aria-label="Zoom in">+</button><button id="reset8">Reset view</button><span>Drag to rotate &nbsp;·&nbsp; Scroll to zoom</span></div>
   </div></div>`;
    panel.hidden = true;
    doc.body.append(panel);
    const cv = by("model8");
    renderer = new Heart(cv);
    panel
      .querySelectorAll("[data-scene]")
      .forEach((b) => (b.onclick = () => show(+b.dataset.scene)));
    panel.querySelectorAll("[data-mode8]").forEach(
      (b) =>
        (b.onclick = () => {
          mode = +b.dataset.mode8;
          refresh8();
        }),
    );
    by("back8").onclick = hide;
    by("labels8").onchange = refresh8;
    by("spread8").onclick = () => {
      if (!source) return;
      spread = !spread;
      make();
      loadParts();
      mode = spread ? 2 : 0;
      refresh8();
    };
    by("fit8").onclick = () => {
      cam.full = !cam.full;
      cam.mag = 1;
      refresh8();
    };
    by("less8").onclick = () => zoom(0.82);
    by("more8").onclick = () => zoom(1.22);
    by("reset8").onclick = () => {
      stop();
      reset();
      refresh8();
    };
    by("auto8").onclick = () => {
      if (playing) stop();
      else {
        playing = true;
        prev = 0;
        by("auto8").textContent = "Pause";
        by("auto8").setAttribute("aria-pressed", "true");
        refresh8();
      }
    };
    by("all8").onclick = () => {
      active.fill(true);
      syncLayers();
    };
    cv.onpointerdown = (e) => {
      stop();
      cv.setPointerCapture(e.pointerId);
      drag = [e.clientX, e.clientY];
      moving = true;
    };
    cv.onpointermove = (e) => {
      if (!drag) return;
      cam.yaw += (e.clientX - drag[0]) * 0.009;
      cam.pitch = cl(cam.pitch + (e.clientY - drag[1]) * 0.009, -1.55, 1.55);
      drag = [e.clientX, e.clientY];
      refresh8();
    };
    cv.onlostpointercapture = () => {
      drag = null;
      moving = false;
      refresh8();
    };
    cv.onwheel = (e) => {
      e.preventDefault();
      zoom(Math.exp(-e.deltaY * 0.0017));
    };
    cv.ondblclick = by("reset8").onclick;
    cv.onkeydown = (e) => {
      if (e.key.startsWith("Arrow")) {
        e.preventDefault();
        cam.yaw += 0.15 * ((e.key === "ArrowRight") - (e.key === "ArrowLeft"));
        cam.pitch = cl(
          cam.pitch + 0.15 * ((e.key === "ArrowDown") - (e.key === "ArrowUp")),
          -1.55,
          1.55,
        );
        refresh8();
      }
    };
    addEventListener("keydown", (e) => {
      if (!panel.hidden && e.key === "Escape") hide();
    });
    new ResizeObserver(refresh8).observe(cv);
  }
  function stop() {
    playing = false;
    by("auto8").textContent = "Rotate";
    by("auto8").setAttribute("aria-pressed", "false");
  }
  function zoom(s) {
    cam.mag = cl(cam.mag * s, 0.32, 4.5);
    refresh8();
  }
  function reset() {
    cam = {
      yaw: tab().yaw,
      pitch: tab().pitch,
      mag: 1,
      dx: 0,
      dy: 0,
      full: false,
    };
  }
  function syncLayers() {
    by("layers8")
      .querySelectorAll("input")
      .forEach((b, i) => (b.checked = active[i]));
    by("layers8")
      .querySelectorAll("button")
      .forEach(
        (b, i) =>
          (b.textContent =
            active[i] && active.filter(Boolean).length === 1 ? "All" : "Solo"),
      );
    loadParts();
    refresh8();
  }
  async function anatomy(key) {
    if (key === "hv21") {
      const m = CasePaths.meta,
        n = m.shape.reduce((a, b) => a * b),
        raw = Uint8Array.from(atob(CasePaths.anatomy), (c) => c.charCodeAt(0));
      const buf = await new Response(
        new Blob([raw]).stream().pipeThrough(new DecompressionStream("gzip")),
      ).arrayBuffer();
      const bytes = buf.byteLength - n * 2;
      return {
        m: { ...m, known: false, cardiac: true },
        data: {
          geometry: buf.slice(0, bytes),
          occupancy: new Uint8Array(buf, bytes, n),
          signal: new Uint8Array(buf, bytes + n, n),
        },
      };
    }
    const q = "/" + key + "/";
    const [m, raw, geo, wall, cat] = await Promise.all(
      ["info", "pixels", "mesh", "wall", "patches"].map((k) =>
        request(q + k, !["info", "patches"].includes(k)),
      ),
    );
    const n = m.shape.reduce((a, b) => a * b),
      mask = new Uint8Array(raw, n * 4),
      vol = new Float32Array(raw, 0, n);
    const bytes = wall.byteLength - n,
      all = new Uint8Array(geo.byteLength + bytes);
    all.set(new Uint8Array(geo));
    all.set(new Uint8Array(wall, 0, bytes), geo.byteLength);
    const [lo, hi] = m.window,
      signal = new Uint8Array(n);
    for (let j = 0; j < n; j++)
      signal[j] = cl((255 * (vol[j] - lo)) / (hi - lo), 0, 255);
    const it = cat.items.find((x) => x.id === (key === "hv34" ? 7001 : 829));
    return {
      m,
      data: {
        geometry: all.buffer,
        occupancy: new Uint8Array(wall, bytes, n),
        signal,
      },
      d: Shape4.design(cat, it, [100, 100, 0, 0], m, mask),
    };
  }
  async function show(k = 0) {
    if (!panel) init();
    if (panel.hidden) prior = location.hash;
    if (panel.hidden && !specs.some((s) => "#" + s.slug === location.hash))
      prior = location.hash || "#complex";
    const id = ++version,
      s = specs[k];
    which = k;
    panel.hidden = false;
    by("app").inert = true;
    by("info8").scrollTop = 0;
    if (location.hash !== "#" + s.slug)
      history.replaceState(null, "", "#" + s.slug);
    doc.title = s.nav + " | Baffle Planner";
    stop();
    reset();
    mode = k === 2 ? 1 : 0;
    spread = false;
    source = null;
    active = s.parts.map(() => true);
    by("kicker8").textContent = s.kicker;
    by("title8").textContent = s.title;
    by("intro8").textContent = s.intro;
    by("detail8").textContent = s.detail;
    panel
      .querySelectorAll("[data-scene]")
      .forEach((b, i) => b.setAttribute("aria-pressed", String(i === k)));
    by("explode8").hidden = k !== 0;
    by("layers8").innerHTML = s.parts
      .map(
        ([n, d, c]) =>
          `<div><label style="--tint:${c}"><input type="checkbox" checked><div><b>${n}</b><span>${d}</span></div></label><button aria-label="Isolate ${n}">Solo</button></div>`,
      )
      .join("");
    by("layers8")
      .querySelectorAll("input")
      .forEach(
        (b, i) =>
          (b.onchange = () => {
            active[i] = b.checked;
            syncLayers();
          }),
      );
    by("layers8")
      .querySelectorAll("button")
      .forEach(
        (b, i) =>
          (b.onclick = () => {
            let restore = active[i] && active.filter(Boolean).length === 1;
            active = active.map((_, j) => restore || i === j);
            syncLayers();
          }),
      );
    by("model8").style.visibility = "hidden";
    by("tags8").innerHTML = "";
    by("wait8").textContent = "Loading MRI reconstruction…";
    try {
      const obj = await anatomy(s.study);
      if (id !== version) return;
      caseMeta = obj.m;
      renderer.load(obj.data, obj.m);
      source = obj.d || {};
      make();
      syncLayers();
      by("wait8").textContent = "";
      by("model8").style.visibility = "visible";
    } catch (e) {
      if (id === version)
        by("wait8").textContent = "Cannot load this example. " + e.message;
    }
  }
  function hide() {
    if (!panel || panel.hidden) return;
    ++version;
    stop();
    panel.hidden = true;
    by("app").inert = false;
    renderer.clear();
    source = null;
    if (specs.some((s) => "#" + s.slug === location.hash)) {
      const dest =
        prior && !specs.some((s) => "#" + s.slug === prior)
          ? prior
          : which === 1
            ? "#tunnels"
            : "#complex";
      history.replaceState(null, "", dest);
      if (!meta) openStudy(dest === "#tunnels" ? "hv0" : "hv34", dest);
      else {
        doc.title = meta.title + " | Baffle Planner";
        refresh();
      }
    }
  }
  function make() {
    const { mesh, tube } = Shape4;
    groups = tab().parts.map(() => []);
    pins = [];
    const add = (i, ...grids) => groups[i].push(...grids);
    function passage(i, path, at = 45) {
      const xyz = path.map((p) => p.slice(0, 3)),
        r = path.map((p) => p[3]);
      const rows = tube(xyz, r, 36);
      add(i, rows);
      for (const k of [0, rows.length - 1]) add(i, tube(rows[k], 0.26));
      pins[i] = xyz[at];
    }
    if (which === 0) {
      by("spread8").textContent = spread ? "Join patches" : "Separate patches";
      const d = source;
      const bounds = [0, 20, 40, 60];
      for (let k = 0; k < 3; k++) {
        const v = spread
          ? [
              [4, 0, -7],
              [0, 0, 0],
              [-4, 0, 7],
            ][k]
          : [0, 0, 0];
        const rows = d.skin
          .slice(bounds[k], bounds[k + 1] + 1)
          .map((row) => row.map((x) => plus(x, v)));
        add(
          k,
          rows,
          tube(
            rows.map((r) => r[0]),
            0.24,
          ),
          tube(
            rows.map((r) => r[30]),
            0.24,
          ),
        );
        pins[k] = rows[10][15];
        if (k === 0 || spread) add(k, tube(rows[0], 0.32));
        if (k === 2 || spread) add(k, tube(rows.at(-1), 0.32));
        for (const j of [0, 20])
          if ((j === 20 && k < 2) || (spread && j === 0 && k > 0)) {
            add(3, tube(rows[j], 0.32));
            for (let q = 2; q <= 28; q += 3)
              add(3, tube([rows[j][q], rows[j === 20 ? 19 : 1][q]], 0.21));
          }
      }
    } else if (which === 1) {
      const d = source;
      passage(0, CasePaths.dual[0], 36);
      const anchor = pins[0];
      passage(0, CasePaths.dual[1]);
      pins[0] = anchor;
      const conduit = d.skin.map((row) => {
        const floor = row
          .slice()
          .reverse()
          .map((_, j) => plus(row[30], minus(row[0], row[30]), j / 30));
        return [...row, ...floor.slice(1)];
      });
      add(
        0,
        conduit.map((row, i) =>
          row.map((p) => plus(d.spine[i], minus(p, d.spine[i]), 0.91)),
        ),
      );
      passage(1, CasePaths.dual[2], 61);
      add(
        2,
        d.skin,
        tube(
          d.skin.map((r) => r[0]),
          0.27,
        ),
        tube(
          d.skin.map((r) => r[30]),
          0.27,
        ),
      );
      pins[2] = d.skin[32][15];
    } else {
      const r = CasePaths.routes;
      passage(0, r[0]);
      passage(0, r[1], 24);
      passage(1, r[2], 33);
      passage(2, r[3], 62);
      passage(3, r[4], 49);
      const rings = tube(
        r[4].map((p) => p.slice(0, 3)),
        r[4].map((p) => p[3]),
        36,
      );
      for (const k of [28, 31, 62, 65]) add(3, tube(rings[k], 0.44));
    }
    groups = groups.map((g) => mesh(...g));
  }
  function loadParts() {
    if (!source) return;
    const layers = [],
      all = new Uint8Array(
        groups.reduce((s, g, i) => s + (active[i] ? g.byteLength : 0), 0),
      );
    let offset = 0;
    groups.forEach((g, i) => {
      if (active[i]) {
        layers.push({ id: i });
        all.set(new Uint8Array(g), offset);
        offset += g.byteLength;
      }
    });
    renderer.load(all.buffer, { layers }, true);
  }
  function refresh8() {
    if (panel && !panel.hidden && !frame) frame = requestAnimationFrame(draw);
  }
  function draw(t) {
    frame = 0;
    if (!source || panel.hidden) return;
    if (playing) {
      cam.yaw += prev ? Math.min(50, t - prev) * 0.00045 : 0;
      prev = t;
      refresh8();
    }
    panel
      .querySelectorAll("[data-mode8]")
      .forEach((b) =>
        b.setAttribute("aria-pressed", String(+b.dataset.mode8 === mode)),
      );
    by("fit8").textContent = cam.full ? "Focus repair" : "Whole heart";
    const s = tab(),
      target = cam.full ? renderer.center : s.mid,
      span = cam.full ? renderer.extent * 1.02 : s.span;
    const settings = {
      line: true,
      ring: true,
      colors: s.parts.map((row) => color(row[2])),
      mid: s.mid,
      target,
      span,
      radius: s.radius,
      through: mode !== 0,
      alpha: [1, 0.21, 0][mode],
    };
    renderer.draw(
      {
        display: "tissue",
        wall: true,
        visible: caseMeta.layers.map((x) => x.id),
        camera: cam,
        cut: -1,
        reveal: mode === 0,
      },
      caseMeta,
      rgb,
      moving,
      settings,
    );
    labels(target, span);
  }
  function labels(target, span) {
    const svg = by("tags8");
    if (!by("labels8").checked) {
      svg.innerHTML = "";
      return;
    }
    const W = svg.clientWidth,
      H = svg.clientHeight;
    const { yaw, pitch } = cam,
      a = Math.cos(yaw),
      b = Math.sin(yaw),
      f = Math.cos(pitch),
      g = Math.sin(pitch);
    const d = (Math.min(W, H) * 0.88 * cam.mag) / span;
    let placed = [[], []];
    pins.forEach((p, i) => {
      if (!p || !active[i]) return;
      const q = minus(p, target),
        x = W / 2 + d * dot(q, [-a, -b, 0]),
        y = H / 2 + d * dot(q, [-b * g, a * g, -f]);
      if (x < 0 || x > W || y < 0 || y > H) return;
      const side =
        which === 0
          ? +(i === 1)
          : which === 1
            ? +[0, 1].includes(i)
            : +(i >= 2);
      placed[side].push({ x, y, i });
    });
    let out = "";
    placed.forEach((items, right) => {
      items.sort((a, b) => a.y - b.y);
      items.forEach(({ x, y, i }, j) => {
        const k = tab().parts[i],
          end = right ? W * 0.95 : W * 0.05,
          dy = cl(
            (((j + 1) * H) / (items.length + 1)) * 0.55 + y * 0.45,
            76,
            H - 55,
          );
        const tip =
          end + (right ? -1 : 1) * k[3].length * (W < 620 ? 5.8 : 7.5);
        out += `<g class="tag8" fill="${k[2]}"><path d="M${x} ${y} L${tip} ${dy} H${end}" stroke="${k[2]}"/><circle cx="${x}" cy="${y}" r="3.6"/><text x="${end}" y="${dy - 6}" text-anchor="${right ? "end" : "start"}">${k[3]}</text></g>`;
      });
    });
    svg.innerHTML = out;
  }
  return {
    show,
    hide,
    get open() {
      return !!panel && !panel.hidden;
    },
  };
})();
