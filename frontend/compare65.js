"use strict";
const PDA65 = {
  id: "pda",
  detail65: true,
  title: "PDA · high-resolution CT",
  source: "SlicerHeart · CT reference",
  cta: true,
  known: false,
  shape: [288, 208, 132],
  spacing: [0.296875, 0.296875, 0.5],
  center: [143, 105, 65],
  layers: [],
  window: [-120, 880],
  minimum: -1024,
  maximum: 1896,
  resampled: false,
  affine: [
    [0.296875, 0, 0, 75.8515625 - 403 * 0.296875],
    [0, 0.296875, 0, 226.3515625 - 323 * 0.296875],
    [0, 0, 0.5, 915.8],
    [0, 0, 0, 1],
  ],
};
function support65(scan, threshold, focus) {
  const out = new Uint8Array(scan.length / 2),
    t = threshold / 100;
  for (let i = 0; i < out.length; i++) {
    const v = scan[i * 2],
      a = focus ? scan[i * 2 + 1] : 255;
    out[i] =
      a < 3
        ? 0
        : v <= t * 255 || a === 255
          ? v
          : Math.round(t * 255 + (v - t * 255) * Math.sqrt(a / 255));
  }
  return out;
}
const Compare65 = (() => {
  let engine,
    prev,
    solo,
    field,
    signature,
    cached,
    uploaded,
    benchGl,
    benchRay,
    token = 0;

  function kit() {
    if (!engine) engine = Kit65.create();
    return engine;
  }
  function change() {
    const v = el("engine65").value;
    state.engine65 = v;
    el("vtkHint65").hidden = v !== "vtk";
    el("shade65").hidden = v !== "vtk";
    refresh();
  }
  function setup(m) {
    const pick = el("target65");
    pick.innerHTML =
      '<option value="all">All visible tissue</option>' +
      (m.known
        ? '<option value="2,5">RV + aorta</option><option value="1,2,5,6">Ventricles + outlets</option>'
        : "");
    for (const l of m.layers) pick.add(new Option(l.name, String(l.id)));
    el("targetWrap65").hidden = !m.known;
    el("bench65").hidden = !Reference65[m.id];
    el("extraCT65").hidden = m.detail65 || !camera.gl;
    state.engine65 = m.cta ? "vtk" : "studio";
    state.slab65 = 0;
    state.vtkAO = false;
    el("engine65").value = state.engine65;
    el("ao65").checked = false;
    el("slab65").value = "0";
    el("vtkHint65").hidden = el("shade65").hidden = true;
    prev = solo = field = signature = cached = uploaded = null;
  }
  function paint() {
    const on =
      focus === "model" && camera.hasScan && state.display === "volume";
    const use = on && !plans && state.engine65 === "vtk";
    const c = el("vtk65");
    c.hidden = !use;
    if (!camera.hasScan || !anatomyBuffer?.scan) return false;
    const scan = anatomyBuffer.scan;
    const target = on && !plans && meta.known ? el("target65").value : "all";
    if (prev !== scan || solo !== target) {
      prev = scan;
      solo = target;
      field = scan;
      cached = null;
      if (target !== "all") {
        const ok = new Uint8Array(256);
        target.split(",").forEach((v) => (ok[+v] = 1));
        field = scan.slice();
        for (let i = 0; i < mask.length; i++)
          if (!ok[mask[i]]) field[2 * i] = field[2 * i + 1] = 0;
      }
    }
    if (!use) {
      if (uploaded !== field) {
        if (uploaded || field !== scan) camera.volume.load(meta, field);
        uploaded = field;
      }
      return false;
    }
    try {
      const s = state,
        cam = s.camera,
        moving = !!drag;
      const sig = s.threshold + "|" + s.isolate;
      if (!cached || signature !== sig) {
        cached = support65(field, s.threshold, s.isolate);
        signature = sig;
      }
      const width = c.clientWidth,
        height = c.clientHeight;
      if (width < 2 || height < 2) return true;
      const ratio = moving
        ? 0.52
        : Math.min(devicePixelRatio, 1.5, 1280 / width);
      const w = Math.round(width * ratio),
        h = Math.round(height * ratio);
      const a = Math.cos(cam.yaw),
        b = Math.sin(cam.yaw),
        g = Math.sin(cam.pitch),
        f = Math.cos(cam.pitch);
      const R = [-a, -b, 0],
        D = [-b * g, a * g, -f],
        F = [-b * f, a * f, g];
      const ext =
        meta.cta && !s.isolate ? (meta.detail65 ? 92 : 206) : camera.extent;
      const unit = ext / (Math.min(width, height) * 0.88 * cam.mag),
        span = height * unit;
      const center = camera.center.map(
        (v, i) => v - (R[i] * cam.dx + D[i] * cam.dy) * unit,
      );
      const src = kit().draw({
        buf: cached,
        m: meta,
        s,
        w,
        h,
        center,
        D,
        R,
        F,
        span,
        moving,
      });
      if (c.width !== w || c.height !== h) {
        c.width = w;
        c.height = h;
      }
      c.getContext("2d").drawImage(src, 0, 0);
      el("modelStat").textContent =
        "VTK.js · " +
        (meta.cta ? "CT reference" : "MRI volume") +
        (solo !== "all" ? " · mask isolated" : "");
      return true;
    } catch (e) {
      console.error(e);
      el("engine65").value = "studio";
      change();
      c.hidden = true;
      say("VTK.js could not render on this device. Returned to Studio.");
      return false;
    }
  }
  const next = () => new Promise((r) => requestAnimationFrame(r));
  async function compare() {
    const test = ++token,
      m = meta,
      ref = Reference65[m.id];
    if (!ref || !anatomyBuffer?.scan) return;
    const scan = anatomyBuffer.scan,
      level = m.detail65 ? 47 : m.cta ? 27 : 46;
    const s = {
      threshold: level,
      absorption: m.cta ? 78 : 93,
      light: 92,
      cut: -1,
      isolate: true,
      mono: false,
    };
    const labels = ["Stage 6", "Studio", "VTK.js", "Slicer CPU reference"];
    dialog(
      "Renderer comparison",
      `<div id="lab65">
   <div class="meta65"><b>${m.title}</b> &nbsp; / &nbsp; Anterior · ${m.shape.join(" × ")} voxels · 512 × 512 output</div>
   <div id="screens65">${labels.map((x, i) => `<section><div><b>${x}</b><output id="ms65${i}">${i === 3 ? ref.ms + " ms" : "Preparing…"}</output></div>${i === 3 ? `<img alt="3D Slicer native CPU reference" src="data:image/png;base64,${ref.png}">` : `<canvas width="512" height="512" id="benchFrame${i}" aria-label="${x} comparison"></canvas>`}</section>`).join("")}</div>
   <p id="result65">Preparing matched camera views…</p>
   <p>Fixed anterior view and standard preset. Timings show median render time over five draws after warm-up, including a one-pixel GPU readback in the browser. Lower is faster. Lighting and opacity interpolation vary by renderer.</p>
   <p>The fourth image and time were recorded offline using 3D Slicer 5.12’s MRML and VTK ${ref.version} CPU ray caster on the development Mac. It is a static reference. Browser times depend on your hardware.</p>
   </div>`,
      '<button id="repeat65" class="control" disabled>Run again</button><button class="primary" id="done65">Done</button>',
    );
    action("done65", () => el("modal").close());
    action("repeat65", compare);
    const live = () =>
      token === test && el("modal").open && el("result65") && meta === m;
    await next();
    if (!live()) return;
    const center = m.shape.map((n, i) => ((n - 1) * m.spacing[i]) / 2),
      R = [-1, 0, 0],
      D = [0, 0, -1],
      F = [0, 1, 0];
    const input = support65(scan, level, true);
    let sum = 0;
    for (const x of input) sum += x;
    const readings = [];
    try {
      if (!benchGl) {
        const canvas = document.createElement("canvas");
        canvas.width = canvas.height = 512;
        benchGl = canvas.getContext("webgl2", {
          alpha: false,
          antialias: true,
        });
        benchRay = new ScanVolume(benchGl);
      }
      benchRay.load(m, scan);
      if (benchGl.getError() !== benchGl.NO_ERROR)
        throw Error(
          "The scan could not be loaded into the comparison renderer.",
        );
      const probe = new Uint8Array(4);
      for (let i = 0; i < 3; i++) {
        if (!live()) return;
        el("result65").textContent = "Measuring " + labels[i] + "…";
        const c = el("benchFrame" + i),
          times = [];
        let valid = false;
        for (let j = 0; j <= 5; j++) {
          await next();
          if (!live()) return;
          const start = performance.now();
          let src;
          if (i === 2) {
            src = kit().draw({
              buf: input,
              m,
              s: { ...s, light: 100 },
              w: 512,
              h: 512,
              center,
              R,
              D,
              F,
              span: ref.span,
              moving: false,
            });
          } else {
            s.engine65 = i ? "studio" : "classic";
            benchGl.clearColor(0.018, 0.026, 0.038, 1);
            benchGl.clear(benchGl.COLOR_BUFFER_BIT | benchGl.DEPTH_BUFFER_BIT);
            benchRay.draw(
              s,
              m,
              false,
              center,
              R,
              D,
              F,
              512,
              512,
              512 / ref.span,
              0,
              0,
              ref.span,
              [0, 0, 0, 1],
              [0, 0, 0, 0],
              1,
            );
            src = benchGl.canvas;
          }
          const gl = src.getContext("webgl2");
          gl.readPixels(256, 256, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, probe);
          if (j) times.push(performance.now() - start);
          if (!j) {
            const ctx = c.getContext("2d");
            ctx.drawImage(src, 0, 0);
            valid = ctx
              .getImageData(0, 0, 512, 512)
              .data.some((v, i) => i % 4 === 0 && v > 35);
            if (!valid) throw Error("No visible volume from " + labels[i]);
          }
        }
        const ms = times.sort((a, b) => a - b)[2];
        readings.push(ms);
        el("ms65" + i).textContent = ms.toFixed(1) + " ms";
      }
      if (!live()) return;
      const fastest = readings.indexOf(Math.min(...readings));
      el("result65").textContent =
        (sum === ref.sum
          ? "Reference voxel sum matched. "
          : "Voxel sum differs from reference. ") +
        labels[fastest] +
        " was fastest in this browser run. Compare vessel edges and depth before choosing a view.";
    } catch (e) {
      if (live()) {
        el("result65").textContent = "Benchmark incomplete. " + e.message;
        for (let j = readings.length; j < 3; j++)
          el("ms65" + j).textContent = "Unavailable";
      }
    } finally {
      if (live()) el("repeat65").disabled = false;
    }
  }
  function connect() {
    const c = el("vtk65");
    bind(c, 3);
    c.onwheel = camera.canvas.onwheel;
    c.ondblclick = camera.canvas.ondblclick;
    el("engine65").onchange = change;
    el("target65").onchange = refresh;
    el("ao65").onchange = (e) => {
      state.vtkAO = e.target.checked;
      refresh();
    };
    el("slab65").onchange = (e) => {
      state.slab65 = +e.target.value;
      refresh();
    };
    action("extraCT65", () => openStudy("pda"));
    action("bench65", compare);
  }
  return { connect, paint, setup };
})();
