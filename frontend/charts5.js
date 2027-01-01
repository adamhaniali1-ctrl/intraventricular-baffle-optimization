"use strict";
const Charts5 = (() => {
  const fmt = (x) =>
    x === 0
      ? "0"
      : x >= 100
        ? x.toFixed(0)
        : x >= 10
          ? x.toFixed(1)
          : x >= 1
            ? x.toFixed(2)
            : x.toFixed(3);
  const short = (x) => +fmt(x);
  const aColor = "#ffc267",
    bColor = "#7fd9ff";
  function graph(host, xmin, xmax, ymin, ymax, xLabel, yLabel) {
    const w = host.clientWidth,
      h = host.clientHeight;
    const l = 45,
      r = w - 18,
      t = 22,
      b = h - 34;
    const X = (x) => l + ((r - l) * (x - xmin)) / (xmax - xmin || 1);
    const Y = (y) => b - ((b - t) * (y - ymin)) / (ymax - ymin || 1);
    const line = (x, y, u, v, color = "#33404d", dash = "") =>
      `<path d="M${x},${y} L${u},${v}" fill="none" stroke="${color}" stroke-dasharray="${dash}"/>`;
    const label = (x, y, s, align = "middle") =>
      `<text x="${x}" y="${y}" text-anchor="${align}">${s}</text>`;
    let main =
      label(10, 14, yLabel, "start") + label((l + r) / 2, h - 5, xLabel);
    const n = w < 300 ? 2 : 3;
    for (let i = 0; i <= n; i++) {
      const x = xmin + ((xmax - xmin) * i) / n;
      main += line(X(x), t, X(x), b, "#23303a") + label(X(x), b + 15, short(x));
    }
    for (let i = 0; i < 4; i++) {
      const y = ymin + ((ymax - ymin) * i) / 3;
      main += line(l, Y(y), r, Y(y)) + label(l - 6, Y(y) + 4, short(y), "end");
    }
    function mount(marks, name) {
      host.innerHTML = `<svg viewBox="0 0 ${w} ${h}" role="img" aria-label="${name}">${main}${marks}</svg><div class="tip5" hidden></div>`;
      const svg = host.firstElementChild,
        tip = host.lastElementChild;
      const hint = (x, y, text) => {
        tip.innerHTML = text;
        tip.hidden = false;
        tip.style.left =
          Math.max(0, Math.min(x + 8, w - tip.offsetWidth - 2)) + "px";
        tip.style.top =
          Math.max(0, Math.min(y - 48, h - tip.offsetHeight - 2)) + "px";
      };
      svg.onpointerleave = () => (tip.hidden = true);
      return { svg, hint, tip };
    }
    return { X, Y, w, h, l, r, t, b, line, mount };
  }
  function pareto(host, rows, s, choose) {
    const x = rows.map((a) => a.volume),
      y = rows.map((a) => a.loss * s.q);
    if (!rows.length) {
      host.innerHTML = '<p class="help5">No profiles in this group.</p>';
      return;
    }
    const range = (a) => {
      const l = Math.min(...a),
        r = Math.max(...a),
        pad = (r - l || r || 1) * 0.065;
      return [Math.max(0, l - pad), r + pad];
    };
    const g = graph(
      host,
      ...range(x),
      ...range(y),
      "Tunnel volume (mL)",
      "Loss (mmHg)",
    );
    let marks = "",
      points = [];
    const front = rows
      .filter((a) => a.front)
      .sort((a, b) => a.volume - b.volume);
    const p = (a) => [g.X(a.volume), g.Y(a.loss * s.q)];
    marks += `<polyline fill="none" stroke="#45c5a3" stroke-width="1.5" points="${front.map((a) => p(a).join(",")).join(" ")}"/>`;
    function draw(a, active) {
      const [x, y] = p(a);
      const color = active
        ? a.i === s.ids[0]
          ? aColor
          : bColor
        : a.front
          ? "#64dec0"
          : "#7493af";
      points.push({ x, y, a });
      marks += `<circle cx="${x}" cy="${y}" r="${active ? 5 : a.front ? 2.7 : 2.1}" fill="${color}" fill-opacity="${!active && !a.front ? 0.61 : 1}" stroke="${active ? "#fff" : "none"}" stroke-width="1.4"/>`;
      if (active)
        marks += `<text x="${x + (x > g.r - 40 ? -6 : 6)}" y="${y + (y < g.t + 15 ? 14 : -7)}" text-anchor="${x > g.r - 40 ? "end" : "start"}" style="fill:${color};font-weight:bold;stroke:#121820;stroke-width:3;paint-order:stroke">${a.i === s.ids[0] ? "A" : "B"}</text>`;
    }
    rows.forEach((a) => draw(a, false));
    for (const a of rows) if (s.ids.includes(a.i)) draw(a, true);
    const { svg, hint, tip } = g.mount(
      marks,
      "Pareto chart of viscous loss versus tunnel volume",
    );
    function nearest(e) {
      let d = 144,
        found = null;
      const box = svg.getBoundingClientRect();
      for (const a of points) {
        const d2 =
          (a.x - e.clientX + box.left) ** 2 + (a.y - e.clientY + box.top) ** 2;
        if (d2 <= d) {
          d = d2;
          found = a;
        }
      }
      return found;
    }
    svg.onpointermove = (e) => {
      const hit = nearest(e);
      if (!hit) {
        tip.hidden = true;
        return;
      }
      const { a, x, y } = hit;
      hint(
        x,
        y,
        `#${a.id} ${a.front ? " · Pareto" : ""}<br>${fmt(a.loss * s.q)} mmHg · ${fmt(a.volume)} mL`,
      );
    };
    svg.onclick = (e) => {
      const hit = nearest(e);
      if (hit) choose(hit.a.i);
    };
  }
  function profile(host, models, s, select) {
    const g = graph(
      host,
      0,
      100,
      0,
      s.max,
      "Distance along tunnel (%)",
      s.pressure ? "Pressure (mmHg)" : "Peak speed (m/s)",
    );
    const points = models.map((m) =>
      m.rows.map((r) => [
        g.X((100 * r.arc) / m.rows[60].arc),
        g.Y(s.q * (s.pressure ? r.pressure : r.peak)),
      ]),
    );
    const marks = points
      .map((a, i) => {
        const color = i ? bColor : aColor;
        return `<polyline fill="none" stroke="${color}" stroke-width="2" points="${a.map((p) => p.join(",")).join(" ")}"/>`;
      })
      .join("");
    const { svg, hint } = g.mount(
      marks + '<g id="cursor5"></g>',
      "Flow profile from inlet to outlet",
    );
    const cursor = svg.lastElementChild;
    function move(i) {
      cursor.innerHTML = points
        .map((r, j) => {
          const [x, y] = r[i];
          return (
            g.line(x, g.t, x, g.b, j ? bColor : aColor, "3 4") +
            `<circle cx="${x}" cy="${y}" r="3.4" stroke="#fff" fill="${j ? bColor : aColor}"/>`
          );
        })
        .join("");
    }
    move(s.at);
    const pick = (e) => {
      const x = e.clientX - svg.getBoundingClientRect().left;
      const i = points[s.active].reduce(
        (best, p, i, a) =>
          Math.abs(x - p[0]) < Math.abs(x - a[best][0]) ? i : best,
        0,
      );
      const r = models[s.active].rows[i];
      hint(
        x,
        e.clientY - svg.getBoundingClientRect().top,
        `Section ${i + 1} · ${fmt(r.arc)} mm<br>${fmt((s.pressure ? r.pressure : r.peak) * s.q)} ${s.pressure ? "mmHg" : "m/s"}`,
      );
      if (e.buttons || e.type === "pointerdown") select(i);
    };
    svg.onpointerdown = (e) => {
      svg.setPointerCapture(e.pointerId);
      pick(e);
    };
    svg.onpointermove = pick;
    return move;
  }
  return { pareto, profile, fmt };
})();
