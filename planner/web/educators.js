// Educators: the school's educator list, each subject's educators and the school timetable file.
const educatorNames = () => state.educators || [];
const subjectEducators = item => item?.educators || [];
const educatorLine = names => (names || []).join(" / ");
const SEVERAL = "__several";

/* The Educator column on Subjects and classes: one name from the list, or several. */
function educatorSelect(item) {
  const chosen = subjectEducators(item);
  const single = chosen.length === 1 && educatorNames().includes(chosen[0]) ? chosen[0] : "";
  const other = chosen.length && !single ? `<option value="${SEVERAL}" selected>${safe(educatorLine(chosen))}</option>` : "";
  return `<select class="input compact educator-select" data-educator="${safe(item.code)}" aria-label="Educator for ${safe(item.name)} (${safe(item.group)})">
    <option value="">${educatorNames().length ? "Choose…" : "No educators yet"}</option>${other}
    ${educatorNames().map(name => `<option${name === single ? " selected" : ""}>${safe(name)}</option>`).join("")}
    <option value="${SEVERAL}-pick">More than one…</option></select>`;
}

function showSubjectEducators(code) {
  const item = activityBy(code);
  const chosen = subjectEducators(item);
  const names = [...new Set([...educatorNames(), ...chosen])];
  const body = names.length ? `<fieldset class="choice-list"><legend>Educators of ${safe(item.name)} (${safe(item.group)})</legend>
      ${names.map(name => `<label class="check-field"><input type="checkbox" name="educator" value="${safe(name)}"${chosen.includes(name) ? " checked" : ""}> ${safe(name)}</label>`).join("")}</fieldset>
      <p class="hint">Tick up to six, for example both language teachers when the class is split for Afrikaans and isiZulu.</p>`
    : `<p>There are no educators on the list yet. Add them in <a href="#settings/educators">Settings → Educators</a>.</p>`;
  showEditor({heading: "Choose educators", collection: "subject-educators", id: code, body, submit: "Save"});
}

async function saveSubjectEducators(form) {
  const names = [...form.querySelectorAll('[name="educator"]:checked')].map(box => box.value);
  if (names.length > 6) { notify("Choose up to six educators."); return; }
  dialog.close();
  await savedSubject(form.dataset.id, {educators: names});
}

document.addEventListener("change", event => {
  const code = event.target.dataset?.educator;
  if (!code) return;
  const value = event.target.value;
  if (value === `${SEVERAL}-pick`) { showSubjectEducators(code); return; }
  if (value === SEVERAL) return;
  savedSubject(code, {educators: value ? [value] : []});
});

/* Settings → Educators and moderators: one table for every class subject. */
function staffSubjects() {
  return (state.subjects || []).filter(s => s.grid === "Class" && s.group)
    .sort((a, b) => a.group.localeCompare(b.group, undefined, {numeric: true}) || String(a.name).localeCompare(String(b.name)));
}

function subjectStaffPanel() {
  const rows = staffSubjects();
  if (!rows.length) return panel("Subject educators and moderators", `<p class="hint">Add your classes under <a href="#settings/activities">Subjects and classes</a> first.</p>`);
  const cell = (item, field, value, label) => `<td><input class="input compact" list="staff-names" maxlength="${field === "educators" ? 300 : 80}"
    data-staff="${safe(item.code)}" data-staff-field="${field}" value="${safe(value)}" aria-label="${label} for ${safe(item.name)} (${safe(item.group)})"></td>`;
  const body = rows.map(item => `<tr${item.teaches ? "" : ' class="is-muted"'}><th scope="row">${safe(item.group)}</th><td>${safe(item.name)}</td>
    ${cell(item, "educators", subjectEducators(item).join(", "), "Educator")}${cell(item, "moderator", item.moderator || "", "Moderator")}
    ${cell(item, "dh_moderator", item.dh_moderator || "", "DH moderator")}</tr>`).join("");
  return panel("Subject educators and moderators", `<form id="subject-staff-form">
    <datalist id="staff-names">${educatorNames().map(n => `<option value="${safe(n)}"></option>`).join("")}</datalist>
    <div class="sheet-scroll"><table class="paper-grid staff-table"><thead><tr><th>Class</th><th>Subject</th><th>Educator</th><th>Moderator</th><th>DH moderator</th></tr></thead>
    <tbody>${body}</tbody></table></div>
    <p class="hint">Choose from the educator list or type a name. Separate two educators with a comma. Every assessment of the subject on Marks and moderation uses these names, unless you type other names for one task.</p>
    <div class="actions"><button class="button primary">Save educators and moderators</button>
      <a class="button" href="${yearUrl("/exports/educators-and-moderators.xlsx")}" download>Download as Excel</a></div>
    <p class="hint">The school can hand these out at the start of the year: tick “Educators and moderators” under Make a school pack, or fill in the downloaded workbook and add it to the pack.</p></form>`, "users");
}

/* Settings → Educators */
function educatorRow(name = "") {
  return `<li class="educator-row"><input class="input" name="educator-name" maxlength="80" value="${safe(name)}" data-original="${safe(name)}" aria-label="Educator name">
    ${button("Remove", "educator-remove", {kind: "text"})}</li>`;
}

function educatorsPage() {
  const file = state.school_timetable;
  const fileText = file
    ? `<p>The school timetable <strong>${safe(file.title || "")}</strong> is added, with ${file.educators.length} educators.</p>`
    : `<p class="hint">No school timetable file yet. A colleague who has the file can share it with you.</p>`;
  return title("Educators and moderators", "The educators at your school, and who teaches and moderates each of your subjects. Class timetables show the educator under the subject; Marks and moderation uses all three names.",
      `<a class="button" href="#settings/activities">Subjects and classes</a>`)
    + subjectStaffPanel()
    + panel("School timetable", `${fileText}
      <form id="school-timetable-form" class="actions"><label class="field">${file ? "Replace with a newer file" : "Add the school timetable file"}
        <input class="input" type="file" name="file" accept=".json,application/json"></label><button class="button primary">Add file</button></form>
      <p class="hint">Adding the file puts its educators on the list below. It does not change your timetable.</p>
      ${file ? `<div class="actions">${button("Fill in each subject's educators", "educators-fill", {primary: false})}
        <label class="check-field"><input type="checkbox" id="educators-replace"> Also replace educators I have already chosen</label></div>
        <p class="hint">This names the educators of your subjects from the school timetable, for classes it lists. Your timetable stays as it is.</p>` : ""}`)
    + (file && !state.classes.length ? panel("Set up my classes from the school timetable", `<div class="actions">
        <label class="field">Your name<select class="input" id="school-setup-educator"><option value="">Choose…</option>${file.educators.map(e =>
          `<option value="${safe(e.code)}"${e.name === state.teacher ? " selected" : ""}>${safe(e.name)}${e.classes.length ? ` (${safe(e.classes.join(", "))})` : ""}</option>`).join("")}</select></label>
        ${button("Set up", "school-setup", {primary: true})}</div>
        <p class="hint">Adds your classes in Grades 1 to 9 with their CAPS subjects, ticks what you teach, names each subject's educator and fills in the class timetables and your own timetable.</p>`) : "")
    + panel("Educator list", `<form id="educator-form"><ol class="educator-list">${educatorNames().map(educatorRow).join("")}</ol>
      <div class="actions"><input class="input" id="new-educator" maxlength="80" placeholder="For example Mrs A Smith" aria-label="New educator">
        ${button("Add", "educator-add", {icon: "plus"})}</div>
      <div class="actions"><button class="button primary">Save list</button></div>
      <p class="hint">Changing a name here also changes it on every subject that uses it.</p></form>`);
}

function educatorHandlers() {
  return {
    "educator-add": () => {
      const input = document.querySelector("#new-educator");
      const name = input.value.trim();
      if (!name) { input.focus(); return; }
      document.querySelector(".educator-list").insertAdjacentHTML("beforeend", educatorRow(""));
      document.querySelector(".educator-list li:last-child input").value = name;
      input.value = "";
      input.focus();
    },
    "school-setup": async () => {
      const educator = document.querySelector("#school-setup-educator")?.value;
      if (!educator) { notify("Choose your name first."); return; }
      try {
        const result = await api("/api/change/school-setup", {educator});
        state = await api("/api/state");
        location.hash = "#timetable";
        notify(`Set up ${result.classes.length} class${result.classes.length === 1 ? "" : "es"} from the school timetable.`);
      } catch (error) { notify(error.message); }
    },
    "educators-fill": async () => {
      const replace = document.querySelector("#educators-replace")?.checked === true;
      try {
        const result = await api("/api/change/fill-educators", {replace});
        state = await api("/api/state");
        await redrawEditor();
        notify(result.changed ? `Educators filled in for ${result.changed} subject${result.changed === 1 ? "" : "s"}.` : "Every subject already has its educators.");
      } catch (error) { notify(error.message); }
    },
  };
}

document.addEventListener("click", event => {
  const remove = event.target.closest('[data-action="educator-remove"]');
  if (remove) remove.closest("li").remove();
});

document.addEventListener("keydown", event => {
  if (event.target.id === "new-educator" && event.key === "Enter") {
    event.preventDefault();
    educatorHandlers()["educator-add"]();
  }
});

async function readSchoolFile(file) {
  if (!file) throw new Error("Choose the school timetable file.");
  if (file.size > 2e6) throw new Error("That file is too large to be a school timetable file.");
  let doc;
  try { doc = JSON.parse(await file.text()); } catch { throw new Error("Choose a school timetable file made for the WKS Staff Planner."); }
  if (doc?.kind !== "wks-school-timetable") throw new Error("Choose a school timetable file made for the WKS Staff Planner.");
  return doc;
}

document.addEventListener("submit", async event => {
  const form = event.target;
  if (form.id === "subject-staff-form") {
    event.preventDefault();
    const subjects = {};
    for (const input of form.querySelectorAll("[data-staff]")) {
      const item = activityBy(input.dataset.staff), field = input.dataset.staffField, value = input.value.trim().replace(/\s+/g, " ");
      const saved = field === "educators" ? subjectEducators(item).join(", ") : (item?.[field] || "");
      if (value === saved) continue;
      subjects[input.dataset.staff] ||= {};
      subjects[input.dataset.staff][field] = field === "educators" ? value.split(",").map(n => n.trim()).filter(Boolean) : value;
    }
    if (!Object.keys(subjects).length) { notify("Nothing has changed."); return; }
    try {
      const result = await api("/api/change/subject-staff", {subjects});
      state = await api("/api/state");
      await redrawEditor();
      notify(`Saved for ${result.changed} subject${result.changed === 1 ? "" : "s"}.`);
    } catch (error) { notify(error.message); }
    return;
  }
  if (form.id === "educator-form") {
    event.preventDefault();
    const rows = [...form.querySelectorAll('[name="educator-name"]')];
    const names = rows.map(input => input.value.trim()).filter(Boolean);
    const renamed = Object.fromEntries(rows.filter(input => input.dataset.original && input.value.trim() && input.value.trim() !== input.dataset.original)
      .map(input => [input.dataset.original, input.value.trim()]));
    try {
      const result = await api("/api/change/educators", {names, renamed});
      state = await api("/api/state");
      await redrawEditor();
      notify(`Educator list saved${result.subjects ? `; ${result.subjects} subject${result.subjects === 1 ? "" : "s"} updated` : ""}.`);
    } catch (error) { notify(error.message); }
  } else if (form.id === "school-timetable-form") {
    event.preventDefault();
    try {
      const doc = await readSchoolFile(form.elements.file.files[0]);
      const result = await api("/api/change/school-timetable", {file: doc});
      state = await api("/api/state");
      await redrawEditor();
      notify(`School timetable ${result.title} added with ${result.educators} educators.`);
    } catch (error) { notify(error.message); }
  }
});
