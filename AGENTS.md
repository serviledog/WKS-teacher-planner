# WKS Staff Planner

Teacher planning app for Wartburg Kirchdorf School (CAPS, South Africa). Built with Codex 2-5 Dec 2026; also worked on with Claude Code. These notes are shared by both.

## Layout (paths relative to `../`, i.e. the `i/` folder)
- `app/` this repository: the source of truth from 7 Dec 2026. Taken from the 5 Dec release zip.
  - `planner/` Python 3 standard-library HTTP server + SQLite; `planner/web/` plain JS/CSS, no build step.
  - `AppRun`, `packaging/` AppImage launcher. `packaging/build.sh` still points at the old `work/` tree and must be adapted before use.
- `resources/WKS-Resources/` curriculum and teaching files. `originals/` (collected PDFs), `documents/` (converted page-cited text).
- `outputs/` released builds, planning packs, proposals. `outputs/Subject-Planner-Proposal.txt` is the integration design.
- `work/` Codex scratch space and old copies. Not source. `outputs/teacher-planner*` are older editions.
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
