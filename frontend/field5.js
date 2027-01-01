"use strict";
// Orthographic projection of the Stage 4 construction planes. Static
// geometry is cached separately from the time-dependent flow tracers.
const Field5 = (() => {
  const ramps = [
    [
      "#263d89",
      "#1e75d3",
      "#18cce6",
      "#47e3b2",
      "#e7e65f",
      "#ff9637",
      "#ff4935",
    ],
    [
      "#37316b",
      "#5646ac",
      "#8a53be",
      "#c95594",
      "#fa7158",
      "#fbb343",
      "#fff3af",
    ],
  ];
  const tables = ramps.map((r) => {
    const c = r.map((hex) =>
      hex
        .slice(1)
        .match(/../g)
        .map((a) => parseInt(a, 16)),
    );
    return Array.from({ length: 256 }, (_, i) => {
      const f = (i / 255) * (c.length - 1),
        j = Math.min(c.length - 2, Math.floor(f));
      return c[j].map((v, k) => Math.round(v + (c[j + 1][k] - v) * (f - j)));
    });
  });
  const color = (p, f) =>
    tables[+p][Math.max(0, Math.min(255, Math.round(f * 255)))];
  const css = (p, f) => "rgb(" + color(p, f).join(",") + ")";
  function context(canvas) {
    const ratio = Math.min(devicePixelRatio || 1, 2);
    const w = canvas.clientWidth,
      h = canvas.clientHeight;
    canvas.width = Math.round(w * ratio);
    canvas.height = Math.round(h * ratio);
    const c = canvas.getContext("2d");
    c.scale(ratio, ratio);
    return { c, w, h, ratio };
  }
  function heat(canvas, row, q, max, pressure) {
    const { c, w, h, ratio } = context(canvas);
    if (w < 1 || h < 1) return;
    const z = Math.min((w - 28) / (row.w * 2), (h - 20) / row.h);
    const W = Math.ceil(row.w * 2 * z * ratio),
      H = Math.ceil(row.h * z * ratio);
    const img = c.createImageData(W, H);
    for (let j = 0; j < H; j++)
      for (let i = 0; i < W; i++) {
        const x = ((i + 0.5) * 2) / W - 1,
          y = 1 - (j + 0.5) / H;
        if (y > 1 - x * x) continue;
        const v = pressure
          ? row.pressure
          : row.speed * Duct5.field(row.c, x, y);
        const k = (i + j * W) * 4;
        img.data.set(color(pressure, (v * q) / max), k);
        img.data[k + 3] = 255;
      }
    c.putImageData(
      img,
      Math.round((canvas.width - W) / 2),
      Math.round((canvas.height - H) / 2),
    );
    const dx = z * row.w,
      dy = z * row.h;
    c.strokeStyle = "#c6d6e8";
    c.lineWidth = 1;
    c.beginPath();
    c.moveTo(w / 2 - dx, h / 2 + dy / 2);
    c.quadraticCurveTo(w / 2, h / 2 - dy * 1.5, w / 2 + dx, h / 2 + dy / 2);
    c.stroke();
    c.setLineDash([4, 3]);
    c.beginPath();
    c.moveTo(w / 2 - dx, h / 2 + dy / 2);
    c.lineTo(w / 2 + dx, h / 2 + dy / 2);
    c.stroke();
  }
  function build(canvas, archive, d, model, s) {
    const { c, w, h, ratio } = context(canvas);
    if (w < 10 || h < 10) return () => {};
    const base = document.createElement("canvas");
    base.width = canvas.width;
    base.height = canvas.height;
    const g = base.getContext("2d");
    g.scale(ratio, ratio);
    const dot = (x, y) => x.reduce((v, a, i) => v + a * y[i], 0);
    const { normal, across, start, end } = archive;
    const axis = end.map((x, i) => (x - start[i]) / archive.length);
    const a = Math.cos(s.yaw),
      b = Math.sin(s.yaw),
      f = Math.cos(s.pitch),
      j = Math.sin(s.pitch);
    function project(v) {
      const x = dot(v, axis),
        y = dot(v, normal),
        z = dot(v, across);
      return [
        a * x + b * z,
        -f * y + j * (a * z - b * x),
        f * (a * z - b * x) + j * y,
      ];
    }
    const frames = d.sections.map((r) => ({
      p: project(r.p.map((x, i) => x - start[i])),
      u: project(r.u),
      v: project(r.v),
      r,
    }));
    function xyz(i, x, t) {
      const { p, u, v, r } = frames[i],
        dx = r.w * x,
        dy = r.h * (t * (1 - x * x) - 0.45);
      return [
        p[0] + u[0] * dx + v[0] * dy,
        p[1] + u[1] * dx + v[1] * dy,
        p[2] + u[2] * dx + v[2] * dy,
      ];
    }
    const bounds = [];
    for (let i = 0; i < 61; i += 2)
      for (let k = -8; k <= 8; k++) {
        bounds.push(xyz(i, k / 8, 1), xyz(i, k / 8, 0));
      }
    const extremes = (k) => [
      Math.min(...bounds.map((v) => v[k])),
      Math.max(...bounds.map((v) => v[k])),
    ];
    const [l, r] = extremes(0),
      [top, bot] = extremes(1);
    const projected = Math.min((w - 55) / (r - l), (h - 93) / (bot - top));
    const factor = s.zoom * (s.linkScale || projected);
    const px = (i, x, t) => {
      const p = xyz(i, x, t);
      return [
        w / 2 + (p[0] - (l + r) / 2) * factor,
        h / 2 + 12 + (p[1] - (top + bot) / 2) * factor,
        p[2],
      ];
    };
    function path(list, stroke, width = 1, fill = null) {
      g.beginPath();
      for (let p of list) g.lineTo(p[0], p[1]);
      if (fill) {
        g.closePath();
        g.fillStyle = fill;
        g.fill();
      }
      if (stroke) {
        g.lineWidth = width;
        g.strokeStyle = stroke;
        g.stroke();
      }
    }
    const grid = Array.from({ length: 61 }, (_, i) => i);
    const ring = (i) => [
      ...grid.map((k) => px(i, k / 30 - 1, 1)),
      px(i, -1, 0),
    ];
    g.lineJoin = "round";
    for (let i = 0; i <= 60; i += 3)
      path(ring(i), "#8dbdec35", 0.85, "#5485b708");
    for (let k = -4; k <= 4; k++)
      path(
        grid.map((i) => px(i, k / 4, 1)),
        "#9dd8f832",
        0.8,
      );
    const side = (i, x, t) => px(i, x, t);
    // A true center-plane heatmap. The grid spans the whole parabolic rise.
    const max = s.max / s.q;
    const { rows } = model;
    const lineCount = 40;
    for (let i = 0; i < 60; i++)
      for (let m = 0; m < lineCount; m++) {
        const t = m / lineCount,
          u = (m + 1) / lineCount;
        const value = (k) =>
          s.pressure ? rows[k].pressure : Duct5.u(rows[k], 0, (t + u) / 2);
        const rgb = css(s.pressure, (value(i) + value(i + 1)) / (2 * max));
        g.globalAlpha = s.pressure ? 0.94 : 0.74;
        path(
          [side(i, 0, t), side(i, 0, u), side(i + 1, 0, u), side(i + 1, 0, t)],
          rgb,
          0.75,
          rgb,
        );
      }
    g.globalAlpha = 1;
    // Constant normalized transverse coordinates approximate streamlines.
    // Travel time is integrated using the local axial speed, then slowed for playback.
    const lines = [];
    for (let k = -5; k <= 5; k++)
      for (let m = 0; m < 7; m++) {
        const x = k * 0.156,
          t = 0.055 + (0.89 * (m + 0.22 * Math.sin(k * 14))) / 6;
        const points = grid.map((i) => px(i, x, t));
        const values = rows.map((r) => Duct5.u(r, x, t));
        const times = [0];
        for (let i = 1; i < 61; i++) {
          const ds = rows[i].arc - rows[i - 1].arc;
          times.push(
            times[i - 1] +
              (0.001 * ds * 2) /
                Math.max(1e-6, s.q * (values[i] + values[i - 1])),
          );
        }
        const seed = (k + 6) * 37 + m * 13;
        lines.push({
          points,
          values,
          times,
          seed,
          z: points[30][2],
          period: times[60],
          core: (1 - x * x) * Math.sin(t * Math.PI),
        });
      }
    lines.sort((a, b) => a.z - b.z);
    g.lineCap = "round";
    const thickness = Math.max(
      0.68,
      Math.min(1.65, (factor * archive.length) / 430),
    );
    for (const [k, line] of lines.entries()) {
      const { points, values, core } = line;
      g.globalAlpha =
        (0.38 + (0.47 * k) / lines.length) * (s.pressure ? 0.68 : 1);
      for (let i = 0; i < 60; i++) {
        const rgb = css(
          s.pressure,
          (s.pressure ? rows[i].pressure : values[i]) / max,
        );
        path([points[i], points[i + 1]], rgb, thickness * (0.87 + core * 0.6));
      }
    }
    g.globalAlpha = 1;
    for (let x of [-1, 1])
      path(
        grid.map((i) => px(i, x, 0)),
        "#bfdbef99",
        1.15,
      );
    for (let i of [0, 60]) path(ring(i), "#cae2f0b8", 1.4, "#72b8e010");
    path(ring(s.at), "#f4fcffe6", 1.35, "#abc8ff0e");
    g.font = "12px Plex, sans-serif";
    for (let i of [0, 60]) {
      const title = i ? "Outlet" : "Inlet",
        p = px(i, 0, 1),
        dir = (i ? 1 : -1) * (a >= 0 ? 1 : -1);
      const tx = Math.min(w - 30, Math.max(30, p[0] + dir * 21));
      const ty = Math.max(56, Math.min(h - 16, p[1] - 26));
      g.textAlign = "center";
      g.fillStyle = "#dae6ef";
      g.fillText(title, tx, ty - 4);
      path(
        [
          [tx, ty],
          [p[0], p[1]],
        ],
        "#b5cbd69c",
        1,
      );
    }
    g.fillStyle = "#a3b9ca";
    g.font = "11px Plex, sans-serif";
    g.textAlign = "left";
    const bar =
      [0.5, 1, 2, 5, 10, 20].filter((v) => v * factor <= 65).pop() || 0.5;
    g.fillText(bar + " mm", 14, h - 11);
    path(
      [
        [14, h - 8],
        [14, h - 5],
        [14 + bar * factor, h - 5],
        [14 + bar * factor, h - 8],
      ],
      "#bcd2df",
      1,
    );
    function at(line, t) {
      const { times, points } = line;
      let i = 1,
        j = 60;
      while (i < j) {
        let k = (i + j) >> 1;
        if (times[k] < t) i = k + 1;
        else j = k;
      }
      const f = (t - times[i - 1]) / (times[i] - times[i - 1]),
        a = points[i - 1],
        b = points[i];
      return [a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f];
    }
    const frame = (time) => {
      c.clearRect(0, 0, w, h);
      c.drawImage(base, 0, 0, w, h);
      c.lineCap = "round";
      c.globalCompositeOperation = "lighter";
      for (const line of lines) {
        const period = line.period,
          seed = (line.seed * 0.61803) % 1;
        const count = Math.min(5, Math.max(1, Math.floor(period / 0.045)));
        for (let m = 0; m < count; m++) {
          const age = (time / 40 + period * (seed + m / count)) % period;
          let p = at(line, age);
          const tail = Math.min(0.0023, period * 0.047, age);
          for (let k = 0; k < 4; k++) {
            const q = at(line, age - (tail * (k + 1)) / 4);
            c.beginPath();
            c.moveTo(...p);
            c.lineTo(...q);
            c.strokeStyle =
              "rgba(192,231,255," +
              (1 - k * 0.245) * (0.45 + 0.44 * line.core) +
              ")";
            c.lineWidth = thickness * (1.7 - k * 0.23);
            c.stroke();
            p = q;
          }
        }
      }
      c.globalCompositeOperation = "source-over";
    };
    frame.scale = projected;
    return frame;
  }
  return { build, heat, css, ramps };
})();
