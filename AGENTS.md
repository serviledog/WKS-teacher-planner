# WKS Staff Planner

Teacher planning app for Wartburg Kirchdorf School (CAPS, South Africa). Built with Codex 2-5 Dec 2026; also worked on with Claude Code. These notes are shared by both.

## Layout (paths relative to `../`, i.e. the `i/` folder)
- `app/` this repository: the source of truth from 7 Dec 2026. Taken from the 5 Dec release zip.
  - `planner/` Python 3 standard-library HTTP server + SQLite; `planner/web/` plain JS/CSS, no build step.
  - `planner/library_store.py` lesson library loading, validation and import. There is no built-in library: every library is imported (tests use `tests/fixtures/nst6-library.json`).
  - `AppRun`, `packaging/build.sh` builds `dist/*.AppImage` (the Python runtime and appimagetool are in `packaging/toolchain/`, not in git; `packaging/open-planner.c` is the source of the release folder's "Open WKS Staff Planner" launcher).
  - `tests/` run with `python3 -B -m unittest discover -s tests`.
  - `docs/chat-kit/` earlier library prompt. Current kit: `outputs/Lesson-Library-Kit-2027` (built by `outputs/Year-plans-2027/source/library_kit.py`; one pack per subject, lessons follow the year plans).
- `resources/WKS-Resources/` curriculum and teaching files. `originals/` (collected PDFs), `documents/` (converted page-cited text).
- `outputs/`: `WKS Staff Planner/` (release), `WKS-Resource-Converter/`, `Year-plans-2027/` (year plans, sources and scripts), `Year-plans.zip` (Word year plans: sections, numbered lessons, target weeks; built from `source/sections.json`), `Lesson-Library-Kit-2027/`, 2027 assessment tasks, `WKS-private-backups/`.
- Older files (Codex `work/` folder, earlier planner editions, Term 1 packs, old kits, the integration proposal) are in `../Archive/Old-files-2026-12-07.tar.gz`.
- `app/docs/EVALUATION.md` current state and priorities. `app/docs/codex-history.md` conversation extract (untracked, truncated messages).

## Run safely
    python3 planner/run.py --db /tmp/some-test-dir/planner.sqlite3 --port 0 --no-browser
Open the printed `/open/<token>` URL. Never point tests at the real data in `~/.local/share/wks-staff-planner/`.

## Rules
- Do not open, print or send learner or parent data (`*.wks.json`, `outputs/WKS-private-backups/`, registers in the databases).
- Never invent curriculum requirements, page numbers, exercise references, marks or dates. Converted text is unreviewed; check formulas, tables and diagrams against the original PDF.
- Existing saved lessons are never overwritten without a preview and teacher approval; changes stay undoable.
- The teacher asked that planned changes be collected and applied only when they say so, when they announce a batch.
- The final teaching week of each term is kept free as catch-up.
- UI is for non-technical staff (mostly Windows). No development commentary in the interface.

## Added 7 December 2026

- `planner/data_admin.py`: Settings → Your data (open the data folder, remove data, delete safety backups, start again).
  Planning removals are undoable in History; class and history removals are permanent.
- `docs/nst6-review/`: Grade 6 NST requirement review. Edit `build_review.py`, then run it to rebuild
  `Review.html`, `requirements.csv` and `library.json` (revision 2, imported through the app only after the teacher approves).

- Timetable: stored as entered in `classes`, `overlays` (half-hour Library/Music/Assembly) and `own` grids
  (`planner/grids.py`); my teaching timetable and the older `schedule` form are derived from them. CAPS subject lists and
  hours are in `planner/school.py`. `required` is hours per two-week cycle. Duties are typed names per term
  (`term_duties`). Lesson colours come from `planner/colours.py`; the editor is `planner/web/timetable.js`.
- The page's security policy blocks `style="…"` attributes: set colours with `data-colour` / `data-bg` (see staff.js).
- Lesson libraries fill plans through `planner/lesson_fill.py` (preview/apply with a receipt; rows per period with
  Add/Skip/Merge/Overwrite; sequence = saved Subject Planner sequence, else library order) and `planner/web/fill.js`.
  A library lesson may carry `weekly` {topic 50, outline 72, activities 72, homework 45}; otherwise one is made
  from the lesson. Libraries match classes by template, short code (`school.ALIASES`) and class or catalogue group.
