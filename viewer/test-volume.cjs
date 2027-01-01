const { readFileSync } = require("node:fs");
const { join } = require("node:path");
const assert = require("node:assert/strict");
const { nifti, canonical, segmentMeshes } = require("./volume.js");

function open(name) {
  return new Blob([readFileSync(join(__dirname, "..", "data", name + ".nii"))]);
}
async function main() {
  const scan = await nifti(open("phantom")),
    labels = await nifti(open("labels"));
  const study = canonical(scan, labels);
  assert.deepEqual(study.shape, [96, 96, 96]);
  assert.equal(study.layers.length, 2);
  const surface = segmentMeshes(study);
  assert.ok(surface.byteLength > 0);
  console.log(
    "Read two synthetic regions and built",
    surface.byteLength,
    "bytes of surface geometry.",
  );
  labels.M[0][3] += 10;
  assert.throws(() => canonical(scan, labels), /same grid/);
  console.log("Rejected labels on an incompatible grid.");
}
main().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
