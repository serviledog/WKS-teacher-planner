"use strict";

const paths = {
  moon:'<path d="M20 14a8.5 8.5 0 0 1-10-11A9 9 0 1 0 20 14Z"/>',
  sun:'<circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l2 2m10 10 2 2M5 19l2-2M17 7l2-2"/>',
  logo: '<path d="M12 6a7 7 0 0 0-8-2v14a8 8 0 0 1 8 2 8 8 0 0 1 8-2V4a7 7 0 0 0-8 2Zm0 0v14"/><path d="M7 8h2m-2 4h2m6-4h2m-2 4h2"/>',
  week: '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M8 3v4m8-4v4M3 10h18m-13 4h2m-2 3h4"/>',
  table: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 9h18M3 14h18M9 9v11m6-11v11"/>',
  users: '<circle cx="9" cy="8" r="3.2"/><path d="M3 20c0-3.3 2.7-6 6-6s6 2.7 6 6"/><path d="M16 4.6a3.2 3.2 0 0 1 0 6.2M18 14.4c1.8.8 3 2.6 3 4.6"/>',
  school: '<path d="M3 20h18M6 20V9l6-5 6 5v11M3 11l9-7 9 7M10 20v-5h4v5"/><path d="M11 10h2"/>',
  calendar: '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M8 3v4m8-4v4M3 10h18m-12 4h.01M12 14h.01m4 0h.01m-7 3h.01m3 0h.01"/>',
  book: '<path d="M4 18V6a2 2 0 0 1 2-2h14v16H6a2 2 0 0 1 0-4h14M8 8h8m-8 4h5"/>',
  tasks: '<rect x="5" y="5" width="14" height="16" rx="2"/><rect x="9" y="3" width="6" height="4" rx="1"/><path d="m8 13 2 2 5-5m-6 8h6"/>',
  print: '<path d="M7 8V3h10v5m-10 9H4v-7a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2v7h-3"/><path d="M7 14h10v7H7zM7 11h.01"/>',
  settings: '<path d="M4 6h16M4 12h16M4 18h16"/><circle cx="8" cy="6" r="2" fill="currentColor"/><circle cx="15" cy="12" r="2" fill="currentColor"/><circle cx="10" cy="18" r="2" fill="currentColor"/>',
  left: '<path d="m14 6-6 6 6 6"/>',
  right: '<path d="m10 6 6 6-6 6"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  close: '<path d="m6 6 12 12M18 6 6 18"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  up: '<path d="m6 15 6-6 6 6"/>',
  down: '<path d="m6 9 6 6 6-6"/>',
  download: '<path d="M12 4v11m-5-5 5 5 5-5M5 20h14"/>',
  move: '<path d="M4 8h16M4 8l4-4M4 8l4 4m12 4H4m16 0-4-4m4 4-4 4"/>',
  sequence: '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/><path d="M14 6h4v5m-12 3v4h5m-1-3 3 3-3 3"/>',
  chart: '<path d="M4 20h16M7 16v-5m5 5V5m5 11V8"/>',
};

const pages = {
  today: ["Today", "clock"], "subject-planner": ["Subject Planner", "sequence"], library: ["Lesson Library", "book"], checklist: ["ATP Checklists", "tasks"],
  week: ["My Week", "week"], weekly: ["Weekly Plan", "table"], daily: ["Daily Planner", "clock"], timetable: ["Timetable", "table"], calendar: ["Calendar", "calendar"],
  curriculum: ["Annual Teaching Plan", "book"], assessments: ["Programme of Assessment", "tasks"], marks: ["Marks and moderation", "tasks"],
  "report-year": ["Year at a Glance","calendar"], start: ["Quick start", "start"], learners: ["Learner information","school"], reports: ["Print Centre", "print"], data: ["Import/Export", "move"], admin: ["School admin", "users"], settings: ["Settings", "settings"],
};
const reportTypes = {
  daily: "Daily lesson plan", weekly: "Weekly lesson plan", timetable: "Timetable",
  month: "Monthly calendar", year: "Year at a Glance", curriculum: "Annual Teaching Plan",
  annual: "Programme of Assessment", term: "Term Assessment Planner",
};
const calendarAudiences = [["teacher", "Teacher"], ["learner", "Learner"]];
const eventAudiences = ["Teacher only", "Teacher and learner"];
const calendarWeekdays = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];
const phoneMode = !["127.0.0.1", "localhost"].includes(location.hostname);
const app = document.querySelector("#main");
const dialog = document.querySelector("#editor");
const nav = document.querySelector("#nav");
const fullDate = {weekday: "long", day: "numeric", month: "long", year: "numeric"};
const formatters = new Map();
const dateFormat = (raw, options = {day: "numeric", month: "short"}) => {
  const key = JSON.stringify(options);
  if (!formatters.has(key)) formatters.set(key, new Intl.DateTimeFormat("en-ZA", {...options, timeZone: "UTC"}));
  return formatters.get(key).format(dayObject(raw));
};
const dayObject = raw => new Date(`${raw}T12:00:00Z`);
const dateKey = date => date.toISOString().slice(0, 10);
const dayShift = (raw, days) => {
  const date = dayObject(raw);
  date.setUTCDate(date.getUTCDate() + days);
  return dateKey(date);
};
const mondayOf = raw => dayShift(raw, -((dayObject(raw).getUTCDay() + 6) % 7));
const safe = raw => String(raw ?? "").replace(/[&<>"']/g, char =>
  ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"})[char]);
const icon = name => `<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">${paths[name]}</svg>`;
const options = (items, current) => items.map(item => {
  const [key, label] = Array.isArray(item) ? item : [item, item];
  return `<option value="${safe(key)}"${String(key) === String(current) ? " selected" : ""}>${safe(label)}</option>`;
}).join("");
const timeRange = item => `${item.start}–${item.end}`;
const subjectLabel = code => state.subjects.find(item => item.code === code)?.name || code;
const subjectGroup = code => state.subjects.find(item => item.code === code)?.group || "";
const curriculumSubjects = () => myActivities().filter(item => !item.duty).map(item => [item.code, `${item.name} · ${item.group}`]);
const subjectsForForms = () => curriculumSubjects().filter(([code]) =>
  !["HW", "CLUB"].includes(code) && (state.subjects.find(item => item.code === code)?.teaches
    || state.assessments.some(task => task.code === code)));
// Subjects offered on the Annual Teaching Plan page: the ones you teach, or that already hold ATP topics (or the one open now).
const atpSubjects = (keep = "") => {
  const all = curriculumSubjects();
  const taught = all.filter(([code]) => ["HW", "CLUB"].includes(code) ? false : code === keep
    || state.subjects.find(item => item.code === code)?.teaches || state.topics.some(topic => topic.code === code));
  return taught.length ? taught : all;
};
const termOptions = () => state.terms.map(term => [term.number, `Term ${term.number}`]);
const isSchoolYear = day => day && day.startsWith(String(state.year) + "-");
const termOn = day => state.terms.find(term => term.start <= day && day <= term.end);
const eventOn = (event, day) => event.date <= day && day <= (event.end || event.date);
const dayMonthLabel = day => `${Number(day.slice(8))} ${dateFormat(day, {month: "short"})}`;
const dateSpan = (first, last) => !last || last === first ? dayMonthLabel(first)
  : first.slice(0, 7) === last.slice(0, 7) ? `${Number(first.slice(8))}–${dayMonthLabel(last)}` : `${dayMonthLabel(first)} – ${dayMonthLabel(last)}`;
const entriesByDate = array => [...array].sort((first, second) => first.date.localeCompare(second.date) || first.title.localeCompare(second.title));
const weekday = (day, length = "long") => dateFormat(day, {weekday: length});

let state;
let week;
let sequence = 0;
let toastTimer;
let timetableDraft;
let navigationDraft;
const ui = {
  page: "week", date: "", month: "", dataset: "atp", rotation: "A", timetable: "teacher",
  calendarAudience: "teacher", calendarClass: "",
  printRotation: "both", printView: "teacher", topicTerm: "", topicSubject: "",
  weeklyZoom: null, weeklyFit: "width", report: "weekly", reportTerm: "1", assessmentTerm: "", assessmentSubject: "",
};
try {
  const zoom = localStorage.getItem("staff-weekly-zoom") || "";
  if (/^\d+$/.test(zoom)) ui.weeklyZoom = Math.min(1.5, Math.max(.15, Number(zoom) / 100));
  else if (["width", "single", "double"].includes(zoom)) ui.weeklyFit = zoom;
} catch { /* the default zoom is used */ }

async function api(path, body) {
  const response = await fetch(yearUrl(path), body === undefined ? {} : {
    method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body),
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "The local server returned an error.");
  if (data && data.safety_backup) safetyNote = true;
  return data;
}

let safetyNote = false;
function notify(message) {
  clearTimeout(toastTimer);
  const toast = document.querySelector("#toast");
  toast.textContent = safetyNote ? `${message} A copy of your planner from before this was saved (Settings → Data on this computer).` : message;
  const long = safetyNote; safetyNote = false;
  toastTimer = setTimeout(() => { toast.textContent = ""; }, long ? 8000 : 3900);
}

// Each page's part of the user guide (guide-pages.json is written by docs/user-guide/pages.py with the PDF).
let guidePages = {};
const GUIDE_SECTIONS = {
  today: "Today", "settings/phone": "Using the planner on your phone", week: "My Week", daily: "Daily Planner", weekly: "Weekly Plan", timetable: "Setting up your timetable",
  calendar: "Calendar", "report-year": "Year at a Glance", curriculum: "Annual Teaching Plan (ATP)",
  assessments: "Programme of Assessment", marks: "Programme of Assessment", "subject-planner": "Subject Planner: one class for the whole term",
  library: "The Lesson Library page", checklist: "ATP Checklists: when each section was completed", start: "Quick start",
  learners: "7. Learner information", reports: "8. Printing", data: "9. Import/Export and the import files",
  "data/frameworks": "CAPS starter frameworks", admin: "Making a school pack", settings: "11. Settings", "settings/activities": "Subjects and classes",
  "settings/educators": "Educators", "settings/weeks": "School weeks (Week A and B)", "settings/libraries": "Importing a library",
  "settings/convert": "Converting documents", "settings/school": "Theme, look and sidebar", "settings/theme": "Theme, look and sidebar",
  "settings/sidebar": "Theme, look and sidebar", "settings/pack": "Adding the school pack", "settings/admin": "Making a school pack",
  "settings/backup": "Your data and backups", "settings/data": "Imports never overwrite your work", "settings/install": "Linux computers",
  "settings/updates": "Updates", "settings/profile": "Adding the school pack",
};

function helpLink() {
  const hash = location.hash.replace(/^#/, "");
  const key = [hash.split("/").slice(0, 2).join("/"), hash.split("/")[0]].find(k => GUIDE_SECTIONS[k]) || "";
  const page = guidePages[GUIDE_SECTIONS[key]];
  return `<a class="button help-link" href="/User-guide.pdf${page ? "#page=" + page : ""}" target="_blank" rel="noopener"
    title="Open the user guide at this page">${icon("book")}Help</a>`;
}

function title(heading, description, actions = "") {
  return `<header class="page-title no-print"><div><h1>${heading}</h1><p>${description}</p></div>
    <div class="actions">${actions}${helpLink()}</div></header>`;
}

function button(label, action, settings = {}) {
  const classes = ["button", settings.primary ? "primary" : "", settings.kind || ""].join(" ");
  return `<button type="button" class="${classes}" data-action="${action}"${settings.value === undefined ? "" : ` data-value="${safe(settings.value)}"`}>${settings.icon ? icon(settings.icon) : ""}${label}</button>`;
}

function iconButton(name, label, action, value, enabled = true) {
  return `<button type="button" class="icon-button" aria-label="${label}" title="${label}" data-action="${action}" data-value="${value}"${enabled ? "" : " disabled"}>${icon(name)}</button>`;
}

function panel(heading, content, panelIcon = "", foot = "", actions = "") {
  return `<section class="panel"><div class="panel-title"><h2>${panelIcon ? icon(panelIcon) : ""}${heading}</h2>${actions}</div><div class="panel-body">${content}</div>${foot}</section>`;
}

function selector(label, key, items, current) {
  return `<select class="input compact" aria-label="${label}" data-filter="${key}">${options(items, current)}</select>`;
}

function chips(label, key, choices, current) {
  return `<div class="chips" role="group" aria-label="${label}">${choices.map(([value, name]) =>
    `<button type="button" data-action="toggle" data-key="${key}" data-value="${value}" aria-pressed="${value === current}">${name}</button>`).join("")}</div>`;
}

function changeDate(day, page = ui.page) {
  if (!isSchoolYear(day)) return;
  ui.date = day;
  ui.month = day.slice(0, 7) + "-01";
  if (ui.page !== page) location.hash = page;
  else return draw();
}

function dateField() {
  return `<input aria-label="Choose a date" type="date" class="input compact" data-filter="date"
    min="${state.year}-01-01" max="${state.year}-12-31" value="${ui.date}">`;
}

function dateButtons(unit = "week") {
  const amount = unit === "day" ? 1 : 7;
  return iconButton("left", `Previous ${unit}`, "date-offset", -amount, isSchoolYear(dayShift(ui.date, -amount)))
    + iconButton("right", `Next ${unit}`, "date-offset", amount, isSchoolYear(dayShift(ui.date, amount)));
}

function dateControl(unit = "week") {
  return `<div class="actions date-control">${dateField()}${dateButtons(unit)}</div>`;
}

function weekLabel() {
  const start = week.days.find(item => isSchoolYear(item.date))?.date || week.monday;
  const end = week.days.filter(item => isSchoolYear(item.date)).at(-1)?.date || week.days[4].date;
  const sameMonth = start.slice(0, 7) === end.slice(0, 7);
  return `${dateFormat(start, sameMonth ? {day: "numeric"} : {day: "numeric", month: "short"})}–${dateFormat(end, {day: "numeric", month: "long", year: "numeric"})}`;
}

const planIncomplete = plan => !!plan && !plan.library_ids?.length && !["title", "objectives", "activities", "resources", "assessment", "homework", "exercises"].some(k => String(plan[k] || "").trim());
function lessonCard(item) {
  const sub=displayCode(item.code);
  const label = item.assessment_tasks?.map(task => task.title).join(", ") || item.plan?.title || item.plan?.weekly_topic || state.topics.find(topic => topic.id === item.plan?.topic)?.title;
  return `<button type="button" title="${safe(subjectLabel(item.code))}" class="lesson-card tone-${safe(item.code)}${lessonStatusClass(item.plan)}" data-action="lesson" data-value="${safe(item.id)}">
    <time>${timeRange(item)}</time><strong>${safe(sub)} ${lessonAttention(item.plan)}</strong>${label ? `<small class="plan-preview">${safe(label)}</small>` : ""}<span class="card-detail"><small>${safe(item.group)}</small>
    ${item.plan?.outcome_note && !item.plan.rescheduled_to ? `<small>${safe(item.plan.outcome_note)}</small>` : ""}
    ${rescheduleMessage(item.plan) ? `<span class="state-word">${safe(rescheduleMessage(item.plan))}</span>` : item.plan ? `<span class="state-word">${safe(planIncomplete(item.plan) ? "Topic only" : item.plan.status)}</span>` : item.moved_from ? '<span class="state-word">Moved</span>' : ""}</span></button>`;
}

const dutyLabel = duty => duty.start ? `${timeRange(duty)} · ${duty.label}` : duty.label;

function dayTimeline(day) {
  const start = item => item.start || (item.period === "before_school" ? "00:00" : "24:00");
  return [...day.items, ...(day.duties || [])].sort((a, b) => start(a).localeCompare(start(b)));
}

function weekBoard() {
  return `<div class="board">${week.days.map(day => {
    const lessons = day.items.filter(item => item.kind === "lesson");
    const notices = day.events.filter(event => !eventCloses(event)).map(event =>
      `<span class="day-event">${safe(event.title)}</span>`).join("");
    let schedule = dayTimeline(day).map(item => {
      if (item.kind === "lesson") return lessonCard(item);
      if (item.kind === "duty") return `<span class="fixed-entry">${safe(dutyLabel(item))} · ${safe(item.name)}</span>`;
      if (lookName() === "school" && ttBand(item.name)) return `<span class="week-band">${ttBandLabel(item.name)}</span>`;
      return item.name.includes("Assembly") ? `<span class="fixed-entry">${timeRange(item)} · ${safe(item.name)}</span>` : "";
    }).join("");
    if (day.closed) schedule = `<span class="empty-day">${safe(day.closed)}</span>${day.closed !== "School break" && lessons.length
      ? `<details class="affected"><summary>${lessons.length} affected lesson${lessons.length === 1 ? "" : "s"}</summary>${lessons.map(lessonCard).join("")}</details>` : ""}`;
    const selected = day.date === ui.date;
    const available = isSchoolYear(day.date);
    const dateLabel = `<strong>${weekday(day.date)}${day.date===today()?" · Today":""}</strong><time datetime="${day.date}">${dateFormat(day.date)}</time>`;
    return `<section class="day-column"><div class="day-head week-day-head${selected ? " selected" : ""}">
      ${available ? `<button type="button" class="week-day-select" data-action="select-week-day"
        data-value="${day.date}" aria-pressed="${selected}">${dateLabel}</button>` : dateLabel}
      ${available ? `<button type="button" class="day-link" data-action="open-date" data-value="${day.date}"
        aria-label="Open ${weekday(day.date)} daily planner">Plan day</button>` : ""}</div>
      <div class="day-list">${notices}${movedOriginNotes(day)}${schedule || '<p class="empty-day">No lessons scheduled.</p>'}</div></section>`;
  }).join("")}</div>`;
}

function assessmentDates(learner = false) {
  const labels = {start: "Assessment", end: "Assessment ends"};
  if (!learner) Object.assign(labels, {pre: "Pre-moderation", post: "Post-moderation"});
  return entriesByDate(state.assessments.filter(task => !learner || ["Scheduled", "Completed"].includes(task.status))
    .flatMap(task => Object.entries(labels).filter(([key]) =>
    task[key] && (key !== "end" || task.end !== task.start))
    .filter(([key]) => task.planning !== "Due-date note" || !["start", "end"].includes(key))
    .concat(task.planning === "Due-date note" && (task.end || task.start) ? [[task.end ? "end" : "start", "Due date"]] : [])
    .map(([key, type]) => ({date: task[key], title: task.title + (task.status === "Draft" && task.notes?.includes("Proposed school examination date.") && ["start","end"].includes(key) ? (task.id==="poa-mat-t4-test" ? (key==="start"?" · P1 (session 2)":" · P2"):"")+" (proposed)" : ""), type, id: task.id, code: task.code, status: task.status}))));
}

function upcoming() {
  const end = dayShift(week.monday, 13);
  const rows = assessmentDates().filter(item => week.monday <= item.date && item.date <= end);
  return rows.map(item => `<div class="rail-row"><time datetime="${item.date}" class="mini-date">
    <strong>${dateFormat(item.date, {day: "numeric"})}</strong>${dateFormat(item.date, {month: "short"})}</time>
    <div><button data-action="assessment" data-value="${safe(item.id)}" type="button">${safe(item.title)}</button>
    <small>${safe(item.type)} · ${safe(subjectGroup(item.code))}</small></div></div>`).join("")
    || '<p class="stat-note">No assessment dates in this week or next.</p>';
}

function weekPage() {
  const term = week.term ? `Term ${week.term} · Week ${week.week_number}` : "Outside term";
  const importing = state.data_catalog ? dataLink("lesson-plans")
    : state.lesson_import ? button("Import plans", "plan-import") : "";
  const weekReport = fillButton("week") + checklistLink() + button("Print week", "show-report", {icon: "print", value: "weekly"});
  return `${title("My Week", "Plan lessons, track progress and see what’s due.", weekReport)}
    <section class="hero week-hero" aria-label="Selected school week"><div class="week-hero-details">
      <h2>${weekLabel()}</h2><p class="meta">${term}</p>
      <div class="actions"><span class="tag">${icon("clock")} Week ${week.rotation}${week.overridden ? " (changed)" : ""}</span>
      ${state.settings.term_starts ? "" : '<a class="demo-link" href="#settings/weeks">Check Week A and B</a>'}</div>
    </div><div class="hero-controls">${dateControl()}${ui.date === state.default_date ? "" : button("Start of year", "demo-week", {kind: "text"})}</div></section>
    <div class="layout-week">
      <section class="panel"><div class="panel-title"><h2>${icon("table")} ${week.week_number ? `WEEK ${week.week_number} Teaching Summary` : "Teaching Summary"}</h2>
        <button class="button text" data-action="cycle-summary">View A/B cycle</button></div>${weekBoard()}
        <p class="footnote">Select a lesson to edit its plan or move that occurrence.</p>
        ${unplacedPlans()}</section>
      <aside class="rail" aria-label="Weekly overview">
        ${birthdayPanel()}
        ${panel("Upcoming dates", upcoming(), "calendar", '<div class="footnote"><a href="#assessments">View assessments</a></div>')}
      </aside>
    </div>`;
}

function timetablePage() {
  if (timetableDraft) return editorTimetable();
  const days = schoolDays;
  const content = state.patterns[ui.rotation][ui.timetable];
  const pattern = content.map((day, i) => `<section class="day-column"><div class="day-head"><strong>${days[i]}</strong></div>
    <div class="day-list">${day.map(item => item.kind === "lesson"
      ? `<div class="lesson-card tone-${safe(item.code)}${lessonStatusClass(item.plan)}"><time>${timeRange(item)}</time><strong>${safe(item.name)}</strong><small>${safe(item.educators?.length ? educatorLine(item.educators) : item.group)}</small></div>`
      : `<span class="fixed-entry">${timeRange(item)} · ${safe(item.name)}</span>`).join("")}</div></section>`).join("");
  const shown = ui.timetable.startsWith("class:") ? classSubjects(ui.timetable.slice(6))
    : myActivities().filter(item => item.teaches && (item.required != null || onTimetable(item.code)));
  const rows = shown.map(subject => {
    const {A, B} = state.allocations[subject.code];
    const placed = (A.blocks + B.blocks) / 2;
    return `<tr><th scope="row">${safe(subject.name)} <small>${safe(ui.timetable === "teacher" ? subject.group : educatorLine(subject.educators))}</small></th><td>${A.blocks / 2}</td><td>${B.blocks / 2}</td>
      <td>${placed}</td><td>${subject.required ?? "—"}</td><td>${subject.required == null ? "—" : placed === subject.required ? "✓" : placed > subject.required ? `${placed - subject.required} h over` : `${subject.required - placed} h short`}</td></tr>`;
  }).join("");
  const printing = excelLink("timetable", ui.rotation, ui.timetable)
    + button("Print timetable", "show-report", {icon: "print", value: "timetable"});
  const editing = state.timetable ? button("Edit timetable", "draft-start", {primary: true}) : "";
  return `${title("Timetable", "Compare the recurring timetable and its two-week allocations.", colourToggle(ui.timetable)+ printing + editing)}
    <section class="panel"><div class="panel-title"><div class="actions">
      ${chips("Rotation week", "rotation", [["A", "Week A"], ["B", "Week B"]], ui.rotation)}
      ${chips("Timetable view", "timetable", cycleViews(), ui.timetable)}
    </div></div>${state.form_bells && lookName() === "school"
      ? `<div class="school-screen" aria-label="Timetable for Week ${ui.rotation}">${ttLegend(ui.rotation, ui.timetable)}${schoolGrid(ui.rotation, ui.timetable)}</div>`
      : state.form_bells
      ? `<div class="sheet-scroll timetable-form-screen" tabindex="0" aria-label="Timetable for Week ${ui.rotation}">${timetableForm(ui.rotation, ui.timetable)}</div>`
      : `<div class="board">${pattern}</div>`}</section>
    ${ui.timetable === "teacher" ? recurringDuties(ui.rotation) : ""}
    <section class="panel spaced"><div class="panel-title"><h2>Hours over the two weeks</h2></div><div class="sheet-scroll">
      <table><thead><tr><th scope="col">Subject</th><th scope="col">Week A hours</th><th scope="col">Week B hours</th>
      <th scope="col">Total</th><th scope="col">Required</th><th scope="col"></th></tr></thead><tbody>${rows}</tbody></table></div>
      <p class="footnote">Library counts towards English and Music towards Creative Arts.</p></section>`;
}

function monthShift(day, offset) {
  const date = dayObject(day);
  date.setUTCMonth(date.getUTCMonth() + offset, 1);
  return dateKey(date);
}

function monthDays(month) {
  const first = mondayOf(month);
  const next = monthShift(month, 1);
  const days = [];
  for (let day = first; day < next || dayObject(day).getUTCDay() !== 1; day = dayShift(day, 1)) days.push(day);
  return days;
}

const calendarLearner = () => ui.calendarAudience === "learner";
const calendarTitle = () => `${calendarLearner() ? "Learner" : "Teacher"} Calendar`;
const monthLabel = () => dateFormat(ui.month, {month: "long", year: "numeric"});
const classGroups = group => group.split("/").map(name => name.trim()).filter(Boolean);

function calendarControls() {
  const groups = [...new Set(state.subjects.filter(item => !item.duty).flatMap(item => classGroups(item.group || "")))].sort();
  return chips("Calendar audience", "calendarAudience", calendarAudiences, ui.calendarAudience)
    + (calendarLearner() ? selector("Learner calendar class", "calendarClass", [["", "All classes"], ...groups], ui.calendarClass) : "");
}

function monthPicker(heading = false) {
  const months = Array.from({length: 12}, (_, index) => {
    const month = monthShift(`${state.year}-01-01`, index);
    return [month, dateFormat(month, {month: "long", year: "numeric"})];
  });
  return `<select class="input compact${heading ? " month-select" : ""}" aria-label="Choose a month" data-filter="month">${options(months, ui.month)}</select>`;
}

function monthButtons() {
  return iconButton("left", "Previous month", "month-offset", -1, isSchoolYear(monthShift(ui.month, -1)))
    + iconButton("right", "Next month", "month-offset", 1, isSchoolYear(monthShift(ui.month, 1)));
}

function calendarEntries() {
  const prefix = ui.month.slice(0, 7);
  const learner = calendarLearner();
  const entries = new Map();
  function add(date, entry) {
    if (!date.startsWith(prefix)) return;
    if (!entries.has(date)) entries.set(date, []);
    const day = entries.get(date);
    if (entry.category !== "closure" || !day.some(item => item.category === "closure" && item.title === entry.title)) day.push(entry);
  }
  for (const event of entriesByDate(state.events)) {
    const shared = event.audience === eventAudiences[1];
    const closure = eventCloses(event);
    if (learner && !closure && !shared) continue;
    const generic = learner && (event.kind === "Staff day" || event.kind === "Closure" && !shared);
    const span = event.end ? dateSpan(event.date, event.end) : "";
    for (let day = event.date; day <= (event.end || event.date); day = dayShift(day, 1)) {
      const first = day === event.date || day.endsWith("-01");
      add(day, {category: closure ? "closure" : "event", type: (event.kind === "Holiday" ? "holiday" : closure ? "closure" : "event") + (first ? "" : " continued"),
        action: "event", id: event.id, title: generic ? "School closed" : event.title,
        detail: first ? [!generic && event.kind !== "School event" ? event.kind : "", span].filter(Boolean).join(" · ") : ""});
    }
  }
  for (const task of assessmentDates(learner)) {
    // A task with a window shows once, on its first day with the dates; its last day shows only in a later month.
    const saved = state.assessments.find(item => item.id === task.id) || {};
    if (task.type === "Assessment ends" && saved.start?.startsWith(prefix)) continue;
    if (task.type === "Assessment" && saved.end && saved.end !== saved.start) task.type = `Assessment · ${dateSpan(saved.start, saved.end)}`;
    const group = subjectGroup(task.code);
    if (learner && ui.calendarClass && !classGroups(group).includes(ui.calendarClass)) continue;
    const classLabel = [subjectLabel(task.code), group].filter(Boolean).join(" · ");
    add(task.date, {category: "assessment", type: "assessment", action: "assessment", id: task.id, title: task.title,
      detail: [task.type, classLabel, task.status === "Draft" && "Draft"].filter(Boolean).join(" · ")});
  }
  return entries;
}

function calendarDateButton(day, label, classes = "cal-day") {
  return `<button type="button" class="${classes}" ${day===today()?'aria-current="date" title="Today"':""} data-action="open-date" data-value="${day}"
    aria-label="Open daily planner for ${dateFormat(day, fullDate)}"><time datetime="${day}">${safe(label)}</time></button>`;
}

function calendarPage() {
  const month = ui.month;
  const learner = calendarLearner();
  const entries = calendarEntries();
  const entriesFor = day => (entries.get(day) || []).map(item => {
    const details = `${safe(item.title)}${item.detail ? `<small>${safe(item.detail)}</small>` : ""}`;
    const classes = `cal-entry ${item.type}`;
    return learner ? `<div class="${classes}">${details}</div>`
      : `<button type="button" class="${classes}" data-action="${item.action}" data-value="${safe(item.id)}">${details}</button>`;
  }).join("");
  const cells = monthDays(month).map(day => {
    const active = day.startsWith(month.slice(0, 7));
    return `<div class="cal-cell${active ? "" : " outside"}">
      ${active ? calendarDateButton(day, dayObject(day).getUTCDate()) + entriesFor(day) : ""}</div>`;
  }).join("");
  const agenda = [...entries.keys()].sort().map(day =>
    `<section>${calendarDateButton(day, dateFormat(day, fullDate))}${entriesFor(day)}</section>`).join("");
  return `${title("Calendar", "School dates, events and assessments.", dataLink("calendar")
    + (learner ? "" : button("Add event", "event", {icon: "plus"}))
    + button("Print month", "show-report", {icon: "print", value: "month", primary: true}))}
    <div class="filters no-print">${calendarControls()}</div>
    <section class="panel no-print"><div class="panel-title"><h2>${monthPicker(true)}</h2>
    <div class="actions">${monthButtons()}</div></div>
    <div class="calendar-legend"><span class="legend-assessment">Assessment</span><span class="legend-holiday">School holiday</span><span class="legend-closure">Other non-teaching day</span><span class="legend-event">Event</span></div>
    <div class="calendar-grid">${calendarWeekdays.map(day => `<div class="cal-weekday">${day.slice(0, 3)}</div>`).join("")}${cells}</div>
    <div class="cal-mobile"><div class="field"><label for="calendar-date">Open the daily planner</label><input id="calendar-date"
      class="input compact" type="date" data-filter="calendarDate" min="${state.year}-01-01" max="${state.year}-12-31" value="${month}"></div>${agenda || '<p class="empty-state">No events or assessment dates this month.</p>'}</div>
    </section><article class="report paper-landscape calendar-print">${calendarPaperHeader()}${reportMonth(entries)}</article>`;
}

function topicSource(topic) {
  const registered = state.sources[topic.source];
  const document = topic.source_document ?? registered?.[1];
  const edition = topic.source_edition ?? registered?.[0];
  const pages = topic.source_pages ?? topic.page;
  return [document, edition, pages && `p. ${pages}`].filter(Boolean).join(" · ");
}

function selectedTopicSubject() {
  const subjects = atpSubjects(ui.topicSubject);
  if (!subjects.some(([code]) => code === ui.topicSubject)) {
    ui.topicSubject = subjects.find(([code]) => state.topics.some(topic => topic.code === code))?.[0] || subjects[0]?.[0] || "";
  }
  return ui.topicSubject;
}

function curriculumControls() {
  const code = selectedTopicSubject();
  return selector("Subject", "topicSubject", atpSubjects(code), code)
    + selector("ATP view", "topicTerm", [["", "Full year summary"], ...termOptions()], ui.topicTerm)
    + (state.topics.some(t=>t.code===code&&t.library_module)?selector("Teaching plan source","atpSource",[["library","Library teaching plan"],["all","All saved topics"]],ui.atpSource||"library"):"");
}

function curriculumContext() {
  const code = selectedTopicSubject();
  return [subjectLabel(code), subjectGroup(code), ui.topicTerm ? `Term ${ui.topicTerm} detail` : "Full year summary"]
    .filter(Boolean).join(" · ");
}

function curriculumPage() {
  const controls = curriculumControls();
  return `${title("Annual Teaching Plan", "Choose a subject for its year summary or a detailed term plan.",
    dataLink("atp") + (state.frameworks?.length ? button("Download ATP", "atp-downloads") : "")
    + button("Print ATP", "show-report", {icon: "print", value: "curriculum"})
    + button("Add topic", "topic", {icon: "plus", primary: true}))}
    <div class="filters no-print">${controls}</div>
    
    <article class="report paper-${curriculumOrientation()} atp-sheet spaced">
      ${paperHeader("Annual Teaching Plan", curriculumContext())}${reportCurriculum(true)}</article>`;
}

function taskWindow(task) {
  if (!task.start) return task.suggested_window ? `Suggested · ${task.suggested_window}` : "Date to be set";
  return task.end && task.end !== task.start ? `${dateFormat(task.start)}–${dateFormat(task.end)}` : dateFormat(task.start);
}

function taskDeadlines(task) {
  return [task.pre && `Pre-mod ${dateFormat(task.pre)}`, task.post && `Post-mod ${dateFormat(task.post)}`].filter(Boolean).join(" · ");
}

function assessmentSubjectFilter() {
  const subjects = curriculumSubjects().filter(([code]) =>
    subjectsForForms().some(([taught]) => taught === code) || state.assessments.some(task => task.code === code));
  return selector("Assessment subject", "assessmentSubject", [["", "All subjects"], ...subjects], ui.assessmentSubject);
}

function assessmentMarks(task) {
  return task.marks === "" || task.marks == null ? "To confirm" : String(task.marks);
}

function programmeTable(term = "", interactive = false) {
  const tasks = state.assessments.filter(task => (!ui.assessmentSubject || task.code === ui.assessmentSubject)
    && (!term || String(task.term) === term));
  const groups = termOptions().filter(([number]) => !term || String(number) === term).map(([number, label]) => {
    const termStart = state.terms.find(item => item.number === number)?.start;
    const sequence = task => task.start && termStart
      ? 1 + (dayObject(task.start) - dayObject(mondayOf(termStart))) / (7 * 86400000)
      : Number(task.suggested_window?.match(/weeks?\s+(\d+)/i)?.[1] || 99);
    const items = tasks.filter(task => task.term === number).sort((a, b) =>
      subjectLabel(a.code).localeCompare(subjectLabel(b.code)) || sequence(a) - sequence(b) || a.title.localeCompare(b.title));
    const rows = items.map(task => {
      const closedDate = interactive && [task.start, task.end, task.pre, task.post].filter(Boolean).some(day =>
        !termOn(day) || [0, 6].includes(dayObject(day).getUTCDay()) || state.events.some(event => eventOn(event, day) && eventCloses(event)));
      const heading = interactive ? `<button type="button" class="table-link" data-action="assessment" data-value="${safe(task.id)}">${safe(task.title)}</button>` : `<strong>${safe(task.title)}</strong>`;
      const markLinks = interactive ? `<span class="poa-marks no-print"><a class="button text" href="#marks/${encodeURIComponent(task.id)}/sheet">Marks</a>
        <a class="button text" target="_blank" rel="noopener" href="${yearUrl('/exports/marks.html?part=pre&task=' + encodeURIComponent(task.id))}">Pre-moderation form</a></span>` : "";
      return `<tr>
        <td>${safe(subjectLabel(task.code))}<small>${safe(subjectGroup(task.code))}</small></td>
        <td>${heading}<small>${safe(task.kind)} · ${safe(task.status)}</small>${markLinks}
          ${task.source ? `<small>${safe(task.source)}</small>` : ""}</td>
        <td>${task.content ? safe(task.content) : "—"}${task.notes ? `<small>${safe(task.notes)}</small>` : ""}</td>
        <td><strong>${assessmentMarks(task)}</strong>${task.mark_allocation ? `<small>${safe(task.mark_allocation)}</small>` : ""}</td>
        <td>${safe(taskWindow(task))}${taskDeadlines(task) ? `<small>${taskDeadlines(task)}</small>` : ""}
          ${closedDate ? '<small class="table-warning">Check non-teaching date</small>' : ""}</td>
      </tr>`;
    }).join("");
    return rows ? `<tbody><tr class="programme-term"><th scope="rowgroup" colspan="5">${safe(label)}</th></tr>${rows}</tbody>` : "";
  }).join("");
  return groups ? `<div class="sheet-scroll"><table class="paper-grid programme-table">
    <colgroup><col><col><col><col><col></colgroup>
    <thead><tr><th scope="col">Subject / class</th><th scope="col">Assessment</th><th scope="col">Content and scope</th>
    <th scope="col">Marks and allocation</th><th scope="col">Timing and moderation</th></tr></thead>${groups}</table></div>`
    : '<p class="empty-state">No assessments in this view.</p>';
}

function assessmentPage() {
  return `${title("Programme of Assessment", "Review formal tasks, then confirm the dates and mark allocations for your school.",
    dataLink("assessments") + button("Add assessment", "assessment", {icon: "plus", primary: true}))}
    <div class="filters no-print">${assessmentSubjectFilter()}${selector("Term", "assessmentTerm", [["", "All terms"], ...termOptions()], ui.assessmentTerm)}
    <div class="actions poa-print">${button("Print programme", "show-report", {value: "annual", icon: "print"})}
    ${button("Print term planner", "show-report", {value: "term", icon: "print"})}</div></div>
    <section class="panel">${programmeTable(ui.assessmentTerm, true)}</section>`;
}

function yearPage(){
 return title("Year at a Glance",String(state.year),dataLink("calendar")+button("Print year","print",{icon:"print",primary:true}))+
 '<article class="report paper-landscape year-overview" id="print-report"><div class="year-print-heading">'+paperHeader("Year at a Glance",String(state.year))+'</div>'+reportYear()+'</article>'
}
function reportYear() {
  const reference = state.events.filter(eventCloses);
  const marked = new Set([...state.events.flatMap(event => {
    const days = [];
    for (let day = event.date; day <= (event.end || event.date); day = dayShift(day, 1)) days.push(day);
    return days;
  }), ...assessmentDates().map(item => item.date)]);
  const months = Array.from({length: 12}, (_, index) => {
    const month = monthShift(`${state.year}-01-01`, index);
    const cells = monthDays(month).map(day => {
      if (!day.startsWith(month.slice(0, 7))) return "<span></span>";
      const entry = reference.find(event => eventOn(event, day));
      const term = termOn(day)?.number;
      const weekend = [0, 6].includes(dayObject(day).getUTCDay());
      const tone = entry ? " mini-holiday" : (term && !weekend ? ` mini-term-${term}` : "");
      return calendarDateButton(day, dayObject(day).getUTCDate(), `mini-cell${tone}${marked.has(day) ? " has-entry" : ""}`);
    }).join("");
    return `<section class="mini-month"><h3>${dateFormat(month, {month: "long"})}</h3><div class="mini-grid">
      ${["M", "T", "W", "T", "F", "S", "S"].map(day => `<strong>${day}</strong>`).join("")}${cells}</div></section>`;
  }).join("");
  const termLegend = state.terms.map(term => `<section class="term-key-${term.number}"><h3>Term ${term.number}</h3><p>${dateFormat(term.start)}–${dateFormat(term.end)}</p></section>`).join("");
  const dates = entriesByDate(reference).map(item => `<div><strong>${dateSpan(item.date, item.end)}</strong> · ${safe(item.title)}</div>`).join("");
  return `<div class="year-report"><div><div class="report-terms">${termLegend}
    </div><div class="mini-year">${months}</div></div><aside><p class="year-dot-key"><span class="dot" aria-hidden="true"></span> A dot marks a day with an event or assessment.</p><h3>Non-teaching days</h3><div class="reference-dates">${dates}</div></aside></div>`;
}

function reportAnnual() {
  return programmeTable();
}

function reportTerm() {
  const term = state.terms.find(item => String(item.number) === ui.reportTerm);
  const subjects = subjectsForForms().filter(([code]) => !ui.assessmentSubject || ui.assessmentSubject === code);
  const weeks = [];
  for (let start = mondayOf(term.start); start <= term.end; start = dayShift(start, 7)) {
    const end = dayShift(start, 6);
    const beginTeaching = start < term.start ? term.start : start;
    const lastTeaching = dayShift(start, 4) > term.end ? term.end : dayShift(start, 4);
    const entries = assessmentDates().filter(item => start <= item.date && item.date <= end);
    const tasks = state.assessments.filter(task => task.start && task.end && task.start < start && task.end > end);
    const marks = id => assessmentMarks(state.assessments.find(task => task.id === id) || {});
    const columns = subjects.map(([code]) => `<td>${entries.filter(item => item.code === code).map(item =>
      `<p>${dateFormat(item.date)} · ${item.type === "Assessment" ? "" : `${safe(item.type)} · `}${safe(item.title)}
      ${item.type === "Assessment" ? `(${marks(item.id)})` : ""}</p>`).join("")}
      ${tasks.filter(task => task.code === code).map(task => `<p>${safe(task.title)} · in progress</p>`).join("")}</td>`).join("");
    const events = entriesByDate(state.events.filter(item => item.date <= end && start <= (item.end || item.date)))
      .map(item => `<p>${dateSpan(item.date, item.end)} · ${safe(item.title)}</p>`).join("");
    weeks.push(`<tr><th scope="row">${weeks.length + 1}</th><td>${dateFormat(beginTeaching)}–${dateFormat(lastTeaching)}</td>
      ${columns}<td>${events}</td></tr>`);
  }
  return `<div class="sheet-scroll"><table class="paper-grid paper-term">
    <colgroup><col class="week-number-col"><col class="week-dates-col"><col span="${subjects.length}"><col class="term-notes-col"></colgroup>
    <thead><tr><th scope="col">Week</th><th scope="col">Dates</th>
    ${subjects.map(([code]) => `<th scope="col">${safe(code)}<br><small>${safe(subjectGroup(code))}</small></th>`).join("")}<th scope="col">Notes / events</th>
    </tr></thead><tbody>${weeks.join("")}</tbody></table></div>
    <h3 class="spaced">Assessment details and suggested windows</h3>${programmeTable(ui.reportTerm)}`;
}

function assessmentSubtitle(code) {
  if (!code) return "All subjects";
  const grades = [...new Set(subjectGroup(code).match(/\d+/g) || [])];
  const grade = grades.length ? (grades.length === 1 ? "Grade " : "Grades ") + grades.join(", ") : subjectGroup(code);
  return [subjectLabel(code), grade].filter(Boolean).join(" · ");
}

function paperHeader(heading, details, showTeacher = true, subject = "", boldDetails = false) {
  const owner = showTeacher ? `<div class="print-owner">${safe(state.teacher)}<br>${state.year}</div>` : "";
  return `<header class="paper-head${subject ? " assessment-heading" : ""}"><div><p class="paper-school">${safe(state.school)}</p>
    <h2>${safe(heading)}</h2><p>${boldDetails ? `<strong class="poa-subtitle">${safe(details)}</strong>` : safe(details)}</p></div>${subject ? `<strong class="assessment-heading-subject">${safe(subject)}</strong>` : ""}${owner}</header>`;
}

function paperLesson(item) {
  const plan = item.plan;
  const topic = state.topics.find(entry => entry.id === plan?.topic);
  return `<section class="paper-lesson tone-${safe(item.code)}">
    <h4><span>${timeRange(item)}</span><strong>${safe(item.name)} · ${safe(item.group)}</strong>
      <small>${safe(plan?.status || "Unplanned")}</small></h4>
    ${linkedAssessments(item)}
    ${plan?.title ? `<p class="paper-focus"><strong>${safe(plan.title)}</strong></p>` : ""}
    ${topic ? `<p class="paper-focus">ATP · ${safe(topic.title)}</p>` : ""}
    ${plan && lessonFields.some(([key]) => plan[key]) ? notesList(lessonFields, plan, {compact: true})
      : '<div class="paper-write lesson-write"><strong>Objectives, activities & notes</strong></div>'}
  </section>`;
}

function reportDaily(day = getDay()) {
  const daily = dayRecord(day);
  const cases = day.closed ? `<p class="paper-closed">${safe(day.closed)}</p>` : dayTimeline(day).map(item => {
    if (item.kind === "lesson") return paperLesson(item);
    const time = item.kind === "duty" ? dutyLabel(item) : timeRange(item);
    return `<p class="paper-fixed">${safe(time)} · ${safe(item.name)}</p>`;
  }).join("");
  return `<div class="paper-day-summary">${daily.focus ? `<p class="paper-focus"><strong>Focus</strong> · ${safe(daily.focus)}</p>` : ""}
    ${notesList([...dayFields.slice(1), ...commitmentFields()], daily, {compact: true})}
    <div class="paper-agenda"><h3>Events & deadlines</h3>${dayAgenda(day, false)}</div></div>
    <div class="paper-day-lessons">${cases || "<p>No lessons scheduled.</p>"}</div>
    ${daily.reflection ? "" : '<div class="paper-write day-write"><strong>Follow-up & reflection</strong></div>'}`;
}

function weeklyCell(item) {
  if (!item) return '<td class="paper-week-empty"></td>';
  if (item.kind === "fixed") return `<td class="paper-fixed"><small>${timeRange(item)}</small> · ${safe(item.name)}</td>`;
  const subject = item.code === "NST6" ? "NS & Technology" : item.name;
  const topic = state.topics.find(entry => entry.id === item.plan?.topic);
  const caption = item.plan?.title || topic?.title;
  return `<td><div class="paper-week-card tone-${safe(item.code)}"><small>${timeRange(item)} · ${safe(item.group)}</small>
    <strong>${safe(subject)}</strong>
    ${caption ? `<p>${safe(caption)}</p>` : ""}
    ${item.plan ? `<small>${safe(item.plan.status)}</small>` : '<div class="paper-write"></div>'}</div></td>`;
}

function legacyWeekly() {
  const agenda = assessmentDates();
  const columns = week.days.map(day => ({
    day, plan: dayRecord(day), items: day.closed ? [] : day.items,
    hasAgenda: day.events.length || agenda.some(item => item.date === day.date),
  }));
  const summary = columns.some(({day, plan, hasAgenda}) => day.closed || plan.focus || hasAgenda)
    ? `<tr>${columns.map(({day, plan, hasAgenda}) => `<td>
      ${day.closed ? `<p class="paper-closed">${safe(day.closed)}</p>` : ""}
      ${plan.focus ? `<p class="paper-focus"><strong>Focus</strong> · ${safe(plan.focus)}</p>` : ""}
      ${hasAgenda ? `<div class="paper-agenda">${dayAgenda(day, false)}</div>` : ""}</td>`).join("")}</tr>` : "";
  const maxRows = Math.max(0, ...columns.map(column => column.items.length));
  const rows = Array.from({length: maxRows}, (_, index) =>
    `<tr>${columns.map(column => weeklyCell(column.items[index])).join("")}</tr>`);
  return `<table class="paper-grid paper-weekly"><thead><tr>${week.days.map(day =>
    `<th scope="col">${weekday(day.date)}<br><small>${dateFormat(day.date)}</small></th>`).join("")}</tr></thead>
    <tbody>${summary}${rows.join("")}</tbody></table>`;
}

function excelLink(kind, rotation = "both", view = "class") {
  if (!state.form_bells) return "";
  const query = kind === "weekly" ? new URLSearchParams({date: ui.date}) : new URLSearchParams({rotation, view});
  return `<a class="button" download href="/exports/${kind}.xlsx?${safe(query)}">Download Excel</a>`;
}

function timetableForm(week, view) {
  const pattern = state.patterns[week][view];
  const bellRow = (headers, label) => `<tr class="form-bell-row"><th scope="row">${label}</th>
    ${headers.map(cell => `<th colspan="${cell.span}" class="${cell.fixed ? "fixed-band" : ""}"><strong>${safe(cell.label)}</strong>
      ${cell.time ? `<small>${safe(cell.time)}</small>` : ""}</th>`).join("")}</tr>`;
  return `<table class="form-timetable"><colgroup><col class="day-col"><col span="14"></colgroup>
    <thead>${bellRow(state.form_bells[0], "Mon–Thu")}</thead><tbody>${pattern.map((day, index) => {
      const headers = state.form_bells[index === 4 ? 1 : 0];
      // A half-hour activity (Assembly, Library) gets its own cell and colour, beside the rest of the lesson.
      const cells = ttSplitOverlays(day, index).map(item => {
        const irregular = !headers.some(bell => bell.slot === item.slot && bell.span === item.blocks);
        const className = item.kind === "fixed" ? "fixed-band" : "";
        const group = view === "teacher" && item.group ? `<small>${safe(item.group)}</small>`
          : item.educators?.length ? `<small class="form-educator">${safe(educatorLine(item.educators))}</small>` : "";
        return `<td colspan="${item.blocks}" class="${className}" title="${safe(item.name)}" data-surface="${view}" data-swatch="${safe(item.code||"")}"><strong>${safe(item.kind==="lesson"?item.label||displayCode(item.code):item.kind === "open" ? "" : item.name)}</strong>${group}
          ${item.kind === "lesson" && irregular ? `<small>${timeRange(item)}</small>` : ""}</td>`;
      }).join("");
      const outside = headers.find(bell => !bell.time);
      return `${index === 4 ? bellRow(state.form_bells[1], "Friday bells") : ""}
        <tr class="form-timetable-day"><th scope="row">${schoolDays[index]}</th>${cells}${outside
          ? `<td colspan="${outside.span}" class="outside-band"></td>` : ""}</tr>`;
    }).join("")}</tbody></table>`;
}

function weeklyLesson(lesson, day) {
  const detailLines = lines => lines.map(line => `<span class="weekly-detail">${safe(line)}</span>`).join("");
  const details = lesson.screen_lines
    ? `<span class="weekly-details-screen">${detailLines(lesson.screen_lines)}</span><span class="weekly-details-print">${detailLines(lesson.lines)}</span>`
    : detailLines(lesson.lines);
  const [previousTime, previousGroup] = (lesson.meta || "").split(" · ");
  const group = lesson.group ?? previousGroup ?? "";
  const oldSubject = lesson.heading === lesson.subject ? safe(lesson.subject)
    : `<span class="weekly-subject-screen">${safe(lesson.subject)}</span><span class="weekly-subject-print">${safe(lesson.heading)}</span>`;
  const wkCode=lesson.id?.split(":").pop()||"";const subject=wkCode?safe(lesson.label||displayCode(wkCode)):oldSubject;
  const content = `<span class="weekly-lesson-heading" title="${safe(lesson.subject)}" data-swatch="${safe(wkCode)}"><strong>${subject}${lesson.merged ? mergedBadge : ""}${lesson.attention ? ' <span class="lesson-attention" title="Reflection or notes saved">⚠</span>' : ""}</strong>
    ${group ? `<small title="${safe(group)}">${safe(group)}</small>` : ""}</span>${details
    ? `<span class="weekly-details">${details}</span>` : ""}`;
  const label = `Open ${lesson.subject} on ${day.name}, ${day.date} at ${lesson.time || previousTime}${group ? ` · ${group}` : ""}`;
  return `<div class="weekly-lesson${lesson.pending ? " lesson-incomplete" : ""}">${lesson.id
    ? `<button type="button" class="weekly-lesson-button" data-action="lesson-view" data-value="${safe(lesson.id)}" aria-label="${safe(label)}">${content}</button>`
    : content}</div>`;
}

function weeklyBand(position, day) {
  const {span, index, name, label} = position;
  if (name) {
    const message = (name === "assembly" && !day.closed || day.show_break_label) ? `<span>${safe(label)}</span>` : "";
    return `<td colspan="${span}" class="${name === "spacer" ? "weekly-spacer" : "weekly-break"}${day.closed ? " outside-band" : ""}">${message}</td>`;
  }
  if (index === 2 && Object.hasOwn(day, "next_week")) {
    const content = `<strong>Notes for next week</strong><span>${safe(day.next_week)}</span>`;
    return `<td colspan="${span}" class="weekly-next-week"><div class="weekly-cell">
      ${isSchoolYear(day.id) ? `<button type="button" class="weekly-next-button no-print" data-action="next-week-notes" data-value="${safe(day.id)}">${content}</button>
      <div class="weekly-next-print">${content}</div>` : content}</div></td>`;
  }
  const cell = day.cells[index];
  if (day.closed || !cell.available) {
    const message = day.closed ? (index === 0 ? day.closed : "") : "School closed";
    return `<td colspan="${span}" class="outside-band"><div class="weekly-unavailable">${safe(message)}</div></td>`;
  }
  return `<td colspan="${span}"${cell.lessons.length ? "" : ' class="weekly-free" aria-label="Free period"'}><div class="weekly-cell${cell.dense ? " is-dense" : ""}">
    ${(cell.moves || []).map(text => `<p class="lesson-incomplete weekly-detail">${safe(text)}</p>`).join("")}
    ${cell.lessons.map(lesson => weeklyLesson(lesson, day)).join("")}</div></td>`;
}

function reportWeekly(weekData = week, firstPage = 0) {
  if (!weekData.form) return legacyWeekly();
  const form = weekData.form;
  const widths = form.column_widths;
  const columns = widths ? widths.map(width => `<col class="weekly-col-${Number(width)}">`).join("")
    : '<col class="day-col"><col span="3">';
  return form.pages.map(page => {
    const positions = page.positions || page.times.map((_, index) => ({index, span: 1}));
    return `<section class="paper-cycle weekly-form">
    ${paperHeader(form.title, `${form.context}  ·  Page ${firstPage ? firstPage + page.number - 1 : page.number + " of 2"}`)}
    <table class="form-week"><colgroup>${columns}</colgroup>
      <thead><tr><th scope="col">Day</th>${positions.map(({span, index, name, label}) => name
        ? `<th scope="col" class="weekly-break-header" aria-label="${safe(label)}" title="${safe(label)}"></th>`
        : `<th scope="col" colspan="${span}">Lesson ${page.start + index}<small>${safe(page.times[index])}</small>
          ${page.friday_times?.[index] ? `<small>Fri ${safe(page.friday_times[index])}</small>` : ""}</th>`).join("")}</tr></thead>
      <tbody>${page.days.map((day, index) => {
        const key = day.id || weekData.days[index].date;
        const edit = isSchoolYear(key) && state.daily;
        const notes = (day.notes || [day.summary]).filter(Boolean).map(note => `<span>${safe(note)}</span>`).join("");
        return `<tr class="form-week-day">
          <th scope="row">${safe(day.name)}<small>${safe(day.date)}</small></th>
          ${(day.positions || positions).map(position => weeklyBand(position, day)).join("")}</tr>
          <tr class="form-week-notes"><th scope="row">Notes</th><td colspan="${(widths?.length ?? 4) - 1}">
            <div class="weekly-notes-lines">${notes}</div>
            ${edit ? `<button type="button" class="weekly-note-button no-print" data-action="weekly-notes" data-value="${safe(key)}"
              aria-label="Edit notes for ${safe(dateFormat(key, fullDate))} on page ${page.number}">${dayRecord({date: key}).id ? "Edit notes" : "Add notes"}</button>` : ""}</td></tr>`;
      }).join("")}</tbody></table></section>`;
  }).join("");
}

const weeklyMinZoom = .15;
const weeklyMaxZoom = 1.5;

const weeklyZoomChoices = [["width", "Fit width"], ["single", "Single page"], ["double", "Double page"],
  ...[50, 75, 90, 100, 110, 125, 150].map(percent => [String(percent), `${percent}%`])];

function weeklyZoomControls() {
  if (!week.form) return "";
  const current = ui.weeklyZoom === null ? ui.weeklyFit : String(Math.round(ui.weeklyZoom * 100));
  const choices = weeklyZoomChoices.some(([value]) => value === current) ? weeklyZoomChoices : [...weeklyZoomChoices, [current, `${current}%`]];
  return `<label class="weekly-zoom">Zoom <select class="input compact" data-weekly-zoom aria-label="Zoom">${options(choices, current)}</select></label>`;
}

function weeklyPreview() {
  const pages = reportWeekly();
  if (!week.form) return pages;
  const turn = (side, label, amount) => {
    const enabled = isSchoolYear(dayShift(ui.date, amount));
    return `<button type="button" class="page-turn page-turn-${side} no-print" tabindex="-1" data-action="date-offset"
      data-value="${amount}" aria-label="${label}" title="${label}"${enabled ? "" : " disabled"}>${icon(side)}</button>`;
  };
  return `<div class="weekly-turn">${turn("left", "Previous week", -7)}
    <div class="weekly-preview"><div class="weekly-spread">${pages}</div></div>${turn("right", "Next week", 7)}</div>`;
}

function turnWeeklyPage(event) {
  if (ui.page !== "weekly" || !["ArrowLeft", "ArrowRight"].includes(event.key) || event.defaultPrevented) return;
  if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey || document.querySelector("dialog[open]")) return;
  if (event.target.closest?.("input, textarea, select, [contenteditable]:not([contenteditable='false'])")) return;
  const amount = event.key === "ArrowLeft" ? -7 : 7;
  if (!isSchoolYear(dayShift(ui.date, amount))) return;
  event.preventDefault();
  changeDate(dayShift(ui.date, amount));
}
document.addEventListener("keydown", turnWeeklyPage);

function updateWeeklyZoom(choice) {
  if (choice) {
    if (/^\d+$/.test(choice)) ui.weeklyZoom = Number(choice) / 100;
    else { ui.weeklyFit = choice; ui.weeklyZoom = null; }
    try { localStorage.setItem("staff-weekly-zoom", choice); } catch { /* the choice still applies until the planner closes */ }
  }
  const viewport = app.querySelector(".weekly-preview");
  if (!viewport?.clientWidth) return;
  const spread = viewport.querySelector(".weekly-spread");
  const single = ui.weeklyZoom === null && ui.weeklyFit === "single";
  spread.classList.toggle("single-page", single);
  if (!spread.offsetHeight) return;
  if (choice) viewport.scrollLeft = 0;
  const bounds = viewport.getBoundingClientRect();
  const workspaceScale = bounds.width / viewport.offsetWidth || 1;
  const availableHeight = Math.max(0, app.getBoundingClientRect().bottom - bounds.top - app.scrollTop * workspaceScale - 14);
  const page = single ? spread.firstElementChild : spread;
  const fitWidth = (viewport.clientWidth - 2) / spread.offsetWidth;
  const fitHeight = availableHeight / (page.offsetHeight * workspaceScale);
  const fit = ui.weeklyFit === "width" ? fitWidth : Math.min(fitWidth, fitHeight);
  const zoom = ui.weeklyZoom ?? Math.min(weeklyMaxZoom, Math.max(weeklyMinZoom, fit));
  spread.style.setProperty("--weekly-zoom", zoom);
}

window.addEventListener("resize", () => updateWeeklyZoom());

function weeklyToolbar() {
  return `<div class="page-toolbar no-print"><div class="actions">${dateField()}${dateButtons()}</div>
    <div class="actions">${colourToggle("planner")}${weeklyZoomControls()}</div></div>`;
}

function printOptions(kind) {
  if (kind === "weekly") return weeklyPrintOptions();
  const modes = [["day","Selected day"],["week","School week"],["term","Whole term"],["range","Date range"]];
  showEditor({heading: "Print daily lesson plans", collection:"print-batch", submit:"Print / Save as PDF",
    subtitle: "Week, term and range include teaching days. Each day starts on a new page.",
    body: field("Print scope","scope",modes[0][0],{choices:modes}) +
      '<div data-print-field="term">'+field("Term","term",termOn(ui.date)?.number || 1,{choices:termOptions()})+'</div>' +
      '<div data-print-field="date">'+field("Date","from",ui.date,{type:"date"})+'</div>' +
      '<div data-print-field="range">'+field("Through (inclusive)","through",ui.date,{type:"date"})+'</div>' +
      field("Design","design",ui.printDesign || lookName(),{choices:[["school","School timetable design"],["flat","Flat design"]]})});
  const f=dialog.querySelector("form");
  f.dataset.kind=kind;
  const sync=()=>{const mode=f.elements.scope.value;
    for(const box of f.querySelectorAll("[data-print-field]")){
      const show=box.dataset.printField==="term" ? mode==="term" : box.dataset.printField==="range" ? mode==="range" : mode!=="term";
      box.hidden=!show; box.querySelector("input,select").disabled=!show;
    }
  };
  f.onchange=sync; sync();
}

/* Weekly plans print by school week: one week, a range of weeks or a whole term with a cover. */
async function weeklyPrintOptions() {
  let weeks;
  try { weeks = (await api("/api/weeks")).terms; } catch (error) { notify(error.message); return; }
  const current = termOn(ui.date)?.number || week.term || 1;
  const label = w => `Week ${w.number} · ${Number(w.first.slice(8))}${w.first.slice(0, 7) === w.last.slice(0, 7) ? "" : " " + dateFormat(w.first, {month: "short"})}–${Number(w.last.slice(8))} ${dateFormat(w.last, {month: "short"})} (Week ${w.rotation})`;
  const choices = number => (weeks.find(t => t.number === Number(number))?.weeks || []).map(w => [`${w.first}|${w.last}`, label(w)]);
  const modes = [["week", "One week"], ["range", "Range of weeks"], ["term", "Whole term, with a cover page"]];
  const radios = modes.map(([value, name], index) => `<label><input type="radio" name="scope" value="${value}"${index ? "" : " checked"}> ${name}</label>`).join("");
  showEditor({heading: "Print weekly plans", collection: "print-batch", submit: "Print / Save as PDF",
    subtitle: "For facing pages, print double-sided on A4, flip on the long edge and use one page per side.",
    body: `<fieldset class="choice-list"><legend>Print</legend>${radios}</fieldset>`
      + field("Term", "term", String(current), {choices: termOptions()})
      + '<div data-print-field="week">' + field("Week", "week", "", {choices: []}) + "</div>"
      + '<div data-print-field="range" class="field-pair">' + field("From", "weekFrom", "", {choices: []}) + field("To", "weekTo", "", {choices: []}) + "</div>"
      + '<p class="hint" data-print-summary></p>'});
  const f = dialog.querySelector("form");
  f.dataset.kind = "weekly";
  const excel = document.createElement("a");
  excel.className = "button"; excel.download = ""; excel.textContent = "Download Excel";
  f.querySelector(".dialog-foot .actions").append(excel);
  const fill = (select, number, chosen) => {
    select.innerHTML = options(choices(number), chosen);
  };
  const thisWeek = choices(current).find(([value]) => value.split("|")[0] <= ui.date && ui.date <= value.split("|")[1])?.[0]
    || choices(current).find(([value]) => mondayOf(value.split("|")[0]) === week.monday)?.[0];
  const refill = keep => {
    const number = f.elements.term.value, list = choices(number);
    const pick = keep && list.some(([v]) => v === thisWeek) ? thisWeek : list[0]?.[0];
    fill(f.elements.week, number, pick);
    fill(f.elements.weekFrom, number, pick);
    fill(f.elements.weekTo, number, list.at(-1)?.[0]);
  };
  const sync = event => {
    if (event?.target === f.elements.term) refill(false);
    const mode = f.elements.scope.value;
    for (const box of f.querySelectorAll("[data-print-field]")) {
      box.hidden = box.dataset.printField !== mode;
      for (const control of box.querySelectorAll("select")) control.disabled = box.hidden;
    }
    const [first] = (mode === "range" ? f.elements.weekFrom : f.elements.week).value.split("|");
    const last = (mode === "range" ? f.elements.weekTo : f.elements.week).value.split("|")[1];
    const count = mode === "term" ? choices(f.elements.term.value).length
      : mode === "range" ? Math.max(0, Math.round((dayObject(mondayOf(last)) - dayObject(mondayOf(first))) / 6048e5) + 1) : 1;
    f.querySelector("[data-print-summary]").textContent = mode === "range" && last < first ? "Choose a To week after the From week."
      : `${count} week${count === 1 ? "" : "s"}${mode === "term" ? " and a cover page" : ""}.`;
    excel.href = "/exports/weekly.xlsx?" + new URLSearchParams(mode === "term" ? {term: f.elements.term.value}
      : mode === "range" ? {from: first, to: last} : {date: first});
  };
  refill(true);
  f.onchange = sync; sync();
}
async function printBatch(f) {
  const error=f.querySelector(".form-error"), submit=f.querySelector('[type="submit"]');
  submit.disabled=true; error.hidden=true;
  let root;
  try {
    const mode=f.elements.scope.value, term=state.terms.find(t=>String(t.number)===f.elements.term.value);
    const weekly=f.dataset.kind==="weekly";
    let start, end;
    if (weekly) {
      const pick = mode === "range" ? [f.elements.weekFrom.value, f.elements.weekTo.value] : [f.elements.week.value, f.elements.week.value];
      start = mode === "term" ? term.start : pick[0].split("|")[0];
      end = mode === "term" ? term.end : pick[1].split("|")[1];
      if (!start || !end || end < start) throw Error("Choose a To week after the From week.");
    } else {
      start=mode==="term"?term.start:f.elements.from.value; end=mode==="term"?term.end:mode==="range"?f.elements.through.value:start;
      if (!isSchoolYear(start)||!isSchoolYear(end)||end<start) throw Error("Choose a valid start and end within the school year.");
      if(mode==="week"){start=mondayOf(start);end=dayShift(start,4);}
    }
    const pages=[];
    if(weekly && mode==="term") pages.push('<section class="term-cover"><p>'+safe(state.school)+'</p><h1>Weekly Lesson Planning</h1><h2>Term '+term.number+' · '+state.year+'</h2><p>'+dateFormat(term.start)+' – '+dateFormat(term.end)+'</p><p>'+safe(state.teacher)+'</p></section>');
    for(let mon=mondayOf(start);mon<=end;mon=dayShift(mon,7)){
      const lookup=mon < state.year+"-01-01" ? state.year+"-01-01" : mon;
      const w=await api("/api/week?date="+lookup);
      if(!f.isConnected||!dialog.open) return;
      if(weekly) pages.push(reportWeekly(w,mode==="week"?0:mode==="term"?pages.length*2:pages.length*2+1));
      else {
        const days=mode==="day"?[w.days.find(d=>d.date===start)||{date:start,closed:"Weekend",items:[],events:state.events.filter(e=>eventOn(e,start))}]:w.days;
        for(const d of days) if(d.date>=start && d.date<=end && (mode==="day"||!d.closed))
          pages.push(f.elements.design?.value==="school"
            ? '<section class="batch-day">'+schoolHeader(("Daily lesson plan"+(w.term?" · Term "+w.term+" · Week "+w.week_number:"")+" · Week "+w.rotation).toUpperCase(),dateFormat(d.date,{weekday:"long",day:"numeric",month:"short"}),[state.teacher,state.year].join(" · "))+reportDaily(d)+'</section>'
            : '<section class="batch-day">'+paperHeader("Daily lesson plan",dateFormat(d.date,fullDate)+" · Week "+w.rotation)+reportDaily(d)+'</section>');
      }
    }
    if(!pages.length) throw Error("There are no teaching days in this selection.");
    root=document.createElement("article");
    root.id="batch-print";root.className="report paper-portrait"+(weekly?" weekly-preview-report":"")+(!weekly&&f.elements.design?.value==="school"?" school-print":"");
    root.innerHTML=weekly?'<div class="weekly-spread">'+pages.join("")+'</div>':pages.join("");
    document.body.append(root);dialog.close();
    window.addEventListener("afterprint",()=>root.remove(),{once:true});paintSubjects(root);window.print();
  } catch(e){root?.remove();error.textContent=e.message;error.hidden=false;}
  finally{submit.disabled=false;}
}

function weeklyPage() {
  const printing = button("Print / Save as PDF", "print-options", {value:"weekly", icon: "print", primary: true});
  const context = week.form?.context || `Week ${week.rotation} · ${weekLabel()}`;
  return `${title("Weekly Plan", safe(context), fillButton("week") + checklistLink() + dataLink("lesson-plans") + printing)}${weeklyToolbar()}
    <article class="report paper-${week.form ? "portrait weekly-preview-report" : "landscape"}" id="print-report">
      ${week.form ? "" : paperHeader("Weekly lesson plan", weekLabel())}${weeklyPreview()}</article>${birthdayPanel()}`;
}

function reportTimetable() {
  const rotations = ui.printRotation === "both" ? ["A", "B"] : [ui.printRotation];
  const view = cycleViews().find(([key]) => key === ui.printView)[1];
  if (state.form_bells && (ui.printDesign || lookName()) === "school") return schoolTimetableSheets(rotations, ui.printView);
  if (state.form_bells) return rotations.map(rotation => `<section class="paper-cycle">
    ${paperHeader(`${view} — Week ${rotation}`, "")}
    <div class="sheet-scroll">${timetableForm(rotation, ui.printView)}</div>
    </section>`).join("");
  return rotations.map(rotation => {
    const days = state.patterns[rotation][ui.printView];
    const rows = state.bells.regular.map(({slot, start, end}) => {
      const cells = days.map((entries, weekday) => {
        const item = entries.find(entry => entry.slot <= slot && slot < entry.slot + entry.blocks);
        if (!item) return '<td class="paper-closed">—</td>';
        if (item.slot !== slot) return "";
        return `<td rowspan="${item.blocks}" class="paper-slot ${item.kind === "lesson" ? `tone-${safe(item.code)}` : `paper-${item.kind}`}">
          ${weekday === 4 ? `<small>${timeRange(item)}</small>` : ""}
          <strong>${item.kind === "open" ? "Open" : safe(item.name)}</strong>
          ${item.educators?.length ? `<small>${safe(educatorLine(item.educators))}</small>` : item.group ? `<small>${safe(item.group)}</small>` : ""}</td>`;
      }).join("");
      return `<tr><th scope="row">${slot}</th><td class="bell-column">${start}–${end}</td>${cells}</tr>`;
    }).join("");
    return `<section class="paper-cycle">${paperHeader(view, `Week ${rotation} · recurring pattern`)}
      <table class="paper-grid paper-timetable"><colgroup><col class="slot-col"><col class="bell-col"><col span="5"></colgroup>
      <thead><tr><th scope="col">Slot</th><th scope="col">Mon–Thu bell</th>${schoolDays.map(day => `<th scope="col">${day}</th>`).join("")}</tr></thead>
      <tbody>${rows}</tbody></table>
      <p class="paper-caption">Friday bell times appear in the Friday column. Open slots are available for future scheduling.</p></section>`;
  }).join("");
}

function calendarPaperHeader() {
  const learner = calendarLearner();
  const details = learner ? `${monthLabel()} · ${ui.calendarClass || "All classes"}` : monthLabel();
  return paperHeader(calendarTitle(), details, !learner);
}

function reportMonth(entries = calendarEntries()) {
  const prefix = ui.month.slice(0, 7);
  const dates = monthDays(ui.month);
  const rows = [];
  for (let index = 0; index < dates.length; index += 7) {
    rows.push(`<tr>${dates.slice(index, index + 7).map(day => {
      if (!day.startsWith(prefix)) return '<td class="outside-month"></td>';
      const items = entries.get(day) || [];
      const classes = items.some(item => item.category === "closure")
        ? "paper-closed" : [0, 6].includes(dayObject(day).getUTCDay()) ? "paper-weekend" : "";
      return `<td class="${classes}"><time datetime="${day}">${dayObject(day).getUTCDate()}</time>
        ${items.map(item => `<p class="month-${item.type}"><strong>${safe(item.title)}</strong>
          ${item.detail ? `<small>${safe(item.detail)}</small>` : ""}</p>`).join("")}</td>`;
    }).join("")}</tr>`);
  }
  return `<table class="paper-grid paper-month"><thead><tr>${calendarWeekdays.map(day =>
    `<th scope="col">${day}</th>`).join("")}</tr></thead><tbody>${rows.join("")}</tbody></table>`;
}

function languageActivity(code){const a=state.subjects.find(x=>x.code===code);return code==="ENG"||schoolInfo.library.some(x=>x.code===a?.template&&x.section==="Languages")}
const englishStrands = [
  ["listening_speaking", "Listening and Speaking"], ["reading_viewing", "Reading and Viewing"],
  ["writing_presenting", "Writing and Presenting"], ["language_structures", "Language Structures and Conventions"],
];

function curriculumOrientation() {
  return languageActivity(selectedTopicSubject()) && !ui.topicTerm ? "landscape" : "portrait";
}

function atpHighlight(value, max = 135) {
  const clean = String(value || "").replace(/\s+/g, " ").trim();
  if (clean.length <= max) return clean;
  const sentence = clean.match(/^.*?[.!?](?:\s|$)/)?.[0].trim();
  if (sentence && sentence.length <= max && sentence.length >= max / 3) return sentence;
  const space = clean.lastIndexOf(" ", max);
  return clean.slice(0, space > 0 ? space : max) + "…";
}

function reportCurriculum(interactive = false) {
  const code = selectedTopicSubject();
  const detailed = Boolean(ui.topicTerm);
  const english = languageActivity(code);
  const strandGrid = english && !detailed;
  const terms = detailed ? termOptions().filter(([term]) => String(term) === ui.topicTerm) : termOptions();
  const hasLibrary=state.topics.some(t=>t.code===code&&t.library_module);
  const topics = state.topics.filter(topic => topic.code === code&&(!hasLibrary||ui.atpSource==="all"||topic.library_module));
  const strandKeys = new Set(englishStrands.map(([key]) => key));
  const fields = (state.topic_fields || [["detail", "Teacher notes"]])
    .filter(([key]) => key !== "duration" && !key.startsWith("source_") && !strandKeys.has(key));
  const columns = strandGrid ? ["Pacing and topic", ...englishStrands.map(([, label]) => label)]
    : ["Pacing / time", detailed ? "Topic and teaching plan" : "Topic and key content"];
  const groups = terms.map(([term, label]) => {
    const items = topics.filter(topic => String(topic.term) === String(term));
    const rows = items.map(topic => {
      const name = interactive
        ? `<button type="button" class="table-link no-print" data-action="topic" data-value="${safe(topic.id)}">${safe(topic.title)}</button>
          <strong class="atp-print-title">${safe(topic.title)}</strong>`
        : `<strong>${safe(topic.title)}</strong>`;
      const pacing = `${safe(topic.pacing || "To be planned")}${topic.duration ? `<small class="atp-secondary">${safe(topic.duration)}</small>` : ""}`;
      const source = detailed ? topicSource(topic) : "";
      const linked = interactive ? state.plans.filter(plan => plan.topic === topic.id) : [];
      const progress = linked.length
        ? `<small class="atp-secondary no-print">${linked.length} linked · ${linked.filter(plan => plan.status === "Taught").length} taught</small>` : "";
      const formal = topic.formal
        ? `<small class="atp-key-assessment"><strong>Assessment</strong> ${safe(atpHighlight(topic.formal, 115))}</small>` : "";
      if (strandGrid) {
        return `<tr><td><div class="atp-grid-pacing">${pacing}</div>${name}${progress}${formal}</td>
          ${englishStrands.map(([key, label]) =>
            `<td>${topic[key] ? safe(atpHighlight(topic[key], 102)) : '<span class="atp-secondary">—</span>'}</td>`).join("")}</tr>`;
      }
      const strands = detailed && english && englishStrands.some(([key]) => topic[key])
        ? `<div class="atp-language-detail">${notesList(englishStrands, topic, {compact: true})}</div>` : "";
      const concepts = atpHighlight(topic.concepts || topic.objectives || topic.detail);
      const highlights = `${concepts ? `<p class="atp-highlight">${safe(concepts)}</p>` : ""}${formal}`;
      return `<tr><td>${pacing}</td>
        <td>${name}${progress}${detailed ? strands + notesList(fields, topic, {compact: true}) : highlights}
        ${source ? `<small class="atp-secondary">${safe(source)}</small>` : ""}</td></tr>`;
    }).join("");
    const termRow = detailed ? "" : `<tr class="atp-term"><th colspan="${columns.length}" scope="rowgroup">${safe(label)}</th></tr>`;
    return `<tbody>${termRow}${rows || `<tr><td colspan="${columns.length}" class="atp-empty">No topics recorded for this term.</td></tr>`}</tbody>`;
  }).join("");
  const widths = strandGrid ? '<col class="atp-english-pacing"><col span="4">' : '<col class="atp-pacing"><col>';
  return `<div class="sheet-scroll"><table class="paper-grid atp-table ${detailed ? "atp-detail" : "atp-summary"}${strandGrid ? " atp-english-summary" : english ? " atp-language-term" : ""}">
    <colgroup>${widths}</colgroup>
    <thead><tr>${columns.map(label => `<th scope="col">${label}</th>`).join("")}</tr></thead>
    ${groups}</table></div>`;
}

function reportsPage() {
  if(location.hash==="#reports")return title("Print Centre","Choose the document you want to preview, print or save as a PDF.")+'<div class="print-index">'+Object.entries(reportTypes).map(([k,v])=>'<a href="#reports/'+k+'">'+icon(k==="year"?"yeargrid":k==="weekly"?"spread":k==="month"?"calendar":k==="timetable"?"table":k==="daily"?"clock":k==="curriculum"?"book":"tasks")+'<strong>'+safe(v)+'</strong><small>Open preview</small></a>').join('')+'</div>';
  const view = ui.report;
  const termToday = termOn(ui.date);
  const dailyContext = dateFormat(ui.date, fullDate) + (termToday
    ? ` · Term ${termToday.number}, school week ${week.week_number} · Week ${week.rotation}` : "");
  const specs = {
    daily: [reportDaily, dailyContext, dateField(), "portrait", dateButtons("day")],
    weekly: [weeklyPreview, `${weekLabel()} · Week ${week.rotation}`, "", week.form ? "portrait" : "landscape"],
    timetable: [reportTimetable, "", selector("Design", "printDesign", [["school", "School timetable design"], ["flat", "Flat design"]], ui.printDesign || lookName()) + selector("Timetable view", "printView", cycleViews(), ui.printView)
      + selector("Rotation to print", "printRotation", [["both", "Weeks A and B"], ["A", "Week A"], ["B", "Week B"]], ui.printRotation), "landscape"],
    month: [reportMonth, "", calendarControls() + monthPicker(), "landscape", monthButtons()],
    year: [reportYear, String(state.year), "", "landscape"],
    curriculum: [reportCurriculum, curriculumContext(), curriculumControls(), curriculumOrientation()],
    annual: [reportAnnual, String(state.year), assessmentSubjectFilter(), "landscape"],
    term: [reportTerm, `Term ${ui.reportTerm} · ${state.year}`, assessmentSubjectFilter() + selector("Term", "reportTerm", termOptions(), ui.reportTerm), "landscape"],
  };
  const [builder, context, controls, orientation, pager] = specs[view];
  const excel = view === "timetable" ? excelLink("timetable", ui.printRotation, ui.printView) : "";
  const header = view === "annual" ? paperHeader(reportTypes.annual, assessmentSubtitle(ui.assessmentSubject), true, "", true)
    : view === "month" ? calendarPaperHeader()
    : view === "timetable" || (view === "weekly" && week.form) ? "" : paperHeader(reportTypes[view], context, true,
      view === "term" ? (subjectLabel(ui.assessmentSubject) || "All subjects") : "");
  const actions = (view==="timetable"?colourToggle(ui.printView):"")+excel + dataLink({daily: "lesson-plans", weekly: "lesson-plans", timetable: "timetable", month: "calendar",
    year: "calendar", curriculum: "atp", annual: "assessments", term: "assessments"}[view])
    + button("Print / Save as PDF", ["daily","weekly"].includes(view)?"print-options":"print", {value:view, icon: "print", primary: true});
  const reportSelect = '<a class="button" href="#reports">All printable documents</a>';
  const filters = view === "weekly" ? "" : controls;
  const paging = view === "weekly" ? "" : pager;
  const heading = view === "month" ? calendarTitle() : view === "weekly" && week.form ? week.form.title : reportTypes[view];
  const details = view === "month" ? monthLabel() : view === "weekly" && week.form ? week.form.context : context;
  return `<header class="reports-header no-print">
    <div class="reports-heading"><h1>${safe(heading)}</h1>${details ? `<p>${safe(details)}</p>` : ""}</div>
    <div class="reports-selector">${reportSelect}</div>
    <div class="reports-actions actions">${actions}</div>
    ${filters || paging ? `<div class="reports-filters actions">${filters || ""}${paging ? `<div class="actions">${paging}</div>` : ""}</div>` : ""}
    </header>${view === "weekly" ? weeklyToolbar() : ""}
    <article class="report paper-${orientation}${view === "timetable" && (ui.printDesign || lookName()) === "school" && state.form_bells ? " school-print" : ""}${view === "year" ? " year-overview" : view === "curriculum" ? " atp-sheet" : view === "weekly" && week.form ? " weekly-preview-report" : ""}" id="print-report">
      ${header}${builder()}</article>`;
}


Object.assign(paths,{learn:'<circle cx="10" cy="7" r="3"/><path d="M3 20v-3a7 7 0 0 1 14 0v3M18 6l3 2-3 2"/>',spread:'<path d="M2 4h9v16H2zM13 4h9v16h-9zM4 8h5m6 0h5"/>',yeargrid:'<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 10h18m-18 5h18M9 4v16m6-16v16"/>'});
pages.learners[1]="learn";pages.weekly[1]="spread";pages["report-year"][1]="yeargrid";
const tabLabels = pages;
const navSections={today:'Teaching',week:'Teaching',daily:'Teaching',weekly:'Teaching',timetable:'Teaching','subject-planner':'Teaching',library:'Teaching',checklist:'Teaching',curriculum:'Teaching',assessments:'Teaching',marks:'Teaching',calendar:'School year','report-year':'School year',start:'Workspace',learners:'Workspace',reports:'Workspace',data:'Workspace',admin:'Workspace',settings:'Workspace'};
const tabHref = key => key === "report-year" ? "#report-year" : key.startsWith("report-") ? `#reports/${key.slice(7)}` : `#${key}`;

function defaultTabs() {
  return Object.keys(tabLabels).map(key => ({key, visible: Object.hasOwn(pages, key) && !["start", "admin", ...hubPages].includes(key)}));
}

function currentTabs() {
  const saved = (state.navigation || []).filter(tab => Object.hasOwn(tabLabels, tab.key));
  return [...saved, ...defaultTabs().filter(tab => !saved.some(item => item.key === tab.key))];
}

function homeTab() {
  return phoneMode ? "today" : "week";
}

function updateNavigation(active) {
  const visible = groupedTabs(currentTabs()).filter(tab => tab.visible);
  const order = visible.map(tab => tab.key).join(",");
  if (nav.dataset.order !== order) {
    nav.innerHTML = visible.map(({key},index) => {
      const [label, glyph] = tabLabels[key];
      const name = navNames[key] || label;
      return `${(!index||navSections[visible[index-1].key]!==navSections[key])?'<span class="nav-label">'+navSections[key]+'</span>':""}<a class="nav-link" title="${safe(name)}" href="${tabHref(key)}">${icon(glyph)}${name}</a>`;
    }).join("");
    nav.dataset.order = order;
    document.querySelector(".brand").setAttribute("href", tabHref(homeTab()));
  }
  // A page inside a hub lights up its hub when the page itself is not in the sidebar.
  const shown = new Set(visible.map(tab => tabHref(tab.key)));
  if (!shown.has(active)) { const hub = hubOf(active.slice(1).split("/")[0]); if (hub && shown.has(tabHref(hub))) active = tabHref(hub); }
  for (const link of nav.querySelectorAll("a")) {
    if (link.getAttribute("href") === active) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
}

const navSectionOrder = ["Teaching", "School year", "Workspace"];
const navSection = key => navSections[key] || "Workspace";

/* Tabs keep to their own sidebar section, so a section heading is never repeated. */
function groupedTabs(list) {
  return navSectionOrder.flatMap(section => list.filter(tab => navSection(tab.key) === section));
}

function navigationSettings() {
  if (!state.navigation) return "";
  if (!navigationDraft) navigationDraft = groupedTabs(currentTabs()).map(tab => ({...tab}));
  return `${title("Sidebar", "Choose which pages appear in the sidebar and put them in the order you want.")}
    <form id="navigation-form" class="panel panel-body navigation-settings"><fieldset>
      <legend class="visually-hidden">Choose tabs and their order</legend>
      <p class="hint">Untick a page to hide it. To change the order, drag a page by its handle or use its up and down buttons. Pages stay in their own section.</p>
      <div id="navigation-lists">${navigationLists()}</div>
      <p class="form-error" role="alert" hidden></p>
      <div class="actions"><button class="button primary" type="submit">Save sidebar</button>
      ${button("Restore the usual order", "nav-reset")}</div>
    </fieldset></form>`;
}

function navigationLists() {
  return navSectionOrder.map(section => {
    const tabs = navigationDraft.filter(tab => navSection(tab.key) === section);
    if (!tabs.length) return "";
    const rows = tabs.map(({key, visible}, index) => {
      const [page, glyph] = tabLabels[key], label = navNames[key] || page;
      return `<li data-order-key="${key}"><span class="tab-grip" draggable="true" aria-hidden="true" title="Drag to move">⋮⋮</span>
        <label class="tab-visibility" for="tab-${key}">
        <input type="checkbox" class="tab-toggle" id="tab-${key}" data-nav-tab="${key}"${visible ? " checked" : ""}>
        ${icon(glyph)}<span>${label}</span></label>
        <span class="tab-move">
          <button type="button" class="icon-button" data-tab-move="-1" aria-label="Move ${label} up" title="Move up"${index ? "" : " disabled"}>${icon("up")}</button>
          <button type="button" class="icon-button" data-tab-move="1" aria-label="Move ${label} down" title="Move down"${index < tabs.length - 1 ? "" : " disabled"}>${icon("down")}</button>
        </span></li>`;
    }).join("");
    return `<h3 class="navigation-section">${section}</h3><ol class="navigation-list" data-section="${section}">${rows}</ol>`;
  }).join("");
}

let draggedTab = "";
function placeTab(key, target, focus = "") {
  const from = navigationDraft.findIndex(tab => tab.key === key);
  const to = navigationDraft.findIndex(tab => tab.key === target);
  if (from < 0 || to < 0 || from === to || navSection(key) !== navSection(target)) return;
  const [tab] = navigationDraft.splice(from, 1);
  navigationDraft.splice(to, 0, tab);
  const box = app.querySelector("#navigation-lists");
  if (!box) return;
  box.innerHTML = navigationLists();
  const row = box.querySelector(`[data-order-key="${key}"]`);
  (focus && row.querySelector(`${focus}:not(:disabled)`) || row.querySelector("[data-tab-move]:not(:disabled)"))?.focus();
}
function moveTab(key, step) {
  const same = navigationDraft.filter(tab => navSection(tab.key) === navSection(key));
  const target = same[same.findIndex(tab => tab.key === key) + step];
  if (target) placeTab(key, target.key, `[data-tab-move="${step}"]`);
}
app.addEventListener("click", event => {
  const control = event.target.closest("[data-tab-move]");
  if (control) moveTab(control.closest("li").dataset.orderKey, Number(control.dataset.tabMove));
});
app.addEventListener("dragstart", event => {
  if (!event.target.matches?.(".tab-grip")) return;
  draggedTab = event.target.closest("li").dataset.orderKey;
  event.dataTransfer.setData("text/plain", draggedTab);
  event.dataTransfer.setDragImage(event.target.closest("li"), 12, 12);
  event.dataTransfer.effectAllowed = "move";
});
app.addEventListener("dragover", event => {
  const row = event.target.closest?.("[data-order-key]");
  if (draggedTab && row && navSection(row.dataset.orderKey) === navSection(draggedTab)) {
    event.preventDefault();
    app.querySelector(".tab-drop")?.classList.remove("tab-drop");
    row.classList.add("tab-drop");
  }
});
app.addEventListener("drop", event => {
  const row = event.target.closest?.("[data-order-key]");
  if (!row || !draggedTab) return;
  event.preventDefault();
  placeTab(draggedTab, row.dataset.orderKey);
  draggedTab = "";
});
app.addEventListener("dragend", () => {
  draggedTab = "";
  app.querySelector(".tab-drop")?.classList.remove("tab-drop");
});
app.addEventListener("keydown", event => {
  const row = event.target.closest?.("#navigation-lists li");
  if (!row || !["ArrowUp", "ArrowDown"].includes(event.key) || !event.altKey && !event.target.matches("[data-tab-move]")) return;
  event.preventDefault();
  moveTab(row.dataset.orderKey, event.key === "ArrowUp" ? -1 : 1);
});

async function saveNavigation(form) {
  const fields = form.querySelector("fieldset");
  if (fields.disabled) return;
  const errorBox = form.querySelector(".form-error");
  fields.disabled = true;
  errorBox.hidden = true;
  try {
    const saved = await api("/api/change/navigation", {tabs: navigationDraft});
    state.navigation = saved.tabs;
    navigationDraft = null;
    await draw();
    if (ui.page === "settings") app.querySelector('#navigation-form [type="submit"]')?.focus();
    notify("Sidebar saved.");
  } catch (error) {
    errorBox.textContent = error.message;
    errorBox.hidden = false;
  } finally {
    fields.disabled = false;
  }
}


const themeKey = "teacher-planner-theme";
const themeOptions = {
  look: ["Look", {school: "School timetable", flat: "Flat"}],
  halves: ["Half-hour lessons", {side: "Side by side", stacked: "Stacked"}],
  mode: ["Appearance", {system: "Follow system", light: "Light", dark: "Dark"}],
  font: ["Font family", {default: "Default", sans: "System sans-serif", serif: "Serif", mono: "Monospace"}],
  size: ["Font size", {14: "14 px", 16: "16 px", 18: "18 px", 20: "20 px", 22: "22 px"}],
  scale: ["Interface scale", Object.fromEntries(Array.from({length: 17}, (_, index) => {
    const percent = 60 + index * 5;
    return [percent, `${percent}%`];
  }))],
  density: ["Spacing", {compact: "Compact", normal: "Standard", relaxed: "Spacious"}],
  width: ["Content width", {narrow: "Narrow", standard: "Standard", full: "Full width"}],
  navigation: ["Navigation layout", {side: "Sidebar", top: "Across the top"}],
  corners: ["Panel corners", {square: "Square", standard: "Rounded", soft: "Extra rounded"}],
};
const themeDefaults = {look: "school", halves: "side", mode: "system", font: "default", size: "16", scale: "100",
  density: "normal", width: "standard", navigation: "side", corners: "standard"};
const themeColours = {accent: "Accent", canvas: "Page background", paper: "Panel background",
  ink: "Text", muted: "Secondary text", sidebar: "Navigation"};
const themePalettes = {
  light: {accent: "#2f6b4e", canvas: "#f4f6f5", paper: "#ffffff", ink: "#1f2b3a", muted: "#4f5b6b", sidebar: "#1c2b4b"},
  dark: {accent: "#7fd3a6", canvas: "#1b2638", paper: "#26324a", ink: "#f2f5fa", muted: "#bcc7da", sidebar: "#16223a"},
};
const themePresets = {
  "Wartburg": themePalettes,
  "Slate": {
    light: {accent: "#2f5bd3", canvas: "#f5f6f8", paper: "#ffffff", ink: "#1b1f27", muted: "#555d6b", sidebar: "#1f2530"},
    dark: {accent: "#93b0ff", canvas: "#121418", paper: "#1d2026", ink: "#eef0f4", muted: "#adb4c1", sidebar: "#0d0f12"},
  },
  "Ocean": {
    light: {accent: "#07708f", canvas: "#f2f7f9", paper: "#ffffff", ink: "#10242d", muted: "#4a626d", sidebar: "#0c3446"},
    dark: {accent: "#6fd0e8", canvas: "#0b161c", paper: "#15242c", ink: "#e8f4f8", muted: "#a3bfca", sidebar: "#081117"},
  },
  "Forest": {
    light: {accent: "#3d6b2c", canvas: "#f5f6f1", paper: "#ffffff", ink: "#1d2419", muted: "#57614f", sidebar: "#213524"},
    dark: {accent: "#a9d78f", canvas: "#11160f", paper: "#1b2318", ink: "#eff4ea", muted: "#b1bfa8", sidebar: "#0c100b"},
  },
  "Midnight": {
    light: {accent: "#4a47c4", canvas: "#f4f4fa", paper: "#ffffff", ink: "#191a2e", muted: "#545673", sidebar: "#151735"},
    dark: {accent: "#aeadff", canvas: "#0e0f1c", paper: "#191a2c", ink: "#eeeefa", muted: "#b0b1cc", sidebar: "#090a14"},
  },
  "Sunrise": {
    light: {accent: "#b4471b", canvas: "#fbf6f1", paper: "#ffffff", ink: "#2b1d16", muted: "#6b5548", sidebar: "#4a2316"},
    dark: {accent: "#ffad80", canvas: "#17110e", paper: "#231a15", ink: "#f8eee8", muted: "#cbb3a5", sidebar: "#0f0a08"},
  },
  "Berry": {
    light: {accent: "#a3245e", canvas: "#fbf4f7", paper: "#ffffff", ink: "#2a1520", muted: "#6a5060", sidebar: "#3d1430"},
    dark: {accent: "#ff8fc0", canvas: "#170d13", paper: "#24161f", ink: "#f9ecf2", muted: "#ccb0bf", sidebar: "#0e070b"},
  },
  "Lavender": {
    light: {accent: "#6b4bb8", canvas: "#f7f5fc", paper: "#ffffff", ink: "#221c33", muted: "#5c5574", sidebar: "#2e2452"},
    dark: {accent: "#c3adff", canvas: "#121018", paper: "#1d1a27", ink: "#f1eef9", muted: "#b7b0cc", sidebar: "#0b0a10"},
  },
  "Sandstone": {
    light: {accent: "#8a5a1c", canvas: "#f8f5ef", paper: "#fffdf9", ink: "#2a241b", muted: "#665c4d", sidebar: "#3f3324"},
    dark: {accent: "#e8c07a", canvas: "#14120e", paper: "#201d17", ink: "#f4efe6", muted: "#c4b9a6", sidebar: "#0d0b08"},
  },
  "Sky": {
    light: {accent: "#1f6fc2", canvas: "#f3f8fd", paper: "#ffffff", ink: "#132235", muted: "#4f6178", sidebar: "#1a4f86"},
    dark: {accent: "#8cc4ff", canvas: "#0c1420", paper: "#15202f", ink: "#ebf3fc", muted: "#a8bbd2", sidebar: "#08101a"},
  },
  "Graphite": {
    light: {accent: "#3a3f47", canvas: "#f4f4f5", paper: "#ffffff", ink: "#18191c", muted: "#5a5d64", sidebar: "#25272b"},
    dark: {accent: "#d6d9de", canvas: "#111214", paper: "#1c1d20", ink: "#f1f2f4", muted: "#b0b3ba", sidebar: "#09090a"},
  },
  "Coral Reef": {
    light: {accent: "#c4412b", canvas: "#fdeee8", paper: "#fff8f5", ink: "#2d1713", muted: "#6e4a42", sidebar: "#a8321f"},
    dark: {accent: "#ff9d85", canvas: "#3a2a30", paper: "#47343a", ink: "#fff1ee", muted: "#e0bfb8", sidebar: "#7a2c2c"},
  },
  "Meadow": {
    light: {accent: "#2a7d3f", canvas: "#eaf5e6", paper: "#f9fdf6", ink: "#14281a", muted: "#46604b", sidebar: "#2f7a3f"},
    dark: {accent: "#8fe3a0", canvas: "#27402f", paper: "#314c39", ink: "#f0fbf2", muted: "#bfdcc6", sidebar: "#2e6b43"},
  },
  "Citrus": {
    light: {accent: "#a85800", canvas: "#fdf2cf", paper: "#fffbea", ink: "#2b2208", muted: "#695a2a", sidebar: "#b35c00"},
    dark: {accent: "#ffd25e", canvas: "#4a3a1d", paper: "#594727", ink: "#fff8e1", muted: "#e6d6a6", sidebar: "#8a5a12"},
  },
  "Lagoon": {
    light: {accent: "#0b7f86", canvas: "#e3f4f3", paper: "#f6fcfb", ink: "#0f2a2c", muted: "#3f6366", sidebar: "#0e7c82"},
    dark: {accent: "#6fe3e6", canvas: "#1f4447", paper: "#29555a", ink: "#effcfc", muted: "#b4dcdd", sidebar: "#146a70"},
  },
  "Bubblegum": {
    light: {accent: "#b0319a", canvas: "#fbe9f6", paper: "#fff6fc", ink: "#2e1229", muted: "#6e4565", sidebar: "#9a2a85"},
    dark: {accent: "#ff9ee8", canvas: "#43284a", paper: "#503358", ink: "#fff0fb", muted: "#e2bfdc", sidebar: "#7b2f8a"},
  },
  "Blueberry": {
    light: {accent: "#2b5fd9", canvas: "#e6eefc", paper: "#f7faff", ink: "#12203d", muted: "#435682", sidebar: "#2a58c8"},
    dark: {accent: "#9cbcff", canvas: "#25365f", paper: "#2f4272", ink: "#eff4ff", muted: "#bccbea", sidebar: "#2f4fa3"},
  },
  "Peach and Sage": {
    light: {accent: "#3f7a5f", canvas: "#f6eadf", paper: "#fdf6ef", ink: "#2a2118", muted: "#665a4b", sidebar: "#4a7a62"},
    dark: {accent: "#a6e0c4", canvas: "#3a3a30", paper: "#46463a", ink: "#f8f4ea", muted: "#d3cdb8", sidebar: "#4a6b57"},
  },
  "Grape Soda": {
    light: {accent: "#6a3fd1", canvas: "#eee8fb", paper: "#faf7ff", ink: "#20163d", muted: "#57497f", sidebar: "#5b36c0"},
    dark: {accent: "#cdb8ff", canvas: "#372c61", paper: "#43377a", ink: "#f6f1ff", muted: "#cbc0ea", sidebar: "#5a3fb0"},
  },
  "High Contrast": {
    light: {accent: "#003d83", canvas: "#ffffff", paper: "#ffffff", ink: "#111111", muted: "#333333", sidebar: "#0a1e33"},
    dark: {accent: "#ffe066", canvas: "#000000", paper: "#141414", ink: "#ffffff", muted: "#e0e0e0", sidebar: "#000000"},
  },
};
const themeNotes = {"Coral Reef": "Warm coral, soft blush", "Meadow": "Fresh green, light and airy", "Citrus": "Sunny yellow and amber", "Lagoon": "Bright teal, gentle aqua", "Bubblegum": "Playful pink and magenta", "Blueberry": "Cheerful blue, soft sky", "Peach and Sage": "Calm peach with sage green", "Grape Soda": "Lively violet, soft lilac", "Wartburg": "School navy and green", "Slate": "Neutral grey with blue", "Ocean": "Clear blue and teal", "Forest": "Calm deep green", "Midnight": "Deep blue with indigo", "Sunrise": "Warm orange and clay", "Berry": "Raspberry and plum", "Lavender": "Soft violet", "Sandstone": "Earthy gold and brown", "Sky": "Bright sky blue", "Graphite": "Quiet greys, no colour", "High Contrast": "Strongest text contrast"};
/* Styles set the shape and feel of the planner; colours stay as chosen. */
const themeStyles = {
  "Standard": ["The planner's usual look", {font: "default", size: "16", density: "normal", corners: "standard", width: "standard"}],
  "Classic": ["Serif text and square corners, like a printed page", {font: "serif", size: "16", density: "normal", corners: "square", width: "standard"}],
  "Compact": ["More on screen: smaller text, tighter spacing", {font: "default", size: "14", density: "compact", corners: "square", width: "full"}],
  "Comfortable": ["Larger text and more space", {font: "default", size: "18", density: "relaxed", corners: "soft", width: "standard"}],
  "Soft": ["Rounded and airy", {font: "sans", size: "16", density: "relaxed", corners: "soft", width: "narrow"}],
};
function currentStyle() {
  return Object.keys(themeStyles).find(name => Object.entries(themeStyles[name][1]).every(([key, value]) =>
    String(theme[key] ?? themeDefaults[key]) === value)) || "";
}
const paletteKey = "teacher-planner-saved-palettes";
let savedPalettes = [];
try {
  const saved = JSON.parse(localStorage.getItem(paletteKey));
  if (Array.isArray(saved)) savedPalettes = saved.filter(item => typeof item?.name === "string");
} catch {}

const preferDark = matchMedia("(prefers-color-scheme: dark)");
let theme = {};
try { theme = JSON.parse(localStorage.getItem(themeKey)) || {}; } catch {}
const colourValue = value => /^#[0-9a-f]{6}$/i.test(value);
const appearance = () => theme.mode === "dark" || (theme.mode !== "light" && preferDark.matches) ? "dark" : "light";

function applyTheme() {
  const root = document.documentElement;
  const mode = appearance();
  root.dataset.appearance = mode;
  for (const [key, [, choices]] of Object.entries(themeOptions)) {
    root.dataset["theme" + key[0].toUpperCase() + key.slice(1)] =
      Object.hasOwn(choices, theme[key]) ? theme[key] : themeDefaults[key];
  }
  root.style.setProperty("--interface-scale", Number(root.dataset.themeScale) / 100);
  for (const key of Object.keys(themeColours)) {
    const value = theme[mode]?.[key];
    if (colourValue(value)) root.style.setProperty("--chosen-" + key, value);
    else root.style.setProperty("--chosen-" + key,themePalettes[mode][key]);
  }
  const toggle = document.querySelector("#theme-toggle");
  toggle.innerHTML=icon(mode==="dark"?"sun":"moon");
  toggle.title=mode==="dark"?"Switch to light mode":"Switch to dark mode";
  toggle.setAttribute("aria-label",toggle.title);
}

function storeTheme() {
  applyTheme();
  try { localStorage.setItem(themeKey, JSON.stringify(theme)); } catch {
    notify("This browser could not save the theme preferences.");
  }
}

function completePalette(source) {
  return Object.fromEntries(Object.entries(themePalettes).map(([mode, defaults]) =>
    [mode, Object.fromEntries(Object.entries(defaults).map(([key, fallback]) =>
      [key, colourValue(source[mode]?.[key]) ? source[mode][key] : fallback]))]));
}

function currentPreset() {
  const colours = completePalette(theme);
  return Object.keys(themePresets).find(name => Object.entries(themePresets[name]).every(([mode, values]) =>
    Object.entries(values).every(([key, value]) => colours[mode][key].toLowerCase() === value.toLowerCase()))) || "";
}

function applyPalette(form, palette, name = "") {
  const colours = completePalette(palette);
  theme = {...theme, ...colours};
  for (const [mode, values] of Object.entries(colours)) {
    for (const [key, value] of Object.entries(values)) form.elements.namedItem(`${mode}-${key}`).value = value;
  }
  form.elements.paletteName.value = name;
  form.elements.savedPalette.value = name;
  for (const card of form.querySelectorAll("[data-theme-card]")) {
    card.setAttribute("aria-pressed", String(card.dataset.themeCard === currentPreset()));
  }
  storeTheme();
}

function paletteLibrary() {
  const mode = appearance(), chosen = currentPreset();
  const cards = Object.entries(themePresets).map(([name, palette]) => {
    const c = palette[mode];
    return `<button type="button" class="theme-card" data-theme-card="${name}" aria-pressed="${name === chosen}">
      <span class="theme-preview" data-bg="${c.canvas}"><i data-bg="${c.sidebar}"></i>
        <em data-bg="${c.paper}" data-fg="${c.ink}"><b data-bg="${c.accent}"></b>Aa</em></span>
      <strong>${name}</strong><small>${themeNotes[name]}</small></button>`;
  }).join("");
  const style = currentStyle();
  const styles = Object.entries(themeStyles).map(([name, [note, values]]) =>
    `<button type="button" class="theme-card style-card" data-style-card="${name}" aria-pressed="${name === style}">
      <span class="style-preview" data-style-font="${values.font}" data-style-corners="${values.corners}" data-style-density="${values.density}"><b></b><span>Aa</span><i></i><i></i></span>
      <strong>${name}</strong><small>${note}</small></button>`).join("");
  const sw = ["#1d2b5c", "#2e7d32", "#ad1457", "#1f5fa8", "#2e7d32", "#6a3d9a", "#00838f", "#ad1457"];
  const looks = [["school", "School timetable", "Soft subject colours with a coloured edge and navy headings, like the printed school timetable."],
    ["flat", "Flat", "Solid subject colours, the planner’s original look."]].map(([key, name, note]) =>
    `<button type="button" class="look-card" data-look-card="${key}" aria-pressed="${lookName() === key}"><span class="look-preview is-${key}">${sw.map(c => `<i data-colour="${c}"></i>`).join("")}</span><strong>${name}</strong><small>${note}</small></button>`).join("");
  return `<fieldset><legend>Choose a look</legend><p class="hint">How lessons appear in My Week, the Daily Planner and the Timetable. Printing can use either design.</p><div class="look-cards">${looks}</div></fieldset>
  <fieldset><legend>Choose colours</legend><div class="theme-cards">${cards}</div></fieldset>
  <fieldset><legend>Choose a style</legend><div class="theme-cards">${styles}</div></fieldset>
  <fieldset><legend>Your own palettes</legend>
    <div class="theme-fields palette-library">
      ${field("Saved palettes", "savedPalette", "", {choices: [["", "Choose a saved palette"], ...savedPalettes.map(({name}) => name)]})}
      ${field("Palette name", "paletteName", "", {limit: 60})}
      <button type="submit" class="button" id="palette-save">Save palette</button>
    </div>
    <p class="hint">Adjust the colours below, then save them under a name. Saving under an existing name updates that palette.</p>
  </fieldset>`;
}

function themePage() {
  const controls = Object.entries(themeOptions).map(([name, [label, choices]]) =>
    field(label, name, theme[name] ?? themeDefaults[name], {choices: Object.entries(choices)})).join("");
  const palettes = Object.entries(themePalettes).map(([mode, defaults]) =>
    `<fieldset><legend>${mode === "light" ? "Light colours" : "Dark colours"}</legend><div class="theme-fields">
      ${Object.entries(themeColours).map(([name, label]) => {
        const value = theme[mode]?.[name];
        return `<label>${label}<input type="color" name="${mode}-${name}" value="${colourValue(value) ? value : defaults[name]}"></label>`;
      }).join("")}</div></fieldset>`).join("");
  return `${title("Theme", "Changes apply straight away and are saved on this computer.")}
    <form id="theme-form" class="panel panel-body">
      ${paletteLibrary()}
      <fieldset><legend>Appearance and layout</legend><div class="theme-fields">${controls}</div></fieldset>
      ${palettes}
      <button type="button" class="button" id="theme-reset">Restore defaults</button>
    </form>
    ${lessonColourSets()}`;
}

document.querySelector("#theme-toggle").addEventListener("click", () => {
  theme = {...theme, mode: appearance() === "dark" ? "light" : "dark"};
  storeTheme();
  const mode = document.querySelector("#theme-form [name=mode]");
  if (mode) mode.value = theme.mode;
});
preferDark.addEventListener("change", applyTheme);
app.addEventListener("change", event => {
  if (event.target.form?.id !== "theme-form") return;
  const {name, value} = event.target;
  if (name === "savedPalette") {
    const saved = savedPalettes.find(item => item.name === value);
    if (saved) applyPalette(event.target.form, saved, saved.name);
    return;
  }
  if (name === "paletteName") return;
  if (Object.hasOwn(themeOptions, name)) {
    theme = {...theme, [name]: value};
    queueMicrotask(() => { for (const card of event.target.form.querySelectorAll("[data-style-card]")) card.setAttribute("aria-pressed", String(card.dataset.styleCard === currentStyle())); });
  }
  else {
    const [mode, colour] = name.split("-");
    theme = {...theme, [mode]: {...theme[mode], [colour]: value}};
    for (const card of event.target.form.querySelectorAll("[data-theme-card]")) {
      card.setAttribute("aria-pressed", String(card.dataset.themeCard === currentPreset()));
    }
  }
  storeTheme();
});
app.addEventListener("click", event => {
  if (event.target.id !== "theme-reset") return;
  theme = {};
  storeTheme();
  showSettings("theme", themePage());
  document.querySelector("#theme-reset").focus();
});
applyTheme();

function field(label, name, value, config = {}) {
  const id = `edit-${name}`;
  const required = config.required ? " required" : "";
  const hint = config.hint ? `<small class="hint">${config.hint}</small>` : "";
  const count = config.counter ? `<small class="field-count" id="count-${id}" data-count="${id}">${String(value ?? "").length}/${config.limit}</small>` : "";
  const countReference = config.counter ? ` aria-describedby="count-${id}"` : "";
  let control;
  if (config.choices) {
    control = `<select class="input" id="${id}" name="${name}"${required}>${options(config.choices, value)}</select>`;
  } else if (config.area) {
    control = `<textarea class="input" id="${id}" name="${name}" maxlength="${config.maxLength || 3000}"${countReference}>${safe(value)}</textarea>`;
  } else {
    const type = config.type || "text";
    const bounds = type === "date" ? ` min="${config.min && config.min > `${state.year}-01-01` ? config.min : `${state.year}-01-01`}" max="${state.year}-12-31"`
      : type === "number" ? ' min="0" max="999"' : ` maxlength="${config.limit || 140}"`;
    control = `<input class="input" id="${id}" name="${name}" type="${type}" value="${safe(value)}"${bounds}${required}${countReference}${config.readonly ? " readonly" : ""}>`;
  }
  return `<div class="field"><label for="${id}">${label}</label>${control}${count}${hint}</div>`;
}

function formPair(first, second) {
  return `<div class="field-pair">${first}${second}</div>`;
}

function showEditor({heading, subtitle = "", collection, id = "", body, extra = "", submit = "Save", remove = ""}) {
  const wasOpen = dialog.open;
  const large = ["plans", "moves"].includes(collection);
  if (!wasOpen || !large) dialog.removeAttribute("style");
  dialog.classList.toggle("lesson-editor", large);
  dialog.innerHTML = `<form data-collection="${collection}" data-id="${safe(id)}">
    <header class="dialog-head"><div><h2 id="editor-title">${heading}</h2>${subtitle ? `<p>${subtitle}</p>` : ""}</div>
      ${iconButton("close", "Close editor", "close", "")}</header>
    <div class="dialog-body"><p class="form-error" role="alert" hidden></p>${body}</div>
    <footer class="dialog-foot"><div class="actions">${remove ? button(remove, "remove", {kind: "danger"}) : ""}${extra}</div>
      <div class="actions">${button(collection ? "Cancel" : "Close", "close")}
        ${collection ? `<button type="submit" class="button primary">${submit}</button>` : ""}</div></footer></form>`;
  if (!wasOpen) dialog.showModal();
  dialog.scrollTop = 0;
  const initial = dialog.querySelector('.dialog-body input:not([type="hidden"]), .dialog-body select, .dialog-body textarea')
    || dialog.querySelector(".dialog-head button");
  initial.focus();
}

dialog.addEventListener("pointerdown", event => {
  if (!dialog.classList.contains("lesson-editor") || !event.target.closest(".dialog-head") ||
      event.target.closest("button") || event.button !== 0) return;
  const box = dialog.getBoundingClientRect();
  const factor = box.width / dialog.offsetWidth || 1;
  const left = parseFloat(dialog.style.getPropertyValue("--editor-x")) || 0;
  const top = parseFloat(dialog.style.getPropertyValue("--editor-y")) || 0;
  const {clientX, clientY, pointerId} = event;
  dialog.setPointerCapture(pointerId);
  function move(pointer) {
    const x = Math.max(8 - box.left, Math.min(window.innerWidth - 8 - box.right, pointer.clientX - clientX));
    const y = Math.max(8 - box.top, Math.min(window.innerHeight - 8 - box.bottom, pointer.clientY - clientY));
    dialog.style.setProperty("--editor-x", `${left + x / factor}px`);
    dialog.style.setProperty("--editor-y", `${top + y / factor}px`);
  }
  function stop() { dialog.removeEventListener("pointermove", move); }
  dialog.addEventListener("pointermove", move);
  dialog.addEventListener("lostpointercapture", stop, {once: true});
});

// A lesson in the week on screen, or (for another week) as last loaded by the move editor.
let movedWeek = null;
function findLessonAnywhere(id, day) {
  return findLesson(id) || movedWeek?.days.flatMap(d => d.items).find(item => item.id === id) || null;
}

function findLesson(id) {
  return week.days.flatMap(day => day.items).find(item => item.id === id);
}

function linkedAssessments(item, interactive = false) {
  return (item.assessment_tasks || []).map(task => {
    const text = `Assessment: ${safe(task.title)} · ${safe(task.kind)} · ${task.marks === "" || task.marks == null ? "Marks to confirm" : `${task.marks} marks`}`;
    return `<p class="lesson-topic">${interactive ? `<button class="table-link" type="button" data-action="assessment" data-value="${safe(task.id)}">${text}</button>` : text}</p>`;
  }).join("");
}

function lessonAttention(plan) {
  return (plan?.merged ? mergedBadge : "") + (plan?.reflection ? '<span class="lesson-attention" title="Reflection or notes saved" aria-label="Reflection or notes saved">⚠</span>' : "");
}

function rescheduleMessage(plan) {
  if (!plan?.rescheduled_to) return "";
  const [date, slot, code] = plan.rescheduled_to.split(":");
  const bells = dayObject(date).getUTCDay() === 5 ? state.bells.friday : state.bells.regular;
  const time = bells.find(bell => String(bell.slot) === slot)?.start;
  return [`Moved to ${dateFormat(date)} ${time || `slot ${slot}`} · ${subjectLabel(code)}`,
    plan.reschedule_reason, plan.reschedule_note].filter(Boolean).join(" · ");
}

function lessonStatusClass(plan) {
  return ["Partly taught", "Deferred"].includes(plan?.status) ? " lesson-incomplete" : "";
}

function movedOriginNotes(day) {
  return (day.moved_lessons || []).map(item => `<p class="moved-origin lesson-incomplete">${safe(item.name)} ·
    ${safe(item.reason || "Moved")} · Moved to ${dateFormat(item.target_date)} at ${safe(item.target_start)}
    ${item.reason_note ? ` · ${safe(item.reason_note)}` : ""}</p>`).join("");
}

const dayLessons = day => day?.closed ? [] : day?.items.filter(item => item.kind === "lesson") || [];

// Subjects that can be taught in a period, for changing one period's subject on one day.
function teachingSubjects(current = "") {
  return state.subjects.filter(s => (s.teaches && s.selected !== false) || s.code === current)
    .map(s => [s.code, [s.name, s.group].filter(Boolean).join(" · ")]);
}

// Change the subject of one period on one day (a swapped lesson). Returns the lesson's new id, or "" if cancelled.
async function changePeriodSubject(item, code, extra = {}) {
  const subject = state.subjects.find(s => s.code === code);
  const from = [item.name, item.group].filter(Boolean).join(" · ");
  const to = subject ? [subject.name, subject.group].filter(Boolean).join(" · ") : code;
  const original = item.swapped_from === code;
  const moving = extra.bring ? `\n\nThe lesson you are moving then goes into this period.` : "";
  const note = moving + (item.plan ? `\n\nThe saved plan for ${from} is kept. It waits in this week's list of lessons to place, and comes back if you change the subject back.` : "");
  if (!confirm((original ? `Change this period back to ${to}?` : `Change this period from ${from} to ${to}?`)
    + `\n\n${dateFormat(item.date, fullDate)}, ${timeRange(item)}. Only this day changes; your timetable stays the same.` + note)) return "";
  const result = await api("/api/change/swap-period", {date: item.date, slot: item.slot, code, ...extra});
  state = await api("/api/state");
  await draw(true);
  return result.id;
}

function showLesson(id) {
  const item = findLesson(id);
  if (!item) return;
  const plan = item.plan || {};
  const topics = state.topics.filter(topic => topic.code === item.code).map(topic => [topic.id, `T${topic.term} · ${topic.title}`]);
  const lessons = dayLessons(week.days.find(day => day.date === item.date));
  const index = lessons.findIndex(lesson => lesson.id === id);
  const friday = dayObject(item.date).getUTCDay() === 5;
  const band = state.form_bells?.[friday ? 1 : 0]?.find(entry =>
    !entry.fixed && entry.slot <= item.slot && item.slot < entry.slot + entry.span);
  const lessonLabel = band?.label || `Lesson ${index + 1}`;
  const navigation = `<div class="lesson-editor-nav">
    <div class="actions" aria-label="Teaching day">
      ${iconButton("left", "Previous teaching day", "lesson-day", -1)}<strong>${dateFormat(item.date, {weekday:"long"})}</strong>
      ${iconButton("right", "Next teaching day", "lesson-day", 1)}</div>
    <label class="lesson-subject"><span>Subject</span><select class="input" id="lesson-subject" data-lesson="${safe(id)}"${item.moved_from ? " disabled title=\"Restore this lesson's original time to change its subject.\"" : ""}>${options(teachingSubjects(item.code), item.code)}</select></label>
    <div class="actions" aria-label="Lesson">
      ${iconButton("left", "Previous lesson", "lesson", lessons[index - 1]?.id || "", index > 0)}
      <strong>${safe(lessonLabel)}</strong>
      ${iconButton("right", "Next lesson", "lesson", lessons[index + 1]?.id || "", index + 1 < lessons.length)}</div>
  </div>`;
  const textField = (label, key, kind = "") => `<div class="lesson-field ${kind}">${field(label, key, plan[key], {area: true})}</div>`;
  const moved = rescheduleMessage(plan);
  const learningSupport='<details class="lesson-section"><summary>Assessment and learner support</summary>'+textField("Assessment for learning","assessment")+textField("Differentiation and support","differentiation")+'</details>';
  const body = navigation + lessonLibraryNote(plan) + (plan.merged ? mergedBadge : "") + linkedAssessments(item, true)
    + (moved || plan.outcome_note ? `<p class="${lessonStatusClass(plan).trim()}">${safe(moved || plan.outcome_note)}</p>` : "")
    + `<input type="hidden" name="status" value="${safe(plan.status || "Planned")}"><input type="hidden" name="auto_weekly" value="true">`
    + formPair(field("Title", "title", plan.title ?? item.assessment_tasks?.[0]?.title),
      field("ATP topic", "topic", plan.topic, {choices: [["", "Choose a topic"], ...topics]}))
    + textField("Lesson outline", "objectives")
    + textField("Lesson plan / sequence", "activities", "lesson-field-long")
    + '<details class="lesson-section"><summary>Preparation, practice and homework</summary>'+textField("Resources and textbook references", "resources")
    + textField("Planned activities / exercises", "exercises", "lesson-field-long")
    + textField("Homework", "homework")
    + '</details>'+learningSupport+'<details class="lesson-section"><summary>After the lesson</summary>'+textField("Reflection and notes", "reflection")+'</details>';
  showEditor({heading: `Plan ${safe(item.name)}`, subtitle: `${safe(item.group)} · ${dateFormat(item.date, fullDate)} · ${timeRange(item)}
      ${item.moved_from ? ` · Moved from ${dateFormat(item.moved_from)}` : ""}`,
    collection: "plans", id, body, submit: "Save lesson", remove: item.plan ? "Clear plan" : "",
    extra: (state.subjects.some(s => libraryCompatible(s.code)) && !item.moved_from ?`<button type="button" class="button" data-library-picker="${safe(id)}">Choose library lesson</button>`:"") + button("History / undo", "history", {value:id}) + (moved ? "" : button("Move lesson", "move", {icon: "move", value: id}))});
}

function leaveLesson() {
  // A closed editor keeps its last form in the page, so only an open editor can hold unsaved changes.
  return !dialog.open || !dialog.querySelector('form[data-collection="plans"][data-dirty="true"]') ||
    window.confirm("Discard unsaved changes to this lesson?");
}

async function stepLessonDay(direction) {
  const form = dialog.querySelector("form");
  const item = findLesson(form.dataset.id);
  if (!item || !leaveLesson()) return;
  try {
    let date = item.date;
    for (let attempt = 0; attempt < 14; attempt++) {
      date = dayShift(date, direction);
      if (!isSchoolYear(date)) break;
      if ([0, 6].includes(dayObject(date).getUTCDay())) continue;
      const dated = mondayOf(date) === week.monday ? week : await api(`/api/week?date=${date}`);
      if (!form.isConnected) return;
      const lessons = dayLessons(dated.days.find(day => day.date === date));
      if (!lessons.length) continue;
      const next = lessons.find(lesson => lesson.slot === item.slot) || lessons[0];
      if (dated !== week) await changeDate(date);
      if (form.isConnected) showLesson(next.id);
      return;
    }
    notify("No teaching day with lessons found nearby.");
  } catch (error) { notify(error.message); }
}

async function refreshMoveBells(form) {
  const {date, slot, mode, target} = form.elements;
  const opens = mode.value === "open";
  const outcome = mode.value === "outcome";
  date.closest(".field").hidden = outcome;
  date.disabled = outcome;
  form.elements.reason.options.namedItem("taught").disabled = !outcome;
  if (!outcome && form.elements.reason.value === "Taught") form.elements.reason.value = "";
  const select = opens ? slot : target;
  slot.disabled = !opens;
  target.disabled = opens || outcome;
  slot.closest(".field").hidden = !opens;
  target.closest(".field").hidden = opens || outcome;
  if (outcome) { form.querySelector(".move-status").textContent = ""; return; }
  const current = select.value;
  const requested = date.value;
  const method = mode.value;
  select.innerHTML = options([["", "Loading timetable…"]], "");
  const status = form.querySelector(".move-status");
  status.textContent = "";
  if (!isSchoolYear(requested)) return;
  try {
    const dated = mondayOf(requested) === week.monday ? week : await api(`/api/week?date=${requested}`);
    if (!form.isConnected || requested !== date.value || method !== mode.value) return;
    movedWeek = dated;
    const day = dated.days.find(day => day.date === requested);
    const item = findLesson(form.dataset.id);
    const slots = requested && dayObject(requested).getUTCDay() === 5 ? state.bells.friday : state.bells.regular;
    const teacherItems = dayLessons(day);
    const items = [...teacherItems, ...(item.grid === "Other" ? [] : day?.class_items || [])];
    const choices = [];
    if (day && !day.closed) {
      if (opens) {
        slots.forEach((bell, index) => {
          const span = slots.slice(index, index + item.blocks);
          if (span.length !== item.blocks || span.some(block => block.activity)) return;
          const end = span.at(-1).end;
          const busy = [...new Set(items.filter(other => other.id !== item.id && other.start < end && bell.start < other.end)
            .map(other => `${other.name} · ${other.group}`))];
          choices.push([bell.slot, `${bell.start}–${end} · ${busy.join(" / ") || "Free"}`, busy.length > 0]);
        });
      } else {
        // Replace may also use another subject's period: that period then becomes this lesson's subject for the day.
        teacherItems.forEach(other => {
          const otherSubject = other.code !== item.code || other.group !== item.group;
          choices.push([other.id,
          `${timeRange(other)} · ${other.name} · ${other.group}${other.plan?.title ? ` · ${other.plan.title}` : ""}${otherSubject && method === "replace" ? ` (becomes ${item.name} · ${item.group})` : ""}`,
          other.id === item.id || (otherSubject && method !== "replace") || !!other.moved_from || !!other.plan?.rescheduled_to,
          other.plan || null]);
        });
      }
    }
    select.innerHTML = options([["", "Choose a destination"], ...choices.map(([id, text]) => [id, text])],
      choices.some(([id, , blocked]) => String(id) === current && !blocked) ? current : "");
    choices.forEach(([, , blocked, plan], index) => {
      select.options[index + 1].disabled = blocked;
      if (!opens) select.options[index + 1].dataset.plan = JSON.stringify(plan);
    });
    status.textContent = choices.some(([, , blocked]) => !blocked) ? "" : "No eligible lessons or free periods on this date.";
  } catch (error) { if (form.isConnected) status.textContent = error.message; }
}

function showMove(id) {
  const lesson = findLesson(id);
  if (!lesson) return;
  const methods = [["open", "Move the lesson to a free period"]];
  if (lesson.plan) methods.push(["outcome", "Record teaching outcome without moving"]);
  if (lesson.plan && !lesson.moved_from) methods.push(
    ["replace", "Replace the destination plan"], ["shift", "Shift future plans for this subject and class"],
    ["merge", "Compare plans and edit a merged draft"]);
  const body = formPair(
    field("Destination date", "date", lesson.date, {type: "date", required: true}),
    field("How to move", "mode", "open", {choices: methods}),
  ) + field("Start time and timetable", "slot", "", {choices: [["", "Choose a free period"]], required: true})
    + field("Destination lesson", "target", "", {choices: [["", "Choose a lesson"]], required: true})
    + formPair(field("Reason", "reason", lesson.move_reason, {choices: [["", "Choose a reason"], "Not taught", "Partly taught", "Other"]}),
      field("Reason or notes", "reason_note", lesson.move_note, {limit: 250}))
    + '<p class="move-status hint" role="status"></p><p class="hint">Replace can also use another subject\'s period: you are asked first, and that period becomes this subject for the day. Shift and merge work on plans for the same subject and class. Shifting stops at the first empty lesson. Scheduled assessments stay with their lessons. Save any draft changes before moving.</p>';
  showEditor({heading: `Move ${safe(lesson.name)}`, subtitle: `${safe(lesson.group)} · ${dateFormat(lesson.date, fullDate)} · ${timeRange(lesson)}`,
    collection: "moves", id, body, submit: "Move lesson", remove: lesson.moved_from ? "Restore original time" : "",
    extra: button("Back to lesson", "lesson", {value: id})});
  const form = dialog.querySelector("form");
  form.elements.reason.add(new Option("Taught", "Taught"));
  form.elements.reason.options[form.elements.reason.options.length - 1].id = "taught";
  refreshMoveBells(form);
}

async function assessmentLessonChoices(form, saved = "") {
  const select = form.elements.lesson;
  const mode = form.elements.planning.value;
  select.closest(".field").hidden = mode !== "Lesson plan";
  if (mode !== "Lesson plan") return;
  const date = form.elements.start.value;
  const code = form.elements.code.value;
  const previous = saved || select.value;
  select.innerHTML = options([["", "Choose a scheduled lesson"]], "");
  if (!isSchoolYear(date)) return;
  const status = form.querySelector(".assessment-planning-status");
  status.textContent = "Loading lessons…";
  try {
    const dated = await api(`/api/week?date=${encodeURIComponent(date)}`);
    if (!form.isConnected || date !== form.elements.start.value || code !== form.elements.code.value
        || form.elements.planning.value !== mode) return;
    const day = dated.days.find(day => day.date === date);
    const lessons = !day || day.closed ? [] : day.items.filter(item => item.kind === "lesson" && item.code === code);
    select.innerHTML = options([["", "Choose a scheduled lesson"], ...lessons.map(item =>
      [item.id, `${timeRange(item)} · ${item.name} · ${item.group}`])], previous);
    status.textContent = lessons.length ? "" : "No lessons for this subject on the selected date.";
  } catch (error) {
    status.textContent = error.message;
  }
}

function showAssessment(id) {
  const task = state.assessments.find(item => item.id === id) || {};
  const term = task.term || ui.assessmentTerm || week.term || 1;
  const body = field("Assessment title", "title", task.title, {required: true})
    + formPair(field("Subject", "code", task.code || ui.assessmentSubject, {choices: curriculumSubjects()}), field("Programme term", "term", term, {choices: termOptions()}))
    + formPair(field("Task type", "kind", task.kind, {required: true, limit: 80}), field("Maximum marks", "marks", task.marks, {type: "number", hint: "Leave blank if the marks need confirmation."}))
    + field("Assessment content and scope", "content", task.content, {area: true})
    + field("Mark allocation", "mark_allocation", task.mark_allocation, {area: true})
    + field("Suggested timing", "suggested_window", task.suggested_window, {limit: 240})
    + formPair(field("Assessment date / window start", "start", task.start, {type: "date"}), field("Window end (optional)", "end", task.end, {type: "date"}))
    + formPair(field("Pre-moderation", "pre", task.pre, {type: "date"}), field("Post-moderation", "post", task.post, {type: "date"}))
    + field("Status", "status", task.status || "Draft", {choices: ["Draft", "Scheduled", "Completed"]})
    + field("Add to planner", "planning", task.planning || "Assessment only",
      {choices: ["Assessment only", "Lesson plan", "Due-date note"]})
    + field("Scheduled lesson", "lesson", task.lesson, {choices: [["", "Choose a scheduled lesson"]]})
    + '<p class="hint assessment-planning-status" role="status"></p><p class="hint">A lesson uses the start date. A due-date note uses the window end when entered, or the start date.</p>'
    + field("Assessment source", "source", task.source, {limit: 320})
    + field("Notes", "notes", task.notes, {area: true});
  showEditor({heading: task.id ? "Edit assessment" : "Add assessment", collection: "assessments", id: task.id,
    body, submit: "Save assessment", remove: task.id ? "Delete assessment" : ""});
  assessmentLessonChoices(dialog.querySelector("form"), task.lesson);
}

function showTopic(id) {
  const topic = state.topics.find(item => item.id === id) || {};
  const source = topicSource(topic);
  const fields = Object.fromEntries((state.topic_fields || [["detail", "Teacher notes", 3000]]).map(
    ([key, label, limit]) => [key, field(label, key, topic[key], {area: limit > 500, limit})]));
  const section = (label, keys) => {
    const structured = keys.map(key => fields[key]).filter(Boolean).join("");
    return structured ? `<details class="weekly-overview-edit topic-editor-section"><summary>${label}</summary>
      <div class="topic-fields">${structured}</div></details>` : "";
  };
  const body = formPair(field("Subject", "code", topic.code || ui.topicSubject, {choices: atpSubjects(topic.code || ui.topicSubject)}),
    field("Term", "term", topic.term || ui.topicTerm || String(week.term || 1), {choices: termOptions()}))
    + field("Topic title", "title", topic.title, {required: true})
    + field("Week or pacing", "pacing", topic.pacing, {limit: 80, hint: "Enter a week, week range or duration."})
    + (fields.duration || "") + (fields.detail || "")
    + (languageActivity(topic.code || ui.topicSubject) ? section("Language strands", englishStrands.map(([key]) => key)) : "")
    + section("Curriculum and teaching", ["strand", "caps", "concepts", "skills", "prerequisites", "objectives", "activities", "resources"])
    + section("Assessment", ["informal", "formal"])
    + section("Source details", ["source_document", "source_edition", "source_pages"]);
  showEditor({heading: topic.id ? "Edit topic" : "Add ATP topic", collection: "topics", id: topic.id,
    subtitle: safe(source), body, submit: "Save topic", remove: topic.id ? "Delete topic" : ""});
}

const closedKinds = ["Closure", "Holiday", "Staff day"];
const eventCloses = event => closedKinds.includes(event.kind);
const otherKind = "__other";
function eventKindChoices(current) {
  const offered = state.event_kinds || ["School event", "Closure"];
  const own = [...new Set(state.events.map(item => item.kind)
    .filter(kind => kind && !offered.includes(kind) && !["Holiday", "Staff day"].includes(kind)))].sort();
  if (current && !offered.includes(current) && !own.includes(current)) own.push(current);
  return [...offered, ...own, [otherKind, "Other (type your own)…"]];
}

function showEvent(id) {
  const event = state.events.find(item => item.id === id) || {};
  if (["Staff day", "Holiday"].includes(event.kind)) {
    showEditor({heading: safe(event.title), subtitle: dateFormat(event.date, fullDate), collection: "",
      body: `<p>${safe(event.kind)} · ${safe(event.notes)}</p>`});
    return;
  }
  const body = field("Event name", "title", event.title, {required: true})
    + formPair(field("First day", "date", event.date || ui.month, {type: "date", required: true}),
      field("Last day", "end", event.end || event.date || ui.month, {type: "date", min: event.date || ui.month, hint: "Same as the first day for a one-day event."}))
    + field("Type", "kind", event.kind || "School event", {choices: eventKindChoices(event.kind),
      hint: "Closure means the school is closed that day. Every other type is an event on a school day."})
    + `<div class="field" data-other-kind hidden><label for="edit-kind_other">Your own type</label>
      <input class="input" id="edit-kind_other" name="kind_other" maxlength="40" disabled placeholder="For example: Grade 7 outreach"></div>`
    + field("Calendar audience", "audience", event.audience || eventAudiences[0], {choices: eventAudiences,
      hint: "Choose Teacher and learner for announcements. Both calendars show when school is closed."})
    + field("Teacher notes", "notes", event.notes, {area: true});
  showEditor({heading: event.id ? "Edit event" : "Add event", collection: "events", id: event.id,
    body, submit: "Save event", remove: event.id ? "Delete event" : ""});
}

const schoolDays = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"];
const cycleViews = () => [["teacher", "My teaching timetable"], ...(state.classes.length
  ? state.classes.map(name => [`class:${name}`, `${name} class timetable`]) : [["class", "Class timetable"]])];

function bellAt(day, slot) {
  return state.bells[day === 4 ? "friday" : "regular"].find(bell => bell.slot === slot);
}

const schoolTerms = [1, 2, 3, 4];

function recurringDuties(rotation) {
  const rows = schoolTerms.map(term => {
    const days = (state.duty_patterns?.[term]?.[rotation] || []).map((items, index) => items.length
      ? `<div><dt>${schoolDays[index]}</dt><dd>${items.map(item => `${safe(dutyLabel(item))} · ${safe(item.name)}`).join("<br>")}</dd></div>` : "").join("");
    return days ? `<h3>Term ${term}</h3><dl class="planner-notes">${days}</dl>` : "";
  }).join("");
  return rows ? panel(`Duties in Week ${rotation}`, rows, "clock") : "";
}


async function redrawEditor(selector) {
  const scroll = window.scrollY;
  await draw();
  window.scrollTo(0, scroll);
  if (selector) app.querySelector(selector)?.focus({preventScroll: true});
}


const lessonFields = [
  ["objectives", "Learning objectives"], ["activities", "Lesson sequence"],
  ["resources", "Preparation & resources"], ["assessment", "Assessment for learning"],
  ["differentiation", "Differentiation & support"], ["exercises", "Planned activities and exercises"], ["homework", "Homework"],
  ["reflection", "Reflection & next steps"],
];
const dayFields = [
  ["focus", "Focus for the day"], ["priorities", "Priorities & to-do"],
  ["admin", "Administration & reminders"], ["reflection", "End-of-day reflection"],
];
const commitmentFields = () => state.day_commitment_fields || [];

function getDay() {
  return week.days.find(day => day.date === ui.date) || {date: ui.date, closed: "Weekend", items: [],
    events: state.events.filter(event => eventOn(event, ui.date))};
}

function dayRecord(day) {
  return state.daily?.find(item => item.id === day.date) || {};
}

function notesList(fields, values, options = {}) {
  return `<dl class="planner-notes${options.compact ? " compact-notes" : ""}">${fields
    .filter(([key]) => values?.[key])
    .map(([key, label]) => `<div><dt>${label}</dt><dd>${safe(values[key])}</dd></div>`).join("")}</dl>`;
}

function dayAgenda(day, interactive) {
  const entries = day.events.map(event => ({title: event.title, type: event.kind, action: "event", id: event.id}));
  entries.push(...assessmentDates().filter(item => item.date === day.date).map(item =>
    ({...item, type: `${item.type} · ${subjectGroup(item.code)}`, action: "assessment"})));
  return entries.length ? `<ul class="day-agenda">${entries.map(item => `<li>${interactive
    ? `<button type="button" class="table-link" data-action="${item.action}" data-value="${safe(item.id)}">${safe(item.title)}</button>`
    : `<strong>${safe(item.title)}</strong>`} <small>${safe(item.type)}</small></li>`).join("")}</ul>`
    : '<p class="hint">No events or deadlines scheduled.</p>';
}

function dailyBanner(day) {
  if (!day.closed) return "";
  const lessons = day.items.filter(item => item.kind === "lesson");
  return `<div class="notice"><strong>${safe(day.closed)}</strong>
    ${day.closed !== "School break" && lessons.length
      ? `<details class="affected"><summary>${lessons.length} affected lessons</summary>${lessons.map(lessonCard).join("")}</details>` : ""}
    </div>`;
}

function dailyPage() {
  const day = getDay();
  const plan = dayRecord(day);
  const saved = Boolean(plan.id);
  const term = termOn(day.date);
  const dateStrip = week.days.filter(item => isSchoolYear(item.date)).map(item =>
    `<button type="button" class="day-tab" data-action="daily-date" data-value="${item.date}"${item.date === day.date ? ' aria-current="date"' : ""}>
      <span>${weekday(item.date, "short")}</span><strong>${dateFormat(item.date)}</strong></button>`).join("");
  const entries = day.closed ? dailyBanner(day) : dayTimeline(day).map(item => {
    if (item.kind === "fixed") return `<div class="daily-fixed"><time>${timeRange(item)}</time><span>${safe(item.name)}</span></div>`;
    if (item.kind === "duty") return `<div class="daily-fixed"><span>${safe(dutyLabel(item))}</span><strong>${safe(item.name)}</strong></div>`;
    const topic = state.topics.find(value => value.id === item.plan?.topic);
    const source = topic ? topicSource(topic) : "";
    return `<article class="panel daily-lesson tone-${safe(item.code)}"><div class="daily-lesson-head${lessonStatusClass(item.plan)}">
      <div><p class="lesson-meta">${timeRange(item)} · ${safe(item.group)}</p>
      <h3>${safe(displayCode(item.code))} ${lessonAttention(item.plan)}</h3></div><div class="actions">
      <span class="tag">${safe(item.plan?.status || (item.assessment_tasks?.length ? "Assessment" : "Unplanned"))}</span>
      ${button(item.plan ? "Edit plan" : "Plan lesson", "lesson", {value: item.id})}</div></div>
      <div class="daily-lesson-body">
        ${linkedAssessments(item, true)}
        ${rescheduleMessage(item.plan) || item.plan?.outcome_note ? `<p class="${lessonStatusClass(item.plan).trim()}">${safe(rescheduleMessage(item.plan) || item.plan.outcome_note)}</p>` : ""}
        ${item.plan?.title ? `<h4>${safe(item.plan.title)}</h4>` : ""}
        ${topic ? `<p class="lesson-topic">${safe(topic.title)}${source ? ` · ${safe(source)}` : ""}</p>` : ""}
        ${item.plan ? notesList(lessonFields, item.plan) : '<p class="hint">Add objectives, activities, resources, assessment and follow-up.</p>'}
        ${item.moved_from ? `<p class="hint">Moved from ${dateFormat(item.moved_from)}</p>` : ""}
      </div></article>`;
  }).join("");
  return `${title("Daily Planner", "Prepare each lesson, keep track of deadlines and record what to follow up.",
    fillButton("day") + checklistLink() + dataLink("daily-notes") + button("Print lesson plans", "print-options", {value: "daily", icon: "print"}))}
    <section class="hero daily-hero"><div><p class="meta">${term ? `Term ${term.number} · Week ${week.week_number} · Week ${week.rotation}` : "Outside term"}</p>
    <h2>${dateFormat(day.date, fullDate)}</h2>
    ${!day.closed && dayObject(day.date).getUTCDay() === 5 ? `<p class="meta">School day ends at ${safe(day.bells.at(-1).end)}</p>` : ""}</div><div class="hero-controls">${dateControl("day")}</div></section>
    <nav class="day-strip" aria-label="Days in selected week">${dateStrip}</nav>
    <div class="daily-layout"><section class="daily-timeline" aria-label="Lesson sequence">${movedOriginNotes(day)}${entries || '<p class="panel empty-state">No lessons scheduled.</p>'}
      ${unplacedPlans()}</section><aside class="rail daily-rail">
      ${panel("Day plan", `<div class="day-notes-body">${saved ? notesList([...dayFields, ...commitmentFields()], plan) : '<p class="hint">Add duties, sport, meetings and reminders for this date.</p>'}
      ${state.daily ? button(saved ? "Edit day notes" : "Add day notes", "daily-notes") : ""}</div>`, "book")}
      ${panel("Events & deadlines", dayAgenda(day, true), "calendar")}</aside></div>`;
}

function unplacedPlans() {
  if (!week.unplaced?.length) return "";
  const rows = week.unplaced.map(item => `<div><span>${safe(item.title || subjectLabel(item.id.split(":")[2]))} · ${dateFormat(item.id.slice(0, 10))}</span>
    ${state.timetable ? button("Open saved plan", "reattach", {value: item.id}) : ""}</div>`).join("");
  return `<section class="unplaced-plans"><h3>Saved plans without a timetable slot</h3>${rows}</section>`;
}

function showDayNotes(date = ui.date, showSchedule = false) {
  if (!isSchoolYear(date)) return;
  const plan = dayRecord({date});
  const commitments = commitmentFields();
  const agenda = commitments.length ? `<h3>Duties, sport &amp; meetings</h3>
    <p class="hint">Include the time and location where useful, for example 07:20 Gate duty.</p>
    ${commitments.map(([key, label, limit]) => field(label, key, plan[key], {limit})).join("")}` : "";
  const notes = dayFields.map(([key, label]) => field(label, key, plan[key], {area: key !== "focus", limit: key === "focus" ? 140 : undefined})).join("");
  const scheduled = showSchedule ? (week.form?.pages || []).flatMap(page =>
    page.days.find(day => day.id === date)?.scheduled_notes || []) : [];
  const schedule = scheduled.length ? `<section class="weekly-overview-edit">
    <h3>Scheduled for this day</h3><ul>${scheduled.map(item => `<li>${safe(item)}</li>`).join("")}</ul>
    <p class="hint">These entries come from the timetable, calendar or assessments.</p></section>` : "";
  showEditor({heading: "Day notes", subtitle: dateFormat(date, fullDate), collection: "daily", id: date,
    body: schedule + agenda + notes, submit: "Save day notes", remove: plan.id ? "Clear day notes" : ""});
}

function showReattach(id) {
  const plan = week.unplaced.find(item => item.id === id);
  const code = id.split(":")[2];
  if (!plan) return;
  const candidates = week.days.flatMap(day => day.closed ? [] : day.items)
    .filter(item => item.code === code && !item.plan)
    .map(item => [item.id, `${weekday(item.date)} ${dateFormat(item.date)} · ${timeRange(item)}`]);
  const body = notesList(lessonFields, plan) + (candidates.length
    ? field("Attach to lesson", "target", "", {choices: candidates, required: true})
    : '<p class="hint">Create a lesson for this subject in this week’s timetable, or restore the original slot.</p>');
  showEditor({heading: safe(plan.title || subjectLabel(code)), subtitle: "Saved plan without a timetable slot",
    collection: candidates.length ? "reattach" : "", id, body, submit: "Attach plan"});
}

const builders = {
  "subject-planner": () => subjectPlannerPage(), library: () => lessonLibraryPage(), checklist: () => checklistPage(),
  today: () => todayPage(), "report-year": yearPage, learners: registerPage, week: weekPage, weekly: weeklyPage, daily: dailyPage, timetable: timetablePage, calendar: calendarPage, curriculum: curriculumPage,
  assessments: assessmentPage, marks: () => marksPage(), start: () => quickStartPage(), reports: reportsPage, data: dataPage, admin: () => adminPage(), settings: () => settingsPage(),
};

// The school's badge replaces the planner icon at the top of the sidebar once one is added.
const badgeSrc = () => state.badge ? `/school-badge?v=${encodeURIComponent(state.badge)}` : "";
function applyBranding() {
  const image = document.querySelector("#school-badge"), src = badgeSrc() || "/app-icon.svg";
  if (image.getAttribute("src") !== src) image.setAttribute("src", src);
  image.alt = state.badge ? "School badge" : "";
  document.querySelector("#school-name").textContent = state.school;
}

async function draw(invalidate = false) {
  const request = ++sequence;
  const day = ui.date;
  const page = ui.page;
  app.setAttribute("aria-busy", "true");
  try {
    if (invalidate || week?.monday !== mondayOf(day)) {
      const updated = await api(`/api/week?date=${encodeURIComponent(day)}`);
      if (request !== sequence) return;
      week = updated;
    }
    const routeTab = location.hash.startsWith("#reports/") && page === "reports"
      ? location.hash : location.hash ? `#${page}` : tabHref(homeTab());
    updateNavigation(routeTab);
    drawHubBar(page);
    applyBranding();
    if (page === "calendar" || page === "reports" && location.hash!=="#reports" && ui.report === "month") {
      const group = calendarLearner() && ui.calendarClass ? ` · ${ui.calendarClass}` : "";
      document.title = `${calendarTitle()} · ${monthLabel()}${group}`;
    } else {
      document.title = `${page === "reports" && location.hash!=="#reports" ? reportTypes[ui.report] : pages[page][0]} · WKS Staff Planner`;
    }
    document.querySelector("#breadcrumb").textContent = pages[page][0];
    app.innerHTML = builders[page]();

    if (page === "timetable" && timetableDraft) draftFeedback();
    quickNav(); markLesson();
    if(page==="week"&&!Object.values(state.timetable.schedule).some(week=>week.some(day=>day.some(x=>x.class_code||x.other_code)))) app.querySelector(".page-title")?.insertAdjacentHTML("afterend",panel("Set up your teaching week",setupLinks()));
    if(page==="data")app.querySelector(".page-title").insertAdjacentHTML("beforeend",'<a class="button" href="#settings/convert">File converter</a><a class="button" href="#settings/backup">Backups</a>');
    if(page!=="settings")subjectDraft=null;
    if(page==="settings")await loadSettings();
    if(["curriculum","assessments","timetable","daily","weekly"].includes(page)&&!state.subjects.length&&!timetableDraft){const h=app.querySelector(".page-title,.weekly-screen-header,.weekly-screen-title");if(h){h.insertAdjacentHTML("afterend",prerequisites());for(const b of h.querySelectorAll('[data-action="topic"],[data-action="assessment"]'))b.disabled=true}}
    if(page==="subject-planner")await loadSubjectPlanner();
    if(page==="checklist")await loadChecklist();
    if(page==="marks")await loadMarks();
    if(page==="library")await loadLessonLibrary();
    paintSubjects();updateWeeklyZoom();
  } catch (error) {
    if (request === sequence) showFailure(error);
  } finally {
    if (request === sequence) app.removeAttribute("aria-busy");
  }
}

function showFailure(error) {
  app.innerHTML = `<section class="panel startup"><h1>Could not load the planner</h1>
    <p>${safe(error.message)}</p><p>Close this window and reopen WKS Staff Planner.</p></section>`;
}

function route() {
  const hash = location.hash || tabHref(homeTab());
  const [page, requested] = hash.slice(1).split("/");
  app.scrollTop = 0;
  if(ui.page!=='learners'&&page==='learners'){editing=null;bulk=false}
  ui.page = Object.hasOwn(pages, page) ? page : "settings";
  if (phoneMode && ui.page !== "today") { location.replace("#today"); return; }
  if (ui.page === "today" && isSchoolYear(today())) ui.date = today();
  app.dataset.page = ui.page;
  if (ui.page === "reports" && Object.hasOwn(reportTypes, requested)) ui.report = requested;
  if (ui.page === "data" && (requested === "frameworks" || state.data_catalog?.some(item => item.key === requested))) ui.dataset = requested;
  return draw();
}

const mergedBadge = '<span class="merged-badge">Merged</span>';
async function viewHistory(lesson="") {
  if (!leaveLesson()) return;
  try {
    const all=(await api("/api/history")).entries;
    const entries=lesson?(await api("/api/history?lesson="+encodeURIComponent(lesson))).entries:all;
    const label=e=>"#"+e.id+" · "+e.label+" · "+new Date(e.date.replace(" ","T")+"Z").toLocaleString()+" · "+e.count+" record(s)";
    const openList=()=>{showEditor({heading:lesson?"Lesson history":"Change history",collection:"",subtitle:"Select a change to review it. The newest change is last.",body:[...entries].reverse().map(e=>button(label(e),"history-detail",{value:e.id})).join(" ")||"<p>No recorded changes yet.</p>"});dialog.classList.add("lesson-editor");};
    openList();requestAnimationFrame(()=>dialog.querySelector('[data-action="history-detail"]:last-child')?.scrollIntoView({block:"nearest"}));
    dialog.querySelector("form").onclick=async ev=>{
      const id=Number(ev.target.closest('[data-action="history-detail"]')?.dataset.value);if(!id)return;
      try {
        const detail=await api("/api/history?id="+id), affected=all.filter(e=>e.id>=id);
        const record=v=>v===null?"(absent)":JSON.stringify(JSON.parse(v),null,2);
        showEditor({heading:"Review "+safe(label(entries.find(e=>e.id===id))),collection:"",body:detail.changes.map(([c,k,b,a])=>'<details><summary>'+safe(c+" · "+k)+'</summary>'+((["plans","moves","topics","events","assessments"].includes(c) && a)?button("Edit current record","history-edit",{value:c+"|"+k}):"")+'<div class="history-pair"><div><b>Before</b><pre>'+safe(record(b))+'</pre></div><div><b>After</b><pre>'+safe(record(a))+'</pre></div></div></details>').join("")+
          (detail.alone?"<p>You can undo this change on its own.</p>":"<p>Later edits may depend on this change. Restoring this point also reverts the following changes.</p><ul>"+affected.filter(e=>e.id!==id).map(e=>"<li>"+safe(label(e))+"</li>").join("")+"</ul>"),
          extra:button(detail.alone?"Undo this change":"Revert these "+affected.length+" changes","history-apply")});
        dialog.classList.add("lesson-editor");
        dialog.querySelector('[data-action="history-apply"]').onclick=async()=>{
          if(!confirm(detail.alone?"Undo this change?":"Revert all "+affected.length+" listed changes?"))return;
          try{await api("/api/change/restore",{entry:id,latest:all[0].id,scope:detail.alone?"one":"range"});dialog.close();state=await api("/api/state");classes=Object.assign(Object.create(null),(await api('/api/register')).classes);await draw(true);notify("Reverted. Open history to review or undo the reversal.");}catch(e){notify(e.message);}
        };
      }catch(e){notify(e.message);}
    };
  }catch(e){notify(e.message);}
}
function reviewMerge(values) {
  const src=findLesson(values.id).plan,dst=values.expected_target||{};
  const fields=[["title","Title"],...lessonFields];
  const rows=fields.map(([key,label])=>{
    const side=(plan,side)=>'<div><small>'+side+'</small><pre>'+safe(plan[key]||"—")+'</pre>'+(plan[key]?button("Append to draft","copy-merge",{value:side+"|"+key}):"")+'</div>';
    return '<section><h3>'+safe(label)+'</h3><div class="history-pair">'+side(src,"Source")+side(dst,"Destination")+'</div>'+field("Merged "+label.toLowerCase(),key,dst[key]||src[key],{area:key!=="title"})+'</section>';
  }).join("");
  const topics=state.topics.filter(t=>t.code===findLesson(values.id).code).map(t=>[t.id,t.title]);
  showEditor({heading:"Compare and merge lessons",collection:"merge-review",id:values.id,subtitle:"Source "+values.id+" → Destination "+values.target+". Edit the draft below each pair, then save the merge.",body:field("Merged ATP topic","topic",dst.topic||src.topic,{choices:[["","Choose a topic"],...topics]})+rows,submit:"Save merged lesson"});
  dialog.classList.add("lesson-editor");const f=dialog.querySelector("form");f.pending={...values,expected_source:src};
  f.onclick=e=>{const btn=e.target.closest('[data-action="copy-merge"]');if(!btn)return;const [side,key]=btn.dataset.value.split("|"),input=f.elements[key];input.value=[...new Set([input.value,(side==="Source"?src:dst)[key]].filter(Boolean))].join(key==="title"?" / ":"\n\n");input.focus();};
}
async function save(form, remove = false) {
  if (form.dataset.saving === "true") return;
  let {collection, id} = form.dataset;
  let values = remove ? {id, delete: true} : {id, ...Object.fromEntries(new FormData(form))};
  if (collection === "activities") values.teaches = form.querySelector('[name="teaches"]').checked;
  if (collection === "events" && !remove) {
    if (values.kind === otherKind) values.kind = (values.kind_other || "").trim();
    delete values.kind_other;
  }
  const errorBox = form.querySelector(".form-error");
  errorBox.hidden = true;
  const controls = [...form.querySelectorAll("button")];
  form.dataset.saving = "true";
  for (const control of controls) control.disabled = true;
  let committed = false;
  try {
    if(collection==="activities")values=activityValues(values,id);
    const reviewed=collection==="merge-review";
    if(reviewed){values={...form.pending,draft:values};collection="moves";}
    const outcome = collection === "moves" && !remove && values.mode === "outcome";
    const transfer = collection === "moves" && !remove && ["replace", "merge", "shift"].includes(values.mode);
    if (transfer) {
      if(!reviewed) values.expected_target = JSON.parse(form.elements.target.selectedOptions[0]?.dataset.plan || "null");
      if(values.mode==="merge"&&!reviewed){reviewMerge(values);return;}
      const destination = values.mode === "replace" && findLessonAnywhere(values.target, values.date);
      const source = findLesson(id);
      if (destination && source && (destination.code !== source.code || destination.group !== source.group)) {
        // Another subject's period: change that period's subject, then move this lesson into it, in one step.
        const moved = await changePeriodSubject(destination, source.code, {bring: id, reason: values.reason, reason_note: values.reason_note});
        if (moved) { committed = true; dialog.close(); notify("Lesson moved and that period's subject changed for the day. Undo it in History if needed."); }
        return;
      }
      if (values.mode === "replace" && values.expected_target && !window.confirm("Replace the saved plan at the destination?")) return;
      if (values.mode === "shift" && !window.confirm("Shift plans for this subject and class up to the first empty lesson? Later plans and scheduled assessments will stay in place.")) return;
    }
    const result = await api(`/api/change/${outcome ? "lesson-outcome" : transfer ? "reschedule" : collection}`, values);
    committed = true;
    delete form.dataset.dirty;
    state = await api("/api/state");
    if (collection === "moves" && !remove && !outcome) {
      ui.date = values.date;
      ui.month = ui.date.slice(0, 7) + "-01";
    }
    if (collection === "topics" && !remove) {
      if (ui.topicTerm) ui.topicTerm = values.term;
      ui.topicSubject = values.code;
    }
    // Clear plan keeps the lesson editor open, showing the now empty lesson, so planning can carry on.
    const reopen = collection === "plans" && remove;
    if (!reopen) dialog.close();
    await draw(true);
    if (reopen) {
      if (findLesson(id)) showLesson(id); else dialog.close();
    } else if (collection === "plans" && (ui.page === "weekly" || ui.page === "reports" && ui.report === "weekly")) {
      const lesson = [...app.querySelectorAll(".weekly-lesson-button")].find(item => item.dataset.value === id);
      lesson?.focus({preventScroll: true});
    }
    if (transfer && values.mode === "merge") showLesson(result.id);
    notify(outcome ? "Teaching outcome saved." : transfer ? "Lesson plans updated." : collection === "moves" ? (remove ? "Original lesson time restored." : "Lesson time saved.") : (remove ? (collection === "plans" ? "Plan cleared." : "Removed.") : "Saved."));
  } catch (error) {
    errorBox.textContent = committed ? "Your edit was saved. Reload the page to see it." : error.message;
    errorBox.hidden = false;
  } finally {
    form.dataset.saving = "false";
    for (const control of controls) control.disabled = false;
  }
}

function downloadSnapshot() {
  const keys = ["school", "teacher", "year", "settings", "rotation", "plans", "topics", "assessments", "events", "moves", "daily", "subjects", "timetable", "navigation"];
  const contents = Object.fromEntries(keys.map(key => [key, state[key]]));
  const url = URL.createObjectURL(new Blob([JSON.stringify(contents, null, 2)], {type: "application/json"}));
  const link = document.createElement("a");
  link.href = url;
  link.download = `teacher-planner-${state.year}.json`;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

document.querySelector(".skip-link").addEventListener("click", event => {
  event.preventDefault();
  app.focus();
});

document.addEventListener("click", event => {
  const target = event.target.closest("[data-action]");
  if (!target || target.disabled || !state || !week) return;
  const {action, value, key} = target.dataset;
  const handlers = {
    "date-offset": () => changeDate(dayShift(ui.date, Number(value))),
    "demo-week": () => changeDate(state.default_date),
    "month-offset": () => { ui.month = monthShift(ui.month, Number(value)); draw(); },
    "open-date": () => changeDate(value, "daily"),
    "select-week-day": async () => {
      await changeDate(value);
      app.querySelector('.week-day-select[aria-pressed="true"]')?.focus({preventScroll: true});
    },
    "daily-date": () => changeDate(value),
    "daily-notes": () => showDayNotes(value || ui.date),
    "weekly-notes": () => showDayNotes(value, true),
    "next-week-notes": () => showEditor({heading: "Notes for next week", subtitle: dateFormat(value, fullDate),
      collection: "daily", id: value, body: field("Notes", "next_week", dayRecord({date: value}).next_week,
        {area: true, limit: 250, maxLength: 250, counter: true}), submit: "Save notes"}),
    "plan-import": () => showWorkbookImport("lesson-plans"),
    "workbook-import": () => showWorkbookImport(value),
    "import-choices": () => {
      for (const choice of target.closest("form").querySelectorAll("[data-review-action]")) {
        const action = value === "suggested" ? choice.dataset.suggested : value;
        if ([...choice.options].some(option => option.value === action)) choice.value = action;
      }
    },
    "nav-reset": () => { navigationDraft = groupedTabs(defaultTabs()); const box = app.querySelector("#navigation-lists"); if (box) box.innerHTML = navigationLists(); },
    ...timetableHandlers(value),
    ...subjectHandlers(value),
    ...educatorHandlers(),
    "cycle-summary":cycleSummary,
    reattach: () => showReattach(value),
    toggle: async () => {
      ui[key] = value;
      await draw();
      if (key === "calendarAudience") app.querySelector('[data-key="calendarAudience"][aria-pressed="true"]')?.focus();
    },
    lesson: () => { if (leaveLesson()) showLesson(value); },
    "lesson-view": () => showLessonView(value),
    "lesson-day": () => stepLessonDay(Number(value)),
    move: () => { if (leaveLesson()) showMove(value); },
    assessment: () => showAssessment(value),
    topic: () => showTopic(value),
    "atp-downloads": () => showAtpDownloads(),
    event: () => showEvent(value),
    "show-report": () => {
      ui.report = value;
      if (value === "timetable") {
        ui.printView = ui.timetable;
        ui.printRotation = "both";
      }
      if (value === "term") ui.reportTerm = ui.assessmentTerm || String(week.term || 1);
      location.hash = "reports/"+value;
    },
    "print-options": () => printOptions(value),
    print: () => window.print(),
    "history-edit": async () => {
      const [c,k]=value.split("|");
      if(["plans","moves"].includes(c)){
        const day=state.moves?.find(m=>m.id===k)?.date || k.split(":")[0];
        await changeDate(day);
        if(findLesson(k)) showLesson(k); else notify("This lesson is no longer on the timetable.");
      } else if(state[c]?.some(r=>r.id===k)) ({topics:showTopic,events:showEvent,assessments:showAssessment})[c](k);
      else notify("This record no longer exists.");
    },
    history: () => viewHistory(value || ""),
    snapshot: downloadSnapshot,
    close: () => dialog.close(),
    remove: () => {
      if (window.confirm(`${target.textContent.trim()}?`)) save(target.closest("form"), true);
    },
  };
  handlers[action]?.();
});

document.addEventListener("input", event => {
  const input = event.target;
  if (input.form?.dataset.collection === "plans" && input.id !== "lesson-subject") input.form.dataset.dirty = "true";
  const count = input.id && document.getElementById(`count-${input.id}`);
  if (count) count.textContent = `${input.value.length}/${input.maxLength}`;
});

document.addEventListener("change", async event => {
  const {filter, navTab} = event.target.dataset;
  if (event.target.matches("[data-weekly-zoom]")) {
    updateWeeklyZoom(event.target.value);
  } else if (navTab) {
    const preference = navigationDraft.find(tab => tab.key === navTab);
    preference.visible = event.target.checked;
  } else if (filter === "date") {
    changeDate(event.target.value);
  } else if (filter === "calendarDate") {
    changeDate(event.target.value, "daily");
  } else if (filter) {
    ui[filter] = event.target.value;
    if (filter === "report" && location.hash.startsWith("#reports/")) history.replaceState(null, "", "#reports");
    await draw();
    if (filter === "calendarClass") app.querySelector('[data-filter="calendarClass"]')?.focus();
    if (filter === "report") app.querySelector('[data-filter="report"]')?.focus({preventScroll: true});
  } else if (event.target.dataset.dutyPeriod && timetableDraft) {
    const {dutyPeriod, dutyDay, dutyField} = event.target.dataset;
    setDraftDuty(Number(dutyDay), dutyPeriod, dutyField, event.target.value);
    if (dutyField === "name" && ["before_school", "after_school"].includes(dutyPeriod)) {
      await redrawEditor(`[data-duty-period="${dutyPeriod}"][data-duty-day="${dutyDay}"][data-duty-field="start"]`);
    }
  } else if (event.target.dataset.dutyBoth !== undefined && timetableDraft) {
    timetableDraft.bothDutyWeeks = event.target.checked;
  } else if (event.target.dataset.halves !== undefined && timetableDraft) {
    timetableDraft.halves = event.target.checked;
    await redrawEditor("[data-halves]");
  } else if (event.target.form?.dataset.collection === "assessments" && ["start", "code", "planning"].includes(event.target.name)) {
    event.target.form.querySelector(".assessment-planning-status").textContent = "";
    assessmentLessonChoices(event.target.form);
  } else if (["date", "mode"].includes(event.target.name) && event.target.form?.dataset.collection === "moves") {
    refreshMoveBells(event.target.form);
  }
});

app.addEventListener("click", async event => {
  const lookCard = event.target.closest("[data-look-card]");
  if (lookCard) {
    theme = {...theme, look: lookCard.dataset.lookCard};
    storeTheme();
    const control = lookCard.form?.elements.namedItem("look");
    if (control) control.value = theme.look;
    for (const other of document.querySelectorAll("[data-look-card]")) other.setAttribute("aria-pressed", String(other === lookCard));
    return;
  }
  const card = event.target.closest("[data-theme-card]");
  if (card) applyPalette(card.form, themePresets[card.dataset.themeCard]);
  const styleCard = event.target.closest("[data-style-card]");
  if (styleCard) {
    theme = {...theme, ...themeStyles[styleCard.dataset.styleCard][1]};
    storeTheme();
    for (const [key, value] of Object.entries(themeStyles[styleCard.dataset.styleCard][1])) {
      const control = styleCard.form.elements.namedItem(key);
      if (control) control.value = value;
    }
    for (const other of styleCard.form.querySelectorAll("[data-style-card]")) other.setAttribute("aria-pressed", String(other === styleCard));
  }
  const set = event.target.closest("[data-colour-set]")?.dataset.colourSet;
  if (!set || !confirm(`Give all your subjects and activities colours from the ${set} set? This replaces their current colours. You can undo it in History.`)) return;
  try {
    await api("/api/change/subject-colours", {set});
    state = await api("/api/state");
    await draw();
    notify(`${set} lesson colours applied.`);
  } catch (error) { notify(error.message); }
});

app.addEventListener("submit", event => {
  const form = event.target;
  if (form.id === "theme-form") {
    event.preventDefault();
    const name = form.elements.paletteName.value.trim();
    if (!name) {
      notify("Enter a name for the palette.");
      form.elements.paletteName.focus();
      return;
    }
    const next = [...savedPalettes.filter(item => item.name !== name), {name, ...completePalette(theme)}];
    try {
      localStorage.setItem(paletteKey, JSON.stringify(next));
    } catch {
      notify("This browser could not save the colour palette.");
      return;
    }
    savedPalettes = next;
    const menu = form.elements.savedPalette;
    menu.innerHTML = options([["", "Choose a saved palette"], ...savedPalettes.map(item => item.name)], name);
    notify(`Saved ${name}.`);
    return;
  }
  if (form.id !== "navigation-form") return;
  event.preventDefault();
  saveNavigation(form);
});

dialog.addEventListener("submit", event => {
  event.preventDefault();
  if(event.target.dataset.collection==="copy-class-year")copyClassYear(event.target);
  else if (event.target.dataset.collection === "print-batch") printBatch(event.target);
  else if (event.target.dataset.collection.startsWith("workbook-import-")) submitWorkbookImport(event.target);
  else if (event.target.dataset.collection === "framework-offer") submitFrameworkOffer(event.target);
  else if (event.target.dataset.collection === "subject-educators") saveSubjectEducators(event.target);
  else save(event.target);
});
dialog.addEventListener("cancel", event => {
  if (dialog.querySelector("form")?.dataset.saving === "true") event.preventDefault();
});

function dataLink(kind) {
  return state.data_catalog ? `<a class="button" href="#data/${kind}">Import/Export</a>` : "";
}

function dataWorkbookLink(kind, current = false) {
  const params = new URLSearchParams({mode: current ? "saved" : "template", date: ui.date});
  const href = !state.data_catalog && kind === "lesson-plans"
    ? `/exports/lesson-plan-template.xlsx?date=${encodeURIComponent(ui.date)}`
    : `/exports/data/${kind}.xlsx?${safe(params)}`;
  return `<a class="button" href="${href}" download>${current ? "Export saved data" : "Download template"}</a>`;
}

function dataPage() {
  const catalog = state.data_catalog;
  if (!catalog) return `${title("Import/Export", "Restart the planner to open the data workbooks.")}`;
  const starters = ui.dataset === "frameworks";
  const selected = starters ? {} : catalog.find(item => item.key === ui.dataset) || catalog[0];
  const menu = catalog.map(item =>
    `<a href="#data/${item.key}"${item.key === selected.key ? ' aria-current="true"' : ""}>${safe(item.label)}</a>`).join("")
    + `<h2>Starting material</h2><a href="#data/frameworks"${starters ? ' aria-current="true"' : ""}>CAPS starter frameworks</a>`;
  if (starters) return `${title("Import/Export", "Choose a workbook, fill in its template and preview your changes before saving.")}
    <div class="dataset-layout"><nav class="panel dataset-list" aria-label="Data workbooks"><h2>Workbooks</h2>${menu}</nav>
      ${frameworkPanel()}</div>`;
  const help = selected.key === "timetable"
    ? "Keep Week, Day and Slot as supplied. Add any new activity codes before importing timetable assignments."
    : selected.key === "lesson-plans"
      ? "Each row corresponds to a scheduled lesson. Keep its date, time, class and lesson ID."
      : selected.key === "atp"
        ? "Use one row per topic. Choose a subject code from Activity Reference and leave Record ID blank for new topics."
        : "Keep the existing ID or date when updating a saved row.";
  const date = selected.dated ? `<div class="dataset-date">
    <strong>${weekLabel()}</strong> ${dateControl()}</div>` : "";
  return `${title("Import/Export", "Choose a workbook, fill in its template and preview your changes before saving.")}
    <ol class="import-steps"><li>Choose a workbook</li><li>Download and fill the template</li><li>Preview and apply changes</li></ol><div class="dataset-layout">
      <nav class="panel dataset-list" aria-label="Data workbooks">
        <h2>Workbooks</h2>${menu}
      </nav>
      <section class="panel dataset-workbook" aria-label="${safe(selected.label)} workbook">
        <div class="panel-title"><h2>${safe(selected.label)}</h2></div>
        <div class="dataset-content">
          <p>${safe(selected.description)}</p>
          ${date}
          <div class="actions">${dataWorkbookLink(selected.key)}${dataWorkbookLink(selected.key, true)}
            ${button("Import workbook", "workbook-import", {value: selected.key, primary: true})}</div>
          <div class="dataset-help">
            <p>${safe(help)}</p><p>Review matches and choose Add, Skip, Merge or Overwrite before saving. A saved Record ID identifies a record even if its title changes.</p>
          </div>
        </div>
      </section>
    </div>`;
}

function frameworkPanel() {
  const groups = frameworkOptions();
  return `<section class="panel dataset-workbook" id="frameworks" aria-label="CAPS starter frameworks">
    <div class="panel-title"><h2>CAPS starter frameworks</h2></div>
    <div class="dataset-content">
      <p>Ready-made Annual Teaching Plan (ATP) and Programme of Assessment (POA) workbooks for the main subjects of Grades 1 to 9, taken from the Department of Basic Education’s Annual Teaching Plans. Each one gives the subject code, the topics and content term by term, and the formal assessment tasks with their marks where the ATP states them.</p>
${state.frameworks.length ? `      <form class="actions" method="get" action="/exports/framework.xlsx">
        <label for="framework-choice">Grade and subject</label>
        <select class="input" id="framework-choice" name="id">${groups}</select>
        <button class="button" name="kind" value="atp-blank">ATP blank template</button>
        <button class="button" name="kind" value="atp-structure">ATP structure only</button>
        <button class="button" name="kind" value="atp">Download ATP framework</button>
        <button class="button" name="kind" value="poa">Download POA framework</button>
      </form>
      <p><a class="button" download href="/exports/atp-frameworks.zip">All ATP workbooks, Grades 1 to 9 (.zip)</a></p>` : `<p class="hint">No subjects are on this computer yet. Download them from the curriculum library below (adding a class also downloads its grade).</p>`}
      <div class="actions">${button("Import ATP workbook", "workbook-import", {value: "atp"})}
        ${button("Import POA workbook", "workbook-import", {value: "assessments"})}</div>
      ${state.classes?.length ? `<form class="actions" id="framework-class-form">
        <label for="framework-class">Add every subject’s frameworks to a class</label>
        <select class="input compact" id="framework-class" name="group">${options(state.classes, state.classes[0])}</select>
        <button class="button primary">Choose subjects</button></form>` : ""}
      <div class="curriculum-library"><h3>Curriculum library</h3>
        <p>New and corrected ATPs and POAs are published online. Adding a class downloads its grade’s subjects by itself; here you can download any grade or get newer versions.</p>
        <div class="actions"><button type="button" class="button" data-curriculum="check">Check the curriculum library</button></div>
        <div id="curriculum-list" aria-live="polite"></div></div>
      <div class="dataset-help">
        <p>Adding a class under Settings → Subjects and classes also offers its frameworks. To import a single workbook instead, add the class first: codes such as G7-MAT are given to your Grade 7 classes, and you preview every row before anything is saved.</p>
        <p>These are starting points. Check them against the ATP, then add your own resources, dates and marks. The About this framework tab in each workbook lists the sources and anything the ATP did not make clear.</p>
      </div>
    </div>
  </section>`;
}

const ATP_VERSIONS = [
  ["atp-blank", "Blank template", "The headings only, to write your own plan."],
  ["atp-structure", "Structure only", "Terms, strands (modules) and topics in teaching order, with pacing and teaching time. The content columns are left empty."],
  ["atp", "Full ATP", "The starter ATP with content, prerequisites, resources and informal assessment."],
];

function curriculumList(units) {
  const phases = {FP: "Foundation Phase", IP: "Intermediate Phase", SP: "Senior Phase", FET: "Further Education and Training"};
  const wanted = units.filter(u => u.phase !== "FET");
  const label = {new: "", update: " · newer version", installed: " · downloaded"};
  return `<form id="curriculum-form">${[...new Set(wanted.map(u => u.grade))].map(grade => {
      const items = wanted.filter(u => u.grade === grade);
      return `<fieldset class="pack-group"><legend>Grade ${grade} · ${phases[items[0].phase] || ""}</legend>${items.map(u =>
        `<label class="check-field"><input type="checkbox" name="unit" value="${safe(u.id)}"${u.status === "update" ? " checked" : ""}${u.status === "installed" ? " disabled" : ""}>
          ${safe(u.subject)}<small>${label[u.status]}</small></label>`).join("")}</fieldset>`;
    }).join("")}<div class="actions"><button class="button primary">Download ticked subjects</button></div></form>`;
}

document.addEventListener("click", async event => {
  const check = event.target.closest('[data-curriculum="check"]');
  if (!check) return;
  const box = document.querySelector("#curriculum-list");
  check.disabled = true;
  box.innerHTML = '<p class="hint">Checking…</p>';
  try { box.innerHTML = curriculumList((await api("/api/curriculum")).units); }
  catch (error) { box.innerHTML = `<p class="form-error" role="alert">${safe(error.message)}</p>`; }
  finally { check.disabled = false; }
});

document.addEventListener("submit", async event => {
  if (event.target.id !== "curriculum-form") return;
  event.preventDefault();
  const ids = [...event.target.querySelectorAll('[name="unit"]:checked')].map(box => box.value);
  if (!ids.length) { notify("Tick the subjects to download."); return; }
  const button = event.target.querySelector("button.primary");
  button.disabled = true;
  try {
    const result = await api("/api/change/curriculum-download", {ids});
    state = await api("/api/state");
    document.querySelector("#curriculum-list").innerHTML = curriculumList((await api("/api/curriculum")).units);
    const choice = document.querySelector("#framework-choice");
    if (choice) choice.innerHTML = frameworkOptions(choice.value);
    notify(`Downloaded ${result.downloaded.length} subject${result.downloaded.length === 1 ? "" : "s"}.`);
  } catch (error) { notify(error.message); button.disabled = false; }
});

function frameworkOptions(chosen = "") {
  const phases = {FP: "Foundation Phase", IP: "Intermediate Phase", SP: "Senior Phase"};
  return [...new Set(state.frameworks.map(item => item.grade))].map(grade => {
    const items = state.frameworks.filter(item => item.grade === grade);
    return `<optgroup label="Grade ${grade} · ${phases[items[0].phase]}">${items.map(item =>
      `<option value="${safe(item.id)}"${item.id === chosen ? " selected" : ""}>Grade ${grade} ${safe(item.subject)}</option>`).join("")}</optgroup>`;
  }).join("");
}

function atpDownloadLinks(id) {
  return ATP_VERSIONS.map(([kind, label, about]) =>
    `<li><a class="button" download href="/exports/framework.xlsx?${new URLSearchParams({id, kind})}">${label}</a><span>${about}</span></li>`).join("");
}

function showAtpDownloads() {
  const chosen = state.framework_for?.[selectedTopicSubject()] || state.frameworks[0].id;
  const body = `<p>Excel workbooks in the planner’s ATP import format, from the CAPS starter frameworks for Grades 1 to 9.</p>
    <div class="field"><label for="atp-download-choice">Grade and subject</label>
      <select class="input" id="atp-download-choice">${frameworkOptions(chosen)}</select></div>
    <ul class="atp-downloads" id="atp-download-links">${atpDownloadLinks(chosen)}</ul>
    <p><a class="button" download href="/exports/atp-frameworks.zip">All grades and subjects (.zip)</a></p>
    <p class="hint">The zip has a folder for each grade and subject with all three versions. To use one, add the class under Settings → Subjects and classes, then import it under Import/Export → Annual Teaching Plans. You preview every row before anything is saved.</p>`;
  showEditor({heading: "Download ATP workbooks", collection: "", body});
}

dialog.addEventListener("change", event => {
  if (event.target.id !== "atp-download-choice") return;
  dialog.querySelector("#atp-download-links").innerHTML = atpDownloadLinks(event.target.value);
});

let frameworkGroup = "";

async function showFrameworkOffer(group, tellIfNone = false) {
  let offer;
  try {
    offer = await api(`/api/frameworks/offer?group=${encodeURIComponent(group)}`);
    if (offer.downloaded?.length) state = await api("/api/state");
  } catch (error) {
    notify(error.message);
    return;
  }
  const fresh = list => list.filter(row => !row.saved);
  const subjects = offer.subjects.filter(item => fresh(item.topics).length || fresh(item.tasks).length);
  if (!subjects.length) {
    if (tellIfNone) notify(offer.subjects.length ? `The CAPS starter frameworks for ${group} are already added.` : `There are no CAPS starter frameworks for ${group}.`);
    return;
  }
  const plural = (count, word) => `${count} ${word}${count === 1 ? "" : "s"}`;
  const rows = (list, describe) => list.length ? `<ul class="framework-rows">${list.map(row =>
    `<li${row.saved ? ' class="hint"' : ""}>Term ${safe(row.term)} · ${safe(describe(row))}${row.saved ? " · already saved, left as it is" : ""}</li>`).join("")}</ul>` : "";
  const body = `<p>Each subject below can get its Annual Teaching Plan topics and Programme of Assessment tasks from the Department of Basic Education’s Annual Teaching Plans. Untick any subject you do not want. Open a subject to see every row. Rows you already have are left as they are, and you can undo this in History.</p>
    <div class="actions"><button type="button" class="button" data-framework-all="on">Tick all</button><button type="button" class="button" data-framework-all="off">Untick all</button></div>
    <ul class="framework-offer">${subjects.map(item => {
      const topics = fresh(item.topics).length, tasks = fresh(item.tasks).length;
      return `<li><label class="framework-subject"><input type="checkbox" data-framework-subject="${safe(item.code)}" checked>
          <strong>${safe(item.name)}</strong><span class="hint">${plural(topics, "topic")} and ${plural(tasks, "assessment task")}</span></label>
        <details><summary>Show the changes</summary>
          <label class="framework-part"><input type="checkbox" name="atp:${safe(item.code)}" data-framework-part="${safe(item.code)}"${topics ? " checked" : " disabled"}> Annual Teaching Plan: ${plural(topics, "new topic")}</label>
          ${rows(item.topics, row => row.title + (row.pacing && !row.title.includes(row.pacing) ? ` · ${row.pacing}` : ""))}
          <label class="framework-part"><input type="checkbox" name="poa:${safe(item.code)}" data-framework-part="${safe(item.code)}"${tasks ? " checked" : " disabled"}> Programme of Assessment: ${plural(tasks, "new task")}</label>
          ${rows(item.tasks, row => row.title + (row.marks ? ` · ${row.marks} marks` : ""))}
        </details></li>`;
    }).join("")}</ul>`;
  frameworkGroup = group;
  showEditor({heading: `Add CAPS starter frameworks for ${safe(group)}`, collection: "framework-offer", body, submit: "Add ticked subjects"});
}

dialog.addEventListener("change", async event => {
  const select = event.target;
  if (select.id !== "lesson-subject") return;
  const item = findLesson(select.dataset.lesson);
  if (!item || select.value === item.code) return;
  const chosen = select.value;
  select.value = item.code;
  if (select.form.dataset.dirty) { notify("Save or cancel your changes to this lesson first, then change the subject."); return; }
  try {
    const id = await changePeriodSubject(item, chosen);
    if (id) { showLesson(id); notify("Subject changed for this lesson. Undo it in History if needed."); }
  } catch (error) { notify(error.message); }
});

dialog.addEventListener("change", event => {
  const form = event.target.closest('form[data-collection="events"]');
  if (!form) return;
  const {date, end, kind, kind_other: other} = form.elements;
  if (event.target === date && date.value) {
    // The last day can never be before the first day, and its picker opens at the first day.
    // A one-day event stays one day: its last day moves with the first day.
    const before = date.dataset.before ?? date.defaultValue;
    end.min = date.value;
    if (!end.value || end.value < date.value || end.value === before) end.value = date.value;
    date.dataset.before = date.value;
  }
  if (event.target === kind && other) {
    const own = kind.value === otherKind;
    other.closest("[data-other-kind]").hidden = !own;
    other.disabled = !own;
    other.required = own;
    if (own) other.focus();
  }
});

dialog.addEventListener("change", event => {
  const box = event.target;
  const form = box.closest('form[data-collection="framework-offer"]');
  if (!form) return;
  if (box.dataset.frameworkSubject) {
    for (const part of form.querySelectorAll(`[data-framework-part="${CSS.escape(box.dataset.frameworkSubject)}"]:not(:disabled)`)) part.checked = box.checked;
  } else if (box.dataset.frameworkPart) {
    const parts = [...form.querySelectorAll(`[data-framework-part="${CSS.escape(box.dataset.frameworkPart)}"]:not(:disabled)`)];
    form.querySelector(`[data-framework-subject="${CSS.escape(box.dataset.frameworkPart)}"]`).checked = parts.some(part => part.checked);
  }
});

dialog.addEventListener("click", event => {
  const all = event.target.closest("[data-framework-all]");
  if (!all) return;
  for (const box of dialog.querySelectorAll("[data-framework-subject], [data-framework-part]:not(:disabled)")) box.checked = all.dataset.frameworkAll === "on";
});

app.addEventListener("submit", event => {
  if (event.target.id !== "framework-class-form") return;
  event.preventDefault();
  showFrameworkOffer(event.target.elements.group.value, true);
});

async function submitFrameworkOffer(form) {
  if (form.dataset.saving === "true") return;
  const error = form.querySelector(".form-error");
  const choices = {};
  for (const box of form.querySelectorAll("[data-framework-part]")) {
    const kind = box.name.slice(0, 3);
    choices[box.dataset.frameworkPart] ??= {atp: false, poa: false};
    choices[box.dataset.frameworkPart][kind] = box.checked && !box.disabled;
  }
  if (!Object.values(choices).some(choice => choice.atp || choice.poa)) {
    dialog.close();
    return;
  }
  form.dataset.saving = "true";
  const controls = [...form.querySelectorAll("button,input")];
  for (const control of controls) control.disabled = true;
  try {
    const result = await api("/api/change/add-frameworks", {group: frameworkGroup, choices});
    state = await api("/api/state");
    form.dataset.saving = "false";
    dialog.close();
    await draw();
    notify(`Added ${result.topics} topic${result.topics === 1 ? "" : "s"} and ${result.assessments} assessment task${result.assessments === 1 ? "" : "s"} for ${frameworkGroup}. You can undo this in History.`);
  } catch (failure) {
    form.dataset.saving = "false";
    for (const control of controls) control.disabled = false;
    error.textContent = failure.message;
    error.hidden = false;
  }
}

let workbookUpload;

function showWorkbookImport(kind) {
  const selected = state.data_catalog?.find(item => item.key === kind) || {label: "Lesson Plans"};
  workbookUpload = {kind};
  const body = `<div class="import-guide">
    <p>Choose a filled .xlsx workbook for ${safe(selected.label)}. Review matches and decide what to save.</p>
    <div class="actions">${dataWorkbookLink(kind)}${state.data_catalog ? dataWorkbookLink(kind, true) : ""}</div>
    <p class="hint">Keep the template’s sheet name and headings. Blank planning cells keep saved values.</p></div>
    <div class="field"><label for="import-workbook">Filled workbook</label>
    <input class="input" id="import-workbook" name="workbook" type="file" accept=".xlsx,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" required></div>`;
  showEditor({heading: `Import ${safe(selected.label)}`, collection: "workbook-import-preview", body, submit: "Preview import"});
}

function showImportReview(review) {
  const errors = review.errors;
  const rows = review.changes;
  const count = rows.length;
  const headline = errors.length ? "Correct these rows and choose the workbook again."
    : count ? `${count} row${count === 1 ? "" : "s"} to review.` : "This workbook has no changes to import.";
  const unchanged = review.unchanged ? ` ${review.unchanged} identical row${review.unchanged === 1 ? " was" : "s were"} skipped.` : "";
  const list = errors.length
    ? `<ul class="import-results import-errors">${errors.map(text => `<li>${safe(text)}</li>`).join("")}</ul>`
    : count ? `<ul class="import-results">${rows.map(row => {
      const detail = row.detail || (row.date ? `${dateFormat(row.date)} · ${row.time} · ${row.subject} · ${row.group}` : "");
      const description = [`Excel row ${row.row}`, detail, row.match && `Saved match: ${row.match}`].filter(Boolean).join(" · ");
      const value = raw => raw === null || raw === "" ? '<span class="hint">Empty</span>' : safe(typeof raw === "boolean" ? (raw ? "Yes" : "No") : raw);
      const comparison = row.fields.map(field => `<tr><th scope="row">${safe(field.field)}</th><td>${value(field.saved)}</td>
        <td>${value(field.incoming)}</td>${row.match ? `<td>${value(field.merged)}</td>` : ""}</tr>`).join("");
      return `<li><div class="import-row-heading"><div><strong>${safe(row.title)}</strong><span>${safe(description)}</span></div>
        <select class="input compact" name="choice-${row.row}" data-review-action data-suggested="${safe(row.default)}" aria-label="Action for Excel row ${row.row}">${options(row.choices, row.default)}</select></div>
        ${row.fields.length ? `<details><summary>${row.match ? "Compare saved and incoming fields" : "View incoming fields"}</summary><div class="sheet-scroll">
        <table class="import-comparison"><thead><tr><th scope="col">Field</th><th scope="col">Saved</th><th scope="col">Workbook result</th>${row.match ? '<th scope="col">Merge result</th>' : ""}</tr></thead><tbody>${comparison}</tbody></table></div></details>` : ""}</li>`;
    }).join("")}</ul>` : "";
  const actions = count && !errors.length ? `<div class="import-choice-guide"><p class="hint">Merge fills blank saved fields. Overwrite applies filled cells and <code>[clear]</code>. Skip leaves the saved record alone. Each bulk action changes only rows that offer that choice. You can still adjust individual rows before approval.</p>
    <div class="actions">${button("Restore suggested actions", "import-choices", {value: "suggested"})}${["Add","Merge","Overwrite","Skip"].filter(action => rows.some(row => row.choices.includes(action))).map(action => button(action + " all", "import-choices", {value: action})).join("")}</div></div>` : "";
  showEditor({heading: "Preview workbook import", collection: review.receipt ? "workbook-import-apply" : "",
    body: `<p>${headline}${unchanged}</p>${actions}${list}`,
    extra: button("Choose another workbook", "workbook-import", {value: workbookUpload.kind}),
    submit: "Approve selected actions"});
}

async function packedWorkbook(file) {
  if (!file || !file.name.toLowerCase().endsWith(".xlsx")) throw new Error("Choose a filled .xlsx workbook.");
  if (file.size > 5000000) throw new Error("Choose a workbook of 5 MB or less.");
  const bytes = new Uint8Array(await file.arrayBuffer());
  const blocks = [];
  for (let index = 0; index < bytes.length; index += 8192) {
    blocks.push(String.fromCharCode(...bytes.subarray(index, index + 8192)));
  }
  return btoa(blocks.join(""));
}

async function submitWorkbookImport(form) {
  if (form.dataset.saving === "true") return;
  const error = form.querySelector(".form-error");
  const controls = [...form.querySelectorAll("button,input,select")];
  const preview = form.dataset.collection === "workbook-import-preview";
  const route = `/api/import/${workbookUpload.kind}`;
  error.hidden = true;
  form.dataset.saving = "true";
  for (const control of controls) control.disabled = true;
  let committed = false;
  try {
    if (preview) {
      const workbook = await packedWorkbook(form.elements.workbook.files[0]);
      const review = await api(`${route}/preview`, {workbook});
      Object.assign(workbookUpload, {workbook, receipt: review.receipt});
      showImportReview(review);
    } else {
      const {workbook, receipt} = workbookUpload;
      const decisions = Object.fromEntries([...form.querySelectorAll("[data-review-action]")].map(input => [input.name.slice(7), input.value]));
      const result = await api(`${route}/apply`, {workbook, receipt, decisions});
      committed = true;
      state = await api("/api/state");
      workbookUpload = null;
      dialog.close();
      if (result.date) {
        ui.date = result.date;
        ui.month = result.date.slice(0, 7) + "-01";
      }
      await draw(true);
      const count = result.applied;
      notify(count ? `${count} change${count === 1 ? "" : "s"} imported.` : "No records changed.");
    }
  } catch (cause) {
    error.textContent = committed ? "Changes were imported. Reload the page to see them." : cause.message;
    error.hidden = false;
  } finally {
    form.dataset.saving = "false";
    for (const control of controls) control.disabled = false;
  }
}


async function start() {
  for (const marker of document.querySelectorAll("[data-icon]")) marker.innerHTML = icon(marker.dataset.icon);
  try {
    schoolInfo=await api("/api/workspace");if(!schoolInfo.teacher){welcome();return}
    try { guidePages = await (await fetch("/guide-pages.json")).json(); } catch { guidePages = {}; }
    state = await api("/api/state");
    // A phone signed in over the Wi-Fi sees Today only, and never the class lists.
    if (phoneMode) document.documentElement.classList.add("phone-mode");
    else classes=Object.assign(Object.create(null),(await api("/api/register")).classes);
    ui.date = isSchoolYear(today()) ? today() : state.default_date;
    ui.month = ui.date.slice(0, 7) + "-01";
    window.addEventListener("hashchange", route);
    await route();
    if (!phoneMode) { if (typeof startupUpdateCheck === "function") startupUpdateCheck(); fillScreenOnce(); }
  } catch (error) {
    app.removeAttribute("aria-busy");
    showFailure(error);
  }
}


const today=()=>new Intl.DateTimeFormat('sv-SE',{timeZone:'Africa/Johannesburg'}).format(new Date());
const activeYear=['2026','2027'].includes(new URLSearchParams(location.search).get('year'))?new URLSearchParams(location.search).get('year'):'2027';
function yearUrl(path){let u=new URL(path,location.href);u.searchParams.set('year',activeYear);return u.href}
let classes={}, group='', editing=null, bulk=false;
const cols=['Student number','Surname','Names','Gender','DOB','Parent 1 name','Parent 1 email','Parent 1 phone','Parent 2 name','Parent 2 email','Parent 2 phone'];
const age=r=>r[4]?Number(today().slice(0,4))-Number(r[4].slice(0,4))-(today().slice(5)<r[4].slice(5)):'';
const sorted=rows=>[...rows].sort((a,b)=>a[1].localeCompare(b[1])||a[2].localeCompare(b[2])||a[0].localeCompare(b[0]));
function birthdayPanel(){let list=[];for(let i=0;i<7;i++){const d=dayShift(week.monday,i);for(const [g,rows] of Object.entries(classes))for(const r of rows)if(r[4]?.slice(5)===d.slice(5))list.push('<li>'+safe(dateFormat(d)+' · '+r[2]+' '+r[1]+' · '+g)+'</li>')}return list.length?panel('Birthdays this week','<ul>'+list.join('')+'</ul>','calendar'):''}
document.addEventListener('click',e=>{const a=e.target.closest('a[href^="/exports/"]');if(a)a.href=yearUrl(a.href)},true);
app.addEventListener('submit',async e=>{if(e.target.id==='staffProfile'){e.preventDefault();const n=e.target.elements.teacher.value.trim();if(n){try{await api('/api/change/profile',{teacher:n});state.teacher=n;await draw();notify('Profile saved.')}catch(err){notify(err.message)}}}});
function quickNav(){const staff=state.teacher;document.querySelector('.profile strong').textContent=staff;document.querySelector('.avatar').textContent=staff.split(/\s+/).map(w=>w[0]).slice(-2).join('').toUpperCase();
const q=document.querySelector('#quick'),t=termOn(ui.date)||week.term&&state.terms.find(x=>x.number===week.term), ws=[];
if(t)for(let m=mondayOf(t.start),n=1;m<=t.end;m=dayShift(m,7),n++)ws.push([m<t.start?t.start:m,'Week '+n]);
q.innerHTML='<button class="button" id="now">Today</button>'+[['wk','Week',[['','Week'],...ws],ws.find(x=>mondayOf(x[0])===week.monday)?.[0]],['tm','Term',[['','Term'],...state.terms.map(x=>[x.start,'Term '+x.number])],t?.start],['yr','Year',['2026','2027'],activeYear]].map(([id,label,opts,val])=>'<select class="input compact" aria-label="'+label+'" id="'+id+'">'+options(opts,val)+'</select>').join('');
q.querySelector('#yr').onchange=e=>location.assign('?year='+e.target.value+location.hash);
for(let id of ['tm','wk'])q.querySelector('#'+id).onchange=e=>{if(e.target.value)changeDate(e.target.value,['daily','week','weekly','calendar'].includes(ui.page)?ui.page:'week')};
q.querySelector('#now').onclick=()=>{const page=['weekly','week','calendar'].includes(ui.page)?ui.page:'daily';if(!['2026','2027'].includes(today().slice(0,4))){notify('Today is outside the available school years.');return}if(!isSchoolYear(today()))location.assign('?year='+today().slice(0,4)+'#'+page);else changeDate(today(),page)};
for(const a of app.querySelectorAll('a[href^="/exports/"]'))a.href=yearUrl(a.href)}
function markLesson(){if(!week)return;const clock=new Intl.DateTimeFormat('en-GB',{timeZone:'Africa/Johannesburg',hour:'2-digit',minute:'2-digit'}).format(new Date()),d=week.days.find(x=>x.date===today()),item=!d?.closed&&d?.items.find(x=>x.kind==='lesson'&&x.start<=clock&&clock<x.end);
for(const el of app.querySelectorAll('[data-action="lesson"]')){const card=el.closest('.daily-lesson')||el,active=!!item&&item.id===el.dataset.value;card.classList.toggle('current-period',active);if(active&&ui.page==='daily'&&card.dataset.focused!=='1'){card.dataset.focused='1';card.scrollIntoView({block:'nearest'})}}
}
setInterval(markLesson,30000);
document.querySelector('#back').onclick=()=>history.state?.plannerBack?history.back():location.hash='week';
window.addEventListener('hashchange',()=>{if(!history.state)history.replaceState({plannerBack:true},'')});
document.body.classList.toggle('folded',localStorage.getItem('planner-fold')==='1');
const foldButton=document.querySelector('#fold');
foldButton.setAttribute('aria-pressed',String(document.body.classList.contains('folded')));
foldButton.onclick=()=>{
  const compact=document.body.classList.toggle('folded');
  foldButton.setAttribute('aria-pressed',String(compact));
  localStorage.setItem('planner-fold',compact?'1':'0');
};
(()=>{const handle=document.querySelector('#sidebar-resizer'),root=document.documentElement,KEY='planner-sidebar-width',MIN=180,MAX=420,DEFAULT=232;
  if(!handle)return;
  const clamp=n=>Math.min(MAX,Math.max(MIN,Math.round(n)));
  const apply=n=>{handle.setAttribute('aria-valuenow',String(n));handle.setAttribute('aria-valuemin',String(MIN));handle.setAttribute('aria-valuemax',String(MAX));
    if(n===DEFAULT)root.style.removeProperty('--sidebar-width');else root.style.setProperty('--sidebar-width',n+'px')};
  const current=()=>clamp(parseFloat(root.style.getPropertyValue('--sidebar-width'))||DEFAULT);
  const save=n=>{try{n===DEFAULT?localStorage.removeItem(KEY):localStorage.setItem(KEY,String(n))}catch{}};
  apply(clamp(Number(localStorage.getItem(KEY))||DEFAULT));
  const scale=()=>Number(getComputedStyle(root).zoom)||1;
  handle.addEventListener('pointerdown',event=>{event.preventDefault();handle.setPointerCapture(event.pointerId);handle.classList.add('dragging');document.body.classList.add('resizing-sidebar')});
  handle.addEventListener('pointermove',event=>{if(handle.hasPointerCapture(event.pointerId))apply(clamp(event.clientX/scale()))});
  const stop=event=>{if(!handle.hasPointerCapture(event.pointerId))return;handle.releasePointerCapture(event.pointerId);handle.classList.remove('dragging');document.body.classList.remove('resizing-sidebar');save(current())};
  handle.addEventListener('pointerup',stop);handle.addEventListener('pointercancel',stop);
  handle.addEventListener('dblclick',()=>{apply(DEFAULT);save(DEFAULT)});
  handle.addEventListener('keydown',event=>{const step=event.shiftKey?40:12;let n=current();
    if(event.key==='ArrowLeft')n-=step;else if(event.key==='ArrowRight')n+=step;else if(event.key==='Home')n=DEFAULT;else return;
    event.preventDefault();n=clamp(n);apply(n);save(n)});
})();
const lastClassKey='planner-class-'+activeYear;
function registerPage(){const groups=Object.keys(classes).sort((a,b)=>a.localeCompare(b,undefined,{numeric:true}));
if(!groups.includes(group)&&!bulk){const last=localStorage.getItem(lastClassKey);group=groups.includes(last)?last:groups[0]||''}
const rows=classes[group]||[], actions=(group&&!bulk&&editing===null?button("Print class list","print",{icon:"print"}):"")+(group&&activeYear==='2026'&&!bulk&&editing===null?' <button class="button" id="copy-year">Copy to next year</button>':'')+' <button id="newgroup" class="button">Add class</button> '+(group?'<button id="addrow" class="button primary">Add learner</button>':'');
return title('Learner information','Class registers and parent contacts stay on this computer.',actions)+'<div class="register-tabs no-print" aria-label="Classes">'+groups.map(n=>'<span><button class="button" aria-pressed="'+(group===n)+'" data-class="'+safe(n)+'">'+safe(n)+'</button></span>').join('')+'</div>'+
(editing!==null?panel(editing===-1?'New learner':'Learner profile · Class no. '+(editing+1)+(rows[editing]?.[4]?' · Age '+age(rows[editing]):''), '<form id="learnerForm" class="roster-fields">'+cols.map((c,i)=>'<label>'+c+'<input class="input" name="f'+i+'" type="'+(i===4?'date':i===6||i===9?'email':'text')+'" '+([1,2].includes(i)?'required':'')+' value="'+safe(rows[editing]?.[i]||'')+'"></label>').join('')+'<button class="button primary">Save learner</button><button type="button" class="button" id="rcancel">Cancel</button>'+(editing>=0?'<button type="button" id="delLearner" class="button">Remove learner</button>':'')+'</form>'):
bulk?registerGrid():group?panel(safe(group)+' · '+rows.length+' learners',rows.length?'<div class="class-list"><table><thead><tr>'+['No.','Surname and names','Student number','Gender','Date of birth','Age'].map(k=>'<th>'+k+'</th>').join('')+'</tr></thead><tbody>'+rows.map((r,i)=>'<tr data-profile="'+i+'"><td>'+(i+1)+'</td><td><button class="button text" data-profile="'+i+'">'+safe(r[1]+', '+r[2])+'</button></td>'+[r[0],r[3],r[4],age(r)].map(x=>'<td>'+safe(x||'—')+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>':'<p>Add a learner or choose Edit class to paste a class register.</p>', "", "", '<button class="button no-print" data-editclass="'+safe(group)+'">Edit class</button>'):panel('Your classes','<p>Select Add class to create your first register.</p>'))}
app.addEventListener('keydown',e=>{const el=e.target;if(!el.matches('#registerGrid input')||e.altKey||e.ctrlKey||e.metaKey||e.shiftKey)return;
const delta={ArrowLeft:[0,-1],ArrowRight:[0,1],ArrowDown:[1,0],ArrowUp:[-1,0]}[e.key];if(!delta)return;
const next=app.querySelector('#registerGrid [data-row="'+(+el.dataset.row+delta[0])+'"][data-col="'+(+el.dataset.col+delta[1])+'"]');if(next){e.preventDefault();next.focus();next.select()}});
const drafts=new Map();
function gridDraft(){
 if(!drafts.has(group))drafts.set(group,{name:group,rows:(classes[group]||[]).map(r=>r.slice()),dirty:false});
 return drafts.get(group)
}
function gridRow(i,r){return '<tr><th scope="row">'+(classes[group]?.[i]?'<button class="button text" data-profile="'+i+'" title="Open saved learner profile">'+(i+1)+'</button>':i+1)+'</th>'+cols.map((c,j)=>'<td><input aria-label="'+safe(c)+' row '+(i+1)+'" data-row="'+i+'" data-col="'+j+'" value="'+safe(r[j]||'')+'"></td>').join('')+'</tr>'}
function registerGrid(){const d=gridDraft();while(d.rows.length<(classes[group]?.length||0)+8)d.rows.push([]);
return panel('Class register','<div class="actions">'+(group?'<label>Class name <input id="className" class="input compact" maxlength="80" value="'+safe(d.name)+'"></label>':'<label>Grade<select id="newGrade" class="input compact">'+grades()+'</select></label><label>Class letter<input id="newLetter" class="input compact" maxlength="3" placeholder="A"></label>')+'<button id="saveGrid" class="button primary">Save class</button><button id="moreRows" class="button">Add rows</button><button id="discardGrid" class="button">Cancel</button>'+(classes[group]?'<button id="delClass" class="button">Delete class</button>':'')+'</div><p>Click a cell and paste rows from your spreadsheet, or type directly. Use YYYY-MM-DD for dates. Select a saved row number to open its profile.</p><div class="register-scroll"><table id="registerGrid"><thead><tr><th>No.</th>'+cols.map(c=>'<th scope="col">'+safe(c)+'</th>').join('')+'</tr></thead><tbody>'+d.rows.map((r,i)=>gridRow(i,r)).join('')+'</tbody></table></div><p id="gridStatus" role="status">'+(d.dirty?'Unsaved changes':'')+'</p>')}
function extendGrid(d,count){const tb=document.querySelector('#registerGrid tbody');while(d.rows.length<count){let i=d.rows.length;d.rows.push([]);tb.insertAdjacentHTML('beforeend',gridRow(i,[]))}}
function dirtyGrid(){gridDraft().dirty=true;document.querySelector('#gridStatus').textContent='Unsaved changes'}
app.addEventListener('input',e=>{const el=e.target;if(el.id==='className'){gridDraft().name=el.value;dirtyGrid()}else if(el.matches('#registerGrid input')){gridDraft().rows[+el.dataset.row][+el.dataset.col]=el.value;dirtyGrid()}});
app.addEventListener('paste',e=>{const el=e.target;if(!el.matches('#registerGrid input'))return;const s=e.clipboardData.getData('text/plain').replace(/\r\n?/g,'\n');if(!/[\t\n]/.test(s))return;e.preventDefault();const r=+el.dataset.row,c=+el.dataset.col,block=s.replace(/\n$/,'').split('\n').map(l=>l.split('\t'));
if(c===0&&block[0][0]?.trim().toLowerCase()==='student number'&&block[0][1]?.trim().toLowerCase()==='surname')block.shift();
if(block.some(row=>row.length+c>cols.length)||block.length+r>2000){notify('Paste within the 11 register columns and 2,000 rows.');return}
const d=gridDraft();extendGrid(d,r+block.length);const tb=document.querySelector('#registerGrid tbody');block.forEach((row,i)=>row.forEach((v,j)=>{d.rows[r+i][c+j]=v.trim();tb.rows[r+i].cells[c+j+1].firstChild.value=v.trim()}));dirtyGrid()});
window.addEventListener('beforeunload',e=>{if([...drafts.values()].some(d=>d.dirty)){e.preventDefault();e.returnValue=''}});
async function storeRows(rows,name=group){for(const r of rows){if(!r[1]||!r[2])throw Error('Every learner needs a surname and names.');if(r[4]&&(!/^\d{4}-\d{2}-\d{2}$/.test(r[4])||isNaN(dayObject(r[4]))||dateKey(dayObject(r[4]))!==r[4]||r[4]>today()))throw Error('Enter a valid date of birth in YYYY-MM-DD format.')}
let ids=rows.map(r=>r[0]).filter(Boolean);if(new Set(ids).size!==ids.length)throw Error('A student number occurs twice.');
rows=sorted(rows);await api('/api/change/register',{name,original:group||name,previous:classes[group]??null,rows});drafts.delete(group);if(group!==name)delete classes[group];group=name;localStorage.setItem(lastClassKey,name);classes[group]=rows;editing=null;bulk=false;await draw()}
app.addEventListener('change',e=>{if(e.target.id==='rg'){group=e.target.value;editing=null;bulk=false;draw()}});
app.addEventListener('click',async e=>{if(ui.page!=='learners')return;const b=e.target.closest('button, tr[data-profile]');if(!b)return;try{
if(b.dataset.class!==undefined||b.dataset.editclass!==undefined){group=b.dataset.class??b.dataset.editclass;localStorage.setItem(lastClassKey,group);editing=null;bulk=b.dataset.editclass!==undefined||!!drafts.get(group)?.dirty;await draw();return}
if(b.id==='delClass'){if(!confirm('Permanently delete '+group+' and all '+classes[group].length+' learner profiles from this year?'))return;await api('/api/change/register',{name:group,previous:classes[group],rows:[],remove:true});delete classes[group];drafts.delete(group);group='';bulk=false;await draw();notify('Class deleted.');return}
if(b.id==='delLearner'){const rows=classes[group],r=rows[editing];if(!confirm('Permanently remove '+r[2]+' '+r[1]+' and their contact details from '+group+'?'))return;await storeRows(rows.filter((_,i)=>i!==editing));notify('Learner removed.');return}
if(b.id==='discardGrid'){if(gridDraft().dirty&&!confirm('Discard unsaved register edits?'))return;drafts.delete(group);bulk=false;editing=null;await draw();return}
if(b.id==='copy-year'){copyClassDialog();return}if(b.id==='newgroup'){group='';bulk=true;editing=null;await draw();document.querySelector('#newGrade').focus();return}
if(b.id==='moreRows'){const d=gridDraft();extendGrid(d,d.rows.length+10);return}
if(b.id==='saveGrid'){const d=gridDraft(),name=group?d.name.trim():(document.querySelector('#newGrade').value+document.querySelector('#newLetter').value.trim().toUpperCase());if(!group&&!/^(R|[1-9]|1[0-2])[A-Z]{1,3}$/.test(name))throw Error('Choose a grade and enter the class letter.');if(!name)throw Error('Enter the class name before saving.');if(name!==group&&Object.hasOwn(classes,name))throw Error('A register already exists with that name. Select it to edit it.');
const rows=d.rows.map(r=>cols.map((_,j)=>(r[j]||'').trim()));const removed=(classes[group]||[]).filter((_,i)=>!rows[i].some(Boolean)).length;
if(removed&&!confirm('Remove '+removed+' cleared learner row(s) from this class?'))return;
await storeRows(rows.filter(r=>r.some(Boolean)),name);notify('Class register saved.');return}
if((b.id==='addrow'||b.dataset.profile!==undefined)&&drafts.get(group)?.dirty){notify('Save the register before opening a learner profile.');return}
if(b.id==='addrow'){editing=-1;bulk=false}else if(b.dataset.profile!==undefined){editing=Number(b.dataset.profile)}else if(b.id==='rcancel'){editing=null;bulk=false}else return;await draw()}catch(err){notify(err.message)}});
app.addEventListener('submit',async e=>{if(e.target.id!=='learnerForm')return;e.preventDefault();let rows=[...(classes[group]||[])];rows[editing<0?rows.length:editing]=cols.map((_,i)=>e.target.elements['f'+i].value.trim());try{await storeRows(rows)}catch(err){notify(err.message)}});
window.addEventListener("DOMContentLoaded",start);

/* The planner's own window (Edge or Chrome app mode) is asked to open maximised, but a browser that is already running,
   or remembers the window's last size, ignores that. So once per start the window fills the screen itself.
   Normal browser tabs are left alone (and browsers refuse to resize them anyway). */
function fillScreenOnce() {
  try {
    if (window.toolbar.visible || sessionStorage.getItem("staff-filled")) return;
    sessionStorage.setItem("staff-filled", "1");
    const {availWidth: width, availHeight: height, availLeft: left = 0, availTop: top = 0} = screen;
    if (window.outerWidth >= width - 16 && window.outerHeight >= height - 16) return;
    window.moveTo(left, top);
    window.resizeTo(width, height);
  } catch { /* a window that cannot be resized keeps its size */ }
}
