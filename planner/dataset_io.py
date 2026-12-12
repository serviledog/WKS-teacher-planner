"""Separate Excel data workbooks and atomic imports for the planner."""

from contextlib import closing
from copy import deepcopy
from dataclasses import dataclass
from hashlib import sha256
import re
from unicodedata import normalize
from uuid import NAMESPACE_URL, uuid5

from excel import DETAIL, FIXED, HEADER, SUBTITLE, SUMMARY, TITLE, Sheet, workbook_bytes
from forms import DAYS, time_range
from import_review import Review, supplied_values
from plan_io import import_lesson_plans, label_date, lesson_template, worksheet_records
import school
from planner import ASSESSMENT_PROGRAMME_FIELDS, ASSESSMENT_STATUS, DAY_COMMITMENTS, EVENT_AUDIENCES, EVENT_TYPES, PUBLISHED_EVENT_TYPES, event_kind, LANGUAGE_FIELDS, TOPIC_FIELDS, Planner

CLEAR = '[clear]'


@dataclass(frozen=True)
class Dataset:
    label: str
    sheet: str
    collection: str
    description: str
    columns: tuple


DATASETS = {
    'atp': Dataset('Annual Teaching Plans', 'ATP Topics', 'topics',
                   'Topics, pacing, CAPS content, resources, assessments and source references.',
                   (('id', 'Record ID'), ('code', 'Subject code'), ('term', 'Term'),
                    ('title', 'Topic title'), ('pacing', 'Week or pacing'))
                   + tuple((key, label) for key, label, _ in TOPIC_FIELDS)),
    'lesson-plans': Dataset('Lesson Plans', 'Lesson Plans', 'plans',
                            'Full lesson plans and weekly print summaries for the selected week.', ()),
    'assessments': Dataset('Assessments', 'Assessments', 'assessments',
                           'Assessment tasks, marks, date windows and moderation deadlines.',
                           (('id', 'Record ID'), ('title', 'Assessment title'), ('code', 'Subject code'),
                            ('term', 'Term'), ('kind', 'Task type'), ('marks', 'Maximum marks'),
                            ('start', 'Window start'), ('end', 'Window end'), ('pre', 'Pre-moderation'),
                            ('post', 'Post-moderation'), ('status', 'Status'), ('notes', 'Notes'),
                            ('planning', 'Add to planner'), ('lesson', 'Scheduled lesson ID'))
                           + tuple((key, label) for key, label, _ in ASSESSMENT_PROGRAMME_FIELDS)),
    'calendar': Dataset('School Calendar', 'School Events', 'events',
                        'School events and closures, with the published dates and terms for reference.',
                        (('id', 'Record ID'), ('date', 'Date'), ('end', 'Last day'), ('title', 'Event name'), ('kind', 'Event type'),
                         ('notes', 'Notes'), ('audience', 'Calendar audience'))),
    'daily-notes': Dataset('Daily Notes', 'Daily Notes', 'daily',
                           'Duties, sport, meetings, reminders and reflections, with one row per date.',
                           (('id', 'Date'), ('focus', 'Focus'), ('priorities', 'Priorities'),
                            ('admin', 'Administration and reminders'), ('reflection', 'Reflection'), ('next_week', 'Notes for next week'),
                            *((key, label) for key, label, _ in DAY_COMMITMENTS))),
    'timetable': Dataset('Recurring Timetable', 'Timetable Slots', 'timetables',
                         'Week A and B class and teaching assignments by bell slot.',
                         (('week', 'Week'), ('day', 'Day'), ('slot', 'Slot'), ('time', 'Bell time'),
                          ('fixed', 'Fixed activity'), ('class_code', 'Class activity code'),
                          ('other_code', 'Other activity code'))),
    'activities': Dataset('Activities and Subjects', 'Activity Codes', 'activities',
                          'Subject and activity codes, groups, grids and teaching allocations.',
                          (('code', 'Activity code'), ('name', 'Activity name'), ('grid', 'Grid'),
                           ('group', 'Class or group'), ('teaches', 'I teach'), ('required', 'Two-week lesson target'))),
    'rotation': Dataset('Rotation Overrides', 'Rotation Overrides', 'rotation',
                         'One-off changes to the A/B rotation, with one row per Monday.',
                         (('id', 'Week starting Monday'), ('rotation', 'Rotation'))),
}

DATE_FIELDS = {
    'assessments': ('start', 'end', 'pre', 'post'),
    'events': ('date', 'end'),
    'daily': ('id',),
    'rotation': ('id',),
}
AUTOMATIC_IDS = ('topics', 'assessments', 'events')


def data_catalog():
    return [{'key': key, 'label': spec.label, 'description': spec.description, 'dated': key == 'lesson-plans'}
            for key, spec in DATASETS.items()]


def get_dataset(kind):
    if kind not in DATASETS:
        raise ValueError('Choose a data workbook from Import/Export.')
    return DATASETS[kind]


def make_sheet(name, headers, records, widths=None):
    sheet = Sheet(name, widths or [max(13, min(34, len(label) + 5)) for label in headers], freeze_rows=1)
    for col, label in enumerate(headers, 1):
        sheet.put(1, col, label, HEADER)
    sheet.heights[1] = 31
    for row, record in enumerate(records, 2):
        for col, value in enumerate(record, 1):
            sheet.put(row, col, '' if value is None else value, DETAIL)
    return sheet


def subject_reference(planner):
    return make_sheet('Activity Reference', ('Activity code', 'Activity name', 'Grid', 'Class or group'),
                      ([item[key] for key in ('code', 'name', 'grid', 'group')]
                       for item in planner.subjects.values()))


def worksheet_help(planner, kind):
    rules = [
        ('Workbook', 'Keep the worksheet name and the headings on row 4. Insert more data rows under them.'),
        ('Existing records', 'Keep the record ID, date or slot key when updating. Rows you omit stay saved.'),
        ('Blank cells', f'Blank cells keep saved values. Type {CLEAR} to empty an optional field.'),
        ('Review actions', 'Add creates a new record. Skip saves nothing for that row. Merge fills empty saved fields. Overwrite applies supplied cells, including [clear].'),
        ('Dates', f'Use YYYY-MM-DD in {planner.year}. Excel date cells are also accepted.'),
    ]
    additions = {
        'atp': ('New topics', 'Leave Record ID blank. Choose an activity code from Activity Reference. Term must be 1 to 4. After importing new topics, export saved data to edit their assigned IDs.'),
        'assessments': ('New assessments', 'Leave Record ID blank. Fill title, subject code, term and task type. Leave maximum marks blank if unconfirmed. Suggested timing does not schedule the task. Scheduled and Completed need a start date.'),
        'calendar': ('Editable events', 'Leave Record ID blank to add an event. Type: School event, Closure (school closed), or another type such as Tour or excursion, Sports match or event, Meeting or your own wording. Under Calendar audience, use Teacher only or Teacher and learner. A new row with no audience defaults to Teacher only.'),
        'activities': ('Columns', 'Use Class or Other for Grid, and Yes or No for I teach. A new activity needs a code, name and group. Other activities always count as taught. Use the same code for updates.'),
        'timetable': ('Slots', f'Use an activity code or {CLEAR} to clear an assignment. Import new activity codes first. Week, Day and Slot identify the row. Bell times and fixed activities are reference cells.'),
        'rotation': ('Overrides', 'Enter the Monday and A or B. In Settings, remove a date override if you want it to follow the usual pattern again.'),
    }
    if kind in additions:
        rules.append(additions[kind])
    sheet = make_sheet('Instructions', ('Item', 'How to use it'), rules, [22, 95])
    sheet.heights.update({row: 45 for row in range(2, len(rules) + 2)})
    return sheet


def timetable_rows(planner, current):
    for week, days in planner.timetable['schedule'].items():
        for index, day in enumerate(days):
            for bell in planner.bells(index):
                row = day[bell['slot'] - 1]
                yield dict(week=week, day=DAYS[index], slot=bell['slot'], time=time_range(bell),
                           fixed=bell['activity'], **{key: (row[key] or CLEAR) if current and not bell['activity'] else ''
                                                      for key in ('class_code', 'other_code')})


def export_rows(planner, spec, current):
    if spec.collection == 'timetables':
        yield from timetable_rows(planner, current)
    elif not current:
        return
    elif spec.collection == 'topics':
        yield from planner.ordered_topics()
    elif spec.collection == 'activities':
        for item in planner.subjects.values():
            yield {**item, 'teaches': 'Yes' if item['teaches'] else 'No'}
    else:
        for item in planner.data[spec.collection].values():
            if spec.collection == 'events':
                if item['kind'] not in PUBLISHED_EVENT_TYPES:
                    yield planner.event_details(item)
            else:
                yield item


def dataset_workbook(planner, kind, current, selected_date):
    spec = get_dataset(kind)
    if kind == 'lesson-plans':
        return lesson_template(planner, selected_date, current=current)
    columns = spec.columns
    end = min(len(columns), 9)
    sheet = Sheet(spec.sheet, [max(15, min(34, len(label) + 8)) for _, label in columns], freeze_rows=4)
    sheet.bar(1, 1, end, spec.label, TITLE)
    sheet.heights[1] = 31
    sheet.bar(2, 1, end, f"{planner.year} · " + ('Saved data' if current else 'Import template'), SUBTITLE)
    sheet.heights[2] = 23
    sheet.bar(3, 1, end, 'Keep the headings. Blank cells keep saved values. See the Instructions tab.', SUMMARY)
    sheet.heights[3] = 27
    fixed = {'week', 'day', 'slot', 'time', 'fixed'} if kind == 'timetable' else {'id'}
    for col, (key, label) in enumerate(columns, 1):
        sheet.put(4, col, label, FIXED if key in fixed else HEADER)
    sheet.heights[4] = 31
    rows = list(export_rows(planner, spec, current)) or [{}]
    for row, values in enumerate(rows, 5):
        if kind != 'timetable':
            sheet.heights[row] = 45
        reserved = kind == 'timetable' and bool(values.get('fixed'))
        for col, (key, _) in enumerate(columns, 1):
            value = values.get(key)
            sheet.put(row, col, '' if value is None else value, FIXED if key in fixed or reserved else DETAIL)
    sheets = [sheet, worksheet_help(planner, kind)]
    if kind in ('atp', 'assessments', 'timetable'):
        sheets.append(subject_reference(planner))
    if kind == 'calendar':
        calendar = [
            (f"Term {term['number']}", term['start'], term['end'], 'School term') for term in planner.seed['terms']
        ]
        calendar += [(item['title'], item['date'], '', item['kind'])
                     for item in planner.data['events'].values() if item['kind'] in PUBLISHED_EVENT_TYPES]
        sheets.append(make_sheet('Calendar Reference', ('Name', 'Start', 'End', 'Type'), calendar, [38, 15, 15, 22]))
    suffix = 'saved' if current else 'template'
    return workbook_bytes(sheets), f'{kind}-{planner.year}-{suffix}.xlsx'


def read_dataset(blob, spec):
    rows = worksheet_records(blob, spec.sheet, max_rows=4004)
    headers = rows.get(4, {})
    allowed = {label for _, label in spec.columns}
    optional = {'Notes for next week', *(label for _, label, _ in DAY_COMMITMENTS)} if spec.collection == 'daily' else set()
    if spec.collection == 'topics':
        optional = {label for _, label, _ in LANGUAGE_FIELDS}
    if spec.collection == 'events':
        optional = {'Last day'}
    if spec.collection == 'assessments':
        optional = {'Add to planner', 'Scheduled lesson ID', *(label for _, label, _ in ASSESSMENT_PROGRAMME_FIELDS)}
    values = [value for value in headers.values() if value]
    present = set(values)
    if not allowed - optional <= present <= allowed or len(values) != len(present) or None in headers.values():
        raise ValueError('Use the column headings from row 4 of this dataset’s template.')
    positions = {label: slot for slot, label in headers.items() if label}
    return {number: {key: row.get(positions[label], '') for key, label in spec.columns if label in positions}
            for number, row in rows.items() if number > 4}


def choice_text(value, choices):
    return next((choice for choice in choices if choice.casefold() == value.casefold()), value)


def timetable_changes(planner, rows, review):
    schedule = deepcopy(planner.timetable['schedule'])
    seen = {}
    errors = []
    columns = (('class_code', 'Class activity'), ('other_code', 'Other activity'))
    unknown = {}
    for number, row in rows.items():
        if not any(row[key] != '' for key in ('class_code', 'other_code')):
            continue
        try:
            if any(value is None for value in row.values()):
                raise ValueError('Replace formulas or error cells with plain values.')
            week = row['week'].upper()
            day = choice_text(row['day'], DAYS)
            raw_slot = row['slot']
            if week not in schedule or day not in DAYS or not raw_slot.isascii() or not raw_slot.isdecimal() or len(raw_slot) > 2:
                raise ValueError('Keep Week, Day and Slot from the template.')
            weekday, slot = DAYS.index(day), int(raw_slot)
            bell = next((item for item in planner.bells(weekday) if item['slot'] == slot), None)
            if not bell or (row['time'] and row['time'] != time_range(bell)) or (row['fixed'] and row['fixed'] != bell['activity']):
                raise ValueError('Keep the slot and reference bell information from the template.')
            title = f'Week {week}, {day}, {time_range(bell)}'
            if (week, day, slot) in seen:
                review.skip(number, title, f'Already represented by Excel row {seen[week, day, slot]}.')
                continue
            seen[week, day, slot] = number
            block = schedule[week][weekday][slot - 1]
            incoming = {}
            for key, _ in columns:
                if not row[key]:
                    continue
                code = row[key].upper()
                if row[key].casefold() != CLEAR and code not in planner.subjects:
                    # Unknown codes would quietly empty the period, so they are refused.
                    unknown.setdefault(code, number)
                    continue
                incoming[key] = '' if row[key].casefold() == CLEAR else code
            overwrite = {**block, **{key: value or None for key, value in incoming.items()}}
            merge = {**block, **supplied_values(block, incoming, 'Merge')}
            action = review.row(number, title, block, overwrite, merge, columns)
            if action != 'Skip':
                block.update(merge if action == 'Merge' else overwrite)
        except ValueError as exc:
            errors.append(f'Row {number}: {exc}')
    if unknown:
        codes = sorted(unknown, key=unknown.get)
        errors.append(f'Row {unknown[codes[0]]}: this planner has no subject with the code{"s" if len(codes) > 1 else ""} '
                      f'{", ".join(codes[:12])}{" …" if len(codes) > 12 else ""}. Use the codes on the Activity Reference tab '
                      'of a timetable workbook exported from this planner, or add the subjects first.')
    records = []
    if schedule != planner.timetable['schedule'] and not errors:
        try:
            before = planner.timetable
            record, _ = planner.validate_change('timetables', {'revision': before['revision'], 'schedule': schedule})
            records.append(('timetables', before, record))
        except ValueError as exc:
            errors.append(f'Timetable: {exc}')
    return records, errors


def natural_key(collection, values):
    title = ' '.join(re.findall(r'[^\W_]+', normalize('NFKC', values.get('title', '')).casefold()))
    if not title:
        return None
    if collection in ('topics', 'assessments') and values.get('code') and values.get('term'):
        term = str(values['term'])
        return values['code'], term.lstrip('0'), title
    if collection == 'events' and values.get('date') and values.get('kind'):
        return values['date'], values['kind'], title
    return None


def framework_rows(planner, rows):
    """Give rows with a CAPS starter framework code (G7-MAT) the codes of the matching saved subjects.

    A row that fits several classes becomes one row per class, labelled like "12 · 7B"."""
    spread, missing = {}, {}
    for number, row in rows.items():
        code = row.get('code')
        targets = school.framework_targets(planner.subjects, code.strip().upper()) if isinstance(code, str) else None
        if targets is None:
            spread[number] = row
        elif not targets:
            missing[code.strip().upper()] = missing.get(code.strip().upper(), 0) + 1
        else:
            for target in targets:
                label = number if len(targets) == 1 else f"{number} · {planner.subjects[target].get('group') or target}"
                spread[label] = {**row, 'code': target}
    errors = [f"{code}: no Grade {code[1]} class has this subject yet. Add a Grade {code[1]} class under Settings → "
              f"Subjects and classes, then import this workbook again ({count} row{'s' if count != 1 else ''})."
              for code, count in missing.items()]
    return spread, errors


def prepare_records(planner, spec, rows, file_id, review):
    collection = spec.collection
    records, errors = [], []
    if collection in ('topics', 'assessments'):
        rows, errors = framework_rows(planner, rows)
    seen = {}
    identities = {}
    if collection in AUTOMATIC_IDS:
        for item in planner.data[collection].values():
            identities.setdefault(natural_key(collection, item), []).append(item['id'])
    for number, row in rows.items():
        if all(value == '' for value in row.values()):
            continue
        id_from_sheet = row.get('id')
        if collection in AUTOMATIC_IDS and id_from_sheet and all(value == '' for key, value in row.items() if key != 'id'):
            continue
        try:
            if any(value is None for value in row.values()):
                raise ValueError('Replace formulas or error cells with plain values.')
            changes = {key: '' if value.casefold() == CLEAR else value for key, value in row.items() if value}
            for key in DATE_FIELDS.get(collection, ()):
                if changes.get(key):
                    changes[key] = label_date(changes[key], planner.year)
            if 'code' in changes:
                changes['code'] = changes['code'].upper()
            if collection == 'events' and 'kind' in changes:
                changes['kind'] = event_kind(changes['kind'])
            if collection in AUTOMATIC_IDS:
                identity = natural_key(collection, changes)
                matches = identities.get(identity, []) if identity else []
                key = id_from_sheet if id_from_sheet in planner.data[collection] else None
                if not key and len(matches) > 1:
                    review.skip(number, changes.get('title', 'Repeated entry'),
                                'Several saved records match. Enter the intended Record ID in Excel to update one.', matches)
                    continue
                # A Record ID from another planner (a re-import after starting again) is kept, so lesson plans
                # and assessments exported with it still find their topic.
                kept = id_from_sheet if re.fullmatch(r'[0-9a-f]{32}', id_from_sheet or '') else None
                key = key or (matches[0] if matches else kept or uuid5(NAMESPACE_URL, f'{file_id}:{number}').hex)
                before = planner.data[collection].get(key)
            else:
                key = changes.get('code' if collection == 'activities' else 'id', '').upper()
                if not key:
                    raise ValueError('Enter the activity code or date for this row.')
                before = (planner.subjects if collection == 'activities' else planner.data[collection]).get(key)
            if key in seen:
                review.skip(number, changes.get('title') or key, f'Already represented by Excel row {seen[key]}.')
                continue
            seen[key] = number
            old = before or {}
            if before and collection == 'topics':
                old = planner.topic_details(before)
            if before and collection == 'events':
                old = planner.event_details(before)
            values = {key: value if key == 'educators' else str(value) if value is not None else ''
                      for key, value in old.items()}
            if collection == 'assessments':
                if old:
                    old = {'planning': 'Assessment only', 'lesson': '', **old}
                if 'planning' in changes:
                    changes['planning'] = choice_text(changes['planning'], ('Assessment only', 'Lesson plan', 'Due-date note'))
                values.setdefault('status', 'Draft')
                if 'status' in changes:
                    changes['status'] = choice_text(changes['status'], ASSESSMENT_STATUS)
            if collection == 'events' and 'audience' in changes:
                changes['audience'] = choice_text(changes['audience'], EVENT_AUDIENCES)
            if collection == 'activities':
                values['teaches'] = before['teaches'] if before else True
                if 'teaches' in changes:
                    teaches = changes['teaches'].casefold()
                    if teaches not in ('yes', 'no', 'true', 'false', '1', '0'):
                        raise ValueError('Use Yes or No under I teach.')
                    changes['teaches'] = teaches in ('yes', 'true', '1')
                if 'grid' in changes:
                    changes['grid'] = choice_text(changes['grid'], ('Class', 'Other'))
            if collection == 'rotation' and 'rotation' in changes:
                changes['rotation'] = changes['rotation'].upper()
            changes.pop('id', None)
            values['id'] = key if collection != 'activities' or before else ''
            overwrite, _ = planner.validate_change(collection, {**values, **changes}, validate_dependencies=False)
            merge = (planner.validate_change(collection, {**values, **supplied_values(old, changes, 'Merge')},
                                             validate_dependencies=False)[0] if before else None)
            final_key = natural_key(collection, overwrite) if collection in AUTOMATIC_IDS else None
            already_matched = final_key and before and natural_key(collection, before) == final_key
            title = overwrite.get('title') or overwrite.get('name') or overwrite['id']
            if final_key in seen:
                review.skip(number, title, f'Already represented by Excel row {seen[final_key]}.')
                continue
            if final_key and not already_matched and final_key in identities:
                review.skip(number, title, 'The new title would duplicate another saved record.', identities[final_key])
                continue
            if final_key:
                seen[final_key] = number
            detail = ' · '.join(str(overwrite[field]) for field in ('code', 'term', 'date') if field in overwrite)
            action = review.row(number, title, old, overwrite, merge, spec.columns, detail=detail, record_id=key if before else '')
            if action != 'Skip':
                selected = merge if action == 'Merge' else overwrite
                if not before or any(selected.get(field, '') != old.get(field, '') for field, _ in spec.columns):
                    records.append((collection, before, selected))
        except ValueError as exc:
            errors.append(f'Row {number}: {exc}')
    if collection == 'activities' and records and not errors:
        try:
            overrides = {record['code']: record for _, _, record in records}
            planner.validate_timetable(None, {**planner.data['activities'], **overrides})
        except ValueError as exc:
            errors.append(f'Activities: {exc}')
    return records, errors


def import_dataset(store, kind, blob, confirmation=None, decisions=None):
    spec = get_dataset(kind)
    if kind == 'lesson-plans':
        return import_lesson_plans(store, blob, confirmation, decisions)
    rows = read_dataset(blob, spec)
    digest = sha256(blob).hexdigest()
    with closing(store.connect()) as conn, conn:
        if confirmation is not None:
            conn.execute('BEGIN IMMEDIATE')
        planner = Planner(store.seed, store.read(conn))
        review = Review(decisions)
        records, errors = (
            timetable_changes(planner, rows, review) if kind == 'timetable'
            else prepare_records(planner, spec, rows, f'{kind}:{digest}', review)
        )
        scope = [kind, planner.timetable['revision']] if kind == 'timetable' else kind
        if confirmation is not None and errors and confirmation == review.confirm(blob, scope, None, []):
            raise ValueError(errors[0])
        receipt = review.confirm(blob, scope, confirmation, errors)
        if confirmation is not None:
            with store.journal(conn,'Import ' + kind):
                for collection, _, record in records:
                    store.put(conn, collection, record)
    return {'changes': review.rows, 'errors': errors, 'receipt': receipt, 'unchanged': review.unchanged,
            'applied': len(records) if kind != 'timetable' else sum(row['changed'] for row in review.rows)}
