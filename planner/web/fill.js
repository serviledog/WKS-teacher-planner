/* Fill lesson plans from lesson libraries: choose a range, review each period, then accept. */
let fillBox = null, fillRequest = null, fillData = null;
const fillScopes = [["day", "This day"], ["week", "This week"], ["term", "Rest of the term"]];
const fillActions = {Add: "Add", Skip: "Skip", Merge: "Merge (fill blanks)", Overwrite: "Overwrite"};

function fillButton(scope) {
  return state.library_subjects?.length ? button(scope === "day" ? "Fill day from library" : "Fill week from library", "library-fill", {value: scope}) : "";
}

async function openFill(scope, date = ui.date, codes = null) {
  fillRequest = {scope, date, codes, choices: {}, decisions: {}};
  if (!fillBox) {
    fillBox = document.createElement("dialog");
    fillBox.id = "fill-dialog";
    document.body.append(fillBox);
    fillBox.addEventListener("change", fillChange);
    fillBox.addEventListener("click", fillClick);
  }
  fillBox.innerHTML = '<div class="dialog-body"><p>Finding lessons…</p></div>';
  if (!fillBox.open) fillBox.showModal();
  await refreshFill();
}

async function refreshFill(focus) {
  const scroll = fillBox.querySelector(".fill-rows")?.scrollTop || 0;
  try { fillData = await api("/api/change/library-fill-preview", fillRequest); }
  catch (error) { fillBox.innerHTML = `<div class="dialog-body"><p class="form-error">${safe(error.message)}</p><button class="button" data-fill="close">Close</button></div>`; return; }
  renderFill();
  const rows = fillBox.querySelector(".fill-rows");
  if (rows) rows.scrollTop = scroll;
  if (focus) fillBox.querySelector(focus)?.focus();
}

function fillLines(pairs) {
  return pairs.filter(([, text]) => text).map(([label, text]) => `<p><strong>${safe(label)}:</strong> ${safe(text)}</p>`).join("");
}

function fillRow(row) {
  const choices = fillData.options[`${row.code}:${row.term}`] || [];
  const lesson = `<select class="input compact" data-fill-lesson="${safe(row.id)}" aria-label="Library lesson for ${safe(row.subject)} ${dateFormat(row.date)} ${row.start}">
    ${options([["", "No library lesson"], ...choices.map(([id, title], n) => [id, `${n + 1}. ${title}`])], row.lesson)}</select>`;
  const action = `<select class="input compact" data-fill-action="${safe(row.id)}" aria-label="Action for ${safe(row.subject)} ${dateFormat(row.date)} ${row.start}">
    ${options(row.choices.map(choice => [choice, fillActions[choice]]), row.action)}</select>`;
  const saved = row.saved ? `<span class="fill-saved">Saved: ${safe(row.saved.title || "untitled plan")}${row.saved.status ? ` · ${safe(row.saved.status)}` : ""}</span>` : '<span class="fill-saved empty">Empty</span>';
  const detail = row.incoming ? `<details><summary>Preview</summary><div class="fill-preview">
      <section><h4>Weekly plan</h4>${fillLines(row.incoming.weekly)}</section>
      <section><h4>Daily plan · ${row.incoming.minutes} min</h4>${fillLines(row.incoming.daily)}</section>
      ${row.saved ? `<section><h4>Saved now</h4>${fillLines(row.saved.fields) || "<p>No text yet.</p>"}</section>` : ""}</div></details>` : "";
  const status = row.error && row.action !== "Skip" ? `<p class="form-error">${safe(row.error)}</p>`
    : row.note ? `<small class="fill-note">${safe(row.note)}</small>` : row.unchanged ? '<small class="fill-note">Already the same</small>' : "";
  return `<tr class="fill-${row.action.toLowerCase()}"><td><strong>${row.start}</strong></td>
    <td><span class="fill-subject" data-swatch="${safe(row.code)}">${safe(row.subject)}</span><small>${safe(row.group)}</small></td>
    <td>${saved}</td><td>${lesson}${status}${detail}</td><td>${action}</td></tr>`;
}

function renderFill() {
  const d = fillData, rows = d.rows;
  const counts = Object.fromEntries(["Add", "Merge", "Overwrite", "Skip"].map(a => [a, rows.filter(r => r.action === a).length]));
  const days = [...new Set(rows.map(r => r.date))];
  const subjects = [["", "All subjects"], ...d.subjects.map(s => [s.code, `${s.group} · ${s.name}`])];
  const table = rows.length ? days.map(day => `<tbody><tr class="fill-day"><th colspan="5" scope="colgroup">${dateFormat(day, fullDate)}</th></tr>
      ${rows.filter(r => r.date === day).map(fillRow).join("")}</tbody>`).join("")
    : '<tbody><tr><td colspan="5">No periods of these subjects in this range.</td></tr></tbody>';
  const bulk = ["Add", "Merge", "Overwrite", "Skip"].filter(a => rows.some(r => r.choices.includes(a) && (a === "Skip" || r.lesson)))
    .map(a => `<button type="button" class="button text" data-fill="all" data-value="${a}">${a} all</button>`).join("");
  fillBox.innerHTML = `<div class="dialog-head"><div><h2>Fill lessons from lesson libraries</h2>
      <p>${dateFormat(d.start, fullDate)}${d.end !== d.start ? ` to ${dateFormat(d.end, fullDate)}` : ""}</p></div>
      <button type="button" class="button" data-fill="close">Close</button></div>
    <div class="dialog-body"><div class="fill-controls">
      <div class="chips" role="group" aria-label="Range">${fillScopes.map(([key, label]) => `<button type="button" data-fill="scope" data-value="${key}" aria-pressed="${fillRequest.scope === key}">${label}</button>`).join("")}</div>
      <label>Subject <select class="input compact" data-fill-subject>${options(subjects, fillRequest.codes?.[0] || "")}</select></label></div>
      <p class="hint">Each period gets the next lesson in that class’s sequence. Change a lesson and the later periods follow on. Skip leaves a period as it is and moves its lesson to the next period. Merge only fills blank fields of a saved plan. Nothing is saved until you accept.</p>
      <div class="actions fill-bulk">${bulk}<button type="button" class="button text" data-fill="suggested">Restore suggestions</button></div>
      <div class="fill-rows sheet-scroll"><table class="fill-table"><thead><tr><th scope="col">Time</th><th scope="col">Class</th><th scope="col">Now</th><th scope="col">Library lesson</th><th scope="col">Action</th></tr></thead>${table}</table></div></div>
    <div class="dialog-foot"><p>${counts.Add} to add · ${counts.Merge} to merge · ${counts.Overwrite} to overwrite · ${counts.Skip} skipped</p>
      <div class="actions"><p class="form-error" id="fill-error" hidden></p><button type="button" class="button" data-fill="close">Cancel</button>
      <button type="button" class="button primary" data-fill="accept" ${d.changes && !d.errors ? "" : "disabled"}>Accept ${d.changes} change${d.changes === 1 ? "" : "s"}</button></div></div>`;
  paintSubjects(fillBox);
}

async function fillChange(event) {
  const {fillLesson, fillAction, fillSubject} = event.target.dataset;
  if (fillLesson) {
    fillRequest.choices[fillLesson] = event.target.value;
    // Later periods follow the newly chosen lesson.
    const row = fillData.rows.find(r => r.id === fillLesson);
    for (const later of fillData.rows) if (later.code === row.code && later.date + later.start > row.date + row.start) delete fillRequest.choices[later.id];
    if (event.target.value && row.choices.includes("Add") && fillRequest.decisions[fillLesson] === undefined) fillRequest.decisions[fillLesson] = "Add";
    await refreshFill(`[data-fill-lesson="${CSS.escape(fillLesson)}"]`);
  } else if (fillAction) {
    fillRequest.decisions[fillAction] = event.target.value;
    await refreshFill(`[data-fill-action="${CSS.escape(fillAction)}"]`);
  } else if (fillSubject !== undefined) {
    fillRequest = {...fillRequest, codes: event.target.value ? [event.target.value] : null, choices: {}, decisions: {}};
    await refreshFill("[data-fill-subject]");
  }
}

async function fillClick(event) {
  const b = event.target.closest("[data-fill]");
  if (!b) return;
  const what = b.dataset.fill;
  if (what === "close") { fillBox.close(); return; }
  if (what === "scope") { fillRequest = {...fillRequest, scope: b.dataset.value, choices: {}, decisions: {}}; return refreshFill(`[data-fill="scope"][data-value="${b.dataset.value}"]`); }
  if (what === "suggested") { fillRequest.decisions = {}; fillRequest.choices = {}; return refreshFill(); }
  if (what === "all") {
    for (const row of fillData.rows) if (row.choices.includes(b.dataset.value) && (b.dataset.value === "Skip" || row.lesson)) fillRequest.decisions[row.id] = b.dataset.value;
    return refreshFill();
  }
  if (what === "accept") {
    b.disabled = true;
    try {
      const result = await api("/api/change/library-fill-apply", {request: fillRequest, receipt: fillData.receipt});
      fillBox.close();
      state = await api("/api/state");
      await draw(true);
      notify(`${result.applied} lesson plan${result.applied === 1 ? "" : "s"} filled. Undo is in History.`);
    } catch (error) {
      const box = fillBox.querySelector("#fill-error");
      box.hidden = false; box.textContent = error.message; b.disabled = false;
    }
  }
}

document.addEventListener("click", event => {
  const b = event.target.closest('[data-action="library-fill"]');
  if (b) openFill(b.dataset.value, b.dataset.date || ui.date, b.dataset.code ? [b.dataset.code] : null).catch(error => notify(error.message));
});
