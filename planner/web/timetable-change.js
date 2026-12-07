/* Applying a changed timetable: choose the date it applies from and what happens to planned lessons. */
let changeBox = null, changeRequest = null, changeData = null;

async function reviewTimetable(timetable) {
  changeRequest = {timetable, mode: "move"};
  const first = await api("/api/change/timetable-preview", changeRequest);
  // Before the school year starts, with nothing planned, there is nothing to decide.
  if (!first.start && !first.past && !first.plans && !first.released) return applyTimetable(first.receipt);
  changeRequest.from = first.start;
  changeData = first;
  if (!changeBox) {
    changeBox = document.createElement("dialog");
    changeBox.id = "timetable-change";
    document.body.append(changeBox);
    changeBox.addEventListener("change", changeInput);
    changeBox.addEventListener("click", changeClick);
  }
  renderChange();
  if (!changeBox.open) changeBox.showModal();
  return false;
}

function changeWhen(item) {
  return item ? `${dateFormat(item.date, {weekday: "short", day: "numeric", month: "short"})} ${item.start}` : "";
}

function changeRow(row) {
  const parts = [row.moving && `${row.moving} move`, row.staying && `${row.staying} stay where ${row.staying === 1 ? "it is" : "they are"}`,
    row.unplaced && `${row.unplaced} ${row.unplaced === 1 ? "has" : "have"} no lesson left in the term`].filter(Boolean).join(", ");
  const lines = row.lessons.map(item => `<tr><td>${safe(item.title)}</td><td>${changeWhen(item.was)}</td>
    <td>${item.now ? (item.now.date === item.was.date && item.now.start === item.was.start ? "No change" : changeWhen(item.now))
      : `<span class="change-wait">Listed in the week of ${dateFormat(mondayOf(item.was.date))} to place yourself</span>`}</td></tr>`).join("");
  return `<details class="change-subject"><summary><span class="fill-subject" data-swatch="${safe(row.code)}">${safe(row.group)} ${safe(row.name)}</span>
      Term ${row.term}: ${parts}</summary>
    <table class="fill-table"><thead><tr><th>Planned lesson</th><th>Was</th><th>Now</th></tr></thead><tbody>${lines}</tbody></table></details>`;
}

function renderChange(error = "") {
  const d = changeData, whole = !changeRequest.from;
  const dated = changeRequest.from || d.suggested || d.first;
  const explain = whole
    ? (d.past ? "Every lesson this year changes, including lessons already taught. Use this only to correct a mistake."
      : "The school year has not started, so the timetable applies to the whole year.")
    : `Lessons before ${dateFormat(changeRequest.from, fullDate)} keep the timetable they had, so what you have taught stays on record.`;
  const changed = d.rows.filter(row => row.moving || row.unplaced);
  const same = d.rows.filter(row => !row.moving && !row.unplaced);
  const summary = (changed.map(changeRow).join("") || `<p class="footnote">${changeRequest.mode === "move" ? "No planned lessons need to move." : "Every planned lesson still has its lesson."}</p>`)
    + (same.length ? `<p class="footnote">Already in the right place: ${same.map(row => `${safe(row.group)} ${safe(row.name)} (Term ${row.term}, ${row.staying} planned)`).join("; ")}.</p>` : "");
  changeBox.innerHTML = `<div class="dialog-head"><div><h2>Apply the new timetable</h2>
      <p>Check when it starts and where your planned lessons go. Nothing changes until you apply it.</p></div>
      <button type="button" class="button" data-change="close">Close</button></div>
    <div class="dialog-body">
      <fieldset class="change-choice"><legend>Applies from</legend>
        <label><input type="radio" name="change-from" value="date" ${whole ? "" : "checked"}> From
          <input class="input compact change-date" type="date" data-change-date min="${d.first}" max="${d.last}" value="${safe(dated)}" aria-label="Date the new timetable applies from"></label>
        <label><input type="radio" name="change-from" value="whole" ${whole ? "checked" : ""}> The whole year</label>
        <p class="footnote">${explain}</p></fieldset>
      <fieldset class="change-choice"><legend>Your planned lessons from then on</legend>
        <label><input type="radio" name="change-mode" value="move" ${changeRequest.mode === "move" ? "checked" : ""}>
          Move them to the new periods, in the same order (recommended)</label>
        <label><input type="radio" name="change-mode" value="keep" ${changeRequest.mode === "keep" ? "checked" : ""}>
          Keep them on their dates. Plans left without a lesson are listed in their week for you to place.</label>
        ${d.released ? `<p class="footnote">${d.released} lesson${d.released === 1 ? " you moved yourself goes" : "s you moved yourself go"} back into the order with the others.</p>` : ""}
      </fieldset>
      <div class="change-rows">${summary}</div>
      ${error ? `<p class="form-error" role="alert">${safe(error)}</p>` : ""}
    </div>
    <div class="dialog-foot"><span></span><div class="actions">
      <button type="button" class="button" data-change="close">Cancel</button>
      <button type="button" class="button primary" data-change="apply">Apply timetable</button></div></div>`;
  paintSubjects(changeBox);
}

async function refreshChange() {
  try { changeData = await api("/api/change/timetable-preview", changeRequest); renderChange(); }
  catch (error) { renderChange(error.message); }
}

function changeInput(event) {
  const target = event.target;
  if (target.name === "change-from") changeRequest.from = target.value === "whole" ? "" : changeBox.querySelector("[data-change-date]").value;
  else if (target.matches("[data-change-date]")) {
    if (!target.value) return;
    changeRequest.from = target.value;
  } else if (target.name === "change-mode") changeRequest.mode = target.value;
  else return;
  refreshChange();
}

async function changeClick(event) {
  const action = event.target.closest("[data-change]")?.dataset.change;
  if (action === "close") changeBox.close();
  if (action === "apply") {
    event.target.disabled = true;
    try { await applyTimetable(changeData.receipt); changeBox.close(); }
    catch (error) { renderChange(error.message); }
  }
}

async function applyTimetable(receipt) {
  const result = await api("/api/change/timetable-apply", {request: changeRequest, receipt});
  timetableDraft = null;
  state = await api("/api/state");
  await draw(true);
  const moved = result.moved ? ` ${result.moved} planned lesson${result.moved === 1 ? "" : "s"} moved to the new periods.` : "";
  const waiting = result.unplaced ? ` ${result.unplaced} ${result.unplaced === 1 ? "waits" : "wait"} in ${result.unplaced === 1 ? "its week" : "their weeks"} for you to place.` : "";
  notify((result.start ? `Timetable saved from ${dateFormat(result.start, fullDate)}.` : "Timetable saved.") + moved + waiting + " Undo is in History.");
  return true;
}
