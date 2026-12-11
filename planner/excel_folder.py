"""Readable Excel copies of the planner's data, kept up to date in "<data folder>/Planner files (Excel)".

The planner keeps working from its database (undo, history and safety checks). These workbooks are copies in the
same layout as Import/Export, so a teacher can read, print or edit one and bring it back in with Import/Export,
which shows a review first. Learner registers are not written here. A file that is open in Excel is skipped and
written again after the next change."""
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path
import json, os, re, tempfile, threading, time, traceback, zipfile
from xml.etree import ElementTree

from dataset_io import dataset_workbook
from excel import DETAIL, HEADER, SUBTITLE, TITLE, Sheet, workbook_bytes
from plan_io import lesson_template, week_lessons
import library_store

FOLDER = 'Planner files (Excel)'
DATASETS = (('atp', 'ATP - Annual Teaching Plans.xlsx'), ('assessments', 'POA - Programme of Assessment.xlsx'),
            ('calendar', 'School calendar.xlsx'), ('timetable', 'Timetable.xlsx'),
            ('activities', 'Subjects and classes.xlsx'), ('daily-notes', 'Daily notes.xlsx'),
            ('rotation', 'Week A and B changes.xlsx'))
WEEK_FILE = re.compile(r'Term \d - Week \d\d - \d{4}-\d\d-\d\d\.xlsx')
README = """Planner files (Excel)

The planner keeps these workbooks up to date by itself, a few seconds after each change.
They are copies: the planner itself keeps working from its own file in the folder above.

To change something from Excel:
  1. Copy the workbook somewhere else (for example Documents) and edit the copy.
  2. In the planner, open Import/Export, choose the matching kind of data and import your copy.
  3. Check the review, then apply it. Every import can be undone with History / undo.

Edits made directly in this folder are replaced at the next change in the planner.

What is here, for each school year:
  ATP - Annual Teaching Plans, POA - Programme of Assessment, School calendar, Timetable,
  Subjects and classes, Daily notes, Week A and B changes, and Lesson plans (one workbook per teaching week).
Lesson libraries: one workbook per imported library, to read and print. Change library lessons in the
Lesson Library tab; library files themselves are imported as they come. Column widths you change in one
library workbook (save it in Excel format) are kept and used for every library workbook.

Learner registers are not written here, to keep learner and parent details in one place.
"""


def folder(server):
    return Path(server.store.path).resolve().parent / FOLDER


def _write(path, data, skipped):
    """Write only when the content changed, through a temporary file so a reader never sees half a workbook."""
    try:
        if path.exists() and path.read_bytes() == data:
            return
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix='.saving-', delete=False) as handle:
            handle.write(data)
            temporary = Path(handle.name)
        try:
            os.replace(temporary, path)
        finally:
            if temporary.exists():
                temporary.unlink()
    except OSError:
        skipped.append(path.name)  # Usually open in Excel on Windows; written after the next change.


def _year_has_data(planner):
    return any(planner.data[name] for name in ('plans', 'topics', 'assessments', 'daily'))


def lesson_weeks(planner):
    """(file name, week workbook) for every teaching week with at least one saved lesson plan."""
    for term in planner.seed['terms']:
        monday = date.fromisoformat(term['start'])
        monday -= timedelta(days=monday.weekday())
        while monday.isoformat() <= term['end']:
            day = max(monday.isoformat(), term['start'])
            week = planner.week(day)
            if any(entry.get('plan') for entry in week_lessons(week)):
                data, _ = lesson_template(planner, day, current=True)
                yield f"Term {term['number']} - Week {week.get('week_number') or 0:02} - {week['monday']}.xlsx", data
            monday += timedelta(days=7)


def _text(value):
    if isinstance(value, list):
        return '\n'.join(_text(item) for item in value)
    if isinstance(value, dict):
        if 'instructions' in value:
            return f"{value.get('minutes', '')} min · {value.get('title', '')}: {value['instructions']}"
        if 'assignment' in value:
            return f"Activity {value.get('number', '')} (p. {value.get('printed_page', '')}): {value.get('assignment', '')}"
        return ', '.join(f'{k}: {v}' for k, v in value.items() if not isinstance(v, (list, dict)))
    return '' if value is None else str(value)


# Widths as the teacher set them in the Grade 7 Technology library workbook (11 Dec 2026), to fit a screen.
LIBRARY_COLUMNS = (('term', 'Term', 6.69), ('topic', 'Topic', 10.94), ('sub_topic', 'Sub-topic', 14.75),
                   ('order', 'Lesson', 6.82), ('title', 'Lesson title', 15.2), ('estimated_minutes', 'Time', 6.82),
                   ('content_points', 'Content', 21.95), ('objectives', 'Objectives', 18.43), ('stages', 'Lesson sequence', 60),
                   ('activities', 'Activities', 15.78), ('textbook_activities', 'Textbook activities', 17.41),
                   ('assessment', 'Assessment', 36), ('differentiation', 'Differentiation', 16.81), ('homework', 'Homework', 15.93),
                   ('resources', 'Resources', 16.96), ('safety', 'Safety', 10.79), ('teacher_note', 'Teacher note', 17.69),
                   ('id', 'Lesson ID', 14.75))


DEFAULT_LIBRARY_WIDTHS = [width for *_, width in LIBRARY_COLUMNS]
LIBRARY_WIDTHS_FILE = 'library-column-widths.json'
_MAIN = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'


def workbook_widths(path):
    """The column widths of a library workbook's first sheet, one per library column, or None if unreadable."""
    try:
        with zipfile.ZipFile(path) as book:
            names = sorted(n for n in book.namelist() if re.fullmatch(r'xl/worksheets/sheet\d+\.xml', n))
            if not names:
                return None
            root = ElementTree.fromstring(book.read('xl/worksheets/sheet1.xml' if 'xl/worksheets/sheet1.xml' in names else names[0]))
    except (OSError, zipfile.BadZipFile, ElementTree.ParseError, KeyError):
        return None
    widths = list(DEFAULT_LIBRARY_WIDTHS)
    for col in root.iter(_MAIN + 'col'):
        try:
            first, last, width = int(col.get('min')), int(col.get('max')), float(col.get('width'))
        except (TypeError, ValueError):
            continue
        for index in range(max(first, 1), min(last, len(widths)) + 1):
            if 0 < width <= 255:
                widths[index - 1] = round(width, 2)
    return widths


def library_widths(root, data_folder):
    """Column widths for library workbooks: the teacher's, if they changed them in any library workbook.
    The most recently saved workbook whose widths differ from the remembered ones wins and is remembered."""
    store = Path(data_folder) / LIBRARY_WIDTHS_FILE
    try:
        saved = json.loads(store.read_text(encoding='utf-8'))
        widths = [float(w) for w in saved['widths']][:len(DEFAULT_LIBRARY_WIDTHS)]
        widths += DEFAULT_LIBRARY_WIDTHS[len(widths):]
    except (OSError, ValueError, KeyError, TypeError):
        widths = list(DEFAULT_LIBRARY_WIDTHS)
    try:
        remembered = store.stat().st_mtime
    except OSError:
        remembered = 0
    changed = []
    for path in root.glob('*.xlsx'):
        try:
            saved_at = path.stat().st_mtime
        except OSError:
            continue
        found = saved_at > remembered and workbook_widths(path)
        if found and found != widths:
            changed.append((saved_at, found))
    if changed:
        widths = max(changed, key=lambda item: item[0])[1]
        try:
            store.write_text(json.dumps({'widths': widths}), encoding='utf-8')
        except OSError:
            pass
    return widths


def library_workbook(doc, widths=None):
    sheet = Sheet('Lessons', list(widths or DEFAULT_LIBRARY_WIDTHS), orientation='landscape', freeze_rows=4)
    sheet.bar(1, 1, 8, doc.get('title') or doc['id'], TITLE)
    sheet.bar(2, 1, 8, f"{doc['id']} · revision {doc.get('revision', '')} · {len(doc.get('lessons', []))} lessons", SUBTITLE)
    sheet.bar(3, 1, 8, 'A copy to read and print. Change library lessons in the Lesson Library tab.', SUBTITLE)
    for col, (_, label, _) in enumerate(LIBRARY_COLUMNS, 1):
        sheet.put(4, col, label, HEADER)
    modules = {m['id']: m for m in doc.get('modules', [])}
    sections = {s['id']: s for m in modules.values() for s in m.get('sections', [])}
    for row, lesson in enumerate(doc.get('lessons', []), 5):
        values = {**lesson, 'topic': modules.get(lesson.get('module_id'), {}).get('title', ''),
                  'sub_topic': sections.get(lesson.get('section_id'), {}).get('title', '')}
        for col, (key, _, _) in enumerate(LIBRARY_COLUMNS, 1):
            sheet.put(row, col, _text(values.get(key)), DETAIL)
    return workbook_bytes([sheet])


def safe_name(text):
    return re.sub(r'[\\/:*?"<>|\x00-\x1f]', '-', text).strip(' .') or 'Library'


def write_all(server):
    """Bring every workbook up to date. Returns the names of files that could not be written."""
    root = folder(server)
    root.mkdir(parents=True, exist_ok=True)
    skipped = []
    _write(root / 'Read me.txt', README.replace('\n', os.linesep).encode('utf-8'), skipped)
    for store in (server.previous, server.store):
        planner = store.snapshot()
        if store is server.previous and not _year_has_data(planner):
            continue
        year = root / str(planner.year)
        weeks = year / 'Lesson plans'
        weeks.mkdir(parents=True, exist_ok=True)
        for kind, name in DATASETS:
            data, _ = dataset_workbook(planner, kind, True, planner.seed['default_date'])
            _write(year / name, data, skipped)
        current = set()
        for name, data in lesson_weeks(planner):
            current.add(name)
            _write(weeks / name, data, skipped)
        for old in weeks.iterdir():
            if WEEK_FILE.fullmatch(old.name) and old.name not in current:
                try:
                    old.unlink()
                except OSError:
                    skipped.append(old.name)
    libraries = root / 'Lesson libraries'
    libraries.mkdir(exist_ok=True)
    wanted = set()
    widths = library_widths(libraries, root.parent)
    for doc in library_store.export():
        name = safe_name(f"{doc.get('title') or doc['id']} ({doc['id']}).xlsx")
        wanted.add(name)
        _write(libraries / name, library_workbook(doc, widths), skipped)
    for old in libraries.glob('*.xlsx'):
        if old.name not in wanted:
            try:
                old.unlink()
            except OSError:
                skipped.append(old.name)
    return skipped


class Keeper:
    """Writes the folder a few seconds after the last change, one run at a time, away from the request."""
    DELAY = 3.0

    def __init__(self, server):
        self.server, self.lock, self.due, self.thread = server, threading.Lock(), 0.0, None
        self.updated, self.skipped = None, []

    def touch(self):
        with self.lock:
            self.due = time.monotonic() + self.DELAY
            if self.thread is None:
                self.thread = threading.Thread(target=self._run, daemon=True)
                self.thread.start()

    def _run(self):
        while True:
            with self.lock:
                wait = self.due - time.monotonic()
                if wait <= 0:
                    self.due = 0.0
            if wait > 0:
                time.sleep(min(wait, 1.0))
                continue
            try:
                self.skipped = write_all(self.server)
                self.updated = time.time()
            except Exception:  # A copy must never stop the planner.
                traceback.print_exc()
            with self.lock:
                if not self.due:
                    self.thread = None
                    return

    def status(self):
        return {'folder': str(folder(self.server)), 'updated': self.updated, 'skipped': self.skipped}
