const axes = [
  [1, 0, 0],
  [0, 1, 0],
  [0, 0, 1],
];
const plus = (a, b, f = 1) => a.map((x, i) => x + f * b[i]),
  sub = (a, b) => plus(a, b, -1),
  mul = (a, f) => a.map((x) => x * f);
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2],
  unit = (a) => mul(a, 1 / (Math.hypot(...a) || 1));
const cross = ([a, b, c], [x, y, z]) => [
    b * z - c * y,
    c * x - a * z,
    a * y - b * x,
  ],
  clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const avg = (a) =>
  mul(
    a.reduce((s, q) => plus(s, q), [0, 0, 0]),
    1 / a.length,
  );
function merge(parts) {
  const out = new Uint8Array(parts.reduce((s, p) => s + p.byteLength, 0));
  let k = 0;
  for (const p of parts) {
    out.set(new Uint8Array(p), k);
    k += p.byteLength;
  }
  return out.buffer;
}
const check = (ok, msg) => {
  if (!ok) throw Error(msg);
};
const limitBytes = 256 * 1024 * 1024;
function validateShape(shape) {
  check(
    shape.length === 3 &&
      shape.every((x) => Number.isInteger(x) && x > 1 && x <= 1536) &&
      shape.reduce((a, b) => a * b) <= 48000000,
    "Use a single 3D volume up to 48 million voxels.",
  );
}
async function inflateFile(file) {
  let raw = await file.arrayBuffer();
  if (new Uint8Array(raw)[0] === 31 && new Uint8Array(raw)[1] === 139) {
    const reader = file
      .stream()
      .pipeThrough(new DecompressionStream("gzip"))
      .getReader();
    let size = 0;
    const chunks = [];
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      size += value.byteLength;
      check(size <= limitBytes, "Expanded file exceeds 256 MiB.");
      chunks.push(value);
    }
    raw = await new Blob(chunks).arrayBuffer();
  }
  return raw;
}
async function nifti(file) {
  const raw = await inflateFile(file),
    d = new DataView(raw),
    le = d.getInt32(0, true) === 348;
  const i = (k) => d.getInt16(k, le),
    f = (k) => d.getFloat32(k, le),
    dim = [i(42), i(44), i(46)];
  check(
    d.getInt32(0, le) === 348 &&
      d.getUint8(344) === 110 &&
      d.getUint8(345) === 43,
    "Select a single-file NIfTI-1 image.",
  );
  check(
    i(40) === 3 || (i(40) === 4 && i(48) === 1),
    "Only single 3D scans are supported.",
  );
  validateShape(dim);
  const unitCode = d.getUint8(123) & 7;
  check(unitCode === 2, "NIfTI units must be millimeters.");
  const fn = {
    2: "Uint8",
    4: "Int16",
    8: "Int32",
    16: "Float32",
    64: "Float64",
    256: "Int8",
    512: "Uint16",
    768: "Uint32",
  }[i(70)];
  check(fn, "Unsupported voxel type. Choose a scalar NIfTI-1 image.");
  const len = dim.reduce((a, b) => a * b),
    offset = f(108),
    stride = parseInt(fn.match(/\d+/)[0]) / 8;
  check(
    offset >= 352 &&
      offset + stride * len <= raw.byteLength &&
      Number.isInteger(offset),
    "Truncated NIfTI volume.",
  );
  const val = new Float32Array(len),
    s = f(112) || 1,
    t = f(112) && Number.isFinite(f(116)) ? f(116) : 0;
  for (let j = 0; j < len; j++)
    val[j] = d["get" + fn](offset + j * stride, le) * s + t;
  let M;
  if (i(254) > 0)
    M = [0, 1, 2].map((a) => [0, 1, 2, 3].map((b) => f(280 + 16 * a + 4 * b)));
  else {
    check(i(252) > 0, "The scan needs a qform or sform orientation.");
    let b = f(256),
      c = f(260),
      z = f(264),
      a = Math.sqrt(Math.max(0, 1 - b * b - c * c - z * z));
    const sp = [f(80), f(84), f(88) * (f(76) < 0 ? -1 : 1)];
    M = [
      [1 - 2 * (c * c + z * z), 2 * (b * c - a * z), 2 * (b * z + a * c)],
      [2 * (b * c + a * z), 1 - 2 * (b * b + z * z), 2 * (c * z - a * b)],
      [2 * (b * z - a * c), 2 * (c * z + a * b), 1 - 2 * (b * b + c * c)],
    ].map((v, k) => [...v.map((x, j) => x * sp[j]), f(268 + 4 * k)]);
  }
  return { dim, val, M };
}
async function dicom(files) {
  check(
    files.length > 1 && files.length <= 1536,
    "Choose every slice in one DICOM MRI series.",
  );
  let series,
    normal,
    U,
    V,
    spacing,
    dim,
    slices = [],
    first;
  const ras = (v) => [-v[0], -v[1], v[2]];
  for (const file of files) {
    const bytes = new Uint8Array(await file.arrayBuffer()),
      ds = dicomParser.parseDicom(bytes);
    const str = (k) => ds.string("x" + k),
      vec = (k) => String(str(k)).split("\\").map(Number);
    const px = ds.elements.x7fe00010,
      format = str("00020010"),
      id = str("0020000e");
    check(
      str("00080060") === "MR" &&
        id &&
        px &&
        ["1.2.840.10008.1.2", "1.2.840.10008.1.2.1"].includes(format) &&
        +(str("00280008") || 1) === 1 &&
        ds.uint16("x00280002") === 1,
      "Use single-frame uncompressed little-endian MR slices.",
    );
    const w = ds.uint16("x00280011"),
      h = ds.uint16("x00280010"),
      bits = ds.uint16("x00280100"),
      stored = ds.uint16("x00280101"),
      signed = ds.uint16("x00280103") === 1;
    check(
      [8, 16].includes(bits) &&
        stored > 0 &&
        stored <= bits &&
        ds.uint16("x00280102") === stored - 1 &&
        px.length >= (w * h * bits) / 8,
      "Unsupported DICOM pixel representation.",
    );
    const pos = ras(vec("00200032")),
      ori = vec("00200037"),
      sp = vec("00280030");
    check(
      pos.length === 3 &&
        ori.length === 6 &&
        sp.length === 2 &&
        [...pos, ...ori, ...sp].every(Number.isFinite),
      "Missing DICOM geometry.",
    );
    if (!series) {
      series = id;
      first = ori;
      spacing = sp;
      dim = [w, h, files.length];
      validateShape(dim);
      U = ras(ori.slice(0, 3));
      V = ras(ori.slice(3));
      normal = unit(cross(U, V));
    }
    check(
      id === series &&
        w === dim[0] &&
        h === dim[1] &&
        ori.every((x, j) => Math.abs(x - first[j]) < 0.0001) &&
        sp.every((x, j) => Math.abs(x - spacing[j]) < 0.0001),
      "Choose a single series with matching dimensions, orientation and spacing.",
    );
    const view = new DataView(bytes.buffer, px.dataOffset, px.length),
      data = new Float32Array(w * h);
    for (let i = 0; i < data.length; i++) {
      let v =
        (bits === 8 ? view.getUint8(i) : view.getUint16(i * 2, true)) &
        ((1 << stored) - 1);
      if (signed && v >= 1 << (stored - 1)) v -= 1 << stored;
      data[i] = v;
    }
    const slope = +(str("00281053") || 1),
      bias = +(str("00281052") || 0);
    for (let i = 0; i < data.length; i++) data[i] = data[i] * slope + bias;
    slices.push({ p: pos, z: dot(pos, normal), data });
  }
  slices.sort((a, b) => a.z - b.z);
  const dz = (slices.at(-1).z - slices[0].z) / (slices.length - 1),
    base = slices[0].p,
    val = new Float32Array(dim.reduce((a, b) => a * b));
  check(
    dz > 0.001 &&
      slices.every(
        (s, i) =>
          Math.hypot(...sub(s.p, plus(base, normal, dz * i))) <
          Math.max(0.02, 0.01 * dz),
      ),
    "Slices overlap, are missing, or have inconsistent spacing.",
  );
  slices.forEach((s, i) => val.set(s.data, i * s.data.length));
  return {
    dim,
    val,
    M: base.map((o, k) => [
      U[k] * spacing[1],
      V[k] * spacing[0],
      normal[k] * dz,
      o,
    ]),
  };
}
function canonical(scan, label) {
  const { dim, M, val } = scan;
  if (label)
    check(
      label.dim.every((d, i) => d === dim[i]) &&
        M.flat().every((x, i) => Math.abs(x - label.M.flat()[i]) < 0.001),
      "The segmentation must have the same grid and orientation as the MRI.",
    );
  const vecs = [0, 1, 2].map((i) => M.map((r) => r[i])),
    length = vecs.map((v) => Math.hypot(...v)),
    dirs = vecs.map(unit);
  check(
    length.every((x) => x > 0 && Number.isFinite(x)) &&
      Math.abs(dot(cross(dirs[0], dirs[1]), dirs[2])) > 0.9999,
    "Unsupported affine. Resample the scan to an orthogonal grid.",
  );
  const axesUsed = new Set(),
    spacing = M.map((_, i) => {
      const order = [0, 1, 2].sort(
        (a, b) => Math.abs(dirs[b][i]) - Math.abs(dirs[a][i]),
      );
      const j = order.find((x) => !axesUsed.has(x));
      axesUsed.add(j);
      return length[j];
    });
  const origin = M.map(
    (r) => r[3] + dim.reduce((s, x, i) => s + Math.min(0, (x - 1) * r[i]), 0),
  );
  const shape = M.map(
    (r, i) =>
      1 +
      Math.ceil(
        dim.reduce((s, x, j) => s + Math.abs((x - 1) * r[j]), 0) / spacing[i] -
          1e-5,
      ),
  );
  validateShape(shape);
  const total = shape.reduce((a, b) => a * b),
    mask = new Uint8Array(total),
    vol = new Uint8Array(total);
  let dist = [];
  for (
    let i = 0;
    i < val.length;
    i += Math.max(1, Math.floor(val.length / 50000))
  )
    if (Number.isFinite(val[i])) dist.push(val[i]);
  dist.sort((a, b) => a - b);
  let low = dist[Math.floor(0.005 * dist.length)],
    high = dist[Math.floor(0.997 * dist.length)];
  if (high <= low) {
    high = dist.at(-1);
    low = dist[0];
  }
  check(high > low, "The scan has no visible intensity range.");
  const start = dirs.map(
    (v, k) =>
      dot(
        v,
        sub(
          origin,
          M.map((r) => r[3]),
        ),
      ) / length[k],
  );
  const delta = dirs.map((v, k) =>
    v.map((x, i) => (x * spacing[i]) / length[k]),
  );
  const [w, h, d] = dim,
    ids = new Set();
  if (label)
    for (const x of label.val)
      check(
        Number.isInteger(x) && x >= 0 && x <= 8,
        "Use a label map with integer structure IDs 1 through 8 and 0 for background.",
      );
  for (let z = 0, idx = 0; z < shape[2]; z++)
    for (let y = 0; y < shape[1]; y++) {
      let [a, b, c] = start.map(
        (v, k) => v + delta[k][1] * y + delta[k][2] * z,
      );
      for (
        let x = 0;
        x < shape[0];
        x++, idx++, a += delta[0][0], b += delta[1][0], c += delta[2][0]
      ) {
        const l = Math.round(a),
          m = Math.round(b),
          n = Math.round(c);
        if (l < 0 || m < 0 || n < 0 || l >= w || m >= h || n >= d) continue;
        const j = l + w * (m + n * h);
        if (label && label.val[j]) {
          mask[idx] = label.val[j];
          ids.add(mask[idx]);
        }
        vol[idx] = clamp(((val[j] - low) * 255) / (high - low), 0, 255);
      }
    }
  const names = [
    "",
    "Left ventricle",
    "Right ventricle",
    "Left atrium",
    "Right atrium",
    "Aorta",
    "Pulmonary artery",
    "Superior vena cava",
    "Inferior vena cava",
  ];
  const layers = [...ids].sort().map((id) => ({ id, name: names[id] })),
    center = shape.map((x) => (x - 1) / 2);
  return {
    shape,
    spacing,
    origin,
    mask,
    vol,
    layers,
    center,
    basis: axes,
    span: 0,
    start: center.map((v, k) => v * spacing[k]),
    cardiac: true,
    imported: true,
  };
}
function segmentMeshes(s) {
  const [w, h, d] = s.shape,
    A = w * h,
    W = w + 1,
    H = h + 1,
    K = W * H;
  const out = s.layers.map(() => ({ index: new Map(), points: [], tris: [] })),
    byId = new Map(s.layers.map((l, j) => [l.id, out[j]]));
  const f = [
    [0, K, K + W, W],
    [1, 1 + W, 1 + W + K, 1 + K],
    [0, 1, 1 + K, K],
    [W, W + K, W + K + 1, W + 1],
    [0, W, W + 1, 1],
    [K, K + 1, K + 1 + W, K + W],
  ];
  let count = 0;
  for (let j = 0; j < s.mask.length; j++) {
    let id = s.mask[j];
    if (!id) continue;
    const x = j % w,
      y = Math.floor(j / w) % h,
      z = Math.floor(j / A),
      base = x + y * W + z * K;
    const { index, points, tris } = byId.get(id);
    const neighbor = [
      x && s.mask[j - 1],
      x < w - 1 && s.mask[j + 1],
      y && s.mask[j - w],
      y < h - 1 && s.mask[j + w],
      z && s.mask[j - A],
      z < d - 1 && s.mask[j + A],
    ];
    for (let k = 0; k < 6; k++)
      if (neighbor[k] !== id) {
        check(
          ++count < 900000,
          "Segmentation surface is too large. Crop the MRI and label map before importing.",
        );
        const indices = f[k].map((l) => {
          const t = base + l;
          if (!index.has(t)) {
            index.set(t, points.length / 3);
            points.push(
              ((t % W) - 0.5) * s.spacing[0],
              ((Math.floor(t / W) % H) - 0.5) * s.spacing[1],
              (Math.floor(t / K) - 0.5) * s.spacing[2],
            );
          }
          return index.get(t);
        });
        tris.push(
          indices[0],
          indices[1],
          indices[2],
          indices[0],
          indices[2],
          indices[3],
        );
      }
  }
  return merge(
    out.map(({ points, tris }) => {
      const n = points.length / 3,
        b = new ArrayBuffer(8 + 24 * n + 4 * tris.length);
      new Uint32Array(b, 0, 2).set([n, tris.length]);
      new Uint32Array(b, 8 + 24 * n).set(tris);
      const v = new Float32Array(b, 8, 6 * n);
      for (let j = 0; j < n; j++)
        for (let k = 0; k < 3; k++) v[6 * j + k] = points[j * 3 + k];
      for (let t = 0; t < tris.length; t += 3) {
        const tri = tris.slice(t, t + 3),
          [a, b, c] = tri.map((j) => points.slice(j * 3, j * 3 + 3)),
          normal = unit(cross(sub(b, a), sub(c, a)));
        for (let j of tri)
          for (let k = 0; k < 3; k++) v[6 * j + k + 3] += normal[k];
      }
      return b;
    }),
  );
}

if (typeof module !== "undefined")
  module.exports = { nifti, canonical, segmentMeshes };
