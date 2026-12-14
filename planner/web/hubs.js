// Hubs (14 December 2026): the sidebar shows a few hubs; the pages inside a hub are tabs at the top of the page.
// Today: the lesson being taught now, its steps, and what comes next. Also laid out for a phone or tablet.
const HUBS = {
  week: {label: "My Week", pages: [["daily", "Day"], ["week", "Week"], ["weekly", "Weekly plan"], ["timetable", "Timetable"]]},
  "subject-planner": {label: "Classes", pages: [["subject-planner", "Plan"], ["library", "Lesson library"], ["checklist", "ATP checklist"],
    ["curriculum", "ATP"], ["assessments", "Assessments"], ["marks", "Marks"]]},
  calendar: {label: "Calendar", pages: [["calendar", "Month"], ["report-year", "Year at a Glance"]]},
};
const hubPages = Object.values(HUBS).flatMap(hub => hub.pages.map(([key]) => key)).filter(key => !Object.hasOwn(HUBS, key));
const hubOf = page => Object.keys(HUBS).find(key => HUBS[key].pages.some(([p]) => p === page)) || "";
// Sidebar names that differ from the page title.
const navNames = {"subject-planner": "Classes"};

function drawHubBar(page) {
  const bar = document.querySelector("#hub-bar");
  const hub = hubOf(page);
  if (!hub || (page === "timetable" && timetableDraft)) { bar.hidden = true; bar.innerHTML = ""; return; }
  bar.hidden = false;
  bar.setAttribute("aria-label", HUBS[hub].label);
  bar.innerHTML = `<span class="hub-name">${safe(HUBS[hub].label)}</span><div class="hub-tabs">${HUBS[hub].pages.map(([key, label]) =>
    `<a href="#${key}"${key === page ? ' aria-current="page"' : ""}>${safe(label)}</a>`).join("")}</div>`;
}

const clockNow = () => new Intl.DateTimeFormat("en-GB", {timeZone: "Africa/Johannesburg", hour: "2-digit", minute: "2-digit"}).format(new Date());

/* "7 min — Hook: Vote …" lines become timed steps; anything else stays as written. */
function lessonSteps(text) {
  const steps = [];
  for (const line of String(text || "").split(/\n+/).map(x => x.trim()).filter(Boolean)) {
    const match = line.match(/^(\d{1,3})\s*min(?:utes?)?\s*[—–:-]\s*(?:([^:]{1,40}):\s*)?(.*)$/i);
    if (match) steps.push({minutes: Number(match[1]), name: match[2] || "", text: match[3]});
    else if (steps.length) steps.at(-1).text += " " + line;
    else steps.push({minutes: 0, name: "", text: line});
  }
  return steps;
}

function todayLessonCard(item, clock, live) {
  const plan = item.plan;
  const left = live ? minutesOf(item.end) - minutesOf(clock) : 0;
  const into = live ? minutesOf(clock) - minutesOf(item.start) : -1;
  let elapsed = 0;
  const all = lessonSteps(plan?.activities);
  const timed = all.some(step => step.minutes);
  // Lines before the first timed step are an introduction; a first line that repeats the title is left out.
  const intro = timed ? all.filter((step, i) => !step.minutes && i < all.findIndex(x => x.minutes)).map(x => x.text)
    .filter(text => text.trim() !== String(plan?.title || "").trim()) : [];
  const steps = timed ? all.filter(step => step.minutes) : all;
  const list = steps.map(step => {
    const from = elapsed; elapsed += step.minutes;
    const state = !timed || into < 0 ? "" : into >= elapsed ? " done" : into >= from ? " now" : "";
    return `<li class="today-step${state}">${step.minutes ? `<span class="today-min">${step.minutes} min</span>` : '<span class="today-min" aria-hidden="true"></span>'}
      <span>${step.name ? `<strong>${safe(step.name)}</strong>` : ""}${safe(step.text)}</span></li>`;
  }).join("");
  const taught = plan?.status === "Taught";
  const actions = plan && !taught && item.date <= today()
    ? `<button type="button" class="button primary" data-today="Taught" data-value="${safe(item.id)}">Mark as taught</button>
       <button type="button" class="button" data-today="Partly taught" data-value="${safe(item.id)}">Partly taught</button>` : taught ? '<span class="tag">Taught</span>' : "";
  return `<section class="today-now panel" aria-label="${live ? "Lesson now" : "Next lesson"}">
    <div class="today-now-head">
      <p>${live ? `<span class="now-badge">Now, ${left} minute${left === 1 ? "" : "s"} left</span>` : `<span class="now-badge next">Next, at ${safe(item.start)}</span>`}
        <span>${safe(subjectLabel(item.code))}, ${safe(item.group)}, ${timeRange(item)}</span></p>
      <h2>${safe(plan?.title || (plan ? "Untitled plan" : "No plan yet"))}</h2></div>
    <div class="today-now-body">
      ${intro.length ? `<p class="today-intro">${safe(intro.join(" "))}</p>` : ""}
      ${list ? `<ol class="today-steps">${list}</ol>` : `<p class="hint">${plan ? "This plan has no lesson sequence yet." : "Plan this lesson, or choose one from the library."}</p>`}
      ${plan?.resources ? `<p class="today-resources"><strong>Preparation and resources.</strong> ${safe(plan.resources)}</p>` : ""}
      <div class="actions">${actions}${phoneMode ? (plan ? button("Open the full plan", "phone-plan", {value: item.id, kind: "text"}) : "") : button(plan ? "Open the full plan" : "Plan this lesson", "lesson", {value: item.id, kind: plan ? "text" : "primary"})}</div>
    </div></section>`;
}

function todayPage() {
  const day = week.days.find(d => d.date === ui.date);
  const clock = ui.date === today() ? clockNow() : "00:00";
  const heading = dateFormat(ui.date, {weekday: "long"});
  const sub = `${dateFormat(ui.date, {day: "numeric", month: "long", year: "numeric"})}${week.term ? `, Term ${week.term}, Week ${week.week_number} (${week.rotation})` : ""}`;
  const head = `<header class="page-title no-print today-title"><div><h1>${heading}</h1><p>${sub}</p></div>
    <div class="actions"><button type="button" class="icon-button" data-today-day="-1" aria-label="Previous school day" title="Previous school day">${icon("left")}</button>
      ${ui.date === today() ? "" : button("Back to today", "today-now")}
      <button type="button" class="icon-button" data-today-day="1" aria-label="Next school day" title="Next school day">${icon("right")}</button>${phoneMode ? "" : helpLink()}</div></header>`;
  if (!day || day.closed || !day.items.some(x => x.kind === "lesson")) {
    return head + `<section class="panel panel-body today-empty"><h2>${safe(day?.closed || "No lessons on this day")}</h2>
      <p>Your week, plans and timetable are on My Week.</p><div class="actions"><a class="button primary" href="#week">Open My Week</a></div></section>`;
  }
  const lessons = day.items.filter(x => x.kind === "lesson");
  const live = lessons.find(x => x.start <= clock && clock < x.end);
  const next = lessons.find(x => x.start > clock);
  const focus = live || next || lessons.at(-1);
  const timeline = dayTimeline(day).map(item => {
    const done = item.end && item.end <= clock, now = item === live;
    const title = item.kind === "lesson" ? (item.plan?.title || (item.plan ? "Untitled plan" : "Not planned")) : item.kind === "duty" ? dutyLabel(item) : "";
    const name = item.kind === "lesson" ? `${subjectLabel(item.code)}, ${item.group}` : item.name;
    const inner = `<span class="today-time">${safe(item.start || "")}</span><span class="today-bar tone-${safe(item.code || "none")}"></span>
      <span class="today-what"><strong>${safe(name)}</strong>${title ? `<small>${safe(title)}</small>` : ""}</span>`;
    return `<li class="today-slot${done ? " done" : ""}${now ? " now" : ""}${item.kind === "lesson" ? "" : " fixed"}">${item.kind === "lesson"
      ? `<button type="button" data-action="${phoneMode ? "phone-plan" : "lesson"}" data-value="${safe(item.id)}">${inner}</button>` : `<div>${inner}</div>`}</li>`;
  }).join("");
  const after = lessons.filter(x => x.start > (focus?.start || clock));
  const nextCard = focus === live && after[0] ? `<section class="today-side"><h2>Next, at ${safe(after[0].start)}</h2>
    <button type="button" class="today-next" data-action="${phoneMode ? "phone-plan" : "lesson"}" data-value="${safe(after[0].id)}"><span class="tone-text tone-${safe(after[0].code)}">${safe(subjectLabel(after[0].code))}, ${safe(after[0].group)}</span>
    <strong>${safe(after[0].plan?.title || "Not planned")}</strong>${after[0].plan?.resources ? `<small>Bring: ${safe(after[0].plan.resources.split("\n")[0])}</small>` : ""}</button></section>` : "";
  const open = week.days.filter(d => d.date >= ui.date && !d.closed).flatMap(d => d.items.filter(x => x.kind === "lesson" && (!x.plan || x.plan.incomplete)));
  const toPlan = open.length && !phoneMode ? `<section class="today-side panel panel-body"><h2>Still to plan</h2>
    <p>${open.length} lesson${open.length === 1 ? "" : "s"} this week ${open.length === 1 ? "has" : "have"} no plan yet.</p>
    <div class="actions">${fillButton("week")}<a class="button text" href="#week">Open My Week</a></div></section>` : "";
  return head + `<div class="today-layout">
    <section class="today-day" aria-label="Today's timetable"><ol>${timeline}</ol></section>
    ${todayLessonCard(focus, clock, focus === live)}
    <aside class="today-rail">${nextCard}
      <section class="today-side"><h2>Coming up</h2>${upcoming()}</section>${toPlan}</aside></div>`;
}

/* The next or previous weekday; the week is loaded again when it changes. */
function schoolDayFrom(date, step) {
  let day = dayShift(date, step);
  while ([0, 6].includes(dayObject(day).getUTCDay())) day = dayShift(day, step);
  return day;
}

/* On a phone the plan opens to read, not to edit. */
function showPhonePlan(id) {
  const item = week.days.flatMap(d => d.items).find(x => x.id === id);
  if (!item) return;
  let box = document.querySelector("#phone-plan");
  if (!box) { box = document.createElement("dialog"); box.id = "phone-plan"; box.setAttribute("aria-labelledby", "phone-plan-title"); document.body.append(box); }
  box.innerHTML = `<div class="dialog-head"><div><h2 id="phone-plan-title">${safe(item.plan?.title || subjectLabel(item.code))}</h2>
    <p>${safe(subjectLabel(item.code))}, ${safe(item.group)}, ${dateFormat(item.date, {weekday: "long", day: "numeric", month: "long"})}, ${timeRange(item)}</p></div>
    <button type="button" class="button" data-phone-close>Close</button></div>
    <div class="dialog-body">${item.plan ? notesList(lessonFields, item.plan) : '<p class="hint">No plan yet. Plan this lesson on your computer.</p>'}</div>`;
  box.querySelector("[data-phone-close]").onclick = () => box.close();
  box.showModal();
}

app.addEventListener("click", async event => {
  const step = event.target.closest("[data-today-day]");
  if (step) { const day = schoolDayFrom(ui.date, Number(step.dataset.todayDay)); if (isSchoolYear(day)) changeDate(day, "today"); return; }
  const read = event.target.closest('[data-action="phone-plan"]');
  if (read) { event.stopPropagation(); showPhonePlan(read.dataset.value); return; }
  const choice = event.target.closest("[data-today]");
  if (!choice) {
    if (event.target.closest('[data-action="today-now"]')) changeDate(today(), "today");
    return;
  }
  choice.disabled = true;
  try {
    await api("/api/change/lesson-outcome", {id: choice.dataset.value, reason: choice.dataset.today, reason_note: ""});
    await draw(true);
    notify(choice.dataset.today === "Taught" ? "Marked as taught. Undo is in History." : "Marked as partly taught. Undo is in History.");
  } catch (error) { choice.disabled = false; notify(error.message); }
});
setInterval(() => { if (ui.page === "today" && !document.querySelector("dialog[open]")) draw(); }, 60000);

// Settings → Use on your phone: share Today on this computer's Wi-Fi address, with a QR code to sign a phone in.
let phoneStatus = null;
function phonePage() {
  const d = phoneStatus;
  const intro = title("Use on your phone", "Open Today on your phone while the planner is open on this computer.");
  if (!d) return intro + '<p class="hint" role="status">Loading…</p>';
  const rules = `<ul class="phone-rules"><li>The phone sees your timetable and lesson plans, and can mark a lesson taught.</li>
    <li>It cannot see learner information, change settings, import or print.</li>
    <li>It works only while the planner is open on this computer, and only on the same Wi-Fi.</li></ul>`;
  if (!d.enabled) return intro + `<section class="panel panel-body phone-panel"><h2>Sharing is off</h2>${rules}
    ${d.error ? `<p class="sp-notice">${safe(d.error)}</p>` : ""}
    <div class="actions"><button type="button" class="button primary" data-phone="on">Share on this Wi-Fi</button></div></section>`;
  return intro + `<section class="panel panel-body phone-panel"><div class="phone-share">
    <div class="phone-qr">${d.qr || ""}</div>
    <div><h2>Scan this with your phone</h2>
      ${d.error ? `<p class="sp-notice">${safe(d.error)}</p>` : `<ol class="phone-steps">
        <li>Connect your phone to the same Wi-Fi as this computer.</li>
        <li>Open the phone's camera, point it at the code and tap the link. The phone stays signed in.</li>
        <li>In Chrome, tap the menu (three dots), then <strong>Add to Home screen</strong>. The planner then opens like an app.</li></ol>`}
    </div></div>${rules}
    <div class="phone-address"><p>If the phone cannot scan the code, copy this link and send it to the phone (for example by e-mail or a message to yourself), then open it there. Typing the address alone does not sign the phone in.</p>
      <p><button type="button" class="button" data-phone-copy="${safe(d.link)}">Copy link</button> <small class="phone-url">${safe(d.address)}</small></p>
      ${(d.addresses || []).length > 1 ? `<label>This computer has more than one network address. Pick the one on your phone's Wi-Fi:
        <select data-phone-address>${d.addresses.map(a => `<option value="${safe(a)}"${a === d.chosen ? " selected" : ""}>${safe(a)}</option>`).join("")}</select></label>` : ""}</div>
    <details class="phone-help"><summary>The phone says "unreachable" or the page does not load</summary>
      <ul>
        <li>The phone and this computer must be on the <strong>same Wi-Fi</strong>. Mobile data on the phone will not work.</li>
        <li>Some routers keep devices apart ("guest network" or "client isolation"), and school Wi-Fi nearly always does. Try the main home network.</li>
        <li><strong>Phone hotspot:</strong> connect this computer to the phone's hotspot, then press Stop sharing and Share again so the code is made for the hotspot's address. Pick the matching address above if there are several.</li>
        <li><strong>Windows:</strong> if Windows asks, tick <strong>Private networks</strong> and choose <strong>Allow</strong> for WKS Staff Planner.</li>
        <li><strong>Linux:</strong> the computer's firewall may block port ${safe(String(d.port || ""))}. In a terminal, run <code>sudo ufw allow ${safe(String(d.port || ""))}/tcp</code> (Ubuntu and Mint), or <code>sudo firewall-cmd --add-port=${safe(String(d.port || ""))}/tcp</code> (Fedora).</li>
        <li>The planner must stay open on this computer, and the computer must not be asleep.</li>
      </ul></details>
    <div class="actions"><button type="button" class="button" data-phone="off">Stop sharing</button>
      <button type="button" class="button" data-phone="key" title="Phones that scanned the code before must scan the new one">Sign out all phones</button></div></section>`;
}
async function loadPhonePage() {
  const request = sequence;
  const data = await api("/api/phone");
  if (request !== sequence) return;
  phoneStatus = data;
  showSettings("phone", phonePage());
}
app.addEventListener("change", async event => {
  const pick = event.target.closest("[data-phone-address]");
  if (!pick) return;
  try {
    phoneStatus = await api("/api/phone?address=" + encodeURIComponent(pick.value));
    showSettings("phone", phonePage());
  } catch (error) { notify(error.message); }
});
app.addEventListener("click", async event => {
  const copy = event.target.closest("[data-phone-copy]");
  if (copy) {
    try { await navigator.clipboard.writeText(copy.dataset.phoneCopy); notify("Link copied. Send it to your phone and open it there."); }
    catch { notify("Could not copy. Scan the QR code instead."); }
    return;
  }
  const b = event.target.closest("[data-phone]");
  if (!b) return;
  const action = b.dataset.phone;
  if (action === "key" && !confirm("Sign out every phone? Each phone must scan the new code to use the planner again.")) return;
  b.disabled = true;
  try {
    phoneStatus = await api("/api/change/phone", action === "key" ? {new_key: true} : {enabled: action === "on"});
    showSettings("phone", phonePage());
    notify(action === "on" ? (phoneStatus.enabled ? "Sharing on this Wi-Fi." : "Could not share on the network.") : action === "off" ? "Sharing stopped." : "All phones signed out. Scan the new code.");
  } catch (error) { b.disabled = false; notify(error.message); }
});

/* Weekly Plan: a lesson opens as a large, read-only plan. Left/right (or the buttons) step through the lessons,
   up/down (or the buttons) go to the same place on the previous or next day. Edit lesson opens the editor. */
function viewerDays() {
  return week.days.map(day => ({date: day.date, lessons: dayLessons(day)})).filter(day => day.lessons.length);
}
function viewerStep(id, kind, amount) {
  const days = viewerDays();
  const d = days.findIndex(day => day.lessons.some(item => item.id === id));
  if (d < 0) return "";
  const i = days[d].lessons.findIndex(item => item.id === id);
  if (kind === "lesson") {
    if (i + amount >= 0 && i + amount < days[d].lessons.length) return days[d].lessons[i + amount].id;
    const other = days[d + amount];
    return other ? other.lessons[amount > 0 ? 0 : other.lessons.length - 1].id : "";
  }
  const other = days[d + amount];
  return other ? other.lessons[Math.min(i, other.lessons.length - 1)].id : "";
}
function planText(text) {
  const steps = lessonSteps(text);
  if (steps.some(step => step.minutes))
    return `<ol class="view-steps">${steps.map(step => `<li${step.minutes ? "" : ' class="view-plain"'}>${step.minutes ? `<span class="view-min">${step.minutes} min</span>` : ""}<div>${step.name ? `<strong>${safe(step.name)}</strong> ` : ""}${safe(step.text)}</div></li>`).join("")}</ol>`;
  return String(text).split(/\n+/).filter(line => line.trim()).map(line => `<p>${safe(line)}</p>`).join("");
}
function showLessonView(id) {
  const item = findLesson(id);
  if (!item) return;
  const plan = item.plan || {};
  let box = document.querySelector("#lesson-view");
  if (!box) {
    box = document.createElement("dialog");
    box.id = "lesson-view";
    box.className = "lesson-view";
    box.setAttribute("aria-labelledby", "lesson-view-title");
    document.body.append(box);
    box.addEventListener("keydown", event => {
      if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey || event.defaultPrevented) return;
      const move = {ArrowRight: ["lesson", 1], ArrowLeft: ["lesson", -1], ArrowDown: ["day", 1], ArrowUp: ["day", -1]}[event.key];
      if (!move || event.target.closest?.("input, textarea, select")) return;
      event.preventDefault();
      const next = viewerStep(box.dataset.id, ...move);
      if (next) showLessonView(next);
    });
    box.addEventListener("click", event => {
      const b = event.target.closest("[data-view]");
      if (!b || b.disabled) return;
      if (b.dataset.view === "close") box.close();
      else if (b.dataset.view === "edit") { const target = box.dataset.id; box.close(); if (leaveLesson()) showLesson(target); }
      else { const next = viewerStep(box.dataset.id, b.dataset.kind, Number(b.dataset.amount)); if (next) showLessonView(next); }
    });
  }
  box.dataset.id = id;
  const nav = (kind, amount, name, label) => `<button type="button" class="button view-nav" data-view="step" data-kind="${kind}" data-amount="${amount}" aria-label="${label}" title="${label}"${viewerStep(id, kind, amount) ? "" : " disabled"}>${icon(name)}<span>${label}</span></button>`;
  const fields = lessonFields.filter(([key]) => plan[key]);
  const status = plan.status && plan.status !== "Planned" ? `<span class="tag">${safe(plan.status)}</span>` : "";
  const topic = state.topics.find(value => value.id === plan.topic);
  box.innerHTML = `<div class="view-head"><div>
      <p class="view-meta">${safe(subjectLabel(item.code))} · ${safe(item.group)} · ${dateFormat(item.date, {weekday: "long", day: "numeric", month: "long"})} · ${timeRange(item)} ${status}</p>
      <h2 id="lesson-view-title">${safe(plan.title || (item.plan ? "Untitled lesson" : "No plan yet"))}</h2>
      ${topic ? `<p class="view-topic">${safe(topic.title)}</p>` : ""}</div>
    <div class="view-actions"><button type="button" class="button primary" data-view="edit">Edit lesson</button>
      <button type="button" class="button" data-view="close">Close</button></div></div>
    <div class="view-nav-row" role="group" aria-label="Move to another lesson">
      ${nav("lesson", -1, "left", "Previous lesson")}${nav("day", -1, "up", "Day before")}${nav("day", 1, "down", "Day after")}${nav("lesson", 1, "right", "Next lesson")}
      <span class="view-keys">Arrow keys: ← → lessons, ↑ ↓ days</span></div>
    <div class="view-body">${linkedAssessments(item, false)}${fields.length ? fields.map(([key, label]) =>
      `<section class="view-section"><h3>${label}</h3>${planText(plan[key])}</section>`).join("")
      : '<p class="hint view-empty">This lesson has no plan yet. Choose Edit lesson to plan it.</p>'}</div>`;
  if (!box.open) box.showModal();
  box.querySelector(".view-body").scrollTop = 0;
  box.querySelector('[data-view="edit"]').focus({preventScroll: true});
}
