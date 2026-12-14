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
    <p class="hint">If the phone cannot open it, the network may keep devices apart (school Wi-Fi often does). Try your home Wi-Fi, or your phone's hotspot with this computer connected to it. On Windows, choose <strong>Allow</strong> if Windows asks whether WKS Staff Planner may use private networks.</p>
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
app.addEventListener("click", async event => {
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
