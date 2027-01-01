"use strict";
let current,
  defaults,
  stored = "",
  pending = null,
  failure = null,
  timer,
  busy = false;
const html = (s) =>
  String(s).replace(
    /[&<>"']/g,
    (ch) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        ch
      ],
  );
const snapshot = () =>
  Object.fromEntries(Object.keys(defaults).map((k) => [k, st[k]]));
const encoded = () => JSON.stringify({ name: current.name, state: snapshot() });
const dirty = () => current && encoded() !== stored;
const endpoint = (id) => "/api/cases/" + id;

async function api(path, method = "GET", body) {
  const res = await fetch(path, {
    method,
    headers: { "Content-Type": "application/json", "X-Planner": "2" },
    body: body === undefined ? undefined : JSON.stringify(body),
    signal: AbortSignal.timeout(10000),
  });
  const obj = await res.json();
  if (!res.ok)
    throw Object.assign(new Error(obj.error || "Could not complete request."), {
      status: res.status,
    });
  return obj;
}
function updateStatus() {
  const button = $("sync");
  if (!button) return;
  const text = failure
    ? "Save failed"
    : pending
      ? "Saving…"
      : dirty()
        ? "Unsaved"
        : "Saved";
  button.querySelector("span").textContent = text;
  button
    .querySelector("path")
    .setAttribute(
      "d",
      ic[failure ? "warn" : pending ? "clock" : dirty() ? "save" : "check"],
    );
  button.classList.toggle("warn", !!failure);
  button.title = failure
    ? "Review unsaved changes"
    : "Save case now · revision " + current.revision;
}
function queueSave() {
  if (!current) return;
  updateStatus();
  clearTimeout(timer);
  if (dirty() && !failure && !pending)
    timer = setTimeout(() => flush().catch(() => {}), 260);
}
async function flush() {
  clearTimeout(timer);
  if (pending) return pending;
  if (!dirty()) {
    failure = null;
    updateStatus();
    return;
  }
  failure = null;
  pending = (async () => {
    while (dirty()) {
      const sent = encoded(),
        obj = JSON.parse(sent);
      const result = await api(endpoint(current.id), "PUT", {
        ...obj,
        revision: current.revision,
      });
      current.revision = result.revision;
      current.updated = result.updated;
      stored = sent;
      if (obj.state.verified !== result.state.verified && sent === encoded()) {
        st.verified = result.state.verified;
        stored = encoded();
        draw(true);
      }
    }
  })();
  updateStatus();
  try {
    await pending;
  } catch (err) {
    failure = err;
    throw err;
  } finally {
    pending = null;
    updateStatus();
  }
}
function loadRecord(record, initial = false) {
  clearTimeout(timer);
  current = record;
  failure = null;
  st = Object.assign(create(), record.state);
  editor = sketch = drag = null;
  after = "";
  st.active =
    st.p === 0 || (st.p === 1 && st.layout !== "Exterior") ? "B" : "A";
  stored = encoded();
  document.title = record.name + " | Baffle Planner";
  history.replaceState(null, "", "#" + record.id);
  if (dialog.open) dialog.close();
  if (initial) setup();
  else draw();
}
function showFailure(e) {
  const msg = e.status
    ? e.message
    : "Cannot reach the local server. Restart the launcher if needed, then retry.";
  const fork = e.status === 409;
  sectionDialog(
    "Case could not be saved",
    `<p>${html(msg)}</p>` +
      (fork
        ? btn(
            "project-reload",
            "Discard local edits and reload…",
            "reset",
            "control",
          )
        : ""),
    fork ? "Save as copy" : "Retry save",
    fork ? "project-copy" : "project-save",
    "Keep editing",
  );
}
function caseList(rows) {
  const items = rows
    .map(
      (r) => `<button class="caseItem" data-act="project-open:${r.id}">
 <span><b>${html(r.name)}</b><small>${html(new Date(r.updated).toLocaleString())} · Rev ${r.revision}</small></span>
 ${r.id === current.id ? "<strong>Open</strong>" : shape("next")}</button>`,
    )
    .join("");
  sectionDialog(
    "Local cases",
    `<div class="actions">${btn("project-new", "New case", "plus", "primary")}${btn("project-copy", "Save a copy", "save", "control")}${btn("project-rename", "Rename", "pen", "control")}</div>
 <div class="caseList">${items}</div>` +
      hint(
        "All cases use the same synthetic MRI. Each has separate edits and settings. Use demo names only.",
      ) +
      btn("project-workflow", "Inspect data handoff", "list", "control"),
  );
}
function labelDialog(kind) {
  const title = {
    new: "New demo case",
    copy: "Save a copy",
    rename: "Rename case",
  }[kind];
  const name =
    kind === "new"
      ? ""
      : kind === "copy"
        ? current.name.slice(0, 41) + " · copy"
        : current.name;
  sectionDialog(
    title,
    `<label for="caseName">Case label</label><input id="caseName" maxlength="48" autocomplete="off" placeholder="e.g. Trial 02" value="${html(name)}">` +
      hint(
        kind === "new"
          ? "Starts with the original demo and no edits. Avoid patient information."
          : "Use a fictional label. Data stays on this computer.",
      ),
    kind === "new" ? "Create case" : kind === "copy" ? "Save copy" : "Rename",
    "project-commit:" + kind,
    "Cancel",
  );
  $("caseName").focus();
  $("caseName").select();
}
async function projectAction(a, k) {
  if (busy) return;
  busy = true;
  try {
    if (["new", "rename", "copy"].includes(a)) return labelDialog(a);
    if (a === "reload")
      return sectionDialog(
        "Discard this tab’s edits?",
        hint(
          "This will replace the local edits with the newest saved version.",
        ),
        "Reload",
        "project-discard",
        "Cancel",
      );
    if (a === "discard") return loadRecord(await api(endpoint(current.id)));
    if (a === "commit") {
      const name = $("caseName").value.trim();
      if (!name) {
        $("caseName").focus();
        return notify("Enter a case label.");
      }
      if (k === "rename") {
        current.name = name;
        document.title = name + " | Baffle Planner";
        draw();
        await flush();
        dialog.close();
        return notify("Case renamed");
      }
      if (!failure || k === "new") await flush();
      const saved = await api("/api/cases", "POST", {
        name,
        state: k === "new" ? defaults : snapshot(),
      });
      loadRecord(saved);
      return notify("Opened " + name);
    }
    await flush();
    if (a === "save") {
      if (dialog.open) dialog.close();
      return notify("Saved locally · revision " + current.revision);
    }
    if (a === "list") return caseList(await api("/api/cases"));
    if (a === "open") return loadRecord(await api(endpoint(k)));
    if (a === "workflow") {
      const wf = await api(endpoint(current.id) + "/workflow");
      const notes = [
        "Fixed MRI illustration · no volume loaded",
        wf.stages.anatomy.settings.rim_reviewed
          ? "Rim reviewed"
          : "Rim review pending",
        wf.stages.tunnels.settings.count +
          " requested · minimum " +
          wf.stages.tunnels.settings.minimum_area_mm2 +
          " mm²",
        wf.stages.flow.settings.comparison.join(" vs ") +
          " · budget " +
          wf.stages.flow.settings.budget +
          " runs",
      ];
      const rows = Object.values(wf.stages)
        .map(
          (s, i) =>
            `<div class="contract"><b>${names[i]}</b><span>${html(s.method)}</span><small>${s.requires.join(", ")} → ${s.produces.join(", ")}</small><small class="detailNote">${notes[i]}</small></div>`,
        )
        .join("");
      sectionDialog(
        "Data handoff",
        kv("Case", html(current.name) + " · Rev " + wf.revision) +
          rows +
          hint(
            "Only review choices and settings pass between screens. Algorithm inputs and outputs shown here are planned. All four research modules are disconnected.",
          ),
        "Back to cases",
        "project-list",
      );
    }
  } catch (e) {
    showFailure(e);
  } finally {
    busy = false;
  }
}
async function boot() {
  const config = await api("/api/bootstrap");
  if (config.schema !== 1 || config.mode !== "demo")
    throw Error("Unsupported data source");
  defaults = config.defaults;
  examples = config.examples;
  ids = config.gallery;
  all = [...ids, ...Object.keys(examples).filter((id) => !ids.includes(id))];
  const id =
    config.cases.find((c) => c.id === location.hash.slice(1))?.id ||
    config.cases[0].id;
  loadRecord(await api(endpoint(id)), true);
}
window.addEventListener("beforeunload", (e) => {
  if (dirty() || pending) {
    e.preventDefault();
    e.returnValue = "";
  }
});
document.addEventListener("visibilitychange", () => {
  if (document.hidden && dirty() && !failure) flush().catch(() => {});
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && e.target.id === "caseName") {
    e.preventDefault();
    dialog.querySelector(".primary").click();
  } else if (
    (e.metaKey || e.ctrlKey) &&
    e.key.toLowerCase() === "s" &&
    current &&
    !dialog.open
  ) {
    e.preventDefault();
    projectAction("save");
  }
});
boot().catch((e) => {
  console.error(e);
  $("app").innerHTML =
    '<div class="startup"><h2>Cannot open the local planner</h2><p>Start the Python launcher, then reopen the address it displays.</p><button class="control" id="retry">Retry</button></div>';
  $("retry").onclick = () => location.reload();
});
