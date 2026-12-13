// School pack: one ZIP from the school (timetable, ATPs, POAs, calendar, class lists, libraries, badge).
// Teachers open it on Settings → School pack (or at first start); the school's administrator makes it on School admin.
let schoolPack = null, packResults = null, packChoices = {};
const packTypeIcons = {timetable: "table", staff: "users", calendar: "calendar", atp: "book", poa: "tasks", classlist: "school", library: "book", curriculum: "book", badge: "school"};

function packPage() {
  return title("School pack", "Add the files your school gave you in one ZIP: the school timetable, ATPs, POAs, the calendar, class lists and lesson libraries.")
    + panel("Open the school pack", `${schoolPack?.opened ? `<p>The school pack on this computer was opened on ${safe(schoolPack.opened)}. Its files are in the planner’s data folder, in “School pack”.</p>` : ""}
      <label class="field">${schoolPack ? "Open a newer school pack" : "School pack (.zip)"}<input class="input" type="file" id="pack-file" accept=".zip,application/zip"></label>
      <p class="hint">The whole pack is copied to this computer. Nothing in your planner changes until you preview the files and choose Add. Rows you already have are kept unless you choose otherwise, and a copy of your planner is saved first.</p>
      <div id="pack-area" aria-live="polite">${schoolPack ? packChooser() : ""}</div>`, "download");
}

async function readPackFile(file) {
  if (!file) throw new Error("Choose the school pack.");
  if (file.size > 60e6) throw new Error("The school pack is larger than 60 MB.");
  const bytes = new Uint8Array(await file.arrayBuffer());
  if (bytes[0] !== 0x50 || bytes[1] !== 0x4b) throw new Error("Choose the school pack: a .zip file.");
  return api("/api/change/pack-open", {data: bytesToBase64(bytes)});
}

function bytesToBase64(bytes) {
  let text = "";
  for (let i = 0; i < bytes.length; i += 0x8000) text += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  return btoa(text);
}

const gradeOf = name => (String(name).match(/^(R|1[0-2]|[1-9])/) || [])[1] || "";

function packMine() {
  const mine = new Set(schoolPack.mine || []);
  const me = (schoolPack.educators || []).find(e => e.code === schoolPack.educator);
  if (me) {
    for (const pair of me.teaches || []) mine.add(pair);
    if (me.register_class) mine.add(me.register_class + "|");
  }
  return mine;
}

function packRelevant(item, mine) {
  const pairs = [...mine].map(x => x.split("|"));
  const classes = new Set(pairs.map(([c]) => c));
  if (["timetable", "staff", "calendar", "badge"].includes(item.type)) return true;
  if (item.type === "classlist") return item.classes.some(c => classes.has(c));
  if (["atp", "poa", "library", "curriculum"].includes(item.type)) {
    return item.subjects.some(s => s.class ? mine.has(s.class + "|" + s.short)
      : pairs.some(([c, short]) => short === s.short && gradeOf(c) === s.grade));
  }
  return false;
}

function packChooser() {
  const p = schoolPack, mine = packMine(), all = !!p.showAll;
  const who = p.educators?.length ? `<label class="field">Choose your name<select class="input" id="pack-educator"><option value="">I am not on this list</option>${p.educators.map(e =>
    `<option value="${safe(e.code)}"${e.code === p.educator ? " selected" : ""}>${safe(e.name)}</option>`).join("")}</select></label>
    <p class="hint">Your name tells the planner which classes and subjects are yours, so only your files are shown.</p>` : "";
  const groups = Object.entries(p.types).map(([type, label]) => {
    const items = p.items.filter(i => i.type === type && (all || packRelevant(i, mine)));
    if (!items.length) return "";
    return `<fieldset class="pack-group"><legend>${icon(packTypeIcons[type] || "book")}${safe(label)}</legend>${items.map(i => {
      const ticked = p.ticked ? p.ticked.has(i.path) : packRelevant(i, mine);
      return `<label class="check-field pack-item"><input type="checkbox" data-pack-item="${safe(i.path)}"${ticked ? " checked" : ""}>
        <span><strong>${safe(i.title)}</strong><small>${safe([i.note, i.name !== i.title ? i.name : ""].filter(Boolean).join(" · "))}</small></span></label>`;
    }).join("")}</fieldset>`;
  }).join("");
  const others = all ? p.items.filter(i => !i.type) : [];
  const hidden = p.items.filter(i => i.type && !packRelevant(i, mine)).length;
  return `<div class="pack-chooser">${p.title || p.school ? `<p><strong>${safe(p.title || "School pack")}</strong>${p.school ? " · " + safe(p.school) : ""}${p.year ? " · " + safe(p.year) : ""}</p>` : ""}${who}
    <label class="check-field"><input type="checkbox" id="pack-all"${all ? " checked" : ""}> Show all available files${hidden ? ` (${hidden} more)` : ""}</label>
    ${groups || `<p class="hint">None of the files in this pack is for your classes. Tick “Show all available files” to see them.</p>`}
    ${others.length ? `<details class="pack-others"><summary>${others.length} file${others.length === 1 ? "" : "s"} the planner cannot add</summary><ul>${others.map(i => `<li>${safe(i.name)}: ${safe(i.note)}</li>`).join("")}</ul></details>` : ""}
    ${p.items.some(i => i.type === "classlist") ? `<p class="hint">Class lists hold learners’ personal information. Only add the ones you need, and keep this computer private.</p>` : ""}
    <div class="actions"><button type="button" class="button primary" data-pack="preview">Preview</button></div>
    <div id="pack-preview"></div></div>`;
}

function packClasses() {
  return schoolPack.showAll ? null : [...new Set([...packMine()].map(x => x.split("|")[0]))];
}

function packTicked() {
  return [...document.querySelectorAll("[data-pack-item]:checked")].map(box => box.dataset.packItem);
}

function drawPack() {
  const area = document.querySelector("#pack-area");
  if (area) area.innerHTML = schoolPack ? packChooser() : "";
}

function showPackPreview(results) {
  const box = document.querySelector("#pack-preview");
  packResults = results;
  const ready = results.filter(r => r.ok);
  box.innerHTML = `<h3>Preview</h3><ul class="pack-results">${results.map(r => `<li class="${r.ok ? "is-ready" : "is-kept"}">
      <strong>${safe(r.title)}</strong><span>${safe(r.summary)}</span>${(r.warnings || []).map(w => `<small>${safe(w)}</small>`).join("")}
      ${r.saved ? `<label class="field compact-field">Rows already in your planner<select class="input" data-pack-choice="${safe(r.path)}">${[
        ["Skip", "Keep mine (skip them)"], ["Merge", "Keep mine and fill in empty fields"], ["Overwrite", "Replace mine with the school’s"]].map(([v, label]) =>
        `<option value="${v}"${(r.choice || "Skip") === v ? " selected" : ""}>${label}</option>`).join("")}</select></label>` : ""}</li>`).join("")}</ul>
    ${ready.length ? `<div class="actions"><button type="button" class="button primary" data-pack="apply">Add ${ready.length} file${ready.length === 1 ? "" : "s"} to my planner</button></div>`
      : `<p class="hint">There is nothing new to add from the files you ticked.</p>`}`;
}

function showPackDone(results, backup) {
  const box = document.querySelector("#pack-preview");
  box.innerHTML = `<h3>Added</h3><ul class="pack-results">${results.map(r => `<li class="${r.ok ? "is-ready" : "is-kept"}"><strong>${safe(r.title)}</strong><span>${safe(r.summary)}</span></li>`).join("")}</ul>
    <p class="hint">You can undo any of these in History.${backup ? ` A copy of your planner from before this was saved as “${safe(backup)}” (Settings → Data on this computer).` : ""}</p><div class="actions"><button type="button" class="button primary" data-pack="done">Done</button></div>`;
}

async function startPack(result, educator) {
  packChoices = {};
  schoolPack = {...result, educator: educator || "", showAll: false, ticked: null};
  if (!schoolPack.educator && schoolPack.educators?.length && state?.teacher) {
    const name = state.teacher.trim().toLowerCase();
    schoolPack.educator = schoolPack.educators.find(e => e.name.trim().toLowerCase() === name)?.code || "";
  }
}

// After first-run setup the planner opens this page with the pack already chosen.
async function loadPackPage() {
  showSettings("pack", packPage());
  const saved = sessionStorage.getItem("staff-pack");
  sessionStorage.removeItem("staff-pack");
  if (saved || !schoolPack) {
    try {
      const {id, educator} = saved ? JSON.parse(saved) : {};
      const result = await api("/api/change/pack-reopen", id ? {id} : {});
      if (!result.id) return;
      await startPack(result, educator);
      showSettings("pack", packPage());
    } catch (err) { notify(err.message); }
  }
}

document.addEventListener("change", async event => {
  const target = event.target;
  if (target.id === "pack-file") {
    const area = document.querySelector("#pack-area");
    schoolPack = null;
    area.innerHTML = '<p class="hint">Opening the school pack…</p>';
    try { await startPack(await readPackFile(target.files[0])); drawPack(); }
    catch (err) { area.innerHTML = `<p class="form-error" role="alert">${safe(err.message)}</p>`; }
  } else if (target.id === "pack-educator" && schoolPack) {
    schoolPack.educator = target.value; schoolPack.ticked = null; drawPack();
  } else if (target.id === "pack-all" && schoolPack) {
    schoolPack.ticked = new Set(packTicked()); schoolPack.showAll = target.checked; drawPack();
  } else if (target.dataset?.packChoice && schoolPack) {
    packChoices[target.dataset.packChoice] = target.value;
    document.querySelector('[data-pack="preview"]')?.click();
  } else if (target.dataset?.packItem && schoolPack) {
    schoolPack.ticked = new Set(packTicked());
    const box = document.querySelector("#pack-preview"); if (box) box.innerHTML = "";
  }
});

document.addEventListener("click", async event => {
  const choice = event.target.closest("[data-pack]");
  if (!choice || !schoolPack) return;
  const box = document.querySelector("#pack-preview");
  choice.disabled = true;
  try {
    if (choice.dataset.pack === "preview") {
      const items = packTicked();
      if (!items.length) throw new Error("Tick at least one file.");
      box.innerHTML = '<p class="hint">Checking the files…</p>';
      showPackPreview((await api("/api/change/pack-preview", {id: schoolPack.id, items, classes: packClasses(), choices: packChoices})).items);
    } else if (choice.dataset.pack === "apply") {
      const receipts = Object.fromEntries(packResults.filter(r => r.ok).map(r => [r.path, r.receipt]));
      box.innerHTML = '<p class="hint">Adding the files…</p>';
      const done = await api("/api/change/pack-apply", {id: schoolPack.id, receipts, classes: packClasses(), choices: packChoices});
      showPackDone(done.items, done.safety_backup);
    } else if (choice.dataset.pack === "done") {
      schoolPack = null;
      location.reload();
    }
  } catch (err) {
    if (box) box.innerHTML = `<p class="form-error" role="alert">${safe(err.message)}</p>`;
  } finally { choice.disabled = false; }
});

// ---- School admin: make a school pack --------------------------------------------------------------------------
let packUploads = [];
const packSources = [
  ["timetable", "School timetable file", "Educators and class timetables (Settings → Educators and moderators)"],
  ["staff", "Educators and moderators", "Who teaches, moderates and DH-moderates each class subject: your subjects, plus every class on the school timetable file"],
  ["calendar", "School calendar", "Every event saved in this planner"],
  ["atp", "Annual Teaching Plans", "Every ATP topic saved in this planner"],
  ["curriculum", "Curriculum library", "Every CAPS ATP and POA subject downloaded on this computer, for educators without internet"],
  ["poa", "Programme of Assessment", "Every assessment task saved in this planner"],
  ["classlist", "Class lists", "One workbook per class register. These hold learners’ personal information."],
  ["library", "Lesson libraries", "Every library installed in this planner"],
  ["badge", "School badge", "The badge under Settings → School name and badge"],
];

function adminPage() {
  return title("School admin", "Make a school pack: one ZIP with what the school gives its educators. They open it when they set up the planner, or later under Settings → School pack.")
    + panel("Make a school pack", `<form id="pack-make" class="pack-make">
      <label class="field">Name of the pack<input class="input" name="title" maxlength="100" value="${safe((state.school || "School") + " pack " + (state.year || ""))}"></label>
      <fieldset class="pack-group"><legend>From this planner</legend>${packSources.map(([key, name, info]) =>
        `<label class="check-field pack-item"><input type="checkbox" name="include" value="${key}"><span><strong>${name}</strong><small>${info}</small></span></label>`).join("")}</fieldset>
      <fieldset class="pack-group"><legend>Other files</legend>
        <label class="field">Add files<input class="input" type="file" id="pack-add-files" multiple accept=".xlsx,.csv,.json,.zip,.png,.jpg,.jpeg,.gif,.webp"></label>
        <p class="hint">ATP and POA workbooks, the calendar workbook, class lists (D6+ class list exports work as they are: add the learner information and the parent information exports and the planner joins them by admission number; any other list needs one file per class named after it, for example 7A.xlsx, or a Class column), lesson libraries, the school timetable file and the badge. The planner recognises each file by what is in it.</p>
        <ul id="pack-upload-list" class="pack-uploads">${packUploadList()}</ul></fieldset>
      <div class="actions"><button class="button primary">Make the school pack</button></div>
      <div id="pack-made" aria-live="polite"></div></form>`, "download");
}

function packUploadList() {
  return packUploads.map((f, i) => `<li>${safe(f.name)} <button type="button" class="button compact" data-pack-remove="${i}">Remove</button></li>`).join("");
}

document.addEventListener("change", async event => {
  if (event.target.id !== "pack-add-files") return;
  for (const file of event.target.files) {
    if (file.size > 20e6) { notify(`${file.name} is larger than 20 MB.`); continue; }
    packUploads.push({name: file.name, data: bytesToBase64(new Uint8Array(await file.arrayBuffer()))});
  }
  event.target.value = "";
  document.querySelector("#pack-upload-list").innerHTML = packUploadList();
});

document.addEventListener("click", event => {
  const remove = event.target.closest("[data-pack-remove]");
  if (!remove) return;
  packUploads.splice(Number(remove.dataset.packRemove), 1);
  document.querySelector("#pack-upload-list").innerHTML = packUploadList();
});

document.addEventListener("submit", async event => {
  if (event.target.id !== "pack-make") return;
  event.preventDefault();
  const form = event.target, out = form.querySelector("#pack-made"), button = form.querySelector("button.primary");
  const include = [...form.querySelectorAll('[name="include"]:checked')].map(box => box.value);
  button.disabled = true;
  out.innerHTML = '<p class="hint">Making the school pack…</p>';
  try {
    const made = await api("/api/change/pack-make", {title: form.elements.title.value, include, files: packUploads});
    const bytes = Uint8Array.from(atob(made.data), c => c.charCodeAt(0));
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([bytes], {type: "application/zip"}));
    link.download = made.name;
    document.body.append(link); link.click(); link.remove();
    setTimeout(() => URL.revokeObjectURL(link.href), 60000);
    const counts = {};
    for (const item of made.items) counts[item.type] = (counts[item.type] || 0) + 1;
    out.innerHTML = `<p><strong>${safe(made.name)}</strong> has been downloaded (usually to your Downloads folder).</p><ul>${Object.entries(counts).map(([type, n]) =>
      `<li>${safe(packSources.find(s => s[0] === type)?.[1] || type)}: ${n} file${n === 1 ? "" : "s"}</li>`).join("")}</ul>
      ${made.learners ? '<p class="hint">This pack holds learners’ personal information. Give it only to the educators who need it.</p>' : ""}`;
  } catch (err) {
    out.innerHTML = `<p class="form-error" role="alert">${safe(err.message)}</p>`;
  } finally { button.disabled = false; }
});
