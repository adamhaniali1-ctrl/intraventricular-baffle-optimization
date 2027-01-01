// CLI check of the real packed geometry used by the browser, without a GPU.
const fs = require("fs"),
  assert = require("assert/strict"),
  path = require("path");
const base = process.argv[2] || "http://127.0.0.1:8796";
class Heart {
  constructor() {
    this.canvas = { addEventListener() {} };
  }
}
const enabled = new Set(["mark", "seams", "showRim", "conflict"]);
const document = { getElementById: (k) => ({ checked: enabled.has(k) }) };
const js = ["shape4", "session"]
  .map((n) =>
    fs.readFileSync(path.join(__dirname, "..", "frontend", n + ".js"), "utf8"),
  )
  .join("\n;\n");
function check(buf, { layers }) {
  let pos = 0;
  for (let layer of layers) {
    const [n, nt] = new Uint32Array(buf, pos, 2);
    pos += 8;
    assert(n > 2 && nt % 3 === 0 && nt > 0);
    const verts = new Float32Array(buf, pos, 6 * n);
    pos += 24 * n;
    const tris = new Uint32Array(buf, pos, nt);
    pos += 4 * nt;
    for (let v of verts)
      if (!Number.isFinite(v)) throw Error("Invalid position or normal");
    for (let v of tris) if (v >= n) throw Error("Vertex out of bounds");
    if (layer.id <= 1) {
      assert.equal(n, 49 * 33);
      assert.equal(nt, 48 * 32 * 6);
      if (!layer.id) this.patch = verts;
      else
        for (let i = 0; i < 49; i++)
          for (let d = 0; d < 3; d++) {
            assert.equal(this.patch[i * 198 + d], verts[i * 198 + 192 + d]);
            assert.equal(this.patch[i * 198 + 192 + d], verts[i * 198 + d]);
          }
    }
  }
  assert.equal(pos, buf.byteLength);
}
async function test() {
  for (const k of ["034", "000", "025", "035"]) {
    const prefix = base + "/api/slicer/" + k + "/";
    study = await (await fetch(prefix + "study")).json();
    study.catalog = await (await fetch(prefix + "catalog")).arrayBuffer();
    assert.equal(study.rows.length, 288);
    const gpu = {
      patch: [],
      load(buf, meta) {
        check.call({}, buf, meta);
        this.patch = meta.layers.map((o) => ({}));
      },
      gl: {
        bindVertexArray() {},
        createBuffer() {},
        bindBuffer() {},
        bufferData(_, t) {
          assert(t.length === 49 * 33 * 3 && t.every(Number.isFinite));
        },
        enableVertexAttribArray() {},
        vertexAttribPointer() {},
      },
    };
    for (let row of study.rows) {
      station = row.id % 49;
      meshData({ load: check }, row, "A", 1);
      meshData(gpu, row, "B", 1);
    }
    console.log(
      k,
      "joined surfaces, marker rings, seams, station and mask overlays passed",
    );
  }
}
new Function(
  "document",
  "Heart",
  "assert",
  "base",
  js + "\n;" + check + "\n;" + test + "\nreturn test()",
)(document, Heart, assert, base).catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
