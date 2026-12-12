"""Excel template, preview and transactional import for scheduled lessons."""

from contextlib import closing
from datetime import date, timedelta
from io import BytesIO
import posixpath
import re
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

from excel import DETAIL, FIXED, HEADER, MAIN, OFFICE_REL, PACKAGE_REL, SUBTITLE, SUMMARY, TITLE, Sheet, workbook_bytes
from forms import FIELDS
from import_review import Review, supplied_values
from planner import PLAN_STATUS, WEEKLY_FIELDS, Planner, iso_date

DATA_SHEET = 'Lesson Plans'
MAX_UPLOAD_BYTES = 5_000_000
MAX_UNPACKED_BYTES = 40_000_000
META = (('date', 'Date'), ('start', 'Start'), ('end', 'End'),
        ('name', 'Subject'), ('group', 'Class'), ('id', 'Lesson ID'))
INPUTS = [('title', 'Lesson title', 140), ('topic', 'ATP topic ID', 100), ('status', 'Status', 200)]
INPUTS += [(key, label, 3000) for key, _, label in FIELDS]
INPUTS += [(key, f'Weekly {label.lower()}', limit) for key, label, limit in WEEKLY_FIELDS]
Q = f'{{{MAIN}}}'


def week_lessons(week):
    return [entry for day in week['days'] if not day['closed']
            for entry in day['items'] if entry['kind'] == 'lesson']


def lesson_template(planner, selected_date, current=False):
    week = planner.week(selected_date)
    columns = [label for _, label in META] + [label for _, label, _ in INPUTS]
    widths = [14, 10, 10, 26, 15, 29, 29, 20, 16] + [32] * (len(columns) - 9)
    sheet = Sheet(DATA_SHEET, widths, freeze_rows=4)
    sheet.bar(1, 1, 7, 'Lesson Plans' if current else 'Lesson Plan Import Template', TITLE)
    sheet.heights[1] = 29
    sheet.put(2, 1, 'Selected date', SUBTITLE)
    sheet.put(2, 2, selected_date, SUBTITLE)
    sheet.bar(2, 3, 7, f"Week {week['rotation']} · {week['monday']}", SUBTITLE)
    sheet.heights[2] = 23
    sheet.bar(3, 1, 12, 'Edit the white cells and keep the grey schedule columns and headers. '
              'Blank cells keep saved values. [clear] empties an optional field.', SUMMARY)
    sheet.heights[3] = 28
    for index, label in enumerate(columns, 1):
        sheet.put(4, index, label, FIXED if index <= len(META) else HEADER)
    sheet.heights[4] = 31
    lessons = week_lessons(week)
    for row, entry in enumerate(lessons, 5):
        sheet.heights[row] = 46
        for col, (key, _) in enumerate(META, 1):
            sheet.put(row, col, entry[key], FIXED)
        plan = (entry['plan'] or {}) if current else {}
        for col, (key, _, _) in enumerate(INPUTS, len(META) + 1):
            sheet.put(row, col, plan.get(key, ''), DETAIL)
    reference = Sheet('ATP Topics', [22, 33, 12, 48, 25], freeze_rows=1)
    for col, label in enumerate(('ATP topic ID', 'Subject', 'Term', 'Topic', 'Suggested pacing'), 1):
        reference.put(1, col, label, HEADER)
    visible_codes = {entry['code'] for entry in lessons}
    for row, topic in enumerate((item for item in planner.data['topics'].values()
                                 if item['code'] in visible_codes), 2):
        values = [topic['id'], planner.subjects[topic['code']]['name'], topic['term'],
                  topic['title'], topic['pacing']]
        for col, value in enumerate(values, 1):
            reference.put(row, col, value, DETAIL)
    name = 'Lesson-Plans' if current else 'Lesson-Plan-Template'
    return workbook_bytes([sheet, reference]), f"{name}-{week['monday']}.xlsx"


def worksheet_records(blob, sheet_name=DATA_SHEET, max_rows=150):
    if not blob or len(blob) > MAX_UPLOAD_BYTES:
        raise ValueError('Choose an Excel workbook of 5 MB or less.')
    try:
        with ZipFile(BytesIO(blob)) as archive:
            files = archive.infolist()
            if len(files) > 128 or sum(info.file_size for info in files) > MAX_UNPACKED_BYTES:
                raise ValueError('This workbook is too large. Import the rows in smaller batches.')
            if len({info.filename for info in files}) != len(files):
                raise ValueError('This workbook contains duplicate file entries.')
            book = ET.fromstring(archive.read('xl/workbook.xml'))
            sheet = next((item for item in book.findall(f'{Q}sheets/{Q}sheet')
                          if item.attrib.get('name') == sheet_name), None)
            if sheet is None:
                raise ValueError(f'Choose the workbook for {sheet_name} and keep its worksheet name.')
            identifier = sheet.attrib[f'{{{OFFICE_REL}}}id']
            relations = ET.fromstring(archive.read('xl/_rels/workbook.xml.rels'))
            target = next((item.attrib['Target'] for item in relations.findall(f'{{{PACKAGE_REL}}}Relationship')
                           if item.attrib.get('Id') == identifier
                           and item.attrib.get('TargetMode') != 'External'
                           and item.attrib.get('Type', '').endswith('/worksheet')), '')
            path = posixpath.normpath(target.lstrip('/') if target.startswith('/') else 'xl/' + target)
            if not path.startswith('xl/worksheets/') or not path.endswith('.xml'):
                raise ValueError('The planning worksheet is missing or invalid.')
            document = ET.fromstring(archive.read(path))
            texts = []
            if 'xl/sharedStrings.xml' in archive.namelist():
                shared = ET.fromstring(archive.read('xl/sharedStrings.xml'))
                texts = [''.join(node.text or '' for node in item.iter(f'{Q}t'))
                         for item in shared.findall(f'{Q}si')]
    except (BadZipFile, ET.ParseError, KeyError, NotImplementedError, RuntimeError, OSError, UnicodeError) as exc:
        raise ValueError('Open the downloaded template and save it as an Excel .xlsx workbook.') from exc

    rows = {}
    for row in document.findall(f'{Q}sheetData/{Q}row'):
        number = int(row.attrib.get('r', 0))
        if not 1 <= number <= max_rows or number in rows:
            raise ValueError(f'Use intact row numbers and at most {max_rows - 4} data rows per workbook.')
        content = {}
        for cell in row.findall(f'{Q}c'):
            position = re.fullmatch(r'([A-Z]{1,3})[0-9]+', cell.attrib.get('r', ''))
            if position is None:
                continue
            key = position[1]
            if cell.find(f'{Q}f') is not None:
                content[key] = None
                continue
            xtype = cell.attrib.get('t', '')
            value = cell.findtext(f'{Q}v', '')
            if xtype == 's':
                try:
                    position = int(value)
                    if not 0 <= position < len(texts):
                        raise IndexError()
                    value = texts[position]
                except (IndexError, ValueError) as exc:
                    raise ValueError('The workbook contains unreadable text cells.') from exc
            elif xtype == 'inlineStr':
                value = ''.join(node.text or '' for node in cell.iter(f'{Q}t'))
            elif xtype == 'e':
                value = None
            content[key] = value.strip() if isinstance(value, str) else value
        rows[number] = content
    return rows


def label_date(value, year):
    try:
        return iso_date(value, year)
    except ValueError:
        if value and value.isascii() and value.isdecimal() and len(value) <= 6:
            return iso_date((date(1899, 12, 30) + timedelta(days=int(value))).isoformat(), year)
        raise ValueError('Keep the selected date and dates from the template.') from None


def label_time(value):
    if re.fullmatch(r'(?:[01]?\d|2[0-3]):[0-5]\d(?::00)?', value):
        hour, minute, *_ = value.split(':')
        return f'{int(hour):02}:{minute}'
    if re.fullmatch(r'0?\.\d{1,20}', value):
        minute = round(float(value) * 1440)
        return f'{minute // 60:02}:{minute % 60:02}'
    return value


def prepare_import(planner, rows, review):
    selected_date = label_date(rows.get(2, {}).get('B'), planner.year)
    week = planner.week(selected_date)
    by_id = {entry['id']: entry for entry in week_lessons(week)}
    headers = rows.get(4, {})
    positions = {value: col for col, value in headers.items() if value}
    # Workbooks issued before the exercises field can still be imported.
    inputs = [entry for entry in INPUTS if entry[0] != 'exercises' or entry[1] in positions]
    required = [label for _, label in META] + [label for _, label, _ in inputs]
    if any(label not in positions or list(headers.values()).count(label) != 1 for label in required):
        raise ValueError('Keep the template column names in row 4.')
    seen, updates, errors = {}, [], []
    columns = [(key, label) for key, label, _ in inputs]
    for number, data in sorted(rows.items()):
        if number <= 4:
            continue
        fields = {label: data.get(positions[label], '') for label in required}
        if not any(fields[label] for _, label, _ in inputs) and all(value is not None for value in fields.values()):
            continue
        try:
            if any(value is None for value in fields.values()):
                raise ValueError('Replace formulas or error cells with plain text.')
            key = fields['Lesson ID']
            actual = by_id.get(key)
            if not actual:
                raise ValueError('The lesson is no longer scheduled in this week. Download a fresh template.')
            if key in seen:
                review.skip(number, actual['name'], f'Already represented by Excel row {seen[key]}.')
                continue
            seen[key] = number
            fields['Date'] = label_date(fields['Date'], planner.year)
            for label in ('Start', 'End'):
                fields[label] = label_time(fields[label])
            # The Lesson ID already names the subject; subject and class names may be worded differently
            # (a renamed subject, or a workbook from before starting again), so only the date and times must match.
            if any(fields[label] != actual[name] for name, label in META if name not in ('name', 'group')):
                raise ValueError('The date, time, subject or class has changed. Keep the grey schedule cells or use a fresh template.')
            changes = {}
            for name, label, limit in inputs:
                value = fields[label]
                if len(value) > limit:
                    raise ValueError(f'{label} exceeds {limit} characters.')
                if value:
                    changes[name] = '' if value.casefold() == '[clear]' else value
            if 'status' in changes:
                changes['status'] = next((option for option in PLAN_STATUS if option.casefold() == changes['status'].casefold()),
                                         changes['status'])
            before = planner.data['plans'].get(key, {})
            draft = {'status': 'Planned', **before, 'id': key}
            overwrite, _ = planner.validate_change('plans', {**draft, **changes})
            merge = (planner.validate_change('plans', {**draft, **supplied_values(before, changes, 'Merge')})[0]
                     if before else None)
            selected = review.row(number, overwrite['title'] or actual['name'], before, overwrite, merge, columns,
                                  date=actual['date'], time=actual['start'], subject=actual['name'], group=actual['group'],
                                  slot=key)
            term = planner.term(actual['date'])
            if term and not before and review.decisions is None and selected == 'Add':
                end = date.fromisoformat(term['end'])
                if actual['date'] >= (end - timedelta(days=end.weekday())).isoformat():
                    selected = 'Skip'
                    review.rows[-1].update(default='Skip', action='Skip', changed=False, detail=f"{actual['date']} · {actual['name']} · {actual['group']} · Final week kept open. Choose Add to include this lesson.")
            if selected != 'Skip':
                proposal = merge if selected == 'Merge' else overwrite
                if proposal != before:
                    updates.append(proposal)
        except ValueError as exc:
            errors.append(f'Row {number}: {exc}')
    return selected_date, updates, errors


def import_lesson_plans(store, blob, confirmation=None, decisions=None):
    rows = worksheet_records(blob)
    with closing(store.connect()) as conn, conn:
        if confirmation is not None:
            conn.execute('BEGIN IMMEDIATE')
        planner = Planner(store.seed, store.read(conn))
        review = Review(decisions)
        selected, edits, errors = prepare_import(planner, rows, review)
        receipt = review.confirm(blob, ['lesson-plans', selected], confirmation, errors)
        if confirmation is not None:
            with store.journal(conn,'Import lesson plans'):
                for plan in edits:
                    store.put(conn, 'plans', plan)
        return {'date': selected, 'changes': review.rows, 'errors': errors, 'receipt': receipt,
                'unchanged': review.unchanged, 'applied': len(edits)}
