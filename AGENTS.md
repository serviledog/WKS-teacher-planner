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
- Timetables are dated: the `timetables` record keeps `previous` versions (each in force up to `until`) and the
  current one's `from`; `Planner.pattern(day)` picks the version for a date. Saving in the editor goes through
  `planner/timetable_change.py` (preview/apply with a receipt): future plans follow the new periods in order per
  class and term, or stay on their dates; plans that no longer fit get a slot number of 100+ and wait in their
  week's unplaced list. The direct `timetables` change refuses `from`; the Excel timetable import still replaces
  the current version without moving plans.
- Subject Planner (`planner/web/subject.js`, `lesson_library.overview`): one class's term by week with Open/Plan,
  Taught (lesson-outcome), Not taught (reschedule shift, which skips held periods) and Hold/Release
  (`lesson_sequences[<code>-T<term>].held_slots`). Library order is the library's own (it follows the year plan);
  the old sequence builder, combine mode and "Add to ATP" were removed on 2026-12-07.

## Added 8 December 2026

- Weekly Plan: the strips either side of the spread, and the ← → keys, go to the previous or next week.
- Checklist tab (`planner/checklist.py`, `planner/web/checklist.js`, styles in `subject.css`): each library section
  (or, with no library, each Annual Teaching Plan topic) of a class with its lessons, the date completed and a note.
  A lesson counts once its period has passed and it was not marked Not taught or Partly taught; a section's date is
  its last lesson's date. Teacher edits (`checklist` collection, id `<code>:<section>`, state auto/done/open) go through
  `/api/change/checklist` with undo; the generic change route refuses them. Printable from the page (A4 landscape).
- Word checklists from the year plans: `outputs/Year-plans-2027/source/checklists.py` → `Year-plans-2027/Checklists/`
  (also in `Year-plans.zip`). These follow the year plan's subsections; the app follows the library's sections.
- New sidebar tabs are placed after the tab before them in a saved sidebar (`Planner.public_state`).

## Windows version (started 8 December 2026, branch `windows-version`)

- `packaging/windows/build.sh` builds `dist/WKS-Staff-Planner-Windows.zip` on Linux with MinGW: a folder with
  `WKS Staff Planner.exe` (`launcher.c`), the official Windows embeddable Python (pinned version and SHA-256,
  downloaded once into `packaging/toolchain/windows/`) and `planner/`. `python313._pth` adds `..\planner`.
- The launcher asks "Run now" or "Install". Install copies the folder to `%LOCALAPPDATA%\Programs\WKS Staff Planner`
  (no admin), adds Start menu and desktop shortcuts and a Settings > Apps entry (`--uninstall`). The installed copy
  opens the planner directly. Planner data on Windows: `%LOCALAPPDATA%\WKS Staff Planner\data` (`desktop.data_folder`).
- `.github/workflows/windows.yml` builds the ZIP, runs `packaging/windows/smoke_test.py` on a real Windows runner
  (start, open, Excel download, port clash, quit, quiet install/uninstall) and the unit tests on Windows.
  Wine does not run in the Claude cloud sandbox, so GitHub is the only Windows check from there.
- The launcher is not code-signed: Windows SmartScreen shows "Windows protected your PC" the first time.

## File converter (8 December 2026, branch `guide-converter-templates`)

- Settings → File converter (`planner/converter.py`, `planner/web/converter.js`; also linked from Import/Export and
  Lesson libraries). Text PDFs (pypdf) and Word .docx only, no text recognition: PDF pages with under 20 characters
  are listed as probably scanned. Each conversion is kept in `<data folder>/conversions/<pdf|docx>-<sha256>/`
  (content.md with "## PDF page N" / "## Part N", metadata.json, issues.md, the original) and copied to the resource
  folder's `documents/` when one is set, so libraries citing `pdf-<sha256>` can open the pages.
- "Download ZIP for an AI chat" (`/exports/conversions.zip?id=…&code=<class subject>`) packs the chosen conversions
  with prompts for an ATP, a lesson library and an assessment programme, the ATP and Assessments templates, the
  library format example and a library checker (`planner/prompts/check_library.py` plus `library_store.py` and the
  modules it imports). The library prompt's format rules are in `planner/prompts/lesson-library-format.txt`.
- pypdf is not in git: `packaging/fetch-pypdf.sh` downloads a pinned wheel (SHA-256 checked) into
  `packaging/toolchain/` and unpacks it into the build's `planner/vendor/` (both build scripts call it).
  For local runs and tests: `pip install --require-hashes -r packaging/test-requirements.txt`; without it the
  converter still reads Word files and the PDF test is skipped.

## User guide (8 December 2026)

- `planner/web/User-guide.pdf` (served at `/User-guide.pdf`; linked from the sidebar, the welcome screen and Settings)
  is printed from `docs/user-guide/guide.html` by `docs/user-guide/build.sh` (Node Playwright + Chromium).
  `build.sh --capture "<WKS Planner import files.zip>"` first retakes the screenshots in `images/`: it starts a scratch
  planner frozen at Tuesday 2 February 2027 (`run_fixed.py`), fills it with a made-up teacher, classes and learners
  (`demo.py`) and runs `capture.js`. Rebuild the PDF whenever a screen in the guide changes.
- Help on every page (12 Dec): `build.sh` also runs `pages.py`, which writes `planner/web/guide-pages.json` (each h1/h2
  heading → its PDF page). `title()` in app.js adds a Help button opening `/User-guide.pdf#page=N` for the page's
  section (`GUIDE_SECTIONS`, keyed by the hash, e.g. `settings/pack`). A new page needs an entry there, and a guide
  section if none fits. Screenshots are kept at 1280 px wide, JPEG quality 74. The cover crest is
  `docs/user-guide/images/crest.png` (no longer in the app).

## Settings and Weekly Plan redesign (8 December 2026, branch `settings-redesign`)

- Settings (`planner/web/settings.js`): `#settings` is a grouped list (Teaching, Appearance, Your data, Help); every
  `#settings/<page>` is drawn inside `settingsFrame()` with a side menu. Pages that load data first draw with
  `showSettings(key, html)` (libraries, data, convert, weeks). The profile (`#settings/profile`) is reached from the
  sidebar avatar only. Sidebar tabs are edited on `#settings/sidebar`; tabs move only within their own section
  (`groupedTabs`, `navSectionOrder`), with up/down buttons, Alt+arrow keys or dragging.
- Week A/B (`Planner.rotation_for`): `settings.term_starts` {"1".."4": "A"/"B"} gives each term's first week; weeks then
  alternate. A `rotation` record changes one week, or with `follow: true` that week and the rest of its term.
  Workspaces without `term_starts` keep the old year-long count from `anchor` until the first change on
  Settings → School weeks, which converts them keeping each term's current start. `planner/weeks_change.py`
  (GET `/api/weeks`, POST `/api/change/weeks-preview` and `weeks-apply`) previews and applies changes; planned
  lessons from the first changed week follow their class's new periods (`timetable_change.follow`).
- Weekly Plan: standard page title and a `page-toolbar` (week navigation left; Subject colours and a Zoom menu right:
  Fit width, Single page, Double page, percentages, remembered in localStorage `staff-weekly-zoom`). Excel is only in
  the print dialog, which prints one week, a range of weeks in a term or the whole term with a cover;
  `/exports/weekly.xlsx?from=&to=` (`excel.range_weekly_workbook`) gives a range.

## Calendar and themes (8 December 2026, branch `calendar-themes`)

- Events may have a last day (`end`, optional, at most three months; the School Calendar workbook has an optional
  "Last day" column). `Planner.events(day)` and `non_teaching` cover every day of the range; the calendar shows the
  event on each day (later days marked `continued`). Front end helpers: `eventOn`, `dateSpan`.
- An assessment with a window shows once on the calendar, on its first day with its dates; "Assessment ends" appears
  only in a month where the window started earlier.
- The Calendar and the Print Centre month view have a month menu (`monthPicker`, `data-filter="month"`).
- Theme: twelve colour presets (`themePresets`) and five styles (`themeStyles`: font, size, spacing, corners, width).

## CAPS starter frameworks (9 December 2026, branch `caps-frameworks`)

- Import/Export → CAPS starter frameworks (`#data/frameworks`, `frameworkPanel` in app.js): ATP and POA workbooks for
  the main subjects of Grades 1-9 (`planner/frameworks.py`, data `planner/frameworks/caps.json`, route
  `/exports/framework.xlsx?id=7-MAT&kind=atp|poa`). Each has an "About this framework" tab with codes, weighting
  (Circular S33 of 2022, kept by S19 of 2025), DBE sources and gaps. How the data was read: `docs/caps-frameworks/`.
- Framework codes are `G<grade>-<short code>` (G7-MAT, G4-PSW). On ATP and Assessments import,
  `dataset_io.framework_rows` gives them to that grade's class subjects (`school.framework_targets`: taught ones
  first, else every class of the grade, else whole-phase catalogue subjects, LSK for Life Skills parts). A row that
  fits several classes becomes one review row per class, labelled like "12 · 7B". No match gives one plain message.
- Adding a class (or "Add missing CAPS subjects", or the class panel's "Add CAPS starter frameworks", or the class
  chooser on Import/Export) offers every subject's frameworks at once: `planner/framework_import.py` (GET
  `/api/frameworks/offer?group=7A`; change `add-frameworks` {group, choices: {code: {atp, poa}}}), `showFrameworkOffer`
  in app.js. One tick box per subject, expandable to its ATP and POA parts and rows; rows already saved (same code, term
  and title) are left alone; one History entry undoes it.
## Quick start (9 December 2026, branch `small-fixes`)

- `planner/web/start.js` draws `#start`: the setup steps in order (name, subjects, learners, timetable, School weeks, ATP, POA,
  school dates, lesson libraries, planning, backups), each marked Done / To do / Optional from `state`, and a Starting material panel.
  Reached from the sidebar's help links (beside User guide), Settings → Help, My Week's setup panel and, after a new workspace is
  created, straight from the welcome screen. It is a sidebar tab that is hidden by default (`HIDDEN_TABS` in planner.py).

## Lesson Library, Subject Planner topics and the School timetable look (10 December 2026, branch `library-planner-theme`)

- Checklist tab renamed "ATP Checklists" (`checklist` page key unchanged).
- Lesson Library tab (`#library`, `planner/web/library.js`, `planner/library_browser.py`; GET `/api/library-browser?id=`):
  two panes, term → topic (module) → sub-topic (section) → lesson tree with tri-state tick boxes, lesson view on the right.
  "Add selected lessons" (`library-add-preview` / `library-add-apply`, receipt) puts ticked lessons in library order into
  the class's first empty or topic-only periods from today in each lesson's term (not held, not the catch-up week, no
  assessments); lessons already planned for the class are skipped.
- Teacher edits of library lessons: `library_edits` record per lesson id ({library, based_on_revision, library_revision,
  use: edited|original, saved, lesson}), via `/api/change/library-edit` (save/use/remove) only; the generic change route
  refuses it. `library_browser.effective(p, id)` is what fill, prepare and the Subject Planner use. Kept on re-import.
- Subject Planner rows: Topic / Sub-topic selects (library modules and sections, else ATP topics) and a lesson select.
  `/api/change/subject-topic` (`lesson_library.set_topic`) stores a topic-only plan (`library_module`, `library_section`,
  `topic`, `weekly_topic`); `library_browser._empty` treats it as free. My Week shows "Topic only".
- Theme look (`theme.look` school|flat, default school; `planner/web/look.js`, `look.css`): `schoolGrid` draws the timetable
  as a CSS grid of half-hour tracks (`data-grid-columns` / `data-grid-area`, applied by an observer because of the CSP),
  `fitTiles` shrinks tile text to fit (dropping times first). My Week, Daily Planner and Timetable follow the look.
  Printing has its own Design choice (`ui.printDesign`) for the timetable and daily plans; the crest header is print-only;
  class timetables leave out the subject key and counts (`ttLegend` is teacher view only).
- First run is a five-page setup in `staff.js` (About you, Your first class, Look, Colours, Ready).

## Updates (10 December 2026, branch `check-for-updates`)

- Settings → Help → Updates (`#settings/updates`, `planner/updates.py`) reads the newest release of `version.REPOSITORY`
  from the GitHub API without signing in (so the repository, or wherever REPOSITORY points, must be public), compares
  its tag `v<VERSION>` with `planner/version.py`, and downloads this computer's file (`WKS-Staff-Planner-x86_64.AppImage`
  or `WKS-Staff-Planner-Windows.zip`). Each download is checked against the asset's SHA-256 (`digest`, else `SHA256SUMS.txt`).
- Linux replaces the running AppImage (`$APPIMAGE`) and the `~/Applications` menu copy, keeping `<name>.before-update`,
  then "Restart now" starts the new AppImage and closes this one. Copies elsewhere (e.g. `~/.local/bin`) are not touched.
- Windows unpacks `<folder> (update)` beside the running folder; "Restart now" starts a batch helper (`windows_helper`) that
  waits for the planner to close, renames the folder to `<folder> (before update)`, moves the new one in and opens it.
- Routes: GET `/api/updates` (progress), GET `/api/updates/check`, POST `/api/change/update-install`, `update-restart`.
- Releasing: raise `VERSION` in `planner/version.py` (year.month.day, `.2` for a second release that day), merge, then run
  Actions → "Publish a release" (`.github/workflows/release.yml`) with the notes. It builds the AppImage on GitHub with
  `packaging/fetch-linux-toolchain.sh` (standalone Python 3.12 and appimagetool, pinned by SHA-256; a toolchain already in
  `packaging/toolchain/` is kept), checks it with `packaging/linux_smoke_test.py`, builds and checks the Windows ZIP, and
  publishes both with `SHA256SUMS.txt`. Building a release is a rebuild: only when the teacher asks.
## Event types, school name and badge, app icon (11 December 2026, branch `event-types-icon`)

- Event types: `planner.EVENT_KINDS` are offered in the event form (School event, Assessment or test, Examinations,
  Tour or excursion, Camp, Sports, Cultural, Meeting, Parents' evening, Staff development, Fundraiser, Service or
  assembly, Closure) plus "Other (type your own)", which saves the teacher's wording (`event_kind`, up to 40 characters)
  and offers it again from then on. Only `CLOSED_EVENT_TYPES` (Closure, Holiday, Staff day) close the school
  (`event_closes`, `eventCloses` in app.js); Holiday and Staff day stay read-only. The Last day picker cannot go
  before the first day and follows it while the event is one day long.
- Year at a Glance marks any day with an event or assessment date with one dot (`has-entry`).
- School name and badge (`planner/branding.py`, table `main.school`): Settings → School name and badge
  (`#settings/school`), `/api/change/school` {name, badge: base64 | null}, picture served at `/school-badge`
  (PNG/JPEG/GIF/WebP only, no SVG, under 2 MB). Default name Wartburg Kirchdorf School; first-run setup asks for it.
  The badge replaces the app icon at the top of the sidebar and heads School-design printed timetables; it is in
  workspace backups (`school`). `seed['school']` / `seed['badge']` (version tag) are set from it at start.
- App icon: `planner/web/app-icon.svg` is the source; `packaging/make-icons.sh` writes `app-icon.png`,
  `wks-staff-planner.png` and `packaging/windows/planner.ico`. `crest.png` was removed from the app on 12 Dec (only the guide cover uses a copy).
- Linux taskbar: Chrome names an `--app` window from the address's host and path, and on Wayland as
  `chrome-<host>__<path>-<profile>`. `desktop.py` now opens `/open?key=…` (a stable path; `/open/<key>` still works),
  and `integration.refresh` writes the matching `StartupWMClass` (X11: `127.0.0.1__open`; Wayland:
  `chrome-127.0.0.1__open-<last used profile>`) into `~/.local/share/applications/wks-staff-planner.desktop`
  every time the planner opens, so a pinned taskbar icon lights up instead of a second generic icon appearing.
- Library lessons and ATP topics: `lesson_library.atp_topic` picks a lesson's ATP topic (the topic made from its library
  topic, one marked with that library topic, else the same term's ATP topic sharing most of the library topic's name).
  Used by "Choose library lesson" in the lesson editor (`prepare`) and by Fill from library (`library_plan`).
  "Choose library lesson" only asks before replacing when the editor already has something in it.
- One period, another subject (11 Dec): `swaps` records ('<date>:<slot>' → {from, code}) change that period's subject for
  one day; `Planner.template(..., day)` applies them (`apply_swaps`; `swapped_from` on the lesson), so the lesson's key
  becomes `<date>:<slot>:<new code>`. Changed only through `/api/change/swap-period` {date, slot, code, bring?}
  (`Planner.swap_period`; back to the timetable's subject removes the record). The old subject's plan is kept and shows
  in that week's unplaced list. `bring` moves a lesson into the period in the same step (reschedule replace). Front end:
  the Subject select in the lesson editor, Move lesson → Replace into another subject's period, and the Subject select in
  Choose library lesson (`changePeriodSubject` asks first).
- Excel copies (11 Dec, `planner/excel_folder.py`): `<data folder>/Planner files (Excel)/` holds, per year (2026 only when it
  has data), the Import/Export workbooks (ATP, POA, calendar, timetable, subjects, daily notes, Week A/B changes) and
  `Lesson plans/Term N - Week NN - <monday>.xlsx` for weeks with saved plans, plus `Lesson libraries/` (read-only layout)
  and `Read me.txt`. `Keeper.touch()` (called from `Handler.reply` after every successful POST, and at start) rewrites
  them 3 s after the last change in a background thread; unchanged files are not rewritten; a locked file (open in Excel)
  is skipped and listed on Settings → Data on this computer. The database stays the working store; learner registers
  are not written.
## Printing on A4 and library column widths (11 December 2026, branch `print-fit-library-widths`)

- Only named `@page` rules may set an orientation (`planner-portrait`, `planner-landscape`, `planner-weekly`); the
  default `@page` is A4 portrait. A bare `@page { size: landscape }` (the ATP Checklist had one) turns every print landscape.
  Screen pages printed straight from the browser follow `#main[data-page]`: My Week, Timetable, Subject Planner, ATP
  Checklists and Calendar print landscape, the rest portrait.
- Printed daily lesson plans: a long lesson continues on the next page (`.paper-lesson` may break; its heading and each
  note stay whole) instead of leaving most of a page empty.
- Check every print with Playwright `page.pdf({preferCSSPageSize: true})` in both looks (School and Flat).
- Library workbooks in "Planner files (Excel)/Lesson libraries": column widths a teacher saves in any of them are
  remembered in `<data folder>/library-column-widths.json` (newest changed workbook wins) and used for every library
  workbook (`excel_folder.library_widths`). Default widths (and the "Time" heading) are the ones James set on 11 Dec.


## Educators and the school timetable file (11 December 2026, branch `educators`)

- Settings → Educators (`#settings/educators`, `planner/web/educators.js`): the educator list (collection `educators`, id
  `list`, `{names}`), editable; renaming a name there renames it on every subject (`/api/change/educators` {names, renamed}).
  Each class subject may name its educators (activity field `educators`, up to six names); Subjects and classes has an
  Educator column (one name, or "More than one…"). Class timetables (screen, flat form, prints) show the names under
  the subject (`educators` on class-view pattern entries).
- School timetable file (`planner/school_timetable.py`; kind `wks-school-timetable`, version 1): made from the school's
  aSc Timetables "Class" and "Educator" PDF prints by `docs/school-timetable/build.py` (pdfplumber). It holds staff names,
  so it is NOT kept in this public repository; the teacher shares it with colleagues. Stored in collection
  `school_timetable` (id `current`); adding it merges its names into the educator list and never changes a timetable.
  "Fill in each subject's educators" (`fill-educators`) only sets the `educators` field.
- First-run setup can take the file: the new educator picks their name and `school-setup` adds their Grade 1-9 classes
  (CAPS subjects via `school.add_class`, plus PE for Grades 7-9 and any other school subject), ticks what they teach,
  names educators, and fills class grids and their own grid (Club, Homework, meetings by the school's abbreviation).
  A subject they teach in only some periods gets a second code `<class>-<short>-2` for their periods. `school-setup`
  refuses a workspace that already has classes. Grades 10-12 are left out: their classes split into streams and choice
  blocks, which one subject per class per period cannot hold.
- `grids.derive`: the same short code in two classes at once (isiZulu for 6A and 7A together) is one combined lesson,
  not a clash; My teaching timetable shows it once with the classes joined (`7A/6A`).

## Opens maximised, update notice on start (11 December 2026, release 2026.12.11.3)

- `desktop.open_browser` starts the app window with `--start-maximized` (Edge on Windows, Chrome/Chromium on Linux).
- `startupUpdateCheck` (settings.js), called at the end of `start()` in app.js, asks `/api/updates/check` once per start;
  if a newer release exists it shows `#update-bar` at the top ("See the update" opens `#settings/updates` with the result
  already shown; "Later" hides it until the planner is opened again, `sessionStorage` `staff-update-later`). No internet
  or no release: nothing is shown.

## School pack (11 December 2026, branch `school-pack`)

- One ZIP from the school (`planner/school_pack.py`, `planner/web/schoolpack.js`; kind `wks-school-pack`, optional
  manifest `school-pack.json`). Every file is recognised by its contents (`detect`): the school timetable file, ATP / POA /
  calendar workbooks (by sheet name), class lists (.xlsx/.csv, one per class named after it, or one with a Class column such
  as a D6+ export; headings matched by `register_column`), lesson libraries (.json, or a zip with library.json) and a badge.
  A hand-made zip works too. D6+ class list exports (title rows, then headings on row 7; sheet "GRADE 7 7A", title
  "GRADE 7/7A" / "CLASSROOM: 7A") are read as they are: only admission number, surname, preferred name, G, B/DATE and
  PARENT 1 / PARENT 2 with the MOBILE (else HOME/WORK TEL) and E-MAIL columns after each are kept; the learner's own
  e-mail, health and other columns are ignored. Several files for one class are joined (`merge_register`): a learner
  with the same admission number (else surname and names) only gets empty cells filled; saved details never change. Opened packs are kept in `<data folder>/school-packs/<sha256[:20]>.zip`.
- Settings → Add from a school pack (`#settings/pack`; also from first-run setup, which takes a .zip as well as the
  timetable file, and from the profile page): pick your name; only your files are shown and ticked (your classes and
  subjects from the timetable file and the workspace), "Show all available files" shows the rest. Preview
  (`pack-preview`) then Add (`pack-apply` with each file's receipt). Datasets go through `import_dataset` using each
  row's default (never overwrite); class lists add missing classes and learners and fill empty cells (one History entry);
  libraries through `library_store.review/install`; the timetable file through `school-timetable` (own timetable unchanged).
- Make a school pack (`#settings/admin`, also the hidden "School admin" sidebar tab): ticks for what this planner holds
  plus uploaded files; `pack-make` returns the zip. Grades 1-9 only, like the timetable file.
- Opening a pack copies all of it into `<data folder>/School pack/` and remembers it (`school-packs/current.json`);
  `pack-reopen` without an id gives that pack. Rows the teacher already has (with other details) are Skip unless the
  teacher picks Merge or Overwrite for that file on the preview (`choices` {path: action}).
- Profile → "You on the school timetable": choose your name; "Set up my classes and timetable" (`school-setup`, only
  with no classes yet) or "Choose my files from the school pack" (opens `#settings/pack` for that educator).

## Imports never overwrite by default; a copy first (12 December 2026)

- `import_review.Review`: a saved row that differs is suggested as Skip (was Merge); Merge/Overwrite only when chosen.
- `workspace.safety_backup`: before an import is applied (`/api/import/*/apply` and `run.BACKUP_FIRST` routes such as
  pack-apply, library-import-apply, library-fill-apply, library-add-apply, add-frameworks, school-setup), both years
  and the libraries are saved as `Before-import-<time>.wks.json` in the data folder (newest 10 kept); the reply carries
  `safety_backup` and the toast says so. Settings → Data on this computer lists the copies with "Go back to this copy"
  (`restore-workspace` {saved: name}, which itself saves a Before-restore copy).

## Curriculum library (12 December 2026)

- CAPS ATP and POA units live in the separate public repository `version.CURRICULUM` (serviledog/WKS-planner-curriculum):
  `index.json` (id, grade, phase, subject, codes, revision, sha256 per unit) and `units/<grade>-<subject>.json` in the
  `frameworks/caps.json` unit shape plus `revision`; `tools/build_index.py` there rebuilds the index. Grades 10-12 are
  in it too but the planner offers only the phases in `frameworks.PHASES`.
- `planner/curriculum.py` reads `https://raw.githubusercontent.com/<CURRICULUM>/main/`, checks each unit's SHA-256 and
  keeps units in `<data folder>/curriculum/units/` (the index in `curriculum/index.json` for offline use).
  `frameworks.data()` uses the downloaded units. Since 12 Dec nothing is bundled: `planner/frameworks/caps.json` moved to
  `tests/fixtures/caps.json`, which the framework, school pack and curriculum tests point `frameworks.DATA` at. A planner
  with no units yet shows a hint on Import/Export → CAPS starter frameworks and in the templates dialog.
  To change a unit, edit it in the curriculum repository, raise its `revision` and run `tools/build_index.py` there.
- A school pack may carry curriculum units (type `curriculum`, folder "Curriculum library"; "Make a school pack" can
  include every unit on this computer) for educators without internet; adding one copies it into the curriculum folder.
- Opening a class's framework offer (`/api/frameworks/offer`) first downloads that grade's missing units
  (`curriculum.ensure`; index at most hourly, no retry for ten minutes after a failure). Import/Export → CAPS starter
  frameworks → Curriculum library lists every unit (`GET /api/curriculum`) for download or newer revisions
  (`/api/change/curriculum-download` {ids}).
- Lesson library templates (`planner/library_templates.py`; Lesson Library → "Download templates", `/exports/library-templates.zip?id=7-MAT&id=…`):
  per subject a library skeleton made from the ATP unit (a module and section per topic, a requirement per topic with its
  content and ATP pages, no lessons; not importable until lessons are added), the ATP and POA workbooks and a prompt;
  plus the format rules, example and checker. Built from the curriculum units, so a corrected unit updates its template.

## Timetable by the clock, half-hour activities (12 December 2026)

- Edit timetable (`timeGrid` in timetable.js) and the School-look timetable (`schoolGrid` in look.js) lay periods on a grid
  of time tracks (the bells' common minute step): every hour lesson the same width, breaks narrow, all day rows the same
  height, and Friday has its own row of times above it. `data-grid-rows` is applied by the same observer as columns.
- Editor: "Place lessons: By the hour / By the half hour" (`timetableDraft.halves`); two half hours in a period show
  "Side by side" (default) or "Stacked" (`theme.halves`, also on the Theme page; used on screen and in prints).
- Half-hour activities (overlays) show in their own colour in the half hour they take (`overlay_slots` on pattern entries,
  `ttSplitOverlays`). Their `counts_towards`: a subject (Library → ENG), `KEEP` (Assembly: the lesson underneath keeps its
  time; new default for ASM) or empty (takes the lesson's time). A class subject may also have `counts_towards`
  ("Part of another subject": PE → LO); `grids.counts` and `placedHours` add its time to that subject too.
- The app window fills the screen once per start (`fillScreenOnce`, app mode only), because Chrome/Edge ignore
  `--start-maximized` when already running or when they remember the window size.

## Marks and moderation (13 December 2026)

- Marks and moderation tab (`#marks`, `planner/web/marks.js`; `planner/marks.py`): one record per Programme of Assessment
  task in collection `marks` (id `task:<assessment id>`) plus `settings` (school phone, e-mail, principal, minimums by
  class subject code). Changed only through `/api/change/marks` (`marks.save`, journalled, undoable); the generic change
  route refuses it. Learners come from the class list (key `n:<student no>`, else `p:surname|names`); marks are numbers
  per section (up to 10 sections) or `AB` (absent).
- Tabs: Details, Pre-moderation (16 questions), Mark sheet (arrow keys, paste from Excel), Results (CAPS 7 levels,
  rank with shared ties, bands, section averages, diagnostic text), Post-moderation (4-script sample spread over the
  rank order) and Letters (one per learner below the minimum; letter date is today unless one is typed).
  Minimums: Home Language 50%, every other subject 40% (CAPS), changeable per task or per subject.
- Exports (`planner/marks_export.py`): `/exports/marks.html|.pdf?task=&part=details|pre|sheet|rank|diagnostic|post|letters&learner=`.
  The PDF is printed by the computer's Chrome or Edge in headless mode (`WKS_PDF_BROWSER` overrides it; tests skip the
  PDF test without it); if none is found the page says to use Print → Save as PDF. The POA table links each task's
  Marks page and its printable pre-moderation form. There is deliberately NO Excel export of the marks workbook (James, 13 Dec:
  unless it can reproduce his formatted workbook exactly, only the pages are printed or saved as PDF). Every tab has a toolbar
  under the tab buttons (`marksToolbar`): print or save as PDF the tab's own page(s), or tick other pages. Pages show the school
  name and badge from Settings → School name and badge; adding a school pack sets the name from its manifest when the planner
  still has the built-in default name (`school_pack._adopt_school_name`), and its badge file sets the badge.
- No user guide chapter yet: the page's Help opens the Programme of Assessment section. E-mailing letters is not built.
- Educators and moderators (13 Dec, later): each class subject (activity) may name `moderator` and `dh_moderator` besides
  `educators`; all three are edited in one table on Settings → Educators and moderators (`#settings/educators`,
  `subjectStaffPanel` in educators.js; change `subject-staff` {subjects: {code: {educators, moderator, dh_moderator}}},
  `planner/subject_staff.py`), and renaming an educator renames them too. A marks record stores a name only when the task
  overrides the subject (`marks.staff_defaults`; a saved name equal to the subject's is stored empty), so tasks follow later
  changes. School pack type `staff`: an "Educators and moderators" workbook (sheet of that name; Class or "Grade 7", Subject
  code, Subject, Educator, Moderator, DH moderator), made by Make a school pack (this planner's subjects plus every class on the
  school timetable file) or downloaded from `/exports/educators-and-moderators.xlsx` to fill in. Adding it fills empty names
  only (a class row beats a grade row, name by name); Overwrite replaces.

## Resizable sidebar (13 December 2026)

- `#sidebar-resizer` (index.html, handler in app.js before `lastClassKey`) is a separator on the sidebar's edge: drag, arrow keys (Shift = bigger steps), double-click or Home to reset. Width 180-420 px, saved in localStorage `planner-sidebar-width`, applied as `--sidebar-width` on `<html>` (CSSOM, so the CSP is fine) and used by `.shell` only on screens 961 px and wider with the side navigation and not folded; dragging divides by the interface zoom.

## Data management (13 December 2026)

- Settings → Data management (`#settings/data`; `#settings/backup` opens the same page) replaces Backups and Data on this
  computer: save/restore a backup, automatic backups, copies in the data folder, the Information tree, folder, Excel copies, Start again.
- Automatic backups (`workspace.auto_backup`): `Auto-<time>.wks.json` is written when the planner stops (after `serve_forever`
  in run.py); how many to keep (default 5, 0 = off) and for how many days (0 = no limit) are in `<data folder>/backup-settings.json`
  (`/api/change/backup-settings`); only `Auto-` files are pruned.
- Information tree (`planner/data_manage.py`, GET `/api/data-tree`, `/api/change/data-manage` {add, show, hide, delete} of keys
  `<subject code>:atp|poa|plans` or `events|daily|classes|history`; in `BACKUP_FIRST`). Green tick: show (hidden → shown) or add from the
  CAPS starter data when none is saved (`framework_import.records`). Untick: hide, kept in `navigation` record `hidden` and left out of
  `public_state` topics and assessments only (lesson plans and the week views are not hidden). Red cross: delete saved records via
  `data_admin.remove`; the starter data can be added again. Marks records are not deleted by it. Front end: `dataPage` in staff.js (`dmSync`, `dmChanges`).

## Hubs, Today, the new look and Use on your phone (14 December 2026)

- Look (`planner/web/refresh.css`, loaded last): Atkinson Hyperlegible Next is bundled in `planner/web/fonts/` (OFL, `OFL.txt`)
  and is the "Default" font; the Wartburg palette is navy `#1c2b4b` / green `#2f6b4e`; amber `--now` marks what is happening now
  (current lesson "Now", this week in the Subject Planner, the step in progress on Today).
- Hubs (`planner/web/hubs.js`): the sidebar shows Today, My Week, Classes (`subject-planner`), Calendar and the workspace pages;
  the pages inside a hub are tabs in `#hub-bar` (My Week: Day/Week/Weekly plan/Timetable; Classes: Plan/Lesson library/ATP
  checklist/ATP/Assessments/Marks; Calendar: Month/Year at a Glance). `planner.HUB_PAGES` are hidden from a new sidebar; a sidebar
  saved before (no `layout: 2` on the `navigation` record) starts again from the new defaults once. A hub page that is not in the
  sidebar lights up its hub. `navNames` gives sidebar names that differ from the page title ("Classes").
- Today (`#today`, `todayPage`): the lesson now (or next) with its steps parsed from the lesson sequence (`lessonSteps`: lines
  starting "7 min — Name: …"), Mark as taught / Partly taught (`lesson-outcome`), the day's timeline, next lesson, dates, still to plan.
- The lesson editor opens as a right-hand panel on screens 1100 px and wider (CSS only, `dialog.lesson-editor:has(form[data-collection="plans"])`).
- Subject Planner: "Term N at a glance" ribbon (`spRibbon`) and one status `<select data-sp-status>` per period instead of buttons.
- Use on your phone (`planner/phone.py`, `planner/qr.py`; Settings → Use on your phone, `#settings/phone`; GET `/api/phone`,
  POST `/api/change/phone` {enabled | new_key}): a second `PhoneServer` on `0.0.0.0:8766` (else a free port; saved in
  `<data folder>/phone.json`, key in `phone.key`) shares the planner's stores. It accepts only an IPv4 Host header, signs a phone in
  with `/open?key=<phone key>` (shown as a QR code), and answers only `phone.PHONE_GET` / `PHONE_POST` plus the static files: no
  class lists, exports, history or settings. The front end sees a non-localhost address as `phoneMode`: Today only, plans open
  read-only (`showPhonePlan`). It is restarted at start if left on, and stopped when the planner closes.
