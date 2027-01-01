const dialog = $("dialog"),
  clamp = (x, a, b) => Math.max(a, Math.min(x, b));
let drag,
  messageTimer,
  editor = null,
  after = "",
  sketch = null,
  selectedNode = 2;
function notify(text) {
  $("live").textContent = text;
  clearTimeout(messageTimer);
  messageTimer = setTimeout(() => ($("live").textContent = ""), 3000);
}
function cam(k) {
  return st.camera[k] || (st.camera[k] = { x: 0, y: 0, z: 1, b: 1, c: 1 });
}
function applyCamera() {
  document.querySelectorAll(".viewport").forEach((v) => {
    const k = v.dataset.view,
      d = cam(k),
      im = v.querySelector(".plane");
    v.classList.toggle("selected", k === st.active);
    if (!im) return;
    im.style.transform =
      "translate(" + d.x + "px," + d.y + "px) scale(" + d.z + ")";
    const pic = im.querySelector("image");
    pic.style.filter = "brightness(" + d.b + ") contrast(" + d.c + ")";
    im.style.opacity = st.p === 1 ? st.wall / 100 : 1;
  });
  $("zoom").textContent = Math.round(100 * cam(st.active).z) + "%";
  const foot = $("toolhint");
  if (foot)
    foot.textContent =
      st.mode === "level"
        ? "Drag left or right for contrast, up or down for brightness."
        : st.mode === "zoom"
          ? "Drag up or scroll to enlarge. Press F to fit."
          : "Drag to pan. Scroll to zoom. Double-click to enlarge.";
}
function adjust(k, partial) {
  const keys = st.link ? ["A", "B", "C", "D"] : [k];
  keys.forEach((key) => Object.assign(cam(key), partial));
  applyCamera();
}
function zoomBy(factor, k = st.active, at = null) {
  const d = cam(k),
    z = clamp(d.z * factor, 0.6, 4),
    x = at ? at.x : 0,
    y = at ? at.y : 0;
  adjust(k, { z, x: x - ((x - d.x) * z) / d.z, y: y - ((y - d.y) * z) / d.z });
}
function moveTo(n) {
  st.p = n;
  st.camera = {};
  st.focus = "";
  st.active = n === 0 || (n === 1 && st.layout !== "Exterior") ? "B" : "A";
  st.mode = "pan";
  if (n === 2 && !ids.includes(st.sel)) {
    st.comp = st.sel;
    st.sel = "047";
  }
  if (n === 2 && st.only && st.saved.length && !st.saved.includes(st.sel))
    st.only = false;
  if (innerWidth <= 820) st.rail = false;
  draw();
}
function choose(n, side) {
  if (st[side] === n) return;
  const other = side === "sel" ? "comp" : "sel";
  if (st[other] === n) st[other] = st[side];
  st[side] = n;
  st.camera = {};
  st.active = side === "sel" ? "A" : "B";
}
function sectionDialog(
  title,
  body,
  go = "",
  action = "dismiss",
  cancel = "Close",
) {
  dialog.innerHTML = `<div class="pophead"><h2 id="popTitle">${title}</h2>${btn("dismiss", "", "x", "", "Close dialog")}</div><div class="popbody">${body}</div><div class="popfoot">${btn("dismiss", cancel, "", "control")}${go ? btn(action, go, "", "primary") : ""}</div>`;
  dialog.setAttribute("aria-labelledby", "popTitle");
  if (!dialog.open) dialog.showModal();
  dialog.querySelector("button").focus({ preventScroll: true });
}
function sketchGraph() {
  let x = 210 + sketch.shift,
    h = 75 - sketch.bow;
  return `<svg viewBox="0 0 420 170" aria-label="Cross section of the manual patch" style="background:#101115"><path d="M12 148H408" stroke="#8b9299"/><path d="M${x - 119} 148Q${x} ${2 * h - 148} ${x + 119} 148Z" fill="#669fe34d" stroke="#88bdfd" stroke-width="2"/>${[-119, 119].map((l) => '<circle cx="' + (x + l) + '" cy="148" r="5" fill="#ffc073"/>').join("")}</svg>`;
}
function editArt() {
  return frame("detail", guide(editor, true), "editable");
}
function openPanel(a) {
  const pop = sectionDialog;
  switch (a) {
    case "case":
      pop(
        "Study information",
        kv("Local case", html(current.name)) +
          kv("Study", "Synthetic whole-heart MRI") +
          kv("Source", "Embedded artwork") +
          kv("Input formats planned", "DICOM, NIfTI") +
          hint(
            "This prototype contains a single example. Patient file import is unavailable.",
          ),
        "Reset example",
        "reset",
      );
      break;
    case "reset":
      pop(
        "Reset active case?",
        `<p>Clear contour edits, review decisions, saved designs and study settings for this case? This change will be saved automatically.</p>`,
        "Reset example",
        "clear",
        "Cancel",
      );
      break;
    case "help":
      pop(
        "Baffle Planner",
        `<p>This is an interactive design study. The case, clinical values and images are illustrative. No scans are analyzed.</p>` +
          kv("Switch workspaces", "1–4") +
          kv("Toggle the inspector", "I") +
          kv("Pan, zoom or window", "P, Z, W") +
          kv("Link views or fit", "L, F") +
          kv("Maximize view", "Double-click") +
          kv("Browse candidate designs", "[ and ]") +
          kv("Close a panel", "Esc") +
          hint(
            "Direct navigation skips the guided review. Accepted edits save locally. Open the folder to manage cases.",
          ),
        "Start review",
        "start",
      );
      break;
    case "seg":
      pop(
        "Segmentation layers",
        kv("Chambers", "Whole-heart model") +
          kv("VSD boundary", "VSD-RimNet") +
          kv("Review target", "Superior rim") +
          hint(
            "The proposed model would score three sites and trace a 64-point rim around each. This case uses fixed images. Only the axial overlay is interactive.",
          ),
        "Restore overlays",
        "restore",
      );
      break;
    case "edit":
      editor = [...st.edit];
      selectedNode = 2;
      pop(
        "Superior rim",
        `<div id="editor">${editArt()}</div><div class="row">${btn("nodeprev", "", "back", "control", "Previous control point")}<span id="node">Point 3 of 5</span>${btn("nodenext", "", "next", "control", "Next control point")}${btn("higher", "Up", "up", "control")}${btn("lower", "Down", "down", "control")}${btn("resetguide", "Reset", "undo", "control")}</div>` +
          hint(
            "Drag a point vertically or use the controls above. The blue line is your guide. The example values remain fixed.",
          ),
        "Mark reviewed",
        "review",
        "Cancel",
      );
      break;
    case "surface":
      pop(
        "Surface model",
        kv("Proposed method", "Marching Cubes") +
          kv("Illustrations", "Exterior, oblique section") +
          hint(
            "The model views use fixed projections. The future surface builder needs a segmented volume and a reviewed mesh before STL export.",
          ),
      );
      break;
    case "approve":
    case "measure":
      pop(
        "Anatomy review",
        kv("VSD opening", "94 mm²") +
          kv("Aortic annulus", "13.1 mm diameter") +
          kv("Tricuspid attachments", "Protected") +
          kv(
            "Superior rim",
            st.review ? "Reviewed" : "Pending",
            st.review ? "accent" : "warn",
          ) +
          hint(
            "These measurements belong to the illustration. Review the opening, target and protected region before continuing.",
          ),
        st.review ? "Confirm anatomy" : "Review rim first",
        st.review ? "verify" : "reviewfirst",
      );
      break;
    case "limits":
      pop(
        "Screening limits",
        kv("Minimum RVOT area", st.limit + " mm²") +
          kv("Valve attachments", "Protected in plan") +
          hint(
            "The right ventricular outflow tract (RVOT) is the passage toward the lungs. Only the area is checked here. Valve clearance and tissue suitability require anatomical data.",
          ),
      );
      break;
    case "generate":
      pop(
        "DPBS settings",
        kv("Requested designs", st.gen) +
          kv("Route", "VSD to aorta") +
          kv("Attachment line", st.move ? "Movable" : "Fixed") +
          kv("Rim variation", st.variation ? "Enabled" : "Disabled") +
          kv(
            "Examples meeting the limit",
            ids.filter((n) => ok(n)).length + " of 6",
          ) +
          hint(
            "The gallery uses six preloaded illustrations. Only the area filter acts on these examples. Generating new anatomy requires the future 3D solver.",
          ),
        "View gallery",
        "all",
      );
      break;
    case "manual":
      sketch = { shift: st.shift, bow: st.bow };
      pop(
        "Manual patch sketch",
        `<div id="sketch">${sketchGraph()}</div>` +
          range("Attachment offset", "shift", -75, 75, " px") +
          range("Arch adjustment", "bow", -55, 40, " px") +
          hint(
            "This cross-section records an alternative shape for review. It has no simulated results and stays separate from the reference row.",
          ),
        "Save sketch",
        "draft",
        "Cancel",
      );
      break;
    case "opt":
      pop(
        "Optimization settings",
        kv("Planned surrogate", "Gaussian process") +
          kv("CFD budget", st.budget + " runs") +
          kv("Rim variation", st.variation ? "On" : "Off") +
          hint(
            "The budget configures a future run. The table uses illustrative values for simulation and prediction. No solver is connected.",
          ),
        "Compare designs",
        "comparetab",
      );
      break;
    case "info":
      pop(
        "Reading the comparison",
        `<p>ML identifies an example of a surrogate prediction. CFD identifies an example of a flow simulation. Both use fictional values here.</p><p>The trade-off curve connects passing designs for which no other option improves one measure without worsening the other.</p><p>Robustness applies the same area limit after an illustrative change to the rim. A passing area check does not establish feasibility.</p>`,
      );
      break;
    case "report": {
      const stress = st.tab === 2;
      if (!all.some((n) => ok(n, stress ? 6 : 4)))
        pop(
          "No qualifying designs",
          `<p>Every ${stress ? "perturbed" : "baseline"} area falls below ${st.limit} mm². Review the screening settings. No report was produced.</p>`,
          "Review settings",
          "reopen",
        );
      else
        pop(
          "Export comparison",
          kv("Case", html(current.name)) +
            kv("View A", nameOf(st.sel)) +
            kv("View B", nameOf(st.comp)) +
            kv("Area limit", st.limit + " mm²") +
            kv("Format", "HTML") +
            hint(
              "The report includes all eight examples, their sources, both area checks and your review status. It is labeled as a synthetic demonstration.",
            ),
          "Download report",
          "download",
          "Cancel",
        );
      break;
    }
  }
}
function reportContent() {
  const rows = firsts()
    .map((n) => {
      let d = examples[n];
      return (
        "<tr>" +
        [
          n === st.sel ? "A" : n === st.comp ? "B" : "",
          n,
          source(n),
          d[5].toFixed(1),
          d[4],
          ok(n) ? "Pass" : "Below",
          d[6],
          ok(n, 6) ? "Pass" : "Below",
        ]
          .map((v) => "<td>" + v + "</td>")
          .join("") +
        "</tr>"
      );
    })
    .join("");
  return `<!doctype html><html lang="en"><meta charset="utf-8"><title>${html(current.name)} | Example comparison</title><style>body{margin:5% auto;padding:0 3%;max-width:960px;font:15px/1.5 Arial;color:#242b33}table{border-collapse:collapse;font-variant-numeric:tabular-nums;width:100%}td,th{padding:8px;text-align:right;border-bottom:1px solid #bbc4cd}th{background:#e6ebed}aside{border-left:4px solid #ae570e;padding:9px;background:#fff1d5}</style><h1>Baffle Planner / ${html(current.name)}</h1><aside>Synthetic case. All data are illustrative. No clinical use.</aside>
 <p>Rim review ${st.review ? "complete" : "pending"}. Anatomy review ${st.verified ? "complete" : "pending"}. Saved designs ${st.saved.join(", ") || "none"}.</p>
 <p>Requested designs ${st.gen}. CFD budget ${st.budget}. Attachment line ${st.move ? "movable" : "fixed"}. Rim variation ${st.variation ? "on" : "off"}. ${st.sketched ? "A separate manual sketch has no simulation data." : ""}</p>
 <h2>Comparison</h2><p>Minimum RVOT area ${st.limit} mm². Both checks apply only to area. No design is recommended.</p>
 <table><thead><tr>${["View", "Design", "Source", "Drop (mmHg)", "Area (mm²)", "Check", "Changed area (mm²)", "Check"].map((v) => "<th>" + v + "</th>").join("")}</tr></thead><tbody>${rows}</tbody></table>
 <p>ML and CFD indicate example data sources. No scans, learned models or numerical flow solvers were used. The changed area shows one synthetic perturbation.</p></html>`;
}
function download() {
  const url = URL.createObjectURL(
      new Blob([reportContent()], { type: "text/html" }),
    ),
    a = document.createElement("a");
  a.href = url;
  a.download = "Demo-" + current.id.slice(0, 8) + "-Comparison.html";
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 6000);
}
function updateGuide() {
  const canvas = $("editor");
  if (canvas) {
    canvas.innerHTML = editArt();
    $("node").textContent = "Point " + (selectedNode + 1) + " of 5";
    canvas
      .querySelectorAll("circle:not(.anchor)")
      [selectedNode].setAttribute("fill", "#ffd180");
  }
}
function action(value) {
  const [a, k] = value.split(":");
  if (a.startsWith("project-")) return projectAction(a.slice(8), k);
  if (busy) return;
  if (a === "dismiss") {
    after = "";
    dialog.close();
    return;
  }
  if (["nodeprev", "nodenext", "higher", "lower", "resetguide"].includes(a)) {
    if (a === "resetguide") editor = [0, 0, 0, 0, 0];
    else if (a.startsWith("node"))
      selectedNode = (selectedNode + (a === "nodeprev" ? 4 : 1)) % 5;
    else
      editor[selectedNode] = clamp(
        editor[selectedNode] + (a === "higher" ? -2 : 2),
        -28,
        28,
      );
    return updateGuide();
  }
  if (dialog.open) dialog.close();
  switch (a) {
    case "stage":
      after = "";
      return moveTo(+k);
    case "start":
      moveTo(0);
      st.rail = true;
      return draw();
    case "clear":
      st = create();
      after = "";
      return draw();
    case "fit":
      st.camera = {};
      return applyCamera();
    case "mode":
      st.mode = k;
      break;
    case "expand":
      st.focus = st.focus ? "" : k;
      st.active = k;
      break;
    case "exitview":
      st.focus = "";
      break;
    case "link":
      st.link = !st.link;
      if (st.link) adjust(st.active, { ...cam(st.active) });
      break;
    case "in":
      return zoomBy(1.15);
    case "out":
      return zoomBy(1 / 1.15);
    case "rail":
      if (st.focus) st.focus = "";
      else st.rail = !st.rail;
      break;
    case "next":
      if (st.p === 0) {
        if (st.review) return moveTo(1);
        after = "anatomy";
        openPanel("edit");
        return updateGuide();
      }
      if (st.p === 1) {
        if (st.verified) return moveTo(2);
        after = "tunnels";
        return openPanel("approve");
      }
      if (st.p === 2) {
        st.tab = 0;
        st.sort = 0;
        return moveTo(3);
      }
      return openPanel("report");
    case "reviewfirst":
      after = after === "tunnels" ? "tunnels" : "verify";
      openPanel("edit");
      return updateGuide();
    case "review":
      if (st.edit.some((a, i) => a !== editor[i])) st.verified = false;
      st.edit = [...editor];
      st.review = true;
      flush().catch(() => {});
      if (after === "anatomy") {
        after = "";
        return moveTo(1);
      }
      if (after === "tunnels" || after === "verify") {
        draw(true);
        return openPanel("approve");
      }
      notify("Rim marked as reviewed");
      break;
    case "verify":
      st.verified = true;
      if (after === "tunnels") {
        after = "";
        return moveTo(2);
      }
      after = "";
      notify("Anatomy reviewed");
      break;
    case "layout":
      st.layout = k;
      st.camera = {};
      st.active = k === "Exterior" ? "A" : "B";
      break;
    case "mark":
      after = "";
      openPanel(+k === 0 ? "edit" : "measure");
      if (+k === 0) updateGuide();
      return;
    case "mask":
      st.mask[+k] = !st.mask[+k];
      break;
    case "restore":
      st.mask = [true, true, true];
      st.opacity = 55;
      break;
    case "choose":
    case "pick":
    case "compare":
      choose(k, a === "compare" ? "comp" : "sel");
      break;
    case "prev":
    case "nextid": {
      const arr = st.only ? st.saved : ids;
      if (!arr.length) return;
      choose(
        arr[
          (arr.indexOf(st.sel) + (a === "prev" ? -1 : 1) + arr.length) %
            arr.length
        ],
        "sel",
      );
      break;
    }
    case "draft":
      st.sketched = true;
      Object.assign(st, sketch);
      notify("Sketch added to this case");
      break;
    case "save":
      if (st.saved.includes(st.sel)) {
        st.saved = st.saved.filter((n) => n !== st.sel);
        if (st.only && st.saved.length) choose(st.saved[0], "sel");
        else if (!st.saved.length) st.only = false;
      } else st.saved.push(st.sel);
      break;
    case "all":
      st.only = false;
      break;
    case "saved":
      st.only = true;
      if (st.saved.length && !st.saved.includes(st.sel))
        choose(st.saved[0], "sel");
      break;
    case "swap":
      choose(st.comp, "sel");
      break;
    case "tab":
      st.tab = +k;
      st.sort = 0;
      break;
    case "comparetab":
      st.tab = 0;
      st.sort = 0;
      break;
    case "sort":
      st.order = st.sort === +k + 1 ? -st.order : 1;
      st.sort = +k + 1;
      break;
    case "reopen":
      st.focus = "";
      st.rail = true;
      st.collapsed["Area screening"] = false;
      draw();
      document.querySelector("[data-key=limit]")?.focus();
      return;
    case "download":
      download();
      return;
    default:
      after = "";
      openPanel(a);
      if (a === "edit") updateGuide();
      return;
  }
  draw(true);
}
function setup() {
  const closest = (t, sel) => t.closest?.(sel);
  let pendingRedraw = false,
    pointerHeld = false;
  function refreshCommitted() {
    if (!pendingRedraw) return;
    pendingRedraw = false;
    if (!drag) draw(true);
  }
  document.addEventListener(
    "pointerdown",
    () => {
      pointerHeld = true;
    },
    true,
  );
  function releasePointer() {
    pointerHeld = false;
    if (pendingRedraw) setTimeout(refreshCommitted, 0);
  }
  document.addEventListener("pointerup", releasePointer, true);
  document.addEventListener("pointercancel", releasePointer, true);

  document.addEventListener("click", (e) => {
    const b = closest(e.target, "[data-act]");
    if (b) action(b.dataset.act);
  });
  dialog.addEventListener("cancel", (e) => {
    if (busy) e.preventDefault();
    else after = "";
  });
  document.addEventListener("input", (e) => {
    const el = e.target,
      k = el.dataset.key;
    if (!k || el.type !== "range") return;
    const obj = el.closest("dialog") ? sketch : st;
    obj[k] = +el.value;
    if (obj === st) queueSave();
    el.closest(".range").querySelector("output").textContent =
      el.value + el.dataset.unit;
    el.style.setProperty(
      "--pct",
      ((el.value - el.min) * 100) / (el.max - el.min) + "%",
    );
    if (k === "opacity") {
      const ov = $("axialOverlay");
      if (ov)
        ov.querySelectorAll("[fill-opacity]").forEach((p) =>
          p.setAttribute("fill-opacity", st.opacity / 165),
        );
    } else if (k === "wall") applyCamera();
    else if ($("sketch")) $("sketch").innerHTML = sketchGraph();
  });
  document.addEventListener("change", (e) => {
    const el = e.target,
      k = el.dataset.key;
    if (!k || el.type === "range") return;
    if (el.type === "number") {
      if (el.value === "") {
        el.value = st[k];
        return;
      }
      let v = clamp(+el.value, +el.min, +el.max);
      st[k] = Math.round(v / +el.step) * +el.step;
      el.value = st[k];
      if (pointerHeld) {
        pendingRedraw = true;
        return;
      }
      const keepField = document.activeElement === el;
      draw(true);
      if (keepField)
        document
          .querySelector('[data-key="' + k + '"]')
          ?.focus({ preventScroll: true });
      return;
    } else if (el.type === "checkbox") st[k] = el.checked;
    else choose(el.value, k);
    draw(true);
    document
      .querySelector('[data-key="' + k + '"]')
      ?.focus({ preventScroll: true });
  });
  function nodeMove(e) {
    const svg = document.querySelector("#editor svg");
    if (!svg) return;
    const p = svg.createSVGPoint();
    p.x = e.clientX;
    p.y = e.clientY;
    const y = p.matrixTransform(svg.getScreenCTM().inverse()).y;
    editor[selectedNode] = clamp(
      Math.round(y - controls[selectedNode][1]),
      -28,
      28,
    );
    updateGuide();
  }
  document.addEventListener("pointerdown", (e) => {
    if (e.target.classList.contains("anchor")) {
      selectedNode = +e.target.dataset.i;
      drag = { edit: true };
      $("editor").setPointerCapture(e.pointerId);
      nodeMove(e);
      return;
    }
    const view = closest(e.target, ".viewport");
    if (!view || closest(e.target, "button") || e.button !== 0 || dialog.open)
      return;
    const k = view.dataset.view;
    st.active = k;
    drag = { k, view, x: e.clientX, y: e.clientY, ...{ old: { ...cam(k) } } };
    view.classList.add("drag");
    view.setPointerCapture(e.pointerId);
    applyCamera();
  });
  document.addEventListener("pointermove", (e) => {
    if (!drag) return;
    if (drag.edit) {
      nodeMove(e);
      return;
    }
    const { old, k, view } = drag,
      dx = e.clientX - drag.x,
      dy = e.clientY - drag.y;
    if (st.mode === "pan")
      adjust(k, {
        x: clamp(
          old.x + dx,
          -view.clientWidth * old.z * 0.72,
          view.clientWidth * old.z * 0.72,
        ),
        y: clamp(
          old.y + dy,
          -view.clientHeight * old.z * 0.72,
          view.clientHeight * old.z * 0.72,
        ),
      });
    if (st.mode === "zoom")
      adjust(k, { z: clamp(old.z * Math.exp(-dy * 0.009), 0.6, 4) });
    if (st.mode === "level")
      adjust(k, {
        b: clamp(old.b - dy / 150, 0.3, 2.8),
        c: clamp(old.c + dx / 160, 0.35, 2.8),
      });
  });
  function release() {
    if (drag?.view) drag.view.classList.remove("drag");
    drag = null;
  }
  document.addEventListener("pointerup", release);
  document.addEventListener("pointercancel", release);
  document.addEventListener("dblclick", (e) => {
    const view = closest(e.target, ".viewport");
    if (view && !closest(e.target, "button") && !dialog.open)
      action("expand:" + view.dataset.view);
  });
  document.addEventListener(
    "wheel",
    (e) => {
      const view = closest(e.target, ".viewport");
      if (!view || e.ctrlKey || dialog.open || innerWidth <= 620) return;
      e.preventDefault();
      const r = view.getBoundingClientRect();
      st.active = view.dataset.view;
      zoomBy(Math.exp(clamp(-0.0018 * e.deltaY, -0.32, 0.32)), st.active, {
        x: e.clientX - r.left - r.width / 2,
        y: e.clientY - r.top - r.height / 2,
      });
    },
    { passive: false },
  );
  document.addEventListener("keydown", (e) => {
    if (e.ctrlKey || e.altKey || e.metaKey || e.target.matches("input,select"))
      return;
    if (
      e.target.tagName === "g" &&
      e.target.dataset.act &&
      [" ", "Enter"].includes(e.key)
    ) {
      e.preventDefault();
      return action(e.target.dataset.act);
    }
    if (dialog.open || busy) return;
    const k = e.key.toLowerCase();
    if (k === "escape" && st.focus) return action("exitview");
    if (k === "escape" && innerWidth <= 820 && st.rail) return action("rail");
    const map = {
      p: "mode:pan",
      z: "mode:zoom",
      w: "mode:level",
      l: "link",
      i: "rail",
      f: "fit",
      "?": "help",
      "+": "in",
      "-": "out",
    };
    if (st.p === 2) {
      map["["] = "prev";
      map["]"] = "nextid";
    }
    if (/^[1-4]$/.test(k)) return action("stage:" + (+k - 1));
    if (k === "arrowleft" || k === "arrowright")
      return moveTo(clamp(st.p + (k === "arrowleft" ? -1 : 1), 0, 3));
    if (map[k]) {
      e.preventDefault();
      action(map[k]);
    }
  });
  const narrow = matchMedia("(max-width:820px)");
  narrow.addEventListener("change", () => {
    st.rail = !narrow.matches;
    draw();
  });
  draw();
}
