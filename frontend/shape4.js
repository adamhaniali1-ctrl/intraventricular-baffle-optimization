const Shape4 = (() => {
  const plus = (a, b, f = 1) => a.map((v, i) => v + b[i] * f),
    minus = (a, b) => plus(a, b, -1);
  const dot = (a, b) => a.reduce((s, v, i) => s + v * b[i], 0);
  const unit = (a) => {
    let n = Math.hypot(...a) || 1;
    return a.map((v) => v / n);
  };
  const cross = ([a, b, c], [x, y, z]) => [
    b * z - c * y,
    c * x - a * z,
    a * y - b * x,
  ];
  function tube(path, r, steps = 10) {
    let u;
    return path.map((p, i) => {
      let t = unit(minus(path[i + 1] || p, path[i - 1] || p));
      if (!u) {
        let s = t.map(Math.abs);
        u = [0, 0, 0];
        u[s.indexOf(Math.min(...s))] = 1;
      }
      u = unit(plus(u, t, -dot(u, t)));
      const v = cross(t, u);
      const radius = Array.isArray(r) ? r[i] : r;
      return Array.from({ length: steps + 1 }, (_, j) =>
        plus(
          plus(p, u, radius * Math.cos((2 * j * Math.PI) / steps)),
          v,
          radius * Math.sin((2 * j * Math.PI) / steps),
        ),
      );
    });
  }
  function mesh(...grids) {
    let pts = [],
      ix = [];
    for (let rows of grids) {
      let offset = pts.length,
        n = rows[0].length;
      for (let row of rows) pts.push(...row);
      for (let i = 0; i < rows.length - 1; i++)
        for (let j = 0; j < n - 1; j++) {
          let a = offset + i * n + j;
          ix.push(a, a + n, a + n + 1, a, a + n + 1, a + 1);
        }
    }
    const norms = pts.map(() => [0, 0, 0]);
    for (let i = 0; i < ix.length; i += 3) {
      const a = ix[i],
        b = ix[i + 1],
        c = ix[i + 2],
        fn = cross(minus(pts[b], pts[a]), minus(pts[c], pts[a]));
      for (let k of [a, b, c]) norms[k] = plus(norms[k], fn);
    }
    const raw = new ArrayBuffer(8 + pts.length * 24 + ix.length * 4);
    new Uint32Array(raw, 0, 2).set([pts.length, ix.length]);
    const f = new Float32Array(raw, 8);
    pts.forEach((p, i) => {
      f.set(p, i * 6);
      f.set(unit(norms[i]), i * 6 + 3);
    });
    new Uint32Array(raw, 8 + pts.length * 24).set(ix);
    return raw;
  }
  function design(a, item, edit, meta, mask, mix = 1) {
    const [center, half, rise] = item.params;
    const [width, height, side, depth] = edit;
    const spine = [],
      skin = [],
      sections = [],
      flags = [],
      badRows = [];
    const [nx, ny, nz] = meta.shape,
      [dx, dy, dz] = meta.spacing;
    const delta = minus(a.end, a.start);
    const shift = plus(
      [0, 0, 0],
      a.normal,
      0.15 * a.length + item.shift[0] + depth,
    );
    for (let i = 0; i <= 60; i++) {
      const bend = plus(
        item.depth ? plus([0, 0, 0], a.normal, item.depth[i] + depth) : shift,
        a.across,
        center[i] + item.shift[1] + side,
      );
      spine.push(
        plus(plus(a.start, delta, i / 60), bend, Math.sin((Math.PI * i) / 60)),
      );
    }
    let area = 0,
      bad = 0,
      arc = 0;
    for (let i = 0; i <= 60; i++) {
      const p = spine[i],
        tangent = unit(minus(spine[i + 1] || p, spine[i - 1] || p));
      const t = unit(
        plus(
          tangent.map((x) => x * mix),
          unit(delta),
          1 - mix,
        ),
      );
      const u = unit(cross(a.normal, t)),
        v = unit(cross(t, u));
      const w = (half[i] * width) / 100,
        h = (rise[i] * height) / 100,
        row = [];
      if (i) arc += Math.hypot(...minus(p, spine[i - 1]));
      let count = 0;
      for (let j = 0; j <= 30; j++) {
        const k = j / 15 - 1;
        const q = plus(plus(p, u, w * k), v, h * (0.55 - k * k));
        if (
          i &&
          mix > 0 &&
          dot(minus(q, skin[i - 1][j]), plus(t, sections[i - 1].t)) <=
            (0.02 * a.length) / 60
        )
          return design(a, item, edit, meta, mask, mix - 0.25);
        row.push(q);
        const x = Math.round(q[0] / dx),
          y = Math.round(q[1] / dy),
          z = Math.round(q[2] / dz);
        const rv =
          x >= 0 &&
          x < nx &&
          y >= 0 &&
          y < ny &&
          z >= 0 &&
          z < nz &&
          mask[x + nx * (y + ny * z)] === 2;
        const flag = i >= 6 && i <= 54 && !rv;
        flags.push(flag);
        if (flag) count++;
      }
      bad += count;
      if (count) badRows.push(i);
      skin.push(row);
      sections.push({ p, u, v, w, h, count, arc, t });
    }
    return {
      mix,
      spine,
      skin,
      sections,
      flags,
      badRows,
      bad,
      arc,
      width: (Math.max(...half) * width) / 50,
      height: (Math.max(...rise) * height) / 100,
      r: a.length * 0.009,
    };
  }
  function pack(d) {
    const { skin, spine, r, flags } = d;
    const surf = mesh(skin),
      nv = new Uint32Array(surf, 0, 2)[0];
    const ix = new Uint32Array(surf, 8 + nv * 24);
    const pts = skin.flat(),
      groups = [[], []];
    let area = 0;
    for (let i = 0; i < ix.length; i += 3) {
      let a = ix[i],
        b = ix[i + 1],
        c = ix[i + 2];
      groups[+(flags[a] || flags[b] || flags[c])].push(a, b, c);
      area +=
        Math.hypot(...cross(minus(pts[b], pts[a]), minus(pts[c], pts[a]))) / 2;
    }
    d.area = area;
    function subset(indices) {
      let out = new ArrayBuffer(8 + nv * 24 + indices.length * 4);
      new Uint8Array(out).set(new Uint8Array(surf, 0, 8 + nv * 24));
      new Uint32Array(out, 0, 2)[1] = indices.length;
      new Uint32Array(out, 8 + nv * 24).set(indices);
      return out;
    }
    const seam = (k) =>
      tube(
        skin.map((row) => row[k]),
        r,
      );
    const ring = (k) => mesh(tube([...skin[k], skin[k][0]], r * 1.5));
    d.parts = [
      subset(groups[0]),
      mesh(seam(0), seam(30)),
      ring(0),
      ring(60),
      mesh(tube(spine, r * 1.2)),
      subset(groups[1]),
    ];
  }
  function render(d, station, other, openings) {
    const row = d.skin[station];
    const parts = [...d.parts, mesh(tube([...row, row[0]], d.r * 1.25))];
    if (other) {
      const rows = other.skin,
        r = d.r * 0.66;
      const ribs = rows
        .filter((_, i) => i % 6 === 0)
        .map((row) => tube(row, r));
      const rails = [0, 15, 30].map((j) =>
        tube(
          rows.map((row) => row[j]),
          r * 1.3,
        ),
      );
      parts.push(mesh(...rails, ...ribs));
    }
    if (openings)
      for (const ring of openings) parts.push(mesh(tube(ring, d.r * 0.98)));
    const buf = new Uint8Array(parts.reduce((s, x) => s + x.byteLength, 0));
    let offset = 0;
    for (const part of parts) {
      buf.set(new Uint8Array(part), offset);
      offset += part.byteLength;
    }
    return buf.buffer;
  }
  return { design, pack, render, mesh, tube };
})();
