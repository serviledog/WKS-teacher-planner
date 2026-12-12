/* Timetable editor and the Subjects and activities page.

   One grid per class, half-hour activities laid over them, and my own activities.
   My teaching timetable is worked out from these, so the two always agree. */

const timeSlots = 14;
const emptyGrid = () => ({A: schoolDays.map(() => Array(timeSlots).fill(null)), B: schoolDays.map(() => Array(timeSlots).fill(null))});
const copy = value => JSON.parse(JSON.stringify(value));
const activityBy = code => state.subjects.find(subject => subject.code === code);
const isClassName = name => /^(R|1[0-2]|[1-9]) ?[A-Z]{0,3}$/.test(name || "");
const kindOf = item => item.addon ? "addon" : item.grid === "Class" && isClassName(item.group) ? "class" : "own";
const classSubjects = name => myActivities().filter(item => kindOf(item) === "class" && item.group === name);
const ownActivities = () => myActivities().filter(item => kindOf(item) === "own");
const addonActivities = () => myActivities().filter(item => kindOf(item) === "addon");
const inRotation = ["A", "B"];
const chipColour = code => `data-colour="${subjectColour(code)}"`;

function startTimetable() {
  const duties = {};
  for (const term of schoolTerms) {
    duties[term] = emptyDuties();
    for (const rotation of inRotation) {
      (state.term_duties?.[term]?.[rotation] || []).forEach((day, index) => {
        for (const [period, duty] of Object.entries(day)) {
          duties[term][rotation][index][period] = {name: duty.name || activityBy(duty.code)?.name || "",
            ...(duty.start ? {start: duty.start, end: duty.end} : {})};
        }
      });
    }
  }
  const {classes, overlays, own, class_group} = state.grids;
  timetableDraft = {
    baseRevision: state.timetable.revision, classes: copy(classes), overlays: copy(overlays), own: copy(own),
    classGroup: class_group, duties, term: week?.term || 1, bothDutyWeeks: true,
    tab: "mine", brush: null, halves: false, everyClass: false,
  };
  draw();
}

const draftClass = () => timetableDraft.tab.startsWith("class:") ? timetableDraft.tab.slice(6) : "";
const gridOf = (part, name) => timetableDraft[part][name] ??= emptyGrid();
const at = (part, name, rotation, day, slot) => timetableDraft[part][name]?.[rotation][day][slot - 1] || null;
const put = (part, name, rotation, day, slot, code) => { gridOf(part, name)[rotation][day][slot - 1] = code; };
const ownAt = (rotation, day, slot) => timetableDraft.own[rotation][day][slot - 1];
const putOwn = (rotation, day, slot, code) => { timetableDraft.own[rotation][day][slot - 1] = code; };
const draftClassNames = () => [...new Set([...state.classes, ...Object.keys(timetableDraft.classes)])]
  .filter(name => state.classes.includes(name) || Object.values(timetableDraft.classes[name]).some(days => days.some(day => day.some(Boolean))));

/* Everything of mine at one time: [{code, group}]. */
function mineAt(rotation, day, slot) {
  const found = [];
  const names = new Set([...Object.keys(timetableDraft.classes), ...Object.keys(timetableDraft.overlays)]);
  for (const group of names) {
    const lesson = at("classes", group, rotation, day, slot), extra = at("overlays", group, rotation, day, slot);
    if (activityBy(lesson)?.teaches) found.push({code: lesson, group});
    else if (activityBy(extra)?.teaches) found.push({code: extra, group});
  }
  const own = ownAt(rotation, day, slot);
  if (own && !found.some(item => item.code === own)) found.push({code: own, group: ""});
  return found;
}

const timeName = (day, slot) => `${schoolDays[day]} at ${bellAt(day, slot)?.start}`;
const withClass = item => `${activityBy(item.code)?.name || item.code}${item.group ? ` (${item.group})` : ""}`;

function clearMine(day, slot, keepClass) {
  const rotation = ui.rotation;
  for (const item of mineAt(rotation, day, slot)) {
    if (!item.group || item.group === keepClass) continue;
    if (at("classes", item.group, rotation, day, slot) === item.code) put("classes", item.group, rotation, day, slot, null);
    else put("overlays", item.group, rotation, day, slot, null);
  }
  putOwn(rotation, day, slot, null);
}

/* Library, Music, Assembly: half an hour on top of whatever the class has. */
function paintAddon(day, slot) {
  const rotation = ui.rotation, code = timetableDraft.brush, addon = activityBy(code);
  let groups = timetableDraft.everyClass ? draftClassNames() : [draftClass()].filter(Boolean);
  if (!groups.length) {
    const lesson = mineAt(rotation, day, slot).find(item => item.group);
    const already = Object.keys(timetableDraft.overlays).find(name => at("overlays", name, rotation, day, slot) === code);
    groups = already ? [already] : lesson ? [lesson.group] : [];
  }
  if (!groups.length) {
    if (!addon.teaches) return notify(`Open a class timetable to place ${addon.name}.`);
    return putOwn(rotation, day, slot, ownAt(rotation, day, slot) === code ? null : code);
  }
  const remove = groups.every(name => at("overlays", name, rotation, day, slot) === code);
  for (const name of groups) put("overlays", name, rotation, day, slot, remove ? null : code);
}

function paint(day, clicked, period) {
  const code = timetableDraft.brush, rotation = ui.rotation, name = draftClass();
  if (code === null) return notify("First choose a subject above, then click the periods it belongs in.");
  if (code && kindOf(activityBy(code)) === "addon") return paintAddon(day, clicked);
  const slots = timetableDraft.halves ? [clicked] : period;
  if (!code) {
    for (const slot of slots) {
      if (name) { put("classes", name, rotation, day, slot, null); put("overlays", name, rotation, day, slot, null); }
      else {
        for (const item of mineAt(rotation, day, slot)) if (item.group) put("overlays", item.group, rotation, day, slot, null);
        clearMine(day, slot);
      }
    }
    return;
  }
  const subject = activityBy(code);
  const target = name || (kindOf(subject) === "class" ? subject.group : "");
  const holds = slot => target ? at("classes", target, rotation, day, slot) : ownAt(rotation, day, slot);
  const remove = slots.every(slot => holds(slot) === code);
  const replaced = new Set();
  for (const slot of slots) {
    if (remove) { target ? put("classes", target, rotation, day, slot, null) : putOwn(rotation, day, slot, null); continue; }
    if (name && subject.teaches) {
      const busy = mineAt(rotation, day, slot).find(item => item.group !== name && !(item.group === "" && item.code === code));
      if (busy) return notify(`You already have ${withClass(busy)} on ${timeName(day, slot)}. Clear that first.`);
    }
    if (!name) {
      mineAt(rotation, day, slot).filter(item => item.code !== code).forEach(item => replaced.add(withClass(item)));
      const other = target && at("classes", target, rotation, day, slot);
      if (other && other !== code) replaced.add(withClass({code: other, group: target}));
      clearMine(day, slot, target);
    }
    if (target) { put("classes", target, rotation, day, slot, code); if (ownAt(rotation, day, slot) === code) putOwn(rotation, day, slot, null); }
    else putOwn(rotation, day, slot, code);
  }
  if (replaced.size) notify(`Replaced ${[...replaced].join(", ")}.`);
}

/* Half-hour blocks per subject over both weeks, worked out like the planner does (grids.counts):
   a half-hour activity counts towards its subject (Library towards English) or, marked KEEP (Assembly), leaves the
   lesson underneath its time; a class subject that is part of another (PE within Life Orientation) counts towards it too. */
const towardsOf = item => (item?.counts_towards || "").split(",").filter(Boolean);
const keepsTime = item => towardsOf(item).includes("KEEP");
function parentIn(code, name) {
  const wanted = towardsOf(activityBy(code)).filter(key => key !== "KEEP");
  if (!wanted.length) return null;
  return myActivities().find(other => other.code !== code && kindOf(other) === "class" && other.group === name
    && [other.short_code, other.template, other.code].some(key => key && wanted.includes(key)))?.code || null;
}
function placedHours(code) {
  let blocks = 0;
  const counts = (found, name, addon) => found === code || (!addon && name && found && parentIn(found, name) === code);
  const names = new Set([...Object.keys(timetableDraft.classes), ...Object.keys(timetableDraft.overlays)]);
  for (const rotation of inRotation) for (let day = 0; day < 5; day++) for (let slot = 1; slot <= timeSlots; slot++) {
    for (const name of names) {
      const lesson = at("classes", name, rotation, day, slot), extra = at("overlays", name, rotation, day, slot);
      if (!extra) { blocks += counts(lesson, name); continue; }
      blocks += extra === code;
      const under = keepsTime(activityBy(extra)) ? lesson : parentIn(extra, name);
      blocks += counts(under, name);
    }
    blocks += ownAt(rotation, day, slot) === code;
  }
  return blocks / 2;
}

function hourCount(item) {
  const placed = placedHours(item.code), needed = item.required;
  if (needed == null) return {text: placed ? `${placed} h placed` : "", state: ""};
  const state = placed === needed ? "met" : placed > needed ? "over" : "short";
  return {state, text: `${placed} of ${needed} h${state === "met" ? " ✓" : state === "over" ? ` · ${placed - needed} over` : ""}`};
}

function brushChip(item, detail) {
  const count = hourCount(item);
  return `<button type="button" class="brush" ${chipColour(item.code)} data-action="draft-brush" data-value="${safe(item.code)}"
    title="${safe(item.name)}${detail ? ` · ${detail}` : ""}" aria-pressed="${timetableDraft.brush === item.code}"><b>${safe(displayCode(item.code))}</b>
    <small class="count ${count.state}">${count.text}</small>${detail ? `<small>${safe(detail)}</small>` : ""}</button>`;
}

function palette() {
  const name = draftClass();
  const rows = [];
  if (name) {
    rows.push([`${name} subjects`, classSubjects(name).map(item => brushChip(item, item.teaches ? "I teach" : "Another teacher"))]);
  } else {
    for (const group of draftClassNames()) {
      rows.push([group, classSubjects(group).filter(item => item.teaches).map(item => brushChip(item))]);
    }
  }
  rows.push(["Other activities", ownActivities().map(item => brushChip(item))]);
  rows.push(["Half-hour activities", addonActivities().map(item => brushChip(item, [item.teaches ? "I take it" : "", item.counts_towards ? subjectTimeNote(item) : ""].filter(Boolean).join(" · ")))]);
  const chosen = activityBy(timetableDraft.brush);
  const addon = chosen && kindOf(chosen) === "addon";
  const hint = !chosen ? timetableDraft.brush === "" ? "Click a period to empty it." : "1. Choose a subject. 2. Click the periods where it belongs."
    : addon ? `Click the <strong>${halfLayout() === "side" ? "first or second" : "top or bottom"} half</strong> of a period to put ${safe(chosen.name)} there. Click again to remove it.`
    : timetableDraft.halves ? `<strong>By the half hour:</strong> click the first or second half of a period to add <strong>${safe(chosen.name)}</strong>. Click the next half hour too for a longer lesson, for example 1½ hours.`
    : `Click a period to add <strong>${safe(chosen.name)}</strong>; click it again to remove it. Choose <strong>By the half hour</strong> to place half an hour.`;
  return `<div class="palette">${rows.filter(([, chips]) => chips.length).map(([label, chips]) =>
      `<div class="palette-row" role="group" aria-label="${safe(label)}"><h3>${safe(label)}</h3><div class="brush-bar">${chips.join("")}</div></div>`).join("")}
    <div class="palette-row"><h3>Tools</h3><div class="brush-bar"><button type="button" class="brush eraser" data-action="draft-brush" data-value="" title="Empty a period" aria-pressed="${timetableDraft.brush === ""}"><b>Clear</b></button>
      <button type="button" class="brush add" data-action="activity" title="New subject or activity"><b>+ Add</b></button></div></div></div>
    <p class="footnote">${hint} ${chosen ? button(`Edit ${safe(displayCode(chosen.code))}`, "activity", {value: chosen.code, kind: "text"}) : ""}
    ${addon && state.classes.length > 1 ? `<label class="check-field"><input type="checkbox" data-every-class ${timetableDraft.everyClass ? "checked" : ""}> Apply to every class (for example Assembly)</label>` : ""}</p>`;
}

function slotContent(day, slot) {
  const rotation = ui.rotation, name = draftClass();
  let code, extra, group = name, count = 0;
  if (name) {
    code = at("classes", name, rotation, day, slot);
    extra = at("overlays", name, rotation, day, slot);
  } else {
    const mine = mineAt(rotation, day, slot);
    count = mine.length;
    ({code = null, group = ""} = mine[0] || {});
    extra = group ? at("overlays", group, rotation, day, slot) : null;
  }
  if (extra === code) extra = null;
  if (extra) {
    // A half-hour activity shows in its own colour in the half hour it takes, with the subject time it uses.
    const parent = !keepsTime(activityBy(extra)) && group ? parentIn(extra, group) : null;
    const note = parent ? `${displayCode(parent)} time` : code ? `in ${displayCode(code)}` : "";
    return {code: extra, under: code, group, label: displayCode(extra), note, clash: count > 1};
  }
  return {code, extra: null, group, label: code ? displayCode(code) : "", note: "", clash: count > 1};
}

/* "Side by side" (the default) or "Stacked": how two half hours share a period, on screen and in print. */
const halfLayout = () => theme.halves === "stacked" ? "stacked" : "side";
const minutesOf = time => Number(time.slice(0, 2)) * 60 + Number(time.slice(3, 5));

function periodCell(day, period) {
  const contents = period.slots.map(slot => slotContent(day, slot));
  const addon = timetableDraft.brush && kindOf(activityBy(timetableDraft.brush)) === "addon";
  const same = contents.every(item => item.label === contents[0].label && item.group === contents[0].group);
  const split = period.slots.length > 1 && (!same || addon || timetableDraft.halves);
  const button = (content, slot) => {
    const name = draftClass();
    const detail = [name ? (activityBy(content.code)?.teaches ? "Me" : "") : content.group, content.note].filter(Boolean).join(" · ");
    const spoken = `${schoolDays[day]} ${bellAt(day, slot).start}: ${content.label || "empty"} ${content.group}`;
    return `<button type="button" class="period${content.code ? " filled" : ""}${name && activityBy(content.code)?.teaches ? " mine" : ""}${content.clash ? " clash" : ""}"
      ${content.code ? chipColour(content.code) : ""} data-action="draft-paint" data-value="${day}:${slot}:${period.slots.join(",")}" aria-label="${safe(spoken)}">
      <strong>${safe(content.label)}</strong><small>${safe(detail)}</small></button>`;
  };
  const widths = period.slots.map(slot => { const bell = bellAt(day, slot); return `${minutesOf(bell.end) - minutesOf(bell.start)}fr`; }).join(" ");
  const layout = halfLayout();
  return split ? `<div class="halves ${layout}${same ? " joined" : ""}"${layout === "side" ? ` data-grid-columns="${widths}"` : ""}>${contents.map((content, index) => button(content, period.slots[index])).join("")}</div>`
    : button(contents[0], period.slots[0]);
}

function periodTable(cell, edges = []) {
  const days = schoolDays.map((_, index) => dayPeriods(index));
  const shown = days.map(periods => periods.map((period, index) => ({period, index})));
  const columns = Math.max(...days.map(periods => periods.length));
  const head = Array.from({length: columns}, (_, index) => `<th scope="col">${days[0][index] ? timeRange(days[0][index]) : ""}</th>`).join("");
  const edge = (key, day) => `<td class="duty-edge">${dutyInput(day, key, true)}</td>`;
  const rows = shown.map((periods, day) => `<tr><th scope="row">${schoolDays[day].slice(0, 3)}</th>${edges[0] ? edge(edges[0], day) : ""}
    ${Array.from({length: columns}, (_, index) => {
      const period = periods[index]?.period;
      if (!period) return '<td class="edit-fixed"></td>';
      const usual = days[0][index];
      const time = usual && (usual.start !== period.start || usual.end !== period.end) ? `<small class="edit-bell">${timeRange(period)}</small>` : "";
      return `<td${period.activity ? ' class="edit-fixed"' : ""}>${time}${cell(day, period)}</td>`;
    }).join("")}${edges[1] ? edge(edges[1], day) : ""}</tr>`).join("");
  return `<div class="sheet-scroll" tabindex="0" aria-label="Week ${ui.rotation}"><table class="edit-table period-grid">
    <thead><tr><th scope="col">Day</th>${edges[0] ? '<th scope="col">Before school</th>' : ""}${head}${edges[1] ? '<th scope="col">After school</th>' : ""}</tr></thead>
    <tbody>${rows}</tbody></table></div>`;
}

const actionChips = (label, action, choices, current) => `<div class="chips" role="group" aria-label="${label}">${choices.map(([value, name]) =>
  `<button type="button" data-action="${action}" data-value="${value}" aria-pressed="${value === current}">${name}</button>`).join("")}</div>`;

/* The editing grid: columns follow the time (every hour lesson the same width, breaks narrow), every day row has
   the same height, and Friday has its own row of times because its bells differ. */
function timeGrid(cell) {
  const regular = dayPeriods(0), friday = dayPeriods(4), all = [...regular, ...friday];
  const start = Math.min(...all.map(period => minutesOf(period.start))), end = Math.max(...all.map(period => minutesOf(period.end)));
  const gcd = (a, b) => b ? gcd(b, a % b) : a;
  const unit = all.reduce((found, period) => gcd(gcd(found, minutesOf(period.start) - start), minutesOf(period.end) - start), 0) || 5;
  const area = (row, period) => `${row} / ${(minutesOf(period.start) - start) / unit + 2} / span 1 / span ${(minutesOf(period.end) - minutesOf(period.start)) / unit}`;
  const name = period => /lunch/i.test(period.activity) ? "Lunch" : /break/i.test(period.activity) ? "Break" : period.activity.replace(/\s*\(.*\)$/, "");
  const heads = (periods, row, friday) => { let lesson = 0;
    return periods.map(period => `<div class="tg-h${period.activity ? " tg-fixed" : ""}${friday ? " tg-friday" : ""}" data-grid-area="${area(row, period)}">${
      period.activity ? safe(name(period)) : friday ? "" : `Lesson ${++lesson}`}<small>${safe(timeRange(period))}</small></div>`).join(""); };
  const day = (index, row) => `<div class="tg-day" data-grid-area="${row} / 1 / span 1 / span 1">${safe(schoolDays[index].slice(0, 3))}</div>`
    + dayPeriods(index).map(period => period.activity
      ? `<div class="tg-band${minutesOf(period.end) - minutesOf(period.start) <= 25 ? " narrow" : ""}" data-grid-area="${area(row, period)}"><span>${safe(name(period))}</span></div>`
      : `<div class="tg-cell" data-grid-area="${area(row, period)}">${cell(index, period)}</div>`).join("");
  const rows = [`<div class="tg-h tg-corner" data-grid-area="1 / 1 / span 1 / span 1">Day</div>${heads(regular, 1)}`,
    ...[0, 1, 2, 3].map(index => day(index, index + 2)),
    `<div class="tg-h tg-corner tg-friday" data-grid-area="6 / 1 / span 1 / span 1">Friday</div>${heads(friday, 6, true)}`, day(4, 7)];
  return `<div class="sheet-scroll" tabindex="0" aria-label="Week ${ui.rotation}"><div class="time-grid" role="grid"
    data-grid-columns="minmax(52px,.55fr) repeat(${(end - start) / unit}, minmax(0,1fr))" data-grid-rows="auto repeat(4, var(--tg-row)) auto var(--tg-row)">${rows.join("")}</div></div>`;
}

/* A school period is one or two half-hour blocks; breaks and assembly are periods of their own. */
function dayPeriods(weekday) {
  const periods = [];
  for (const bell of state.bells[weekday === 4 ? "friday" : "regular"]) {
    const last = periods.at(-1);
    if (!bell.activity && last && !last.activity && last.slots.length < 2) {
      last.slots.push(bell.slot); last.end = bell.end;
    } else periods.push({activity: bell.activity, slots: [bell.slot], start: bell.start, end: bell.end});
  }
  return periods;
}

const emptyDuties = () => ({A: schoolDays.map(() => ({})), B: schoolDays.map(() => ({}))});

function dutyInput(weekday, key, boundary) {
  const saved = timetableDraft.duties[timetableDraft.term][ui.rotation][weekday][key] || {};
  const address = `data-duty-period="${key}" data-duty-day="${weekday}"`;
  const where = `${schoolDays[weekday]} ${key.replaceAll("_", " ")}`;
  return `<input class="input compact duty-name" ${address} data-duty-field="name" list="duty-names" maxlength="60"
      placeholder="+ duty" aria-label="${where} duty" value="${safe(saved.name)}">`
    + (boundary && saved.name ? `<div class="duty-times">${["start", "end"].map(which =>
      `<input type="time" class="input compact" ${address} data-duty-field="${which}" aria-label="${where} ${which} time" value="${safe(saved[which])}">`).join("")}</div>` : "");
}

function setDraftDuty(weekday, period, field, value) {
  for (const rotation of timetableDraft.bothDutyWeeks ? inRotation : [ui.rotation]) {
    const slots = timetableDraft.duties[timetableDraft.term][rotation][weekday];
    if (field === "name") {
      if (value.trim()) slots[period] = {...slots[period], name: value};
      else delete slots[period];
    } else if (slots[period]) slots[period][field] = value;
  }
}

function dutyEditor() {
  const {term} = timetableDraft;
  const names = new Set(["Gate duty", "Playground duty", "Tuck shop", "Bus duty", "Sport", "Club", "Staff meeting"]);
  for (const saved of Object.values(timetableDraft.duties)) {
    for (const rotation of Object.values(saved)) for (const day of rotation) for (const duty of Object.values(day)) names.add(duty.name);
  }
  const breaks = {"Tea break": "tea_break", "Lunch": "lunch_break"};
  return `<div class="panel-title duty-controls"><div class="actions">
      <div class="chips" role="group" aria-label="Term for duties">${schoolTerms.map(number =>
        `<button type="button" data-action="draft-term" data-value="${number}" aria-pressed="${number === term}">Term ${number}</button>`).join("")}</div>
      <label class="check-field"><input type="checkbox" data-duty-both ${timetableDraft.bothDutyWeeks ? "checked" : ""}> Same duty in Week A and Week B</label></div>
      ${term < 4 ? button(`Copy Term ${term} duties to later terms`, "draft-duty-copy", {kind: "text"}) : ""}</div>
    <datalist id="duty-names">${[...names].map(name => `<option value="${safe(name)}">`).join("")}</datalist>
    ${periodTable((day, period) => breaks[period.activity] ? `<span>${safe(period.activity)}</span>${dutyInput(day, breaks[period.activity])}`
      : `<span class="duty-lesson">${safe(period.activity || period.slots.map(slot => mineAt(ui.rotation, day, slot)[0]?.code)
          .filter((code, index, all) => code && all.indexOf(code) === index).map(displayCode).join("/"))}</span>`, ["before_school", "after_school"])}`;
}

function editorTimetable() {
  const name = draftClass(), duty = timetableDraft.tab === "duties";
  const tab = (key, label) => `<button type="button" role="tab" data-action="draft-tab" data-value="${safe(key)}" aria-selected="${timetableDraft.tab === key}">${label}</button>`;
  const tabs = `<div class="editor-tabs" role="tablist" aria-label="Timetable to edit">
    <span>Mine</span>${tab("mine", "My teaching timetable")}${tab("duties", "My duties")}
    <span>Classes</span>${draftClassNames().map(group => tab(`class:${group}`, `${safe(group)} class timetable`)).join("")}
    <a class="button text" href="#settings/activities">+ Add a class</a></div>`;
  const heading = duty ? "Duty reminders for the term. They appear in your weekly planning."
    : name ? `Everything ${safe(name)} has, whoever teaches it. Subjects you teach also appear in your teaching timetable.`
    : "Your own week. A lesson you add here also goes into that class's timetable.";
  const other = ui.rotation === "A" ? "B" : "A";
  let totals = "";
  if (name) {
    const subjects = classSubjects(name).filter(item => item.required != null);
    const needed = subjects.reduce((sum, item) => sum + item.required, 0);
    const placed = subjects.reduce((sum, item) => sum + Math.min(placedHours(item.code), item.required), 0);
    totals = `<p class="footnote"><strong>${placed} of ${needed} hours</strong> placed for ${safe(name)} over Weeks A and B.</p>`;
  }
  return `${title("Edit timetable", heading)}
    <section class="panel">${tabs}
      <div class="panel-title"><div class="actions">${chips("Rotation week", "rotation", [["A", "Week A"], ["B", "Week B"]], ui.rotation)}</div>
        ${duty ? "" : `<div class="actions">${actionChips("Place lessons", "draft-halves", [["hour", "By the hour"], ["half", "By the half hour"]], timetableDraft.halves ? "half" : "hour")}
        <span class="chip-label">Half hours shown</span>${actionChips("Half-hour lessons shown", "half-layout", [["side", "Side by side"], ["stacked", "Stacked"]], halfLayout())}
        ${button(`Copy Week ${ui.rotation} to Week ${other}`, "draft-copy-week", {kind: "text"})}
        ${button(`Clear Week ${ui.rotation}`, "draft-clear", {kind: "text"})}</div>`}</div>
      <p id="draft-feedback" class="draft-feedback" role="status" hidden></p>
      ${duty ? dutyEditor() : `${palette()}${timeGrid(periodCell)}${totals}`}
      ${state.timetable.from ? `<p class="footnote">In use since ${dateFormat(state.timetable.from, fullDate)}. Lessons before then keep the timetable they had.</p>` : ""}
      <div class="panel-title editor-actions"><p id="draft-save-error" class="form-error" role="alert" hidden></p><div class="actions">
        ${button("Cancel", "draft-cancel")}${button("Save timetable", "draft-save", {primary: true})}</div></div>
    </section>`;
}

function draftFeedback() {
  const box = document.querySelector("#draft-feedback");
  if (!box) return;
  box.hidden = true;
  for (const rotation of inRotation) for (let day = 0; day < 5; day++) for (let slot = 1; slot <= timeSlots; slot++) {
    const mine = mineAt(rotation, day, slot);
    if (mine.length < 2) continue;
    box.hidden = false;
    box.textContent = `Clash in Week ${rotation}, ${timeName(day, slot)}: you have ${mine.map(withClass).join(" and ")}. Clear one of them.`;
    return;
  }
}

function timetableHandlers(value) {
  const focus = (action, key) => redrawEditor(`[data-action="${action}"][data-value="${CSS.escape(key)}"]`);
  return {
    "draft-start": startTimetable,
    "draft-tab": () => { timetableDraft.tab = value; timetableDraft.brush = null; return focus("draft-tab", value); },
    "draft-brush": () => { timetableDraft.brush = value || ""; return focus("draft-brush", value || ""); },
    "draft-paint": () => {
      const [day, slot, period] = value.split(":");
      paint(Number(day), Number(slot), period.split(",").map(Number));
      return focus("draft-paint", value);
    },
    "draft-halves": () => { timetableDraft.halves = value === "half"; return focus("draft-halves", value); },
    "half-layout": () => { theme = {...theme, halves: value}; storeTheme(); return focus("half-layout", value); },
    "draft-term": () => { timetableDraft.term = Number(value); return focus("draft-term", value); },
    "draft-duty-copy": async () => {
      for (const term of schoolTerms.filter(number => number > timetableDraft.term)) {
        timetableDraft.duties[term] = copy(timetableDraft.duties[timetableDraft.term]);
      }
      await redrawEditor();
      notify("Duties copied to the later terms. Save the timetable to keep them.");
    },
    "draft-copy-week": async () => {
      const name = draftClass(), other = ui.rotation === "A" ? "B" : "A";
      if (!confirm(`Replace Week ${other} of ${name ? `the ${name} class timetable` : "all timetables"} with Week ${ui.rotation}?`)) return;
      const grids = name ? [gridOf("classes", name), gridOf("overlays", name)]
        : [...Object.values(timetableDraft.classes), ...Object.values(timetableDraft.overlays), timetableDraft.own];
      for (const grid of grids) grid[other] = copy(grid[ui.rotation]);
      await redrawEditor();
      notify(`Week ${other} now matches Week ${ui.rotation}. Save the timetable to keep it.`);
    },
    "draft-clear": () => {
      const name = draftClass();
      if (!confirm(`Clear Week ${ui.rotation} of ${name ? `the ${name} class timetable` : "your teaching timetable (your lessons also leave the class timetables)"}?`)) return;
      for (let day = 0; day < 5; day++) for (let slot = 1; slot <= timeSlots; slot++) {
        if (name) { put("classes", name, ui.rotation, day, slot, null); put("overlays", name, ui.rotation, day, slot, null); }
        else clearMine(day, slot);
      }
      return redrawEditor();
    },
    "draft-cancel": () => { timetableDraft = null; draw(); },
    "draft-save": saveTimetable,
  };
}

async function saveTimetable() {
  const errorBox = document.querySelector("#draft-save-error");
  const submit = app.querySelector('[data-action="draft-save"]');
  if (!submit || submit.disabled) return;
  const draft = timetableDraft;
  errorBox.hidden = true;
  submit.disabled = true;
  try {
    // The review asks when the timetable applies from and moves planned lessons with it.
    await reviewTimetable({revision: draft.baseRevision, classes: draft.classes, overlays: draft.overlays,
      own: draft.own, class_group: draft.classGroup, duties: {}, term_duties: draft.duties});
  } catch (error) {
    errorBox.textContent = error.message;
    errorBox.hidden = false;
  }
  if (timetableDraft) submit.disabled = false;
}

/* ---- Subjects and activities ---- */

const gradeChoices = ["R", ...Array.from({length: 12}, (_, index) => String(index + 1))];
const parentChoices = [["", "No subject: it takes the lesson's time"], ["KEEP", "No subject: the lesson keeps its time (for example Assembly)"],
  ["ENG", "English"], ["CA", "Creative Arts"], ["MAT", "Mathematics"], ["PE", "Physical Education"], ["LO", "Life Orientation"]];
const partChoices = [["", "No, it is a subject of its own"], ["LO", "Life Orientation (for example PE)"], ["LSK", "Life Skills"], ["ENG", "English"], ["CA", "Creative Arts"]];
function subjectTimeNote(item) {
  if (keepsTime(item)) return "Takes the period; the lesson keeps its time";
  const key = towardsOf(item)[0], label = [...parentChoices, ...partChoices].find(([value]) => value === key)?.[1] || key;
  return `${kindOf(item) === "addon" ? "Counts towards" : "Part of"} ${label.replace(/ \(for example .*\)$/, "")}`;
}
const hoursOf = item => item.required == null ? "" : item.required / 2;
const onTimetable = code => state.allocations[code] ? state.allocations[code].A.blocks + state.allocations[code].B.blocks : 0;

function subjectRow(item, hidden = false, withEducator = false) {
  const kind = kindOf(item);
  const placed = onTimetable(item.code) / 2;
  const hours = kind === "addon" ? `<td>${placed} h in the two weeks</td>`
    : `<td><input class="input compact hours" type="number" min="0" max="40" step="0.5" value="${hoursOf(item)}" data-hours="${safe(item.code)}" aria-label="Hours a week for ${safe(item.name)}"></td>`;
  return `<tr${item.teaches ? ' class="taught"' : ""}>
    <td><input type="checkbox" data-teaches="${safe(item.code)}" ${item.teaches ? "checked" : ""} aria-label="I teach ${safe(item.name)}"></td>
    <td><button type="button" class="colour-dot" ${chipColour(item.code)} data-action="activity" data-value="${safe(item.code)}" title="Change colour" aria-label="Colour of ${safe(item.name)}">${safe(displayCode(item.code))}</button></td>
    <th scope="row">${safe(item.name)}${item.counts_towards ? `<small>${safe(subjectTimeNote(item))}</small>` : ""}</th>
    ${hours}${kind === "addon" ? "" : `<td>${item.required == null ? `${placed} h` : `${placed} of ${item.required} h`}</td>`}${withEducator ? `<td>${kind === "class" ? educatorSelect(item) : ""}</td>` : ""}
    <td class="row-actions">${hidden ? button("Show again", "subject-show", {value: item.code, kind: "text"}) : `${button("Edit", "activity", {value: item.code, kind: "text"})}
      ${button("Hide", "subject-hide", {value: item.code, kind: "text"})}`}${button("Delete", "subject-delete", {value: item.code, kind: "text"})}</td></tr>`;
}

function subjectTable(items, addon = false, hidden = false) {
  const withEducator = !addon && items.some(item => kindOf(item) === "class");
  return `<div class="sheet-scroll"><table class="subject-table"><thead><tr><th scope="col">I teach</th><th scope="col">Colour</th><th scope="col">Subject or activity</th>
    <th scope="col">${addon ? "On the timetable" : "Hours a week"}</th>${addon ? "" : '<th scope="col">Timetabled (two weeks)</th>'}${withEducator ? '<th scope="col">Educator</th>' : ""}<th scope="col"></th></tr></thead>
    <tbody>${items.map(item => subjectRow(item, hidden, withEducator)).join("")}</tbody></table></div>`;
}

function activityPage() {
  const adder = `<form id="add-class" class="actions"><label>Grade <select class="input compact" name="grade">${options(gradeChoices, "7")}</select></label>
    <label>Class letter <input class="input compact" name="letter" maxlength="3" value="B"></label><button class="button primary">Add class</button></form>`;
  const classPanels = state.classes.map(name => panel(`Class ${safe(name)}${state.grids.class_group === name ? " · my register class" : ""}`,
    subjectTable(classSubjects(name)), "", "", `<div class="actions">${state.grids.class_group === name ? "" : button("Make my register class", "home-class", {value: name, kind: "text"})}
      ${button("Add missing CAPS subjects", "class-fill", {value: name, kind: "text"})}
      ${/^[1-9][A-Z]/.test(name) ? button("Add CAPS starter frameworks", "class-frameworks", {value: name, kind: "text"}) : ""}</div>`)).join("");
  const hidden = state.subjects.filter(item => !visibleActivity(item));
  const used = new Set(state.classes.map(name => name.match(/^(R|\d+)/)[1]));
  const grades = state.caps.filter(([grade]) => !used.has(grade)).map(([grade, subjects]) => `<details><summary>Grade ${grade}</summary>
    <form class="grade-form" data-grade="${grade}"><table class="subject-table"><thead><tr><th scope="col">I teach</th><th scope="col">Subject</th><th scope="col">Hours a week</th></tr></thead>
    <tbody>${subjects.map(([short, name, hours]) => `<tr><td><input type="checkbox" name="teach" value="${short}" aria-label="I teach Grade ${grade} ${safe(name)}"></td><th scope="row">${safe(name)}</th><td>${hours}</td></tr>`).join("")}</tbody></table>
    <div class="actions"><label>Class letter <input class="input compact" name="letter" maxlength="3" value="A"></label><button class="button primary">Add Grade ${grade} class</button></div></form></details>`).join("");
  return `${title("Subjects and classes", "Tick what you teach in each class and choose each subject's educator. These are the choices offered in the timetable.",
      `${button("New subject or activity", "activity", {icon: "plus"})} <a class="button" href="#settings/educators">Educators</a> <a class="button primary" href="#timetable">Open timetable</a>`)}
    ${classPanels}
    ${addonActivities().length ? panel("Half-hour activities (placed on top of lessons)", subjectTable(addonActivities(), true)) : ""}
    ${ownActivities().length ? panel("My other activities", subjectTable(ownActivities())) : ""}
    ${panel("Other grades", `<p class="hint">CAPS subjects and weekly hours for each grade. Tick what you teach and add the class; hours can be changed afterwards.</p>${grades}`)}
    ${panel("Another class in a grade you already have", adder)}
    ${hidden.length ? `<details class="panel welcome-card"><summary>Hidden (${hidden.length})</summary>${subjectTable(hidden, false, true)}</details>` : ""}`;
}

async function subjectChange(path, body, message) {
  try {
    await api(`/api/change/${path}`, body);
    state = await api("/api/state");
    await redrawEditor();
    if (message) notify(message);
    return true;
  } catch (error) {
    await redrawEditor();
    notify(error.message);
    return false;
  }
}

const savedSubject = (code, changes) => {
  const item = activityBy(code);
  return subjectChange("activities", {id: code, code, short_code: item.short_code || code, name: item.name, group: item.group,
    grid: item.grid, teaches: item.teaches, colour: item.colour || "", required: item.required == null ? "" : String(item.required),
    educators: item.educators || [], ...changes});
};

function showActivity(code) {
  const item = activityBy(code) || {};
  const name = timetableDraft ? draftClass() : "";
  const kind = item.code ? kindOf(item) : name ? "class" : "own";
  const groups = [...new Set([...state.classes, ...(item.grid === "Class" && isClassName(item.group) ? [item.group] : [])])];
  const body = field("Type", "kind", kind, {choices: [["class", "Subject of one class"], ["addon", "Half-hour activity on top of lessons"], ["own", "Other activity"]]})
    + field("Class (for a class subject)", "class_name", kind === "class" && item.group || name || groups[0] || "", {choices: groups.length ? groups : [["", "Add a class first"]]})
    + field("Subject time (for a half-hour activity)", "counts_towards", item.counts_towards || "", {choices: parentChoices})
    + field("Part of another subject? Its hours then count towards that subject too", "part_of", kind === "class" ? item.counts_towards || "" : "", {choices: partChoices})
    + formPair(field("Short code", "short_code", item.short_code || item.code, {required: true, limit: 12}),
      field("Hours a week", "hours", hoursOf(item), {limit: 6}))
    + field("Name", "name", item.name, {required: true, limit: 100})
    + swatchPicker(item.code ? subjectColour(item.code) : state.next_colour, item.code)
    + `<label class="check-field"><input type="checkbox" name="teaches"${(item.teaches ?? true) ? " checked" : ""}> I teach or take this</label>`;
  showEditor({heading: item.code ? "Edit subject or activity" : "New subject or activity", collection: "activities", id: item.code, body, submit: "Save"});
  showKindFields(document.querySelector('[name="kind"]'));
}

/* Only the fields that apply to the chosen type. */
function showKindFields(select) {
  for (const [name, kind] of [["class_name", "class"], ["counts_towards", "addon"], ["part_of", "class"]]) {
    const control = select.form.querySelector(`[name="${name}"]`);
    (control.closest(".field") || control.closest("label")).hidden = select.value !== kind;
  }
}

/* Turn the dialog's plain choices into the saved record. */
function activityValues(values, id) {
  const {kind, class_name: className, part_of: partOf, ...record} = values;
  const item = activityBy(id) || {};
  record.grid = kind === "class" ? "Class" : "Other";
  record.addon = kind === "addon";
  record.group = kind === "class" ? className : kind === "addon" ? "School" : item.grid === "Other" ? item.group : "Mine";
  if (kind !== "addon") record.counts_towards = kind === "class" ? partOf || "" : "";
  record.code = id || [kind === "class" ? className.replace(" ", "") : "", record.short_code.trim().toUpperCase()].filter(Boolean).join("-").slice(0, 12);
  return record;
}

function subjectHandlers(value) {
  const item = () => activityBy(value);
  return {
    activity: () => showActivity(value),
    "home-class": () => subjectChange("home-class", {name: value}, `${value} is your register class.`),
    "class-fill": async () => {
      if (await subjectChange("add-class", {name: value}, `CAPS subjects checked for ${value}.`)) showFrameworkOffer(value);
    },
    "class-frameworks": () => showFrameworkOffer(value, false),
    "subject-show": () => subjectChange("hide-activity", {code: value, show: true}),
    "subject-hide": () => {
      if (onTimetable(value) && !confirm(`Hide ${item().name}? It is also taken off the timetable. You can undo this in History.`)) return;
      return subjectChange("hide-activity", {code: value}, `${item().name} is hidden.`);
    },
    "subject-delete": () => {
      if (!confirm(`Delete ${item().name} (${item().group})?${onTimetable(value) ? " It is also cleared from the timetable." : ""} You can undo this in History.`)) return;
      return subjectChange("delete-activity", {code: value}, "Deleted.");
    },
  };
}

document.addEventListener("change", event => {
  const {teaches, hours, everyClass} = event.target.dataset;
  if (event.target.name === "kind" && event.target.form?.dataset.collection === "activities") showKindFields(event.target);
  else if (teaches) savedSubject(teaches, {teaches: event.target.checked});
  else if (hours) savedSubject(hours, {hours: event.target.value, required: ""});
  else if (everyClass !== undefined && timetableDraft) timetableDraft.everyClass = event.target.checked;
});

document.addEventListener("submit", async event => {
  const form = event.target;
  if (form.id !== "add-class" && !form.classList.contains("grade-form")) return;
  event.preventDefault();
  const name = (form.dataset.grade || form.elements.grade.value) + form.elements.letter.value.trim().toUpperCase();
  const teaches = [...form.querySelectorAll('[name="teach"]:checked')].map(box => box.value);
  if (await subjectChange("add-class", {name, teaches}, `Class ${name} is set up.`)) showFrameworkOffer(name);
});

document.addEventListener("click", async event => {
  if (!event.target.closest("#power")) return;
  if (timetableDraft && !confirm("The timetable has not been saved. Close the planner anyway?")) return;
  if (!timetableDraft && !confirm("Close the planner?")) return;
  try {
    await api("/api/change/quit", {});
    document.body.classList.add("welcome-mode");
    app.innerHTML = '<section class="panel welcome-card"><h1>Planner closed</h1><p>You can close this window.</p></section>';
    window.close();
  } catch (error) { notify(error.message); }
});
