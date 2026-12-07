# First evaluation, 7 December 2026

Scope: code reading (server side mainly), an HTTP smoke test on an empty database, resource folder and lesson library checks. The browser interface was not clicked through and the front-end code was not reviewed.

## Works (verified)
- App starts; onboarding, state, week, register, history endpoints respond.
- Weekly, term, timetable and lesson-template Excel exports and workspace backup download return successfully (contents not opened).
- Server listens on 127.0.0.1 only, with a session token and Host/Origin checks.
- Installed AppImage is identical to the 5 Dec release.
- 26 documents converted to page-cited text.

## Reported by Codex, not re-tested
Lesson moving/merging, undo history, import preview, printing layouts, themes, learner register, Subject Planner assignment.

## Gaps, in priority order
1. **Only one lesson library can be used.** `lesson_library.py` loads the bundled `lesson-library.json` and accepts only Grade 6 NST. Libraries made with the chat kit cannot be imported.
2. **Curriculum data is not structured.** All converted documents are `unreviewed` with no subject or grade set. Maths formulas, tables and diagrams are unreliable as text.
3. **Years are fixed to 2026 and 2027** (2028 returns "Unknown school year"). No roll-over.
4. **Source PDF links are absolute paths** into this computer's home folder; they fail on any other machine.
5. **Lesson library depth.** 122 lessons; differentiation "support" text is identical in all of them, 37 distinct homework entries, 4 safety notes. Draft status; indicative ATP hours exceed available time, mostly Term 1 (35 vs 29).
6. **No automated tests or build script in the source.** Old check scripts in `work/` target earlier versions.
7. **Windows.** The current release is Linux only, though most staff use Windows.
8. **Learner data** is stored and backed up unencrypted. Needs a decision before school-wide use (POPIA).

## Suggested order
1. Tests around lesson moves, import, backup/restore.
2. General library format: importer, validation, any subject/grade, relative source paths.
3. Document registry: confirm subject/grade/edition for the 26 converted files.
4. Reviewed requirement records for one subject, linked to lessons and coverage.
5. Year roll-over, then Windows packaging.
