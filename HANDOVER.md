# Handover: WKS Staff Planner (8 December 2026)

This is where the teacher planning project stands, for anyone (person or Claude) picking it up.
Read `AGENTS.md` next for how the app is built and its rules, then `docs/EVALUATION.md`.

## What the project is

A desktop planning app for one teacher at Wartburg Kirchdorf School (South Africa, CAPS curriculum),
used for Grade 6 and 7 classes in 2027. It runs on Linux as an AppImage and opens in the browser.
Python standard library server with SQLite; plain JavaScript front end; no build step; no internet needed.
The teacher is not a programmer: explain things in plain language and keep the interface free of technical wording.

It started in Codex (2-5 December 2026) and continued in Claude Code (7-8 December 2026).

## What this repository holds

The app's source, tests and notes. It does **not** hold the teacher's data, the year plans or the lesson
libraries; those are on the teacher's computer (see below).

Main features, in the order they were built:
- Timetable (Week A/B rotation, class and personal timetables, CAPS subjects and hours), dated timetable
  changes that carry planned lessons forward.
- My Week, Daily Planner, Weekly Plan (two-page printable spread), Calendar, Year at a Glance,
  Annual Teaching Plan (ATP) and Programme of Assessment pages, learner registers, Print Centre, Excel import/export.
- Lesson libraries (one JSON file per subject and grade, imported in Settings). "Fill from library" puts lessons
  into empty periods with a review first. Subject Planner shows one class's term period by period
  (Taught / Not taught / Hold).
- History / undo for every change; workspace backup and restore; Settings → Your data.
- 8 Dec: Weekly Plan pages turn by clicking either side of the spread or with the left and right arrow keys.
- 8 Dec: **Checklist** tab. For each class, every section of the lesson library (or ATP topic, when there is no
  library) with its lessons and activities, the date completed and a note. Dates fill in automatically once
  a section's lessons have taken place; the teacher can change any entry. Printable. Links from My Week,
  Daily Planner, Weekly Plan and Subject Planner.

Run the tests with `python3 -B -m unittest discover -s tests` (all pass at commit `0dd39bb`).

## What is on the teacher's computer only

Paths are relative to the project folder `Documents/Codex/2026-12-02/i/`.

| Item | Where |
|---|---|
| This repository | `app/` |
| Build tools (Python runtime, appimagetool), not in git | `app/packaging/toolchain/` |
| Year plans for 2027 (Word), with their source data and scripts | `outputs/Year-plans-2027/` (`source/README.txt` explains the scripts) |
| Word checklists made from the year plans | `outputs/Year-plans-2027/Checklists/` (built by `source/checklists.py`) |
| Year plans, checklists and ATP import workbook in one ZIP | `outputs/Year-plans.zip` |
| Kit for writing lesson libraries in Claude chats, one pack per subject | `outputs/Lesson-Library-Kit-2027/` (built by `source/library_kit.py`) |
| Release folder (AppImage, launcher, staff guide) | `outputs/WKS Staff Planner/` |
| Resource converter (PDF to page-cited text) | `outputs/WKS-Resource-Converter/` |
| Curriculum documents and textbooks | `resources/WKS-Resources/` |
| Older files from before 7 Dec | `Archive/Old-files-2026-12-07.tar.gz` (private) |
| **Private:** the teacher's planner data, registers and backups | `~/.local/share/wks-staff-planner/data/`, `outputs/WKS-private-backups/` |

Imported lesson libraries (in the data folder): Grade 7 Mathematics, English Home Language and Natural Sciences,
and Grade 6 Natural Sciences and Technology. They follow the year plans lesson for lesson.

## How an update is installed

1. `bash packaging/build.sh` builds `dist/WKS-Staff-Planner-x86_64.AppImage`.
2. Close the planner first (power button at the bottom of the sidebar).
3. Copy the new AppImage to **all three** places, keeping a `.previous-<date>` copy of the old one:
   - `~/Applications/WKS-Staff-Planner.AppImage`: the menu shortcut opens this one;
   - `~/.local/bin/WKS-Staff-Planner-x86_64.AppImage`;
   - `outputs/WKS Staff Planner/`, with `planner/web/Start-here.html` if the guide changed.

Since 10 December the planner can also update itself: Settings → Updates installs the newest release published by the
"Publish a release" workflow (see AGENTS.md, Updates).

## GitHub

Private repository `serviledog/WKS-teacher-planner`, branch `main`. The teacher's computer pushes with a
deploy key set in this repository's git config. Commit and push only when the teacher asks.

## Open items and decisions

- **Creative Arts and Technology (Grade 7) have no lesson library yet.** Their chat packs are ready in the kit.
  Until they are imported, these classes' checklists follow the ATP topics instead.
- The Word checklists group lessons by the year plans' subsections; the app's Checklist groups them by the
  library's sections. These differ slightly (for example, Mathematics Term 1 subsections 1.1 and 1.2 are one
  library section). Main sections and lessons are the same.
- Exam dates per subject are still to be added to `outputs/Year-plans-2027/source/exam-periods.json` once the
  school's exam timetable is known; then rebuild the year plans and checklists.
- Each year plan lists assumptions to confirm and gaps (tasks, memos or rubrics still to be written) at the end
  of the Word document.
- Housekeeping the teacher has not yet decided on: deleting a saved text extract from an earlier session that
  contains learner names, and deleting the older `.previous-*` AppImage copies.
- Wider priorities (Windows version, year roll-over beyond 2027, learner data protection under POPIA) are in
  `docs/EVALUATION.md`.

## Ways of working the teacher has asked for

- Plain language, no technical commentary in the app.
- Never open, print or send learner or parent information.
- Never invent curriculum requirements, page numbers, marks or dates.
- Saved lessons are never overwritten without a preview and the teacher's approval; changes stay undoable.
- The year plans carry no dates (lessons have target weeks), so they can be reused in later years.
- Commit, push and install only when asked; say plainly what was and was not checked.
