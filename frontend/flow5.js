"use strict";
const Flow5 = (() => {
  const by = (id) => document.getElementById(id);
  const fmt = Charts5.fmt;
  let active = false,
    opening = false,
    study = null,
    all = [],
    ranked = [],
    models = [],
    designs = [],
    frames = [],
    cursor = null;
  let clock = 0,
    prev = 0,
    loop = 0,
    schedule = 0,
    drag5 = null;
  const s = {
    ids: [],
    active: 0,
    q: 15,
    pressure: false,
    at: 30,
    playing: !matchMedia("(prefers-reduced-motion: reduce)").matches,
  };
  const reset = () => Object.assign(s, { yaw: 0.39, pitch: 0.44, zoom: 1 });
  reset();
  const chosen = () => s.ids[s.active];
  function scan(i) {
    const item = item4(i);
    const d = Shape4.design(
      archiveData,
      item,
      edits4[i] || defaults4(),
      meta,
      mask,
    );
    const { volume, loss, peak, area } = Duct5.calculate(d.sections);
    return {
      i,
      id: item.id,
      volume,
      loss,
      peak,
      area,
      bad: d.bad,
      arc: d.arc,
      edit: (edits4[i] || []).join(","),
    };
  }
  function rank() {
    const wt = +by("weight5").value;
    by("priority5").textContent = `Loss ${100 - wt}%  ·  Volume ${wt}%`;
    ranked = Duct5.rank(
      all.filter((a) => !by("clean5").checked || a.bad === 0),
      wt / 100,
    );
    ranked.forEach((a, i) => (a.rank = i + 1));
    by("front5").textContent = ranked.filter((x) => x.front).length + " Pareto";
  }
  function table(reveal = false) {
    const q = by("query5").value.trim().replace(/^#/, "");
    const f = by("filter5").value;
    const rows = ranked.filter(
      (a) =>
        String(a.id).includes(q) &&
        (!f ||
          (f === "stars" && mark4.has(a.i)) ||
          (f === "front" && a.front) ||
          (f === "edited" && a.edit)),
    );
    by("count5").textContent = rows.length + " / " + all.length;
    const host = by("rows5"),
      scroll = host.scrollTop;
    host.innerHTML =
      rows
        .map(
          (a) =>
            `<button class="list5 ${s.ids[0] === a.i ? "inA" : s.ids[1] === a.i ? "inB" : ""}" data-idx="${a.i}" aria-label="Load #${a.id} into ${s.active ? "B" : "A"}" title="Rank ${a.rank} · #${a.id}${a.front ? " · Pareto frontier" : ""}"><span>${a.rank}</span><b>${a.front ? '<i class="mint5">◆</i>' : ""}${a.id}${a.edit ? "*" : ""}</b><span>${fmt(a.loss * s.q)}</span><span>${fmt(a.volume)}</span><span class="${a.bad ? "warning5" : ""}">${a.bad}</span></button>`,
        )
        .join("") ||
      '<p class="help5">No matching designs. <button id="clear5">Reset filters</button></p>';
    host.scrollTop = scroll;
    if (reveal) {
      const btn = host.querySelector(`[data-idx="${chosen()}"]`);
      if (btn) {
        const h = host.getBoundingClientRect(),
          r = btn.getBoundingClientRect();
        if (r.top < h.top || r.bottom > h.bottom)
          host.scrollTop += r.top - h.top - h.height / 2;
      }
    }
  }
  function metrics() {
    const info = s.ids.map((i) => all[i]);
    const ranks = s.ids.map((i) => ranked.find((a) => a.i === i));
    by("choose5").innerHTML = s.ids
      .map(
        (i, j) =>
          `<button data-side="${j}" aria-pressed="${s.active === j}">${j ? "B" : "A"} · #${item4(i).id}${edits4[i] ? "*" : ""}</button>`,
      )
      .join("");
    by("star5").textContent = mark4.has(chosen()) ? "★" : "☆";
    by("star5").setAttribute("aria-pressed", mark4.has(chosen()));
    const row = (n, fn) =>
      `<div><span>${n}</span>${info.map((a, j) => `<b>${fn(a, j)}</b>`).join("")}</div>`;
    by("metrics5").innerHTML =
      row("Rank", (_, j) => (ranks[j] ? ranks[j].rank : "Out")) +
      row("Loss · mmHg", (a) => fmt(a.loss * s.q)) +
      row("Peak · m/s", (a) => fmt(a.peak * s.q)) +
      row("Volume · mL", (a) => fmt(a.volume)) +
      row("Min area · mm²", (a) => a.area.toFixed(1)) +
      row("RV flags", (a) =>
        a.bad ? `<em class="warning5">${a.bad}</em>` : "0",
      ) +
      `<small>${!ranks[s.active] ? "Excluded by RV filter" : ranks[s.active].front ? "◆ Pareto frontier" : "Off frontier"}${info.length > 1 ? " · B loss " + (info[1].loss > info[0].loss ? "+" : "") + ((info[1].loss / info[0].loss - 1) * 100).toFixed(1) + "% vs A" : ""}</small>`;
    by("msg5").textContent =
      s.ids.length > 1
        ? "Choose A or B, then select a design"
        : "Drag to rotate · scroll to zoom · select a chart point";
  }
  function renderSection() {
    const r = models[s.active].rows[s.at];
    by("at5").textContent =
      (s.active ? "B" : "A") + " · " + (s.at + 1) + " / 61";
    by("station5").value = s.at;
    const field = s.pressure ? "Pressure" : "Peak speed";
    const val =
      fmt(s.q * (s.pressure ? r.pressure : r.peak)) +
      (s.pressure ? " mmHg" : " m/s");
    by("sectionStats5").innerHTML =
      `<div><span>${field}</span><b>${val}</b></div><div><span>Area</span><b>${r.area.toFixed(1)} mm²</b></div><div><span>From inlet</span><b>${r.arc.toFixed(1)} mm</b></div>`;
    Field5.heat(by("section5"), r, s.q, s.max, s.pressure);
    if (cursor) cursor(s.at);
  }
  function draw() {
    if (!active) return;
    s.linkScale = null;
    const build = (d, i) =>
      Field5.build(by("path5" + i), archiveData, d, models[i], s);
    frames = designs.map(build);
    if (frames.length === 2) {
      s.linkScale = Math.min(...frames.map((f) => f.scale));
      if (s.linkScale > 0)
        frames = frames.map((f, i) =>
          f.scale > s.linkScale ? build(designs[i], i) : f,
        );
    }
    for (const f of frames) f(clock);
  }
  function requestDraw() {
    if (!schedule)
      schedule = requestAnimationFrame(() => {
        schedule = 0;
        draw();
      });
  }
  function tick(t) {
    loop = 0;
    if (!active || !s.playing) return;
    if (prev) clock += Math.min(100, t - prev) / 1000;
    prev = t;
    for (const frame of frames) frame(clock);
    loop = requestAnimationFrame(tick);
  }
  function play() {
    by("pause5").textContent = s.playing ? "Ⅱ  Pause" : "▶  Play";
    by("pause5").setAttribute(
      "aria-label",
      s.playing ? "Pause flow" : "Play flow",
    );
    if (s.playing && !loop) {
      prev = 0;
      loop = requestAnimationFrame(tick);
    } else if (!s.playing) {
      cancelAnimationFrame(loop);
      loop = 0;
    }
  }
  function charts() {
    Charts5.pareto(by("pareto5"), ranked, s, choose);
    by("profTitle5").innerHTML =
      (s.pressure ? "Pressure" : "Peak speed") +
      " along path <span>Inlet → Outlet</span>";
    cursor = Charts5.profile(by("profile5"), models, s, station5);
  }
  function render(reveal = false) {
    if (!active) return;
    s.max =
      Math.max(...models.map((a) => (s.pressure ? a.loss : a.peak))) * s.q;
    by("flowRate5").value = s.q + " mL/s";
    by("speed5").setAttribute("aria-pressed", !s.pressure);
    by("pressure5").setAttribute("aria-pressed", s.pressure);
    by("compare5").textContent =
      s.ids.length === 2 ? "Single view" : "Compare A / B";
    by("compare5").classList.toggle("on", s.ids.length === 2);
    by("scale5").innerHTML =
      (s.pressure ? "Pressure · mmHg" : "Velocity · m/s") +
      `<div><i style="background:linear-gradient(90deg,${Field5.ramps[+s.pressure].join(",")})"></i>${[0, 0.5, 1].map((p) => `<span>${+fmt(p * s.max)}</span>`).join("")}</div>`;
    by("viewport5").innerHTML = s.ids
      .map(
        (i, j) =>
          `<div class="field5"><canvas id="path5${j}" aria-label="3D flow through tunnel ${item4(i).id}"></canvas><div class="label5"><b>${j ? "B" : "A"} &nbsp;#${item4(i).id}${edits4[i] ? "*" : ""}</b>${s.pressure ? fmt(models[j].loss * s.q) + " mmHg loss" : fmt(models[j].peak * s.q) + " m/s peak"}</div></div>`,
      )
      .join("");
    table(reveal);
    metrics();
    charts();
    renderSection();
    requestDraw();
  }
  function load(reveal = true) {
    designs = s.ids.map((i) =>
      Shape4.design(
        archiveData,
        item4(i),
        edits4[i] || defaults4(),
        meta,
        mask,
      ),
    );
    models = designs.map((d) => Duct5.calculate(d.sections));
    render(reveal);
  }
  function station5(k) {
    if (k === s.at) return;
    s.at = k;
    renderSection();
    requestDraw();
  }
  function choose(i) {
    if (i === chosen()) return;
    if (s.ids.includes(i)) s.ids.reverse();
    else s.ids[s.active] = i;
    load();
  }
  function compare() {
    if (s.ids.length === 2) {
      s.ids = [s.ids[0]];
      s.active = 0;
    } else {
      const alt =
        ranked.find((a) => a.i !== chosen()) ||
        all.find((a) => a.i !== chosen());
      s.ids.push(alt.i);
      s.active = 1;
    }
    load();
  }
  function close() {
    if (!active) return;
    active = false;
    drag5 = null;
    cancelAnimationFrame(loop);
    loop = 0;
    frames = [];
    by("analysis5").hidden = true;
    by("analysisTab5").classList.remove("active");
    document.body.classList.remove("analysis5");
    if (!plans) return;
    station = s.at;
    shown[0] = s.ids[0];
    if (s.ids.length === 2) shown[1] = s.ids[1];
    else if (shown[1] === shown[0])
      shown[1] = all.find((a) => a.i !== shown[0]).i;
    current4 = s.active;
    baseline4 = false;
    designs4[0] = compute4(shown[0]);
    reload4(0);
    setCompare(s.ids.length === 2);
    by("tunnels").classList.add("active");
    sync();
  }
  async function open() {
    if (opening || active || !meta?.known || loading) return;
    opening = true;
    try {
      if (!plans) await enterPlans();
      if (!plans || !archiveData || !designs4[0]) return;
      const switched = study !== meta.id;
      if (switched) {
        study = meta.id;
        all = [];
        by("clean5").checked = false;
        by("weight5").value = 50;
        by("filter5").value = "";
        by("query5").value = "";
      }
      for (let i = 0; i < archiveData.items.length; i++) {
        if (!all[i] || all[i].edit !== (edits4[i] || []).join(","))
          all[i] = scan(i);
      }
      s.ids = dual && !baseline4 ? [...shown] : [shown[0]];
      if (baseline4)
        say(
          "Flow uses fitted design A. The pre-fit reference stays in the editor.",
        );
      s.active = s.ids.length === 1 ? 0 : current4;
      s.at = station;
      by("study5").innerHTML = icon("open") + meta.title + icon("down");
      by("analysis5").hidden = false;
      by("analysisTab5").classList.add("active");
      by("tunnels").classList.remove("active");
      document.body.classList.add("analysis5");
      active = true;
      reset();
      rank();
      load();
      play();
    } catch (e) {
      close();
      say("Could not open flow analysis. " + e.message);
      console.error(e);
    } finally {
      opening = false;
    }
  }
  function rerank() {
    rank();
    table();
    by("rows5").scrollTop = 0;
    metrics();
    Charts5.pareto(by("pareto5"), ranked, s, choose);
  }
  function saveCSV() {
    const header =
      "study,profile_id,edited,starred,width_pct,height_pct,side_mm,depth_mm,inflow_ml_s,loss_weight,volume_weight,zero_flags_only,rank,score,pareto,viscous_loss_mmHg,peak_m_s,envelope_ml,min_area_mm2,arc_mm,outside_samples,model";
    const w = Number(by("weight5").value) / 100;
    const lines = ranked.map((a) =>
      [
        meta.id,
        a.id,
        !!a.edit,
        mark4.has(a.i),
        ...(edits4[a.i] || defaults4()),
        s.q,
        1 - w,
        w,
        by("clean5").checked,
        a.rank,
        a.score,
        a.front,
        a.loss * s.q,
        a.peak * s.q,
        a.volume,
        a.area,
        a.arc,
        a.bad,
        "local_Stokes_flat_base_unvalidated",
      ].join(","),
    );
    if (!lines.length) {
      say("No eligible designs. Clear the RV filter.");
      return;
    }
    const url = URL.createObjectURL(
      new Blob([[header, ...lines].join("\r\n")], { type: "text/csv" }),
    );
    const a = document.createElement("a");
    a.href = url;
    a.download = meta.id + "-flow-ranking.csv";
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 3000);
    say(`Exported ${lines.length} eligible designs.`);
  }
  function connect() {
    action("analysisTab5", open);
    action("study5", library);
    action("pause5", () => {
      s.playing = !s.playing;
      play();
    });
    action("compare5", compare);
    action("editor5", () => {
      close();
      editor4(true);
      display45(camera.hasScan ? "volume" : "tissue");
    });
    action("export5", saveCSV);
    action("speed5", () => {
      s.pressure = false;
      render();
    });
    action("pressure5", () => {
      s.pressure = true;
      render();
    });
    action("home5", () => {
      reset();
      requestDraw();
    });
    action("star5", () => {
      const i = chosen();
      mark4.has(i) ? mark4.delete(i) : mark4.add(i);
      metrics();
      table();
      save4();
    });
    by("weight5").oninput = by("clean5").onchange = rerank;
    by("filter5").onchange = by("query5").oninput = () => {
      table();
      by("rows5").scrollTop = 0;
    };
    by("in5").oninput = (e) => {
      s.q = Number(e.target.value);
      render();
    };
    by("station5").oninput = (e) => station5(Number(e.target.value));
    by("choose5").onclick = (e) => {
      const b = e.target.closest("button");
      if (b) {
        s.active = +b.dataset.side;
        metrics();
        table(true);
        renderSection();
      }
    };
    by("rows5").onclick = (e) => {
      const b = e.target.closest("button");
      if (!b) return;
      if (b.id === "clear5") {
        by("filter5").value = "";
        by("query5").value = "";
        by("clean5").checked = false;
        rerank();
      } else choose(+b.dataset.idx);
    };
    const viewport = by("viewport5");
    viewport.onpointerdown = (e) => {
      if (e.button !== 0) return;
      viewport.setPointerCapture(e.pointerId);
      drag5 = [e.clientX, e.clientY, s.yaw, s.pitch];
    };
    viewport.onpointermove = (e) => {
      if (!drag5) return;
      s.yaw = drag5[2] + (e.clientX - drag5[0]) * 0.009;
      s.pitch = cl(drag5[3] + (e.clientY - drag5[1]) * 0.009, -1.53, 1.53);
      requestDraw();
    };
    viewport.onpointercancel = viewport.onlostpointercapture = () => {
      drag5 = null;
    };
    viewport.onwheel = (e) => {
      e.preventDefault();
      s.zoom = cl(s.zoom * Math.exp(-0.0019 * e.deltaY), 0.33, 4);
      requestDraw();
    };
    const observer = new ResizeObserver(() => {
      if (active) {
        charts();
        renderSection();
        requestDraw();
      }
    });
    observer.observe(by("mid5"));
    action("method5", () =>
      dialog(
        "Flow model and ranking",
        `
   <p><b>Research demonstration.</b> The MRI and RV mask are study data. The fitted patch profiles are synthetic and the endpoints are estimates. The flow rate is a user assumption. No measured blood flow or surgical outcomes enter the ranking.</p>
   <p><b>Flow.</b> Each arch is closed along its straight chord. At 61 sections a numerical model solves the fully developed, steady Stokes equation with no slip and constant viscosity of 3.5 mPa·s. It integrates the local viscous gradient along the centerline. Pressure is relative to zero at the outlet. The model omits pulsatility, curvature losses, separation, tissue motion and inertial effects. This is a reduced-order model, not full 3D CFD.</p>
   <p><b>Display.</b> The center plane and section use the color bar. The lines connect corresponding positions in adjacent sections. Tracers follow local axial speed at 1/40 real time. They illustrate forward flow only. Both views share the same color and spatial scales.</p>
   <p><b>Ranking.</b> Smaller viscous loss and smaller enclosed volume are preferred. Volume is an estimate of occupied space, not RVOT clearance. Each quantity is scaled from 0 to 1 within the eligible set. The slider weights these values. Lowest weighted sum ranks first. A Pareto design cannot improve on either objective without sacrificing the other.</p>
   <p><b>Flags.</b> Each flag is a sampled point outside the reference RV blood pool. They are displayed separately from the score. Zero flags cannot establish safety. The zero-flags option changes the ranking population. Search and bookmarks only change the list. CSV exports every eligible design. The linear model scales all losses equally with inflow, so the rank can stay unchanged.</p>`,
      ),
    );
  }
  function selection() {
    const items = s.ids.map((i) => {
      const r = ranked.find((x) => x.i === i);
      return {
        id: item4(i).id,
        edit: [...(edits4[i] || defaults4())],
        rank: r?.rank || 0,
        front: !!r?.front,
      };
    });
    return {
      items,
      selected: s.active,
      q: s.q,
      total: ranked.length,
      weight: +by("weight5").value,
      clean: by("clean5").checked,
    };
  }
  return {
    connect,
    open,
    close,
    selection,
    get active() {
      return active;
    },
  };
})();
