// Settings: a home page of grouped settings and, on every settings page, a side menu.
const settingsMenu = () => [
  ["Teaching", [
    ["activities", "Subjects and classes", "What you teach in each class, weekly hours and colours", "school"],
    ["educators", "Educators and moderators", "The educators at your school, who teaches and moderates each subject, and the school timetable file", "users"],
    ["weeks", "School weeks", "Week A and Week B for each term", "calendar"],
    ["libraries", "Lesson libraries", "Prepared lessons that fill the Subject Planner", "book"],
    ["convert", "File converter", "Turn PDF and Word files into text for an AI chat", "move"],
    ["phone", "Use on your phone", "Open Today on your phone over the same Wi-Fi", "clock"],
  ]],
  ["Appearance", [
    ["school", "School name and badge", "Your school's name and badge, shown in the sidebar and on printed pages", "school"],
    ["theme", "Theme", "Colours, text size, spacing and layout", "sun"],
    ["sidebar", "Sidebar", "Choose and order the pages in the sidebar", "table"],
  ]],
  ["School pack", [
    ["pack", "Add from a school pack", "The timetable, ATPs, POAs, calendar, class lists and libraries your school gave you in one ZIP", "download"],
    ["admin", "Make a school pack", "For the school's administrator: put the school's files into one ZIP for its educators", "users"],
  ]],
  ["Your data", [
    ["data", "Data management", "Backups, and the information on this computer by grade and subject", "tasks"],
    ...(state.windows ? [] : [["install", "Applications menu", "Open the planner from your applications menu", "plus"]]),
  ]],
];
const settingsParent = {catalogue: "activities", profile: ""};

function settingsKey() {
  const key = location.hash.split("/")[1] || "";
  return key === "backup" ? "data" : key;
}

function settingsFrame(key, html) {
  const current = settingsParent[key] ?? key;
  const groups = settingsMenu().map(([group, items]) => `<p class="settings-nav-label">${group}</p>` + items.map(([id, name, , glyph]) =>
    `<a href="#settings/${id}"${id === current ? ' aria-current="page"' : ""}>${icon(glyph)}<span>${name}</span></a>`).join("")).join("");
  return `<div class="settings-layout"><nav class="settings-nav no-print" aria-label="Settings">
      <a class="settings-nav-home" href="#settings">${icon("left")}All settings</a>${groups}
      <p class="settings-nav-label">Help</p><a href="#start">${icon("start")}<span>Quick start</span></a><a href="/User-guide.pdf" target="_blank" rel="noopener">${icon("book")}<span>User guide (PDF)</span></a>
      <a href="#settings/updates"${current === "updates" ? ' aria-current="page"' : ""}>${icon("download")}<span>Updates</span></a>
    </nav><div class="settings-main">${html}</div></div>`;
}

function settingsHome() {
  const groups = settingsMenu().map(([group, items]) => `<section class="settings-group"><h2>${group}</h2><div class="panel settings-list">` +
    items.map(([id, name, info, glyph]) => `<a href="#settings/${id}"><span class="settings-icon">${icon(glyph)}</span>
      <span><strong>${name}</strong><small>${info}</small></span>${icon("right")}</a>`).join("") + "</div></section>").join("");
  const help = `<section class="settings-group"><h2>Help</h2><div class="panel settings-list"><a href="#start">
    <span class="settings-icon">${icon("start")}</span><span><strong>Quick start</strong><small>What to set up first, step by step, and where to find starting material</small></span>${icon("right")}</a><a href="/User-guide.pdf" target="_blank" rel="noopener">
    <span class="settings-icon">${icon("book")}</span><span><strong>User guide</strong><small>Every page of the planner explained, with pictures (PDF)</small></span>${icon("right")}</a>
    <a href="#settings/updates"><span class="settings-icon">${icon("download")}</span><span><strong>Updates</strong><small>Check for a new version and install it</small></span>${icon("right")}</a></div></section>`;
  return title("Settings", "Set up your teaching, choose how the planner looks and look after your data.")
    + `<div class="settings-home">${groups}${help}</div>`;
}

function settingsPage() {
  const key = settingsKey();
  if (key !== "catalogue") subjectDraft = null;
  if (!key) return settingsHome();
  if (key === "profile") return profilePage();
  const pages = {activities: activityPage, catalogue: teachingPage, theme: themePage, sidebar: navigationSettings,
    backup: backupPage, install: installPage, updates: updatesPage, school: schoolPage,
    educators: educatorsPage, pack: packPage, admin: adminPage};
  return settingsFrame(key, pages[key] ? pages[key]() : `<p class="hint" role="status">Loading…</p>`);
}

/* Pages that load their data first draw into the frame once it arrives. */
async function loadSettings() {
  const key = settingsKey();
  if (key === "libraries") await loadLibraries();
  if (key === "data") await loadDataPage();
  if (key === "convert") await loadConverter();
  if (key === "weeks") await loadWeeks();
  if (key === "updates") await loadUpdates();
  if (key === "pack") await loadPackPage();
  if (key === "phone") await loadPhonePage();
}

function showSettings(key, html) {
  app.innerHTML = settingsFrame(key, html);
}

function installPage() {
  return title("Applications menu", "Open WKS Staff Planner from your applications menu like any other program.")
    + panel("Add the planner to your applications menu", `<p>This keeps a copy of the planner in your Applications folder and adds a
      WKS Staff Planner shortcut for your account. Do this again after you download a new version.</p>
      <p><button class="button primary" id="install-staff">Add to applications menu</button></p>`);
}

function schoolPage() {
  const badge = badgeSrc();
  return title("School name and badge", "Your school's name appears in the sidebar and on printed plans. Its badge replaces the planner icon at the top of the sidebar and heads printed timetables.")
    + panel("Your school", `<form id="school-form" class="profile-form">
      <label class="field">School name<input class="input" name="school" required maxlength="100" value="${safe(state.school)}"></label>
      <div class="school-badge-row"><span class="school-badge-preview">${badge ? `<img src="${badge}" alt="Current school badge">` : `<img src="/app-icon.svg" alt="">`}</span>
        <p class="hint">${badge ? "This is your school badge." : "No badge yet, so the planner icon is shown."}
        Choose a PNG, JPEG, GIF or WebP picture under 2 MB. A square picture with a clear or white background looks best.</p></div>
      <label class="field">${badge ? "Replace the badge" : "Add the school badge"}<input class="input" type="file" name="badge" accept="image/png,image/jpeg,image/gif,image/webp"></label>
      <div class="actions"><button class="button primary">Save</button>${badge ? '<button type="button" class="button" id="remove-badge">Remove badge</button>' : ""}</div></form>`);
}

async function saveSchool(form, removeBadge = false) {
  const record = {name: form.elements.school.value};
  const file = form.elements.badge.files[0];
  if (removeBadge) record.badge = null;
  else if (file) {
    if (file.size > 2e6) { notify("Choose a badge picture smaller than 2 MB."); return; }
    record.badge = await new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(String(reader.result));
      reader.onerror = () => reject(new Error("The picture could not be read."));
      reader.readAsDataURL(file);
    });
  }
  const controls = [...form.querySelectorAll("button")];
  for (const control of controls) control.disabled = true;
  try {
    const result = await api("/api/change/school", record);
    state.school = result.school;
    state.badge = result.badge;
    await draw();
    notify(removeBadge ? "Badge removed." : "School details saved.");
  } catch (error) {
    notify(error.message);
    for (const control of controls) control.disabled = false;
  }
}

app.addEventListener("submit", event => {
  if (event.target.id !== "school-form") return;
  event.preventDefault();
  saveSchool(event.target);
});
app.addEventListener("click", event => {
  if (event.target.id === "remove-badge") saveSchool(event.target.closest("form"), true);
});

// Pick your name from the school timetable: your classes, subjects and timetables are set up from it, and the school
// pack shows your files.
function profileSchool() {
  const file = state.school_timetable;
  if (!file?.educators?.length) return "";
  const me = file.educators.find(e => e.name.trim().toLowerCase() === String(state.teacher || "").trim().toLowerCase());
  return panel("You on the school timetable", `<label class="field">Choose your name<select class="input" id="profile-educator"><option value="">Choose…</option>${file.educators.map(e =>
      `<option value="${safe(e.code)}" data-name="${safe(e.name)}"${e === me ? " selected" : ""}>${safe(e.name)}${e.classes.length ? ` (${safe(e.classes.join(", "))})` : ""}</option>`).join("")}</select></label>
    <div class="actions">${state.classes.length ? "" : `<button type="button" class="button primary" data-profile-school="setup">Set up my classes and timetable</button>`}
      <button type="button" class="button" data-profile-school="pack">Choose my files from the school pack</button></div>
    <p class="hint">${state.classes.length ? "Your classes are already set up, so your timetable is not changed. The school pack shows the files for your classes." :
      "Adds your classes in Grades 1 to 9 with their subjects, names each subject's educator and fills in the class timetables and your own timetable. A copy of your planner is saved first."}</p>`, "users");
}

document.addEventListener("change", event => {
  if (event.target.id !== "profile-educator") return;
  const option = event.target.selectedOptions[0], field = document.querySelector('#staffProfile [name="teacher"]');
  if (option?.dataset.name && field) { field.value = option.dataset.name; notify("Choose Save to use this name on your plans."); }
});

document.addEventListener("click", async event => {
  const button = event.target.closest("[data-profile-school]");
  if (!button) return;
  const educator = document.querySelector("#profile-educator")?.value;
  if (!educator) { notify("Choose your name first."); return; }
  if (button.dataset.profileSchool === "pack") {
    sessionStorage.setItem("staff-pack", JSON.stringify({educator}));
    schoolPack = null;
    location.hash = "#settings/pack";
    return;
  }
  button.disabled = true;
  try {
    const result = await api("/api/change/school-setup", {educator});
    state = await api("/api/state");
    location.hash = "#timetable";
    notify(`Set up ${result.classes.length} class${result.classes.length === 1 ? "" : "es"} from the school timetable.`);
  } catch (error) { notify(error.message); } finally { button.disabled = false; }
});

function profilePage() {
  const links = [["settings/activities", "Subjects and classes", "What you teach in each class"], ["timetable", "Timetable", "Your lessons in Week A and Week B"],
    ["settings/weeks", "School weeks", "Week A and Week B for each term"], ["learners", "Learner information", "Your class registers"]];
  return title("Your profile", "Your name appears on printed plans and in the sidebar.")
    + `<div class="profile-layout">${panel("Your name", `<form id="staffProfile" class="profile-form"><label class="field">Name on printed plans
      <input class="input" name="teacher" required maxlength="100" value="${safe(state.teacher)}"></label>
      <div class="actions"><button class="button primary">Save</button></div></form>`)}
      <section><h2 class="settings-group-title">Your teaching</h2><div class="panel settings-list">${links.map(([url, name, info]) =>
        `<a href="#${url}"><span><strong>${name}</strong><small>${info}</small></span>${icon("right")}</a>`).join("")}</div>
      <h2 class="settings-group-title">From your school</h2>${profileSchool()}<div class="panel settings-list"><a href="#settings/pack"><span><strong>Add from a school pack</strong>
        <small>The timetable, ATPs, POAs, calendar, class lists and libraries your school gave you in one ZIP</small></span>${icon("right")}</a></div></section></div>`;
}

// School weeks: the letter each term starts on, and changes to single weeks or to the rest of a term.
let weeksData = null;
async function loadWeeks() {
  const request = sequence, data = await api("/api/weeks");
  if (request !== sequence) return;
  weeksData = data;
  showSettings("weeks", weeksPage(data));
}

function dayMonth(day) {
  return `${Number(day.slice(8))} ${dateFormat(day, {month: "short"})}`;
}

function shortRange(first, last) {
  if (first === last) return dayMonth(first);
  return `${first.slice(0, 7) === last.slice(0, 7) ? Number(first.slice(8)) : dayMonth(first)}–${dayMonth(last)}`;
}

function weeksPage(d) {
  const thisWeek = mondayOf(today());
  const terms = d.terms.map(term => {
    const choice = ["A", "B"].map(letter => `<label><input type="radio" name="start-${term.number}" value="${letter}" data-term-start="${term.number}"${term.starts === letter ? " checked" : ""}>Week ${letter}</label>`).join("");
    const tiles = term.weeks.map(w => {
      const note = w.change === "week" ? "Changed for this week" : w.change === "follow" ? "Changed from here to the end of term" : "";
      return `<button type="button" class="week-tile${w.rotation === "B" ? " week-b" : ""}${w.monday === thisWeek ? " this-week" : ""}" data-week="${w.monday}" data-term="${term.number}"
        aria-label="Week ${w.number}, ${shortRange(w.first, w.last)}, Week ${w.rotation}${note ? ". " + note : ""}. Change">
        <span class="week-tile-number">Week ${w.number}</span><span class="week-tile-dates">${shortRange(w.first, w.last)}</span>
        <strong>${w.rotation}</strong>${note ? `<span class="week-tile-note" title="${note}">${w.change === "follow" ? "From here" : "Changed"}</span>` : ""}</button>`;
    }).join("");
    return `<section class="panel weeks-term"><div class="panel-title"><h2>Term ${term.number}<small>${dateFormat(term.start, {day: "numeric", month: "long"})} – ${dateFormat(term.end, {day: "numeric", month: "long"})}</small></h2>
      <fieldset class="segmented"><legend>Term starts on</legend>${choice}</fieldset></div>
      <div class="panel-body"><div class="week-tiles">${tiles}</div></div></section>`;
  }).join("");
  const legacy = d.by_term ? "" : `<p class="sp-notice">Your weeks still follow on from one start date through the whole year, so a term can start on Week B.
    Choose Week A or Week B for the start of each term below. Nothing changes until you confirm it.</p>`;
  return title("School weeks", "Your timetable alternates between Week A and Week B. Each term starts on the week you choose, normally Week A.")
    + legacy + `<p class="hint weeks-help">Select a week to change it, for example when the school repeats a week after a holiday.</p>` + terms;
}

function weekChangeDialog(monday, termNumber) {
  const term = weeksData.terms.find(t => String(t.number) === String(termNumber));
  const w = term.weeks.find(x => x.monday === monday);
  const other = w.rotation === "A" ? "B" : "A";
  const last = w === term.weeks.at(-1);
  const body = `<p>This week is <strong>Week ${w.rotation}</strong>.${w.change ? " It was changed by you." : ""}</p>
    <fieldset class="choice-list"><legend>Make it</legend>
      <label><input type="radio" name="rotation" value="${other}" checked> Week ${other}</label>
      <label><input type="radio" name="rotation" value="${w.rotation}"> Week ${w.rotation}</label></fieldset>
    <fieldset class="choice-list"><legend>For</legend>
      <label><input type="radio" name="follow" value="" ${last ? "checked" : ""}> This week only</label>
      ${last ? "" : `<label><input type="radio" name="follow" value="yes" checked> This week and the rest of Term ${term.number} <small class="hint">The weeks after it alternate from here.</small></label>`}</fieldset>
    <div id="weeks-review" aria-live="polite"></div>`;
  showEditor({heading: `Change Week ${w.number} of Term ${term.number}`, subtitle: shortRange(w.first, w.last) + " " + w.first.slice(0, 4),
    collection: "weeks-change", id: monday, body, submit: "Review change", remove: w.change ? "Undo my change" : ""});
  const form = dialog.querySelector("form");
  form.onchange = () => { form.pending = null; form.querySelector("#weeks-review").innerHTML = ""; form.querySelector('[type="submit"]').textContent = "Review change"; };
}

function weeksReview(result) {
  if (!result.changed.length) return '<p class="hint">No week changes letter, so nothing needs to be saved.</p>';
  const weeks = result.changed.length === 1 ? "1 week changes" : `${result.changed.length} weeks change`;
  const lessons = result.moving || result.unplaced ? `<p>${result.moving} planned lesson${result.moving === 1 ? "" : "s"} move to keep their order in the new periods${result.unplaced ? `, and ${result.unplaced} no longer fit${result.unplaced === 1 ? "s" : ""} and will wait in ${result.unplaced === 1 ? "its" : "their"} week for you to place` : ""}.</p>` : "<p>No planned lessons need to move.</p>";
  const rows = result.rows.filter(r => r.moving || r.unplaced).map(r => `<details><summary>${safe(r.name)} · ${safe(r.group)} · Term ${r.term} (${r.moving + r.unplaced})</summary><ul>${r.lessons.filter(l => !l.now || l.now.date !== l.was.date || l.now.start !== l.was.start).slice(0, 40).map(l =>
    `<li>${safe(l.title)}: ${dateFormat(l.was.date, {weekday: "short"}) + " " + dayMonth(l.was.date)} → ${l.now ? dateFormat(l.now.date, {weekday: "short"}) + " " + dayMonth(l.now.date) + " " + safe(l.now.start) : "waits in its week"}</li>`).join("")}</ul></details>`).join("");
  return `<div class="review-box"><h3>${weeks} letter</h3>${lessons}${rows}<p class="hint">You can undo this in History.</p></div>`;
}

async function reviewWeeks(request, area) {
  const result = await api("/api/change/weeks-preview", request);
  area.innerHTML = weeksReview(result);
  return result;
}

async function applyWeeks(request, receipt) {
  const result = await api("/api/change/weeks-apply", {request, receipt});
  state = await api("/api/state");
  notify(result.changed ? `Week A and B saved.${result.moved ? ` ${result.moved} planned lesson${result.moved === 1 ? "" : "s"} moved.` : ""}` : "Saved.");
  await draw();
}

async function submitWeeks(form, remove = false) {
  const error = form.querySelector(".form-error"), submit = form.querySelector('[type="submit"]'), area = form.querySelector("#weeks-review");
  error.hidden = true;
  const request = remove ? {week: form.dataset.id, rotation: ""}
    : {week: form.dataset.id, rotation: form.elements.rotation.value, follow: form.elements.follow.value === "yes"};
  try {
    for (const b of form.querySelectorAll("button")) b.disabled = true;
    if (form.pending && JSON.stringify(form.pending.request) === JSON.stringify(request)) {
      await applyWeeks(request, form.pending.receipt);
      dialog.close();
      return;
    }
    const result = await reviewWeeks(request, area);
    form.pending = {request, receipt: result.receipt};
    submit.textContent = remove ? "Undo change" : "Save change";
    if (remove) {
      submit.textContent = "Confirm undo";
      form.pending.remove = true;
    }
  } catch (err) {
    error.textContent = err.message;
    error.hidden = false;
  } finally {
    for (const b of form.querySelectorAll("button")) b.disabled = false;
  }
}

function termStartDialog(term, letter) {
  const request = {term_starts: {[term]: letter}};
  showEditor({heading: `Start Term ${term} on Week ${letter}`, collection: "weeks-start", id: String(term),
    body: `<p>The weeks of Term ${term} will alternate from Week ${letter}. Single weeks you changed stay as they are.</p><div id="weeks-review" aria-live="polite"><p class="hint">Checking your planned lessons…</p></div>`,
    submit: "Save change"});
  const form = dialog.querySelector("form"), submit = form.querySelector('[type="submit"]');
  submit.disabled = true;
  reviewWeeks(request, form.querySelector("#weeks-review")).then(result => {
    form.pending = {request, receipt: result.receipt};
    submit.disabled = false;
  }).catch(err => { const box = form.querySelector(".form-error"); box.textContent = err.message; box.hidden = false; });
  dialog.addEventListener("close", () => { if (ui.page === "settings" && settingsKey() === "weeks") showSettings("weeks", weeksPage(weeksData)); }, {once: true});
}

app.addEventListener("click", event => {
  const tile = event.target.closest("[data-week]");
  if (tile && weeksData) weekChangeDialog(tile.dataset.week, tile.dataset.term);
});
app.addEventListener("change", event => {
  const term = event.target.dataset.termStart;
  if (term) termStartDialog(term, event.target.value);
});
dialog.addEventListener("submit", async event => {
  const form = event.target;
  if (!["weeks-change", "weeks-start"].includes(form.dataset.collection)) return;
  event.preventDefault();
  event.stopImmediatePropagation();
  if (form.dataset.collection === "weeks-change") return submitWeeks(form, form.pending?.remove);
  if (!form.pending) return;
  const submit = form.querySelector('[type="submit"]');
  submit.disabled = true;
  try {
    await applyWeeks(form.pending.request, form.pending.receipt);
    dialog.close();
  } catch (err) {
    const box = form.querySelector(".form-error");
    box.textContent = err.message;
    box.hidden = false;
    submit.disabled = false;
  }
}, true);
dialog.addEventListener("click", event => {
  const form = event.target.closest('form[data-collection="weeks-change"]');
  if (!form || !event.target.closest('[data-action="remove"]')) return;
  event.preventDefault();
  event.stopImmediatePropagation();
  submitWeeks(form, true);
}, true);

// Updates: check the planner's Releases page, download and install the new version, then restart.
let updateInfo = null, updateTimer = null;
function updatesPage() {
  return title("Updates", "Get the newest version of WKS Staff Planner. Your plans are kept.")
    + panel(`You have version ${safe(state.version || "")}`, `<div id="update-area" aria-live="polite">
      <p>The planner checks the internet for a newer version. Nothing changes until you choose to install it.</p>
      <p><button type="button" class="button primary" data-update="check">Check for updates</button></p></div>`, "download");
}

function megabytes(bytes) {
  return `${Math.max(1, Math.round((bytes || 0) / 1048576))} MB`;
}

function updateArea(html) {
  const area = document.querySelector("#update-area");
  if (area) area.innerHTML = html;
  return area;
}

function showUpdate(info) {
  const page = `<a href="${safe(info.page)}" target="_blank" rel="noopener">Open the download page</a>`;
  if (!info.newer) {
    return updateArea(`<p><strong>You have the latest version.</strong> Version ${safe(info.current)} is the newest.</p>
      <p><button type="button" class="button" data-update="check">Check again</button></p>`);
  }
  const notes = info.notes ? `<details class="update-notes"><summary>What is new</summary><p>${safe(info.notes)}</p></details>` : "";
  const action = info.can_install
    ? `<p><button type="button" class="button primary" data-update="install">Download and install</button></p>
       <p class="hint">The download is ${megabytes(info.size)}. Your current version is kept in case you need it.</p>`
    : `<p class="sp-notice">${safe(info.reason)}</p><p>${page}</p>`;
  updateArea(`<p><strong>Version ${safe(info.latest)} is available.</strong>${info.date ? ` It was published on ${dateFormat(info.date, {day: "numeric", month: "long", year: "numeric"})}.` : ""}</p>${notes}${action}`);
}

function showProgress(job) {
  clearTimeout(updateTimer);
  if (job.stage === "downloading" || job.stage === "installing") {
    const bar = job.total ? `<progress max="${job.total}" value="${job.done || 0}"></progress> ${megabytes(job.done)} of ${megabytes(job.total)}` : "<progress></progress>";
    updateArea(`<p><strong>${job.stage === "installing" ? "Installing the new version…" : "Downloading the new version…"}</strong></p><p class="update-progress">${bar}</p>
      <p class="hint">You can keep working. Do not close the planner until this has finished.</p>`);
    updateTimer = setTimeout(followUpdate, 800);
  } else if (job.stage === "ready") {
    updateArea(`<p><strong>Version ${safe(job.version)} is installed.</strong> Restart the planner to start using it. Your plans are kept.</p>
      <p><button type="button" class="button primary" data-update="restart">Restart now</button></p>
      <p class="hint">Not now? The new version opens the next time you start the planner.</p>`);
  } else if (job.stage === "error") {
    updateArea(`<p class="sp-notice">${safe(job.error)}</p><p><button type="button" class="button" data-update="check">Try again</button></p>`);
  }
}

async function followUpdate() {
  if (ui.page !== "settings" || settingsKey() !== "updates") return;
  try { showProgress(await api("/api/updates")); } catch (err) { updateArea(`<p class="sp-notice">${safe(err.message)}</p>`); }
}

async function loadUpdates() {
  showSettings("updates", updatesPage());
  const job = await api("/api/updates");
  if (job.stage !== "idle") showProgress(job);
  else if (updateInfo && updateInfo.newer) showUpdate(updateInfo);
}

// On start the planner looks once for a newer version and, if there is one, says so in a bar at the top.
async function startupUpdateCheck() {
  if (sessionStorage.getItem("staff-update-later")) return;
  let info;
  try { info = await api("/api/updates/check"); } catch (err) { return; }  // offline or no release: say nothing
  if (!info || !info.newer || document.querySelector("#update-bar")) return;
  updateInfo = info;
  const bar = document.createElement("div");
  bar.id = "update-bar";
  bar.className = "update-bar no-print";
  bar.setAttribute("role", "status");
  bar.innerHTML = `${icon("download")}<span><strong>A new version of WKS Staff Planner is available.</strong>
    Version ${safe(info.latest)} (you have ${safe(info.current)}).</span>
    <a class="button primary" href="#settings/updates" data-update-bar="open">See the update</a>
    <button type="button" class="button" data-update-bar="later">Later</button>`;
  document.body.prepend(bar);
}

document.addEventListener("click", event => {
  const choice = event.target.closest("[data-update-bar]");
  if (!choice) return;
  if (choice.dataset.updateBar === "later") sessionStorage.setItem("staff-update-later", "1");
  document.querySelector("#update-bar")?.remove();
});

app.addEventListener("click", async event => {
  const choice = event.target.closest("[data-update]");
  if (!choice) return;
  choice.disabled = true;
  try {
    if (choice.dataset.update === "check") {
      updateArea('<p class="hint">Checking for a new version…</p>');
      showUpdate(updateInfo = await api("/api/updates/check"));
    } else if (choice.dataset.update === "install") {
      showProgress(await api("/api/change/update-install", {}));
    } else if (choice.dataset.update === "restart") {
      await api("/api/change/update-restart", {});
      updateArea(`<p><strong>The planner is restarting.</strong> The new version opens in a few seconds. You can close this window.</p>`);
    }
  } catch (err) {
    updateArea(`<p class="sp-notice">${safe(err.message)}</p><p><button type="button" class="button" data-update="check">Try again</button></p>`);
  }
});
