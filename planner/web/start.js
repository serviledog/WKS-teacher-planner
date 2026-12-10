// Quick start: the steps a new teacher takes, in order, each with what it is for, how to do it and whether it is done.
Object.assign(paths, {check: '<path d="m5 12 5 5 9-10"/>', start: '<path d="M5 21V4h12l-2.5 4 2.5 4H5"/>'});
const capsLinks = [
  ["Foundation Phase (Grades R–3)", "https://www.education.gov.za/Curriculum/CurriculumAssessmentPolicyStatements/CAPSFoundation/tabid/571/Default.aspx"],
  ["Intermediate Phase (Grades 4–6)", "https://www.education.gov.za/Curriculum/CurriculumAssessmentPolicyStatements(CAPS)/CAPSIntermediate/tabid/572/Default.aspx"],
  ["Senior Phase (Grades 7–9)", "https://www.education.gov.za/Curriculum/CurriculumAssessmentPolicyStatements(CAPS)/CAPSSenior/tabid/573/Default.aspx"],
];

function hasTimetable() {
  return Object.values(state.timetable?.schedule || {}).some(week => week.some(day => day.some(slot => slot.class_code || slot.other_code)));
}

function quickSteps() {
  const count = (list, one, many) => list.length === 1 ? `1 ${one}` : `${list.length} ${many}`;
  return [
    {name: "Your name", optional: false, done: Boolean(state.teacher), status: state.teacher ? safe(state.teacher) : "",
      why: "Your name appears on printed plans and in the sidebar.",
      how: "Select your name at the bottom of the sidebar to change it.",
      links: [["#settings/profile", "Your profile"]]},
    {name: "Choose your subjects and classes", done: state.classes.length > 0,
      status: state.classes.length ? "Classes: " + state.classes.map(safe).join(", ") : "",
      why: "Everything else (the timetable, the Annual Teaching Plan, assessments and lesson libraries) is linked to a subject in a class.",
      how: "Tick the phases you teach, then the subjects for each class. The planner fills in the CAPS subject codes and weekly hours for you. You can change colours and hours later.",
      links: [["#settings/catalogue", "Choose subjects", true], ["#settings/activities", "Subjects and classes"]]},
    {name: "Add your learners", optional: true,
      why: "Class registers are used for class lists and learner details. You can plan without them.",
      how: "Open Learner information and choose Add class. Paste a register from a spreadsheet or type the names.",
      links: [["#learners", "Learner information"]]},
    {name: "Set up your timetable", done: hasTimetable(),
      why: "The timetable decides which lessons appear on each day, so the planner knows when you teach each class.",
      how: "Open Timetable, choose Edit timetable and click the periods for each subject in Week A and Week B. The counter on each subject shows the hours still to place.",
      links: [["#timetable", "Timetable", true]]},
    {name: "Check Week A and Week B", optional: true,
      why: "Your timetable alternates between Week A and Week B. Each term starts on Week A.",
      how: "Open School weeks and check each term. If the school changes a week, change it there and your planned lessons follow.",
      links: [["#settings/weeks", "School weeks"]]},
    {name: "Add your Annual Teaching Plan (ATP)", done: state.topics.length > 0,
      status: state.topics.length ? count(state.topics, "topic", "topics") : "",
      why: "The ATP lists the topics for each term and week. The planner uses it on the Subject Planner, the ATP Checklists and printed plans.",
      how: "Import an ATP workbook under Import/Export, or add topics one at a time on the Annual Teaching Plan page. "
        + "To start from the CAPS, download a starter framework for your grade and subject under Import/Export → CAPS starter frameworks. It lists the main topics for each term, ready to import and change.",
      links: [["#data/atp", "Import an ATP", true], ["#data/frameworks", "CAPS starter frameworks"], ["#curriculum", "Annual Teaching Plan"]]},
    {name: "Add your Programme of Assessment (POA)", done: state.assessments.length > 0,
      status: state.assessments.length ? count(state.assessments, "assessment", "assessments") : "",
      why: "Your formal assessment tasks, with their dates and marks, show on the calendar and in the term assessment planner.",
      how: "Import an assessment workbook under Import/Export, or add tasks on the Programme of Assessment page. The CAPS starter frameworks include a POA with the formal tasks for each term; add your own dates.",
      links: [["#data/assessments", "Import assessments", true], ["#data/frameworks", "CAPS starter frameworks"], ["#assessments", "Programme of Assessment"]]},
    {name: "Add school dates", optional: true, done: state.events.length > 0,
      status: state.events.length ? count(state.events, "event", "events") : "",
      why: "Exams, outings and public holidays show on your calendar and printed plans.",
      how: "Import a School Calendar workbook, or add events on the Calendar.",
      links: [["#data/calendar", "Import school dates"], ["#calendar", "Calendar"]]},
    {name: "Add a lesson library", optional: true,
      why: "A lesson library holds prepared lessons in the order of the year plan. It can fill a day, a week or a whole term of plans for you.",
      how: "Import one under Lesson libraries. To make your own, turn your CAPS, ATP and textbook files into text with the File converter, download them as a ZIP for an AI chat, and import the library it writes.",
      links: [["#settings/libraries", "Lesson libraries"], ["#settings/convert", "File converter"]]},
    {name: "Plan your lessons", done: state.plans.length > 0,
      status: state.plans.length ? count(state.plans, "lesson planned", "lessons planned") : "",
      why: "This is the everyday work: plan, teach and record.",
      how: "My Week shows the week ahead; select a lesson to plan it. The Subject Planner shows one class for the whole term, and Fill from library fills it from a lesson library. Mark lessons Taught or Not taught as you go.",
      links: [["#week", "My Week", true], ["#subject-planner", "Subject Planner"], ["#weekly", "Weekly Plan"]]},
    {name: "Save a backup", optional: true,
      why: "Your planner is saved only on this computer. A backup lets you move to another computer or recover your work.",
      how: "Download a backup now and then, and keep it in a private folder. It holds learner details.",
      links: [["#settings/backup", "Backups"]]},
  ];
}

function quickStartPage() {
  const steps = quickSteps();
  const needed = steps.filter(step => !step.optional && step.done !== undefined);
  const done = needed.filter(step => step.done).length;
  const next = steps.find(step => !step.optional && step.done === false);
  const items = steps.map((step, index) => {
    const mark = step.done ? `<span class="qs-mark" data-state="done" aria-label="Done">${icon("check")}</span>`
      : `<span class="qs-mark" data-state="${step.optional ? "optional" : "todo"}" aria-hidden="true">${index + 1}</span>`;
    const label = step.done ? "Done" : step.optional ? "Optional" : "To do";
    const links = step.links.map(([href, text, main]) => `<a class="button${main && step === next ? " primary" : ""}" href="${href}">${text}</a>`).join("");
    return `<li class="qs-step${step === next ? " qs-next" : ""}" data-state="${step.done ? "done" : step.optional ? "optional" : "todo"}">${mark}
      <div><h3>${step.name} <small>${label}${step.status ? " · " + step.status : ""}</small></h3>
      <p>${step.why}</p><p class="qs-how">${step.how}</p><p class="qs-links">${links}</p></div></li>`;
  }).join("");
  const lead = next ? `Next: <strong>${next.name}</strong>.` : "Your planner is set up. Keep this page for when you need a reminder.";
  const material = panel("Starting material", `<p>You do not need to type everything yourself.</p><ul>
      <li><strong>CAPS starter frameworks</strong>: an ATP and a POA workbook for the main subjects in Grades 1 to 9, with the subject code, the content for each term and the formal assessment tasks. Add your class first, then import them and fill in your own resources and dates. <a href="#data/frameworks">Open the CAPS starter frameworks</a>.</li>
      <li><strong>Templates</strong>: blank workbooks for the ATP, assessments, school calendar, timetable and lesson plans, also under Import/Export.</li>
      <li><strong>File converter</strong>: turns PDF and Word files (CAPS documents, ATPs, textbooks) into text an AI chat can read, with prompts for an ATP, a lesson library and an assessment programme. <a href="#settings/convert">Open the File converter</a>.</li>
      <li><strong>CAPS documents</strong> from the Department of Basic Education: ${capsLinks.map(([name, url]) => `<a href="${url}" target="_blank" rel="noopener">${name}</a>`).join(", ")}. The Department also publishes updated ATPs each year.</li>
      <li><strong>User guide</strong>: every page of the planner explained, with pictures. <a href="/User-guide.pdf" target="_blank" rel="noopener">Open the user guide (PDF)</a>.</li></ul>`, "book");
  return title("Quick start", `Set up your planner in a few steps. ${done} of ${needed.length} essential steps done. ${lead}`)
    + `<ol class="qs-steps panel">${items}</ol>${material}`;
}
