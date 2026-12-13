"""Educators and moderators per class subject, kept in one place.

Each class subject (an `activities` record) may name its educators (up to six), one moderator and one DH
moderator. They are set on Settings → Educators and moderators, and the Marks and moderation page uses them
for every task of that subject unless a task names someone else.

A school can hand them out in the school pack as an "Educators and moderators" workbook: one row per class
(or grade) and subject. Adding it fills in empty names only, unless the teacher chooses to replace them.
"""
import school
import school_timetable as st
from excel import DETAIL, HEADER, SUBTITLE, TITLE, Sheet, workbook_bytes
from plan_io import worksheet_records

SHEET = 'Educators and moderators'
COLUMNS = ('Class', 'Subject code', 'Subject', 'Educator', 'Moderator', 'DH moderator')
HEAD_ROW = 4
MAX_ROWS = 2000
FIELDS = ('moderator', 'dh_moderator')


def canonical(short):
    import school_pack
    return school_pack.canonical(short)


def short_of(activity):
    return canonical(activity.get('short_code') or activity['code'].split('-')[-1])


def class_subjects(planner):
    """The class subjects of this workspace, in class then timetable order."""
    items = [a for a in planner.subjects.values() if a.get('grid') == 'Class' and a.get('group')]
    return sorted(items, key=lambda a: (st.class_order(a['group']) if a['group'] else (99, ''), a['group'], a.get('name', '')))


def name(value, label='each name'):
    text = ' '.join(str(value or '').split())
    if len(text) > st.MAX_NAME:
        raise ValueError(f'Keep {label} under {st.MAX_NAME} characters.')
    return text


def staff_of(activity):
    """Educator(s), moderator and DH moderator of a class subject."""
    return {'educators': list(activity.get('educators') or []), 'moderator': activity.get('moderator', ''),
            'dh_moderator': activity.get('dh_moderator', '')}


def check(value):
    """{code: {educators, moderator, dh_moderator}} from the settings page or a school pack."""
    if not isinstance(value, dict) or len(value) > 500:
        raise ValueError('Reload the page and try again.')
    clean = {}
    for code, item in value.items():
        if not isinstance(code, str) or not isinstance(item, dict):
            raise ValueError('Reload the page and try again.')
        entry = {}
        if 'educators' in item:
            entry['educators'] = st.check_subject_educators(item['educators'])
        for field in FIELDS:
            if field in item:
                entry[field] = name(item[field], 'the moderator names' if field == 'moderator' else 'the DH moderator names')
        clean[code.upper()] = entry
    return clean


def records(planner, value):
    """Activity records changed by a check()ed value, and the new names for the educator list."""
    changed, names = [], []
    for code, entry in value.items():
        item = planner.subjects.get(code)
        if not item:
            raise ValueError(f'{code} is no longer one of your subjects. Reload the page.')
        updated = {**item, 'id': code}
        for field, new in entry.items():
            if new:
                updated[field] = new
            else:
                updated.pop(field, None)
        names += entry.get('educators', []) + [entry.get(f) for f in FIELDS if entry.get(f)]
        if updated != {**item, 'id': code}:
            changed.append(updated)
    return changed, names


# ---- the workbook -------------------------------------------------------------------------------------------

def rows_for(planner):
    """Rows for the workbook: this planner's class subjects, then the school timetable's other classes."""
    rows, seen = [], set()
    for item in class_subjects(planner):
        key = (item['group'], short_of(item))
        if key in seen:
            continue
        seen.add(key)
        staff = staff_of(item)
        rows.append([item['group'], key[1], item.get('name', ''), ', '.join(staff['educators']),
                     staff['moderator'], staff['dh_moderator']])
    doc = planner.data['school_timetable'].get('current')
    if doc:
        for group in sorted(doc['classes'], key=st.class_order):
            if not st.supported(group):
                continue
            for short, names in sorted(st.class_educators(doc, group).items()):
                key = (group, canonical(short))
                if key in seen:
                    continue
                seen.add(key)
                rows.append([group, key[1], subject_name(group, key[1]), ', '.join(names), '', ''])
    return rows


def subject_name(group, short):
    grade = school.grade_of(group)
    return next((n for code, n, _ in school.subjects_for(grade) if code == short), '') if grade else ''


def workbook(planner, school_name=''):
    sheet = Sheet(SHEET, [10, 14, 34, 30, 26, 26], freeze_rows=HEAD_ROW)
    sheet.bar(1, 1, len(COLUMNS), f'{school_name} educators and moderators'.strip(), TITLE)
    sheet.bar(2, 1, len(COLUMNS), 'One row per class and subject. Class may also be a grade, such as Grade 7, for every '
              'class of that grade. Separate more than one educator with commas.', SUBTITLE)
    for col, label in enumerate(COLUMNS, 1):
        sheet.put(HEAD_ROW, col, label, HEADER)
    for row, values in enumerate(rows_for(planner), HEAD_ROW + 1):
        for col, value in enumerate(values, 1):
            sheet.put(row, col, value, DETAIL)
    return workbook_bytes([sheet])


def read(blob):
    """Rows of an Educators and moderators workbook: class (or grade), subject code and the names."""
    table = worksheet_records(blob, SHEET, max_rows=MAX_ROWS + HEAD_ROW + 4)
    header = next(((n, r) for n, r in sorted(table.items()) if 'Subject code' in r.values()), None)
    if not header:
        raise ValueError(f'The {SHEET} worksheet needs a Subject code heading.')
    columns = {label: key for key, label in header[1].items() if label in COLUMNS}
    if 'Class' not in columns:
        raise ValueError(f'The {SHEET} worksheet needs a Class heading.')
    found = []
    for number, row in sorted(table.items()):
        if number <= header[0]:
            continue
        cell = lambda label: ' '.join(str(row.get(columns.get(label), '') or '').split())
        group, short = cell('Class').upper(), cell('Subject code')
        if not group or not short:
            continue
        educators = [n.strip() for n in cell('Educator').split(',') if n.strip()]
        found.append({'row': number, 'class': group.replace('GRADE', '').strip() if group.startswith('GRADE') else group,
                      'grade_only': group.startswith('GRADE'), 'short': canonical(short),
                      'educators': educators[:6], 'moderator': name(cell('Moderator')),
                      'dh_moderator': name(cell('DH moderator'))})
    return found


def _matches(row, item):
    if row['short'] != short_of(item):
        return False
    if row['grade_only']:
        return school.grade_of(item['group']) == row['class']
    return item['group'].upper() == row['class']


def plan(planner, rows, replace=False):
    """{code: changes} for this planner's class subjects. Saved names are kept unless replace is true."""
    changes = {}
    for item in class_subjects(planner):
        # A row for the class wins over a row for the whole grade, name by name.
        found = [r for r in rows if not r['grade_only'] and _matches(r, item)] + \
            [r for r in rows if r['grade_only'] and _matches(r, item)]
        if not found:
            continue
        row = {field: next((r[field] for r in found if r[field]), []) if field == 'educators' else
               next((r[field] for r in found if r[field]), '') for field in ('educators',) + FIELDS}
        saved, entry = staff_of(item), {}
        if row['educators'] and (replace or not saved['educators']) and row['educators'] != saved['educators']:
            entry['educators'] = st.check_subject_educators(row['educators'])
        for field in FIELDS:
            if row[field] and (replace or not saved[field]) and row[field] != saved[field]:
                entry[field] = row[field]
        if entry:
            changes[item['code']] = entry
    return changes
