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
  return title("Educators", "The educators at your school. Choose one for each subject under Subjects and classes; class timetables show the name under the subject.",
      `<a class="button" href="#settings/activities">Subjects and classes</a>`)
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
