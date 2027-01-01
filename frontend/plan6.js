"use strict";
const Plan6 = (() => {
  let active = false,
    opening = false,
    renderer,
    view,
    zoom = false,
    mode,
    drag = null,
    raf = 0,
    plan,
    draft,
    saved,
    snap,
    expanded = false;
  const v = (x, n = 1) => Number(x).toFixed(n);
  const key = () => "baffle.review.v6." + meta.id;
  const memory = new Map();
  const metric = (name, value) =>
    `<div class="kv6"><span>${name}</span><b>${value}</b></div>`;
  function valid(s) {
    return (
      s &&
      s.study === meta.id &&
      Number.isInteger(s.selected) &&
      s.selected >= 0 &&
      Array.isArray(s.items) &&
      s.items.length <= 2 &&
      s.items[s.selected] &&
      s.items.every(
        (a) =>
          archiveData.items.some((t) => t.id === a.id) &&
          Number.isInteger(a.rank) &&
          a.rank >= 0 &&
          a.rank <= s.total &&
          Array.isArray(a.edit) &&
          a.edit.length === 4 &&
          a.edit.every(
            (x, i) =>
              Number.isFinite(x) && x >= knobs[i][1] && x <= knobs[i][2],
          ),
      ) &&
      Number.isInteger(s.total) &&
      s.total >= 0 &&
      s.total <= archiveData.items.length &&
      Number.isInteger(s.q) &&
      s.q >= 2 &&
      s.q <= 40 &&
      Number.isInteger(s.weight) &&
      s.weight >= 0 &&
      s.weight <= 100 &&
      typeof s.stamp === "string" &&
      /^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d UTC$/.test(s.stamp)
    );
  }
  function resolve(a) {
    const d = Shape4.design(
      archiveData,
      archiveData.items.find((t) => t.id === a.id),
      a.edit,
      meta,
      mask,
    );
    Shape4.pack(d);
    const m = Duct5.calculate(d.sections);
    return {
      ...a,
      d,
      bad: d.bad,
      loss: m.loss,
      peak: m.peak,
      volume: m.volume,
      area: m.area,
      curve: m.rows,
    };
  }
  function populate(s) {
    snap = s;
    const chosen = resolve(s.items[s.selected]),
      other = s.items[1 - s.selected];
    const code =
      meta.id.toUpperCase() +
      "-" +
      chosen.id +
      "-" +
      chosen.edit.join("_") +
      "-Q" +
      s.q;
    plan = {
      ...s,
      ...chosen,
      study: meta.title.replace(/·/g, "/"),
      flat: Geometry6.develop(chosen.d),
      other: other && resolve(other),
      code,
    };
    renderer.load(
      Shape4.render(plan.d, 30),
      { layers: archiveData.colors.map((c, id) => ({ id })) },
      true,
    );
    render();
  }
  function status() {
    const isSaved = saved === snap;
    el("saved6").hidden = !saved || saved === draft;
    el("saved6").textContent = isSaved
      ? "Return to selection"
      : "View saved #" + saved?.items[saved.selected].id;
    el("save6").disabled = isSaved;
    el("save6").textContent = isSaved
      ? "Plan saved"
      : saved
        ? "Replace saved plan"
        : "Save plan";
    el("status6").textContent = isSaved
      ? "Saved locally · " + snap.stamp.slice(11, 16) + " UTC"
      : "Preview · " + plan.q + " mL/s";
  }
  function save() {
    const id = key();
    try {
      localStorage.setItem(id, JSON.stringify(snap));
      memory.set(id, snap);
      saved = snap;
      status();
      say("Saved this study’s plan in this browser.");
    } catch {
      say("Local storage unavailable. Download the report to keep this plan.");
    }
  }
  function render() {
    status();
    const p = plan,
      d = p.d,
      f = p.flat;
    el("source6").innerHTML = snap.items
      .map(
        (a, i) =>
          `<button data-side="${i}" aria-pressed="${i === p.selected}">${i ? "B" : "A"} · #${a.id}</button>`,
      )
      .join("");
    el("summary6").innerHTML =
      `<div class="title6">Tunnel #${p.id}<small>${p.rank ? "Rank " + p.rank + " of " + p.total : "Outside filter"}</small></div>` +
      `<div class="sub6">${p.front ? "◆ Pareto frontier" : p.rank ? "Off frontier" : "Excluded by RV filter"} · ${p.q} mL/s assumed</div>` +
      metric("Pressure loss", v(p.loss * p.q, 3) + " mmHg") +
      metric("Peak speed", v(p.peak * p.q, 3) + " m/s") +
      metric("Enclosed volume", v(p.volume, 2) + " mL") +
      metric("Minimum area", v(p.area) + " mm²") +
      `<div class="small6">Rank weights · ${100 - p.weight}% loss / ${p.weight}% volume${p.clean ? " · zero flags only" : ""}</div>`;
    el("dims6").innerHTML =
      metric("Path length", v(d.arc) + " mm") +
      metric("Peak span", v(d.width) + " mm") +
      metric("Peak rise", v(d.height) + " mm") +
      metric("Patch area", v(d.area) + " mm²") +
      `<div class="small6">Width ${p.edit[0]}% · height ${p.edit[1]}%<br>Side ${p.edit[2]} mm · depth ${p.edit[3]} mm</div>`;
    el("flags6").textContent = p.bad + " / 1,519";
    el("check6").innerHTML =
      `<div class="track6">${d.sections.map((r, i) => `<i style="background:${i < 6 || i > 54 ? "#434852" : r.count ? "#ff776e" : "#5193bb"}"></i>`).join("")}</div><div class="ends6"><span>VSD</span><span>Aorta</span></div>
  <p>${p.bad ? "Samples outside the RV label in " + d.badRows.length + " of 49 checked sections." : "All sampled points in the middle 80% lie inside the RV label."} Attachment and clearance remain unverified.</p>`;
    el("error6").innerHTML =
      metric("Flat bounds", v(f.length) + " × " + v(f.width) + " mm") +
      metric("Edge change · mean", v(f.avg, 2) + "%") +
      metric("Largest change", v(f.max, 2) + "%");
    el("flat6").innerHTML = template(f, false);
    el("large6").innerHTML = template(f, true);
    el("key6").innerHTML =
      `<b>#${p.id}</b>${p.other ? "<span>#" + p.other.id + "</span>" : ""}`;
    chart();
    request();
  }
  function template(f, big) {
    const k = Math.min(236 / f.length, 113 / f.width),
      cx = 160,
      cy = 94;
    const pt = ([x, y]) =>
      `${v(cx + (x - f.length / 2) * k, 3)},${v(cy + y * k, 3)}`;
    const path = (pts, color, w = 1, dash = "") =>
      `<polyline points="${pts.map(pt).join(" ")}" fill="none" stroke="${color}" stroke-width="${w}" stroke-dasharray="${dash}"/>`;
    return `<svg viewBox="0 0 320 200" role="img" aria-label="Approximate flat patch, VSD end on left and aorta on right" xmlns="http://www.w3.org/2000/svg">
   <g font-size="${big ? 8 : 11}" text-anchor="middle" fill="#b6c9dc">
   <path d="M42 26 H278 M42 22 v9 M278 22 v9" fill="none" stroke="#708091"/>
   <text x="160" y="18">${v(f.length, 2)} mm</text>
   <polygon points="${f.outline.map(pt).join(" ")}" fill="#22445c" stroke="#c1e4f9" stroke-width="1.3"/>
   ${f.rows
     .filter((_, i) => i % (big ? 2 : 5) === 0)
     .map((r) => path(r.pts, "#537792", 0.6))
     .join("")}
   ${[5, 10, 20, 25]
     .map((j) =>
       path(
         f.rows.map((r) => r.pts[j]),
         "#537792",
         0.6,
       ),
     )
     .join("")}
   ${path(
     f.rows.map((r) => r.pts[15]),
     "#e1f6ff",
     1,
     "4 3",
   )}
   ${path(f.rows[0].pts, "#ffb074", 2.6)}${path(f.rows.at(-1).pts, "#7be2e7", 2.6)}
   <text x="57" y="174" fill="#ffb074">VSD end</text><text x="258" y="174" fill="#7be2e7">Aortic end</text>
   <text x="160" y="192" fill="#a1b2c6">Preview · enlarged</text>
   </g></svg>`;
  }
  function chart() {
    const all = [plan, plan.other].filter(Boolean),
      peak = Math.max(...all.map((p) => p.loss));
    el("chart6").innerHTML =
      `<svg viewBox="0 0 520 117" preserveAspectRatio="none" role="img" aria-label="Pressure from inlet to outlet in mmHg">
   ${[0, 0.5, 1].map((r) => `<path d="M59 ${13 + r * 76} H506" stroke="#34404c"/><text x="50" y="${17 + r * 76}" text-anchor="end">${v((1 - r) * plan.q * peak, 3)}</text>`).join("")}
   ${all.map((p, i) => `<polyline points="${p.curve.map((r) => `${59 + (447 * r.arc) / p.d.arc},${89 - (76 * r.pressure) / peak}`).join(" ")}" fill="none" stroke="${i ? "#77d6ff" : "#ffc46e"}" stroke-width="2" stroke-dasharray="${i ? "5 3" : ""}"/>`).join("")}
   <text x="58" y="108">Inlet</text><text x="284" text-anchor="middle" y="108">Relative distance · mmHg</text><text x="505" y="108" text-anchor="end">Outlet</text></svg>`;
  }
  function draw(moving = false) {
    const d = plan.d,
      a = archiveData,
      mid = d.spine[30],
      only = mode === "patch";
    const display = mode === "volume" ? "volume" : "planning";
    const setting = {
      mid,
      target: zoom || only ? mid : renderer.center,
      span: zoom || only ? d.arc * 1.48 : renderer.extent * 1.03,
      radius: (a.length * el("radius65").value) / 100,
      line: false,
      ring: false,
      through: only || el("cover65").getAttribute("aria-pressed") === "true",
      alpha: only ? 0 : mode === "volume" ? 1 : +el("alpha65").value / 100,
      colors: a.colors,
    };
    renderer.draw(
      {
        ...state,
        engine65: state.engine65 === "classic" ? "classic" : "studio",
        cut: -1,
        camera: view,
        display,
        reveal: display === "volume",
        isolate: true,
        visible: only ? [] : meta.layers.map((l) => l.id),
      },
      meta,
      rgb,
      moving,
      setting,
    );
  }
  function request() {
    if (!raf)
      raf = requestAnimationFrame(() => {
        raf = 0;
        if (active) draw(!!drag);
      });
  }
  function setMode(m) {
    mode = m;
    view = { ...home(), yaw: 0.78, pitch: -0.18, mag: 1.07 };
    zoom = false;
    for (const b of el("views6").children) {
      b.hidden = b.dataset.mode === "volume" && !renderer.hasScan;
      b.setAttribute("aria-pressed", b.dataset.mode === mode);
    }
    el("visualPlan65").hidden = m === "patch";
    el("radiusLabel65").hidden = m !== "volume";
    el("alphaLabel65").hidden = m !== "planning";
    el("r65").value =
      v((archiveData.length * el("radius65").value) / 100) + " mm";
    el("focus6").hidden = m === "patch";
    el("focus6").textContent = "Zoom to patch";
    request();
  }
  function toggle(big) {
    expanded = big;
    el("large6").hidden = !big;
    el("expand6").textContent = big ? "Show heart ↙" : "Enlarge ↗";
    el("hint6").textContent = big
      ? "Preview only · print the actual-size PDF"
      : "Drag to rotate · scroll to zoom";
  }
  function close() {
    if (!active) return;
    active = false;
    drag = null;
    document.body.classList.remove("review6");
    el("plan6").hidden = true;
    el("planTab6").classList.remove("active");
    el("tunnels").classList.add("active");
    refresh();
  }
  function back() {
    close();
    Flow5.open();
  }
  async function open() {
    if (opening || active || loading || !meta?.known) return;
    opening = true;
    try {
      if (!Flow5.active) await Flow5.open();
      if (!Flow5.active) return;
      draft = {
        ...Flow5.selection(),
        study: meta.id,
        stamp: new Date().toISOString().slice(0, 19).replace("T", " ") + " UTC",
      };
      Flow5.close();
      if (!renderer) renderer = new Heart(el("heart6"));
      if (renderer.ref !== anatomyBuffer) {
        renderer.load(anatomyBuffer, meta);
        renderer.ref = anatomyBuffer;
      }
      saved = memory.get(key());
      try {
        saved = JSON.parse(localStorage.getItem(key()));
      } catch {}
      if (!valid(saved)) saved = null;
      el("study6").innerHTML = icon("open") + meta.title + icon("down");
      active = true;
      document.body.classList.add("review6");
      el("plan6").hidden = false;
      el("planTab6").classList.add("active");
      el("tunnels").classList.remove("active");
      toggle(false);
      setMode(renderer.hasScan ? "volume" : "planning");
      populate(draft);
    } catch (err) {
      close();
      say("Plan could not open. " + err.message);
      console.error(err);
    } finally {
      opening = false;
    }
  }
  function download(blob, name) {
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = name;
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(link.href), 60000);
  }
  function pdf(full) {
    let image = null;
    if (full) {
      draw();
      const c = renderer.canvas;
      const bin = atob(c.toDataURL("image/jpeg", 0.96).split(",")[1]);
      image = {
        w: c.width,
        h: c.height,
        bytes: Uint8Array.from(bin, (x) => x.charCodeAt(0)),
        mode:
          mode === "patch"
            ? "Patch only"
            : (mode === "volume" ? "MRI cutaway" : "Transparent labels") +
              (el("cover65").getAttribute("aria-pressed") === "true"
                ? " / overlay"
                : " / depth test"),
      };
    }
    download(
      Report6.create(plan, image),
      plan.code + (full ? "-review.pdf" : "-template.pdf"),
    );
  }
  async function heart() {
    const b = el("blood6"),
      id = meta.id;
    b.disabled = true;
    b.querySelector("b").textContent = "Building…";
    let worker, url;
    try {
      const script = `const stl=${Geometry6.stl.toString()};const make=${Geometry6.heart.toString()};onmessage=e=>{const bin=make(...e.data);postMessage(bin,[bin])}`;
      url = URL.createObjectURL(
        new Blob([script], { type: "text/javascript" }),
      );
      worker = new Worker(url);
      const buf = await new Promise((resolve, reject) => {
        worker.onmessage = (e) => resolve(e.data);
        worker.onerror = (e) =>
          reject(Error(e.message || "Unable to build the mesh."));
        worker.postMessage([mask, meta.shape, meta.spacing, id]);
      });
      download(
        new Blob([buf], { type: "model/stl" }),
        id + "-blood-pool-mm.stl",
      );
    } catch (e) {
      say("Heart STL unavailable. " + e.message);
    } finally {
      worker?.terminate();
      if (url) URL.revokeObjectURL(url);
      b.disabled = false;
      b.querySelector("b").textContent = "STL ↓";
    }
  }
  function connect() {
    el("radius65").oninput = (e) => {
      el("r65").value = v((archiveData.length * e.target.value) / 100) + " mm";
      request();
    };
    el("alpha65").oninput = (e) => {
      el("a65").value = e.target.value + "%";
      request();
    };
    action("cover65", () => {
      const b = el("cover65"),
        on = b.getAttribute("aria-pressed") !== "true";
      b.setAttribute("aria-pressed", on);
      b.textContent = on ? "Overlay on" : "Depth test";
      request();
    });
    action("planTab6", open);
    action("make6", open);
    action("study6", library);
    action("back6", back);
    action("expand6", () => toggle(!expanded));
    action("large6", () => toggle(false));
    for (const id of ["mpr", "anatomy", "tunnels", "analysisTab5"])
      el(id).addEventListener("click", close, true);
    action("save6", () => {
      if (!saved) {
        save();
        return;
      }
      dialog(
        "Replace saved plan?",
        `<p>Keep #${plan.id} as the saved review for ${meta.title}? This replaces the previous snapshot for this study. The candidate editor remains unchanged.</p>`,
        '<button class="primary" id="replace6">Replace snapshot</button>',
      );
      action("replace6", () => {
        el("modal").close();
        save();
      });
    });
    action("saved6", () => populate(snap === saved ? draft : saved));
    el("source6").onclick = (e) => {
      const b = e.target.closest("[data-side]");
      if (!b || +b.dataset.side === snap.selected) return;
      draft = {
        ...snap,
        selected: +b.dataset.side,
        stamp: new Date().toISOString().slice(0, 19).replace("T", " ") + " UTC",
      };
      current4 =
        draft.items[draft.selected].id === item4(shown[1]).id && dual ? 1 : 0;
      update4();
      populate(draft);
    };
    const c = el("heart6");
    c.onpointerdown = (e) => {
      if (!e.button) {
        c.setPointerCapture(e.pointerId);
        drag = [e.clientX, e.clientY, view.yaw, view.pitch];
      }
    };
    c.onpointermove = (e) => {
      if (drag) {
        view.yaw = drag[2] + (e.clientX - drag[0]) * 0.009;
        view.pitch = cl(drag[3] + (e.clientY - drag[1]) * 0.009, -1.56, 1.56);
        request();
      }
    };
    c.onlostpointercapture = c.onpointercancel = () => {
      drag = null;
      request();
    };
    c.onwheel = (e) => {
      e.preventDefault();
      view.mag = cl(view.mag * Math.exp(-0.002 * e.deltaY), 0.35, 6);
      request();
    };
    for (const b of el("views6").children)
      b.onclick = () => setMode(b.dataset.mode);
    action("reset6", () => setMode(mode));
    action("focus6", () => {
      zoom = !zoom;
      view.mag = 1;
      el("focus6").textContent = zoom ? "Whole heart" : "Zoom to patch";
      request();
    });
    action("pdf6", () => pdf(true));
    action("paper6", () => pdf(false));
    action("solid6", () =>
      download(
        new Blob([Geometry6.tunnel(plan.d, plan.code)], { type: "model/stl" }),
        plan.code + "-tunnel-mm.stl",
      ),
    );
    action("blood6", heart);
    action("method6", () =>
      dialog(
        "Model & export details",
        `
   <p><b>Research preview.</b> The selected synthetic profile uses estimated anchors. Overlay keeps the patch visible through tissue. Depth test allows anatomy to obscure it. Red regions mark samples outside the right ventricular mask over the middle 80%. Zero flags cannot establish surgical feasibility.</p>
   <p><b>Flow.</b> The simulation assumes a straight base under the arch, steady flow and constant viscosity. It estimates viscous pressure loss only. Enclosed volume does not measure pulmonary outflow clearance. Ranking combines normalized loss and volume within the eligible set.</p>
   <p><b>Flat patch.</b> A numerical fit reduces edge distortion across the 61-section grid. Bounds describe the flattened outline. Errors compare the flat and spatial lengths of mesh edges. Local distortion can be large. Use only for paper demonstrations.</p>
   <p><b>STL.</b> Import both files in millimetres at their original coordinates. The heart represents the largest connected blood pool with closed vessel ends. The tunnel solid closes the patch with a flat base and two end caps. Neither file represents a hollow implant. Inspect meshes for intersections before printing.</p>
   <p><b>Saving.</b> Each study has one local snapshot with its selection, comparison and ranking settings. Reopening it leaves the live editor unchanged. Export a PDF to keep a portable copy.</p>`,
      ),
    );
    new ResizeObserver(request).observe(c);
  }
  return {
    connect,
    open,
    close,
    back,
    get active() {
      return active;
    },
  };
})();
