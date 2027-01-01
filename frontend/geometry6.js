"use strict";
const Geometry6 = (() => {
  const dist = (a, b) => Math.hypot(...a.map((v, i) => v - b[i]));
  const mean = (a) => a.reduce((x, y) => x + y, 0) / a.length;
  // Preserve every transverse polyline. Fit one longitudinal step per strip
  // to the mean surface run. Strictly increasing x keeps the outline simple.
  function develop(d) {
    const rows = [];
    let x = 0,
      hi = 0,
      flatArea = 0;
    d.skin.forEach((row, i) => {
      const last = d.skin[i - 1],
        arc = [0];
      for (let j = 1; j < row.length; j++)
        arc.push(arc[j - 1] + dist(row[j], row[j - 1]));
      const width = arc.at(-1);
      hi = Math.max(width, hi);
      if (i) {
        const step = mean(row.map((p, j) => dist(p, last[j])));
        x += step;
        flatArea += step * (width + rows[i - 1].width) * 0.5;
      }
      const pts = arc.map((v) => [x, v - width / 2]);
      rows.push({ pts, width, x });
    });
    const outline = [
      ...rows.map((r) => r.pts[0]),
      ...rows.map((r) => r.pts.at(-1)).reverse(),
    ];
    const simple = {
      rows,
      outline,
      length: x,
      width: hi,
      flatArea,
      ...errorStats(rows, d.skin),
    };
    const result = relax(d.skin, rows);
    if (!result) return simple;
    Object.assign(result, errorStats(result.rows, d.skin));
    return result.avg < simple.avg ? result : simple;
  }
  // Fit a dense spring network. Use both diagonals to discourage shear.
  // The initial strip layout is also the fallback for folding or overlap.
  function relax(skin, rows) {
    const n = skin[0].length,
      m = skin.length,
      N = m * n;
    const x = new Float64Array(rows.flatMap((r) => r.pts.flat())),
      g = new Float64Array(2 * N),
      prev = g.slice(),
      dir = g.slice(),
      trial = x.slice();
    const pts = skin.flat(),
      edges = [];
    for (let i = 0; i < N; i++) {
      const add = (k) => {
        if (k < N) edges.push(2 * i, 2 * k, dist(pts[i], pts[k]));
      };
      if (i % n < n - 1) {
        add(i + 1);
        add(i + n + 1);
      }
      add(i + n);
      if (i % n) add(i + n - 1);
    }
    function energy(p, grad) {
      let E = 0;
      if (grad) grad.fill(0);
      for (let k = 0; k < edges.length; k += 3) {
        const i = edges[k],
          j = edges[k + 1],
          r = edges[k + 2];
        const a = p[i] - p[j],
          b = p[i + 1] - p[j + 1],
          L = Math.sqrt(a * a + b * b) || 1e-12,
          z = L - r;
        E += (z * z) / r;
        if (grad) {
          const f = z / (L * r);
          grad[i] += a * f;
          grad[j] -= a * f;
          grad[i + 1] += b * f;
          grad[j + 1] -= b * f;
        }
      }
      return E;
    }
    let old = 1,
      h = 0.04;
    for (let it = 0; it < 155; it++) {
      const E = energy(x, g);
      let norm = 0,
        q = 0;
      for (let j = 0; j < x.length; j++) {
        norm += g[j] * g[j];
        q += g[j] * prev[j];
      }
      if (norm < 1e-14) break;
      const beta =
        it % 50 === 0 ? 0 : Math.max(0, Math.min(2, (norm - q) / old));
      let dot = 0;
      for (let j = 0; j < x.length; j++) {
        dir[j] = beta * dir[j] - g[j];
        dot += dir[j] * g[j];
      }
      if (dot >= 0) for (let j = 0; j < x.length; j++) dir[j] = -g[j];
      h = Math.min(h * 1.6, 1);
      do {
        for (let j = 0; j < x.length; j++) trial[j] = x[j] + h * dir[j];
        if (energy(trial) < E) break;
        h *= 0.5;
      } while (h > 1e-9);
      if (h <= 1e-9) break;
      prev.set(g);
      old = norm;
      x.set(trial);
    }
    const angle = Math.atan2(x[2 * N - n] - x[n], x[2 * N - n - 1] - x[n - 1]),
      c = Math.cos(angle),
      s = Math.sin(angle);
    const R = rows.map((r, i) => ({
      pts: r.pts.map((_, j) => {
        const k = 2 * (i * n + j);
        return [x[k] * c + x[k + 1] * s, x[k + 1] * c - x[k] * s];
      }),
    }));
    const det = (a, b, c) =>
      (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]);
    const border = [
      ...R[0].pts,
      ...R.slice(1).map((r) => r.pts.at(-1)),
      ...R.at(-1).pts.slice(0, -1).reverse(),
      ...R.slice(1, -1)
        .reverse()
        .map((r) => r.pts[0]),
    ];
    for (let i = 0; i < border.length; i++) {
      const a = border[i],
        b = border[(i + 1) % border.length];
      for (let j = i + 2; j < border.length; j++) {
        if (!i && j === border.length - 1) continue;
        const d = border[j],
          e = border[(j + 1) % border.length];
        if (
          det(a, b, d) * det(a, b, e) <= 0 &&
          det(d, e, a) * det(d, e, b) <= 0
        )
          return null;
      }
    }
    let area = 0;
    for (let i = 1; i < m; i++)
      for (let j = 1; j < n; j++) {
        const a = R[i - 1].pts[j - 1],
          b = R[i].pts[j - 1],
          c = R[i].pts[j],
          d = R[i - 1].pts[j];
        const f = det(a, b, c),
          g = det(c, d, a);
        if (Math.min(f, g) < 1e-8) return null;
        area += (f + g) / 2;
      }
    const xs = border.map((p) => p[0]),
      ys = border.map((p) => p[1]);
    const left = Math.min(...xs),
      bottom = Math.min(...ys),
      width = Math.max(...ys) - bottom;
    for (const row of R)
      for (const p of row.pts) {
        p[0] -= left;
        p[1] -= bottom + width / 2;
      }
    return {
      rows: R,
      outline: border,
      flatArea: area,
      length: Math.max(...xs) - left,
      width,
    };
  }
  function errorStats(R, skin) {
    const errors = [];
    for (let i = 0; i < R.length; i++)
      for (let j = 0; j < R[i].pts.length; j++) {
        const add = (a, b) =>
          errors.push(
            100 *
              Math.abs(
                dist(R[i].pts[j], R[a].pts[b]) / dist(skin[i][j], skin[a][b]) -
                  1,
              ),
          );
        if (i) add(i - 1, j);
        if (j) add(i, j - 1);
        if (i && j) add(i - 1, j - 1);
      }
    return { avg: mean(errors), max: Math.max(...errors) };
  }
  // Vertices in local RAS millimetres, outward normals and binary little endian.
  function stl(points, faces, name) {
    const n = faces.length / 3;
    const bytes = new Uint8Array(84 + n * 50),
      v = new DataView(bytes.buffer);
    bytes.set(
      new TextEncoder()
        .encode("RESEARCH ONLY | Baffle Planner | local RAS mm | " + name)
        .slice(0, 80),
    );
    v.setUint32(80, n, true);
    let volume = 0;
    for (let i = 0; i < faces.length; i += 3) {
      const a = faces[i] * 3,
        b = faces[i + 1] * 3,
        c = faces[i + 2] * 3;
      volume +=
        points[a] *
          (points[b + 1] * points[c + 2] - points[c + 1] * points[b + 2]) +
        points[a + 1] *
          (points[b + 2] * points[c] - points[c + 2] * points[b]) +
        points[a + 2] * (points[b] * points[c + 1] - points[c] * points[b + 1]);
    }
    if (!Number.isFinite(volume) || Math.abs(volume) < 1e-6)
      throw Error("Invalid enclosed volume");
    let k = 84;
    function put(x) {
      v.setFloat32(k, x, true);
      k += 4;
    }
    for (let i = 0; i < faces.length; i += 3) {
      const a = faces[i] * 3,
        b = faces[i + (volume > 0 ? 1 : 2)] * 3,
        c = faces[i + (volume > 0 ? 2 : 1)] * 3;
      const x = points[b] - points[a],
        y = points[b + 1] - points[a + 1],
        z = points[b + 2] - points[a + 2];
      const X = points[c] - points[a],
        Y = points[c + 1] - points[a + 1],
        Z = points[c + 2] - points[a + 2];
      const l = y * Z - z * Y,
        m = z * X - x * Z,
        r = x * Y - y * X,
        s = Math.hypot(l, m, r);
      if (!(s > 1e-10)) throw Error("Degenerate facet");
      put(l / s);
      put(m / s);
      put(r / s);
      for (const p of [a, b, c]) {
        put(points[p]);
        put(points[p + 1]);
        put(points[p + 2]);
      }
      k += 2;
    }
    return bytes.buffer;
  }
  function tunnel(d, name) {
    const verts = [],
      faces = [],
      n = d.skin[0].length + 1;
    const last = (d.skin.length - 1) * n;
    for (const row of d.skin) {
      for (const p of row) verts.push(...p);
      verts.push(...row[0].map((v, k) => (v + row.at(-1)[k]) / 2));
    }
    for (let i = 0; i < last; i += n)
      for (let j = 0; j < n; j++) {
        const a = i + j,
          b = i + ((j + 1) % n);
        faces.push(a, a + n, b + n, a, b + n, b);
      }
    for (let j = 0; j < n - 2; j++)
      faces.push(j, j + 1, n - 1, last + j + 1, last + j, last + n - 1);
    return stl(verts, faces, name + " flat base");
  }
  // Consistent six-tetra subdivision around each cube's main diagonal.
  // Padded background closes vessels even at the boundary of the MRI crop.
  function heart(mask, shape, spacing, name) {
    const [nx, ny, nz] = shape,
      [dx, dy, dz] = spacing,
      s = nx + 2,
      t = s * (ny + 2);
    const data = new Uint8Array(t * (nz + 2));
    for (let z = 0; z < nz; z++)
      for (let y = 0; y < ny; y++) {
        let p = (z + 1) * t + (y + 1) * s + 1,
          q = (z * ny + y) * nx;
        for (let x = 0; x < nx; x++) data[p++] = mask[q++] ? 1 : 0;
      }
    // Retain the largest face-connected blood-pool component.
    const queue = new Int32Array(data.length),
      adj = [1, -1, s, -s, t, -t];
    let largest = [];
    for (let i = t; i < data.length - t; i++) {
      if (data[i] !== 1) continue;
      data[i] = 2;
      queue[0] = i;
      let end = 1;
      for (let j = 0; j < end; j++)
        for (const offset of adj) {
          const k = queue[j] + offset;
          if (data[k] === 1) {
            queue[end++] = k;
            data[k] = 2;
          }
        }
      if (end > largest.length) largest = queue.slice(0, end);
    }
    data.fill(0);
    for (const i of largest) data[i] = 1;
    const offsets = [0, 1, s, s + 1, t, t + 1, t + s, t + s + 1];
    const order = [1, 3, 2, 6, 4, 5, 1],
      vertices = [],
      faces = [],
      cache = new Map();
    let off, x, y, z;
    function edge(a, b) {
      if (b < a) {
        const tmp = a;
        a = b;
        b = tmp;
      }
      const key = (off + offsets[a]) * 8 + (a ^ b);
      let k = cache.get(key);
      if (k !== undefined) return k;
      k = vertices.length / 3;
      vertices.push(
        (x + ((a & 1) + (b & 1)) * 0.5) * dx,
        (y + ((a & 2) + (b & 2)) * 0.25) * dy,
        (z + ((a & 4) + (b & 4)) * 0.125) * dz,
      );
      cache.set(key, k);
      return k;
    }
    for (z = -1; z < nz; z++)
      for (y = -1; y < ny; y++)
        for (x = -1; x < nx; x++) {
          off = (z + 1) * t + (y + 1) * s + x + 1;
          const sum =
            data[off] +
            data[off + 1] +
            data[off + s] +
            data[off + s + 1] +
            data[off + t] +
            data[off + t + 1] +
            data[off + t + s] +
            data[off + t + s + 1];
          if (!sum || sum === 8) continue;
          for (let i = 0; i < 6; i++) {
            const tet = [0, order[i], order[i + 1], 7],
              ins = [],
              out = [];
            for (const j of tet) (data[off + offsets[j]] ? ins : out).push(j);
            if (!ins.length || !out.length) continue;
            const odd = ins.length === 3,
              one = odd ? out : ins,
              other = odd ? ins : out;
            const [a, b] = one,
              [c, d, e] = other;
            const swap = tet.indexOf(a) + tet.indexOf(one.length === 2 ? b : 0);
            if (one.length === 1) {
              const u = edge(a, c),
                v = edge(a, d),
                w = edge(a, e);
              if ((swap % 2) ^ odd) faces.push(u, w, v);
              else faces.push(u, v, w);
            } else {
              const u = edge(a, c),
                v = edge(a, d),
                w = edge(b, d),
                r = edge(b, c);
              if (swap % 2) faces.push(u, v, w, u, w, r);
              else faces.push(u, w, v, u, r, w);
            }
          }
        }
    return stl(vertices, faces, name + " blood pool");
  }
  return { develop, tunnel, heart, stl };
})();
