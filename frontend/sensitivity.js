"use strict";
function bandVisible() {
  return checked("showRim") && checked(page === "mri" ? "band" : "planBand");
}
function setScenarios() {
  const u = study.uncertainty;
  $("scenario").innerHTML = u.scenarios
    .map((s) => '<option value="' + s.index + '">' + s.name + "</option>")
    .join("");
  $("scenario").value = study.index;
  $("primary").disabled = !study.index;
}
function showSensitivity(row) {
  const u = study.uncertainty,
    base = u.scenarios[0],
    s = u.scenarios[study.index],
    r = row.risk;
  const mm = (v) => fixed(v) + " mm";
  const maxCenter = Math.max(...u.scenarios.map((t) => t.delta));
  const pair = (a, b) =>
    '<div class="split"><span>' + a + "</span><b>" + b + "</b></div>";
  $("rimData").innerHTML =
    pair(
      "Primary band width",
      fixed(Math.min(...u.bandWidths)) + "–" + mm(Math.max(...u.bandWidths)),
    ) +
    pair("Max. center shift", mm(maxCenter)) +
    (study.index
      ? pair("Active shift", mm(s.delta)) +
        pair("Active tilt", fixed(s.tilt) + "°")
      : "") +
    '<p>16 shape samples · 6 search shifts<br><span class="warning">Uncalibrated model estimates</span></p>';
  $("riskStats").innerHTML =
    '<div class="split"><h3>Uncertainty · ' +
    active +
    " " +
    num(row.id) +
    '</h3><button id="riskDetail">Details</button></div>' +
    pair("RV mismatch", fixed(r.low[0]) + "–" + fixed(r.high[0]) + "%") +
    pair(
      "Loss · mmHg",
      fixed(r.low[1] * rate, 4) + "–" + fixed(r.high[1] * rate, 4),
    ) +
    pair("Min. area · mm²", fixed(r.low[3]) + "–" + fixed(r.high[3])) +
    '<button id="worst" class="wide">' +
    (r.worst === study.index ? "Viewing worst score" : "View worst score") +
    " · " +
    u.scenarios[r.worst].name +
    "</button>";
  $("worst").disabled = r.worst === study.index;
  on("worst", () => switchScenario(r.worst));
  on("riskDetail", inspectSensitivity);
}
function switchScenario(i) {
  if ($("riskWindow").open) $("riskWindow").close();
  if (study && !loading && study.index !== i) loadStudy(study.study, i);
}
function inspectSensitivity() {
  if (loading || !study) return;
  const u = study.uncertainty,
    r = record(),
    risk = r.risk,
    sc = u.scenarios;
  const worst = sc[risk.worst];
  const table = sc
    .map((s, i) => {
      const [outside, loss, volume, area, score, rank] = risk.tests[i];
      const bar =
        '<i class="bar" style="width:' + fixed(100 * score) + '%"></i>';
      return (
        '<tr class="' +
        (study.index === i ? "current" : "") +
        '"><td><button data-ix="' +
        i +
        '">' +
        s.name +
        "</button></td><td>" +
        fixed(s.delta) +
        "</td><td>" +
        fixed(s.tilt) +
        "</td><td>" +
        fixed(s.gap) +
        "</td><td>" +
        fixed(area) +
        "</td><td>" +
        fixed(loss * rate, 4) +
        "</td><td>" +
        fixed(volume, 2) +
        "</td><td>" +
        fixed(outside) +
        '%</td><td><div class="scoreBar">' +
        bar +
        "<span>" +
        fixed(score, 3) +
        "</span></div></td><td>" +
        rank +
        "</td></tr>"
      );
    })
    .join("");
  $("riskContents").innerHTML =
    "<h2>Uncertainty review · Study " +
    study.study +
    " · " +
    active +
    " " +
    num(r.id) +
    "</h2>" +
    "<p>Primary rank <strong>" +
    risk.primary +
    "</strong> &nbsp; Robust rank <strong>" +
    risk.robust +
    " / 288</strong> &nbsp; Worst score <strong>" +
    worst.name +
    "</strong> &nbsp; Inflow " +
    rate +
    " mL/s</p>" +
    "<p>Click a scenario to inspect its reconstruction. The 16 shape samples keep the primary center and plane fixed. Six new predictions shift the MRI search window by " +
    fixed(u.windowStep) +
    " mm and allow the center, plane and shape to change. All use the same scan.</p>" +
    '<details open><summary>How to read these results</summary><p>The blue band shows the primary model’s 5th–95th percentile radius in each direction. It excludes localization error. The inlet gap is the largest distance from a sampled rim point to the other rim, checked both ways against the fixed primary inlet. All designs share this inlet. <span class="warning">No expert calibration or patient-specific probability is available.</span></p>' +
    "<p>Each row refits the same design settings to that outline. It does not test one fixed physical patch. Lower score is better. RV mismatch counts 50%, estimated viscous loss 25% and volume 25%, scaled across every design and scenario in this study. Robust rank sorts by each design’s highest score. These are exploratory weights. The support is modeled and the RV label stays fixed.</p></details>" +
    '<div class="scrollTests"><table><thead><tr><th>Scenario</th><th>Shift<br>mm</th><th>Tilt<br>deg</th><th>Inlet gap<br>mm</th><th>Min. area<br>mm²</th><th>Loss<br>mmHg</th><th>Vol.<br>mL</th><th>Outside<br>RV</th><th>Score</th><th>Rank</th></tr></thead><tbody>' +
    table +
    "</tbody></table></div>" +
    '<div class="split bottom"><span>Training studies · No full CFD · Research only</span><button id="viewWorst">Inspect worst score · ' +
    worst.name +
    "</button></div>";
  $("riskContents").querySelector("tbody").onclick = (e) => {
    const b = e.target.closest("button");
    if (b) switchScenario(Number(b.dataset.ix));
  };
  on("viewWorst", () => switchScenario(risk.worst));
  $("riskWindow").showModal();
  $("riskWindow").scrollTop = 0;
}
on("inspectRisk", inspectSensitivity);
on("inspectMRI", inspectSensitivity);
on("primary", () => switchScenario(0));
$("scenario").onchange = (e) => switchScenario(Number(e.target.value));
$("band").onchange = () => {
  if (checked("band")) {
    $("vOverlay").checked = true;
    $("showRim").checked = true;
  }
  update();
};
