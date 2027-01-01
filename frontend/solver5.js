"use strict";
// Local fully developed Stokes flow on parabolic ducts. Distances in mm.
// X=x/w and Y=y/h, w=half width. Domain |X|<=1, 0<=Y<=1-X².
// Basis functions vanish at both walls. Monomial moments are integrated
// analytically. Matrices are reusable across all scans and editing sessions.
const Duct5 = (() => {
  function moment(i, j) {
    if (i % 2) return 0;
    let n = 2 / (i + 1);
    for (let k = 1; k <= j + 1; k++) n *= (2 * k) / (i + 1 + 2 * k);
    return n / (j + 1);
  }
  const basis = [];
  for (let n = 0; n <= 3; n++)
    for (let i = 0; i <= n; i++) {
      const a = 2 * i,
        b = n - i + 1;
      basis.push([
        [a, b, 1],
        [a + 2, b, -1],
        [a, b + 1, -1],
      ]);
    }
  const f = basis.map((b) =>
    b.reduce((v, [a, c, r]) => v + r * moment(a, c), 0),
  );
  function stiffness(d) {
    const grads = basis.map((pol) =>
      pol
        .filter((term) => term[d])
        .map(([a, b, c]) => (d ? [a, b - 1, c * b] : [a - 1, b, c * a])),
    );
    return grads.map((p) =>
      grads.map((q) => {
        let v = 0;
        for (const [a, b, c] of p)
          for (const [x, y, z] of q) v += c * z * moment(a + x, b + y);
        return v;
      }),
    );
  }
  const K = stiffness(0),
    L = stiffness(1);
  function field(c, x, y) {
    const X = x * x;
    return (
      y *
      (1 - X - y) *
      (c[0] +
        c[1] * y +
        c[2] * X +
        c[3] * y * y +
        c[4] * X * y +
        c[5] * X * X +
        c[6] * y * y * y +
        c[7] * y * y * X +
        c[8] * X * X * y +
        c[9] * X * X * X)
    );
  }
  const cache = new Map();
  function solve(r) {
    if (!Number.isFinite(r) || r <= 0)
      throw Error("The tunnel has a nonpositive dimension.");
    const m = K.map((row, i) => row.map((v, j) => v + L[i][j] / (r * r)));
    const n = f.length,
      b = f.slice();
    for (let i = 0; i < n; i++) {
      for (let j = i + 1; j < n; j++) {
        const t = m[j][i] / m[i][i];
        for (let k = i; k < n; k++) m[j][k] -= t * m[i][k];
        b[j] -= t * b[i];
      }
    }
    for (let i = n - 1; i >= 0; i--) {
      for (let j = i + 1; j < n; j++) b[i] -= m[i][j] * b[j];
      b[i] /= m[i][i];
    }
    const integral = b.reduce((v, x, i) => v + x * f[i], 0);
    if (!(integral > 0)) throw Error("Invalid flow conductance.");
    let lo = 0,
      hi = 1;
    for (let k = 0; k < 23; k++) {
      const y = (hi - lo) / 3;
      if (field(b, 0, lo + y) < field(b, 0, hi - y)) lo += y;
      else hi -= y;
    }
    return { c: b, integral, peak: field(b, 0, (lo + hi) * 0.5) };
  }
  function profile(r) {
    // Interpolate between neighboring aspect ratios; never extrapolate.
    const ix = Math.floor(r * 100),
      frac = r * 100 - ix;
    if (ix < 1 || ix > 600) return solve(r);
    for (const i of [ix, ix + 1])
      if (!cache.has(i)) cache.set(i, solve(i / 100));
    const a = cache.get(ix),
      b = cache.get(ix + 1),
      mix = (u, v) => u + (v - u) * frac;
    return {
      c: a.c.map((x, i) => mix(x, b.c[i])),
      peak: mix(a.peak, b.peak),
      integral: mix(a.integral, b.integral),
    };
  }
  const mu = 0.0035;
  function calculate(sections) {
    // Per 1 mL/s. Velocity in m/s, viscous loss in mmHg, envelope in mL.
    const rows = sections.map((s) => {
      const { w, h, arc } = s,
        p = profile(h / w);
      const speed = 1 / (w * h * p.integral),
        area = (4 * w * h) / 3;
      return {
        arc,
        w,
        h,
        area,
        c: p.c,
        speed,
        peak: p.peak * speed,
        gradient: (mu * 1000 * speed) / (w * w * 133.322),
        pressure: 0,
      };
    });
    let volume = 0,
      loss = 0;
    for (let i = rows.length - 2; i >= 0; i--) {
      const a = rows[i],
        b = rows[i + 1],
        ds = b.arc - a.arc;
      volume += ((a.area + b.area) * ds) / 2000;
      a.pressure = loss += ((a.gradient + b.gradient) * ds) / 2;
    }
    return {
      rows,
      volume,
      loss,
      peak: Math.max(...rows.map((s) => s.peak)),
      area: Math.min(...rows.map((s) => s.area)),
    };
  }
  function u(s, x, t) {
    return Math.max(0, s.speed * field(s.c, x, (1 - x * x) * t));
  }
  function frontier(rows) {
    // Equal objective pairs are equally nondominated.
    const sorted = rows
      .slice()
      .sort((a, b) => a.volume - b.volume || a.loss - b.loss);
    let best = Infinity,
      previous = -1;
    return sorted.filter((x) => {
      if (x.loss < best) {
        best = x.loss;
        previous = x.volume;
        return true;
      }
      return x.loss === best && x.volume === previous;
    });
  }
  function rank(input, volumeWeight) {
    if (!input.length) return [];
    const scale = (k) => {
      const values = input.map((x) => x[k]),
        min = Math.min(...values),
        range = Math.max(...values) - min;
      return (x) => (range ? (x[k] - min) / range : 0);
    };
    const loss = scale("loss"),
      volume = scale("volume");
    const front = new Set(frontier(input));
    return input
      .map((x) => ({
        ...x,
        front: front.has(x),
        score: (1 - volumeWeight) * loss(x) + volumeWeight * volume(x),
      }))
      .sort(
        (a, b) =>
          a.score - b.score ||
          a.loss - b.loss ||
          a.volume - b.volume ||
          a.id - b.id,
      );
  }
  return { profile, solve, field, calculate, u, frontier, rank, mu };
})();
