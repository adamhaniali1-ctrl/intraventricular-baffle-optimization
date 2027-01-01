"use strict";
// A4 vector output. Millimetre coordinates are converted once at page level.
const Report6 = (() => {
  const fixed = (v, d = 1) => v.toFixed(d);
  const ink = "0.08 0.15 0.22",
    blue = "0.07 0.32 0.52",
    gray = "0.31 0.38 0.45",
    red = "0.66 0.21 0.09",
    line = "0.76 0.81 0.85";
  function create(p, image = null) {
    const f = p.flat,
      raw = (s) => new TextEncoder().encode(s);
    let body = "",
      pages = [];
    const draw = (s) => (body += s + "\n");
    const txt = (x, y, t, h = 3.35, b = false, color = ink) => {
      const str = String(t)
        .replace(/[^\x20-\x7e]/g, " ")
        .replace(/[\\()]/g, "\\$&");
      draw(
        `${color} rg BT /F${b ? 2 : 1} ${h} Tf 1 0 0 -1 ${x} ${y} Tm (${str}) Tj ET`,
      );
    };
    const path = (pts, col = ink, w = 0.25, close = false, fill = "") => {
      draw(
        `${col} RG ${w} w ${fill ? fill + " rg" : ""} ` +
          pts
            .map(
              ([x, y], i) => `${x.toFixed(4)} ${y.toFixed(4)} ${i ? "l" : "m"}`,
            )
            .join(" ") +
          (close ? " h" : "") +
          (fill ? " B" : " S"),
      );
    };
    const rule = (y, x = 15, x1 = 195, c = line) =>
      path(
        [
          [x, y],
          [x1, y],
        ],
        c,
      );
    function start(label) {
      body = "q 2.834645669 0 0 -2.834645669 0 841.889764 cm\n";
      txt(
        15,
        16,
        "BAFFLE PLANNER     /     " + p.study + "     /     #" + p.id,
        3.6,
        true,
        blue,
      );
      txt(148, 16, "RESEARCH ONLY", 3.6, true, red);
      rule(20, 15, 195, blue);
      txt(15, 32, label, 7, true);
      txt(
        15,
        40,
        p.code +
          "     /     " +
          p.stamp +
          "     /     " +
          p.q +
          " mL/s assumed inflow",
        3.3,
        false,
        gray,
      );
    }
    function end() {
      rule(273);
      txt(
        15,
        279,
        "HVSMR-2.0, Pace et al. (2024)    doi.org/10.1038/s41597-024-03469-9    CC BY 4.0    /    Cropped MRI and labels",
        3,
        false,
        gray,
      );
      txt(
        15,
        286,
        "Synthetic geometry and unvalidated estimates. Do not use for surgery or patient care.",
        3.35,
        true,
        red,
      );
      txt(189, 286, String(pages.length + 1), 3.4, true);
      pages.push(raw(body + "Q\n"));
    }
    if (image) {
      start("Tunnel plan review");
      const { w, h } = image,
        scale = Math.min(103 / w, 77 / h);
      draw(
        `q ${w * scale} 0 0 ${-h * scale} ${15 + (103 - w * scale) / 2} ${46 + (77 + h * scale) / 2} cm /Heart Do Q`,
      );
      txt(15, 129, "3D view   /   " + image.mode, 3.2, false, gray);
      const d = p.d;
      txt(124, 51, "Geometry", 4.25, true, blue);
      [
        ["Route length", fixed(d.arc) + " mm"],
        ["Peak span", fixed(d.width) + " mm"],
        ["Peak rise", fixed(d.height) + " mm"],
        ["Patch area", fixed(d.area) + " mm2"],
        ["Width / height", p.edit[0] + " / " + p.edit[1] + " %"],
        ["Side / depth", p.edit[2] + " / " + p.edit[3] + " mm"],
        ["Mask flags", p.bad + " / 1519"],
      ].forEach(([a, b], i) => {
        txt(124, 60 + i * 9, a);
        txt(161, 60 + i * 9, b, 3.35, true);
        rule(63 + i * 9, 124);
      });
      txt(15, 144, "Flow comparison", 4.7, true, blue);
      txt(
        15,
        151,
        "Weights     " +
          (100 - p.weight) +
          "% lower loss    /    " +
          p.weight +
          "% lower volume       " +
          p.total +
          " eligible designs" +
          (p.clean ? " with zero flags" : ""),
      );
      const cells = (y, data, b = false, color = ink) =>
        data.forEach((value, i) =>
          txt([15, 50, 74, 107, 139, 170][i], y, value, 3.3, b, color),
        );
      cells(
        162,
        [
          "Design",
          "Rank",
          "Loss (mmHg)",
          "Peak (m/s)",
          "Volume (mL)",
          "RV flags",
        ],
        true,
        gray,
      );
      rule(165);
      [p, p.other].filter(Boolean).forEach((a, i) => {
        cells(
          172 + i * 10,
          [
            "#" + a.id + (i ? "" : "   selected"),
            a.rank || "Out",
            fixed(a.loss * p.q, 3),
            fixed(a.peak * p.q, 3),
            fixed(a.volume, 2),
            a.bad,
          ],
          !i,
        );
        rule(175 + i * 10);
      });
      if (!p.other)
        txt(
          15,
          182,
          "Single design. Select Compare A / B in Flow & optimization to include a second design.",
          3.2,
          false,
          gray,
        );
      txt(15, 197, "Pressure along the selected tunnel", 4, true, blue);
      const rows = p.curve;
      path(
        [
          [36, 202],
          [36, 224],
          [194, 224],
        ],
        gray,
      );
      path(
        rows.map((r) => [
          36 + (158 * r.arc) / d.arc,
          224 - (21 * r.pressure) / p.loss,
        ]),
        blue,
        0.65,
      );
      txt(15, 205, fixed(p.loss * p.q, 3));
      txt(15, 211, "mmHg", 3, false, gray);
      txt(36, 230, "Inlet", 3);
      txt(169, 230, "Outlet / 0 mmHg", 3);
      txt(15, 242, "Interpretation", 4, true, blue);
      txt(
        15,
        249,
        "The model assumes steady flow in a flat-based duct. The pressure estimate covers viscous loss only.",
      );
      txt(
        15,
        255,
        "It omits pulsatility, tissue motion and bend losses. Enclosed volume cannot establish outflow clearance.",
      );
      txt(
        15,
        261,
        "RV flags count samples outside the right ventricular label over the middle 80% of the patch.",
      );
      txt(
        15,
        267,
        "The rank excludes flags from its score. A zero count cannot establish safe placement.",
        3.35,
        true,
        red,
      );
      end();
    }
    start("Patch template");
    txt(
      15,
      52,
      "Flat outline    /    " +
        fixed(f.length, 2) +
        " x " +
        fixed(f.width, 2) +
        " mm    /    " +
        fixed(f.flatArea) +
        " mm2",
      4,
      true,
    );
    const pattern = (cx, cy, k, detail) => {
      const map = ([x, y]) => [cx + k * (x - f.length / 2), cy + k * y];
      path(
        f.outline.map(map),
        ink,
        detail ? 0.34 : 0.16,
        true,
        detail ? "0.91 0.96 0.99" : "",
      );
      if (detail) {
        for (let i = 5; i < 60; i += 5)
          path(f.rows[i].pts.map(map), "0.54 0.71 0.79", 0.18);
        path(
          f.rows.map((r) => map(r.pts[15])),
          blue,
          0.35,
        );
        path(f.rows[0].pts.map(map), red, 0.65);
        path(f.rows.at(-1).pts.map(map), blue, 0.65);
      }
    };
    txt(15, 64, "Actual size   /   1:1", 3.7, true, blue);
    pattern(105, 90, 1, false);
    txt(18, 91, "VSD end", 3.5, true, red);
    txt(169, 91, "Aortic end", 3.5, true, blue);
    path(
      [
        [15, 114],
        [65, 114],
      ],
      ink,
      0.5,
    );
    for (let j = 0; j <= 5; j++)
      path([
        [15 + j * 10, 112],
        [15 + j * 10, 116],
      ]);
    txt(15, 122, "50 mm scale check", 3.2, true);
    txt(
      79,
      115,
      "Print on A4 at 100% actual size. Disable fit to page.",
      3.4,
      true,
    );
    txt(79, 122, "Check the 50 mm line with a ruler after printing.", 3.2);
    rule(129);
    txt(15, 140, "Enlarged view   /   reference only", 4, true, blue);
    pattern(105, 177, Math.min(155 / f.length, 60 / f.width), true);
    txt(15, 216, "VSD end", 3.5, true, red);
    txt(154, 216, "Aortic end", 3.5, true, blue);
    rule(221);
    txt(15, 231, "Flattening error", 4, true, blue);
    txt(
      15,
      239,
      "Mean absolute edge change   " +
        fixed(f.avg, 2) +
        "%           Maximum   " +
        fixed(f.max, 2) +
        "%",
      3.7,
      true,
    );
    txt(
      15,
      247,
      "The flat approximation uses 61 transverse sections. Local lengths and areas can change substantially.",
    );
    txt(
      15,
      254,
      "The outline excludes seam allowance, material stretch, tissue thickness and attachment margins.",
    );
    txt(
      15,
      263,
      "For paper mock-ups only. This is not a surgical cutting guide.",
      3.7,
      true,
      red,
    );
    end();
    const objects = [],
      stream = (s, bytes) => [
        raw("<< " + s + " /Length " + bytes.length + " >>\nstream\n"),
        bytes,
        raw("\nendstream"),
      ];
    objects.push(
      [raw("<< /Type /Catalog /Pages 2 0 R >>")],
      [
        raw(
          "<< /Type /Pages /Count " +
            pages.length +
            " /Kids [" +
            pages.map((_, i) => `${5 + i * 2} 0 R`).join(" ") +
            "] >>",
        ),
      ],
    );
    for (const font of ["Helvetica", "Helvetica-Bold"])
      objects.push([
        raw("<< /Type /Font /Subtype /Type1 /BaseFont /" + font + " >>"),
      ]);
    for (const page of pages) {
      const im = image ? "/XObject << /Heart 9 0 R >>" : "";
      objects.push(
        [
          raw(
            "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595.275591 841.889764] /Resources << /Font << /F1 3 0 R /F2 4 0 R >> " +
              im +
              " >> /Contents " +
              (objects.length + 2) +
              " 0 R >>",
          ),
        ],
        stream("", page),
      );
    }
    if (image)
      objects.push(
        stream(
          "/Type /XObject /Subtype /Image /Width " +
            image.w +
            " /Height " +
            image.h +
            " /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode",
          image.bytes,
        ),
      );
    const parts = [],
      offsets = [];
    let size = 0;
    function put(b) {
      parts.push(b);
      size += b.length;
    }
    put(raw("%PDF-1.4\n%\\BP\n"));
    objects.forEach((obj, i) => {
      offsets.push(size);
      put(raw(i + 1 + " 0 obj\n"));
      obj.forEach(put);
      put(raw("\nendobj\n"));
    });
    const count = objects.length + 1;
    put(
      raw(
        "xref\n0 " +
          count +
          "\n0000000000 65535 f \n" +
          offsets
            .map((k) => String(k).padStart(10, "0") + " 00000 n \n")
            .join("") +
          "trailer\n<< /Size " +
          count +
          " /Root 1 0 R >>\nstartxref\n" +
          size +
          "\n%%EOF\n",
      ),
    );
    return new Blob(parts, { type: "application/pdf" });
  }
  return { create };
})();
