"""The school's timetable file and what the planner takes from it.

The file is made from the school's aSc Timetables PDF prints by docs/school-timetable/build.py.
It holds every educator (code, name, register class) with their own timetable, and every
class timetable with the educators of each lesson. It is kept in the workspace (collection
'school_timetable', id 'current') and gives:
- the educator list offered for each subject (collection 'educators', id 'list'), which the
  teacher can edit;
- the educators of each subject of a class (activity field 'educators');
- for a new workspace only, the chosen educator's classes, subjects and timetables.
An existing timetable is never changed from here."""
import re

import colours
import school

KIND = 'wks-school-timetable'
TITLES = ('Mr', 'Mrs', 'Ms', 'Miss', 'Dr', 'Prof')
CLASS = re.compile(r'(R|[1-9]|1[0-2])([A-Z]{0,3})')
TIME = re.compile(r'(\d{1,2}):(\d{2})')
# Grades whose class timetables fit the planner: one subject per class in each period.
# Grades 10-12 split each class into streams and choice subjects, so they are left out.
GRADES = tuple(str(n) for n in range(1, 10))
# The school's subject abbreviations and the planner's CAPS short codes.
SUBJECTS = {'Eng': 'ENG', 'Afr': 'FAL', 'Zul': 'FAL', 'Mat': 'MAT', 'NST': 'NST', 'NS': 'NS', 'SS': 'SS',
            'TEC': 'TEC', 'EMS': 'EMS', 'LO': 'LO', 'CART': 'CA', 'PSW': 'PSW', 'BK': 'BK', 'PE': 'PE', 'C&R': 'CR'}
NAMES = {'PE': 'Physical Education', 'CR': 'Coding and Robotics'}  # when the grade's CAPS list has no such subject
BREAKS = ('T', 'L', 'A')  # tea, lunch and assembly are in the bell times already
OWN = {'H/W': ('HW', 'Homework'), 'Club': ('CLUB', 'Club time')}
# Other activities in the school's abbreviations, named as the school uses them (others keep the abbreviation).
ACTIVITY_NAMES = {'SMT': 'School Management Team', 'Comp': 'Computers', 'Grm1+2': 'German', 'AInt': 'Academic Intervention'}
MAX_EDUCATORS = 200
MAX_NAME = 80


def _text(value, limit=40):
    return isinstance(value, str) and 0 < len(value.strip()) <= limit


def _week(raw, entry):
    if not isinstance(raw, list) or len(raw) != 5:
        raise ValueError('The school timetable file is not complete. Ask for a new copy.')
    out = []
    for day in raw:
        if not isinstance(day, list) or len(day) > 10:
            raise ValueError('The school timetable file is not complete. Ask for a new copy.')
        out.append([[entry(item) for item in cell[:6]] if isinstance(cell, list) else [] for cell in day])
    return out


def check(doc):
    """The file reduced to what the planner uses, or ValueError in plain words."""
    if not isinstance(doc, dict) or doc.get('kind') != KIND:
        raise ValueError('Choose a school timetable file made for the WKS Staff Planner.')
    if doc.get('version') != 1:
        raise ValueError('This school timetable file is from a newer planner. Update the planner first.')
    periods = doc.get('periods')
    if not isinstance(periods, dict) or any(not isinstance(periods.get(k), list) or not periods[k] for k in ('regular', 'friday')):
        raise ValueError('The school timetable file has no bell times.')
    clean_periods = {}
    for key in ('regular', 'friday'):
        rows = []
        for pair in periods[key][:10]:
            if not isinstance(pair, list) or len(pair) != 2 or not all(isinstance(t, str) and TIME.fullmatch(t) for t in pair):
                rows.append([])
            else:
                rows.append(['%02d:%s' % (int(TIME.fullmatch(t)[1]), TIME.fullmatch(t)[2]) for t in pair])
        clean_periods[key] = rows

    def lesson(item):
        if not isinstance(item, dict) or not _text(item.get('subject')):
            raise ValueError('The school timetable file has an unreadable lesson.')
        return {'subject': item['subject'].strip(), 'group': str(item.get('group') or '')[:40],
                'teachers': [t for t in item.get('teachers', []) if _text(t, 6)][:8]}

    def duty(item):
        if not isinstance(item, dict) or not _text(item.get('subject')):
            raise ValueError('The school timetable file has an unreadable lesson.')
        return {'subject': item['subject'].strip(), 'classes': [c for c in item.get('classes', []) if _text(c, 4)][:20]}

    classes = {}
    raw_classes = doc.get('classes')
    if not isinstance(raw_classes, dict) or len(raw_classes) > 80:
        raise ValueError('The school timetable file has no class timetables.')
    for name, weeks in raw_classes.items():
        if not CLASS.fullmatch(str(name)) or not isinstance(weeks, dict):
            raise ValueError('The school timetable file has an unknown class.')
        classes[name] = {week: _week(weeks.get(week), lesson) for week in ('A', 'B')}
    educators, seen = [], set()
    raw_educators = doc.get('educators')
    if not isinstance(raw_educators, list) or not raw_educators or len(raw_educators) > MAX_EDUCATORS:
        raise ValueError('The school timetable file has no educators.')
    for item in raw_educators:
        if not isinstance(item, dict) or not _text(item.get('code'), 6) or not _text(item.get('name'), MAX_NAME):
            raise ValueError('The school timetable file has an unreadable educator.')
        if item['code'] in seen:
            raise ValueError('The school timetable file lists an educator twice.')
        seen.add(item['code'])
        home = str(item.get('register_class') or '')
        educators.append({'code': item['code'], 'name': ' '.join(item['name'].split()),
                          'register_class': home if home in classes else '',
                          **{week: _week(item[week], duty) for week in ('A', 'B') if week in item}})
    return {'id': 'current', 'kind': KIND, 'version': 1, 'title': str(doc.get('title') or '')[:60],
            'periods': clean_periods, 'classes': classes, 'educators': educators}


def summary(doc):
    """What the pages need: the title and each educator with the classes they teach."""
    if not doc:
        return None
    return {'title': doc['title'], 'educators': [
        {'code': e['code'], 'name': e['name'], 'register_class': e['register_class'], 'classes': sorted(
            {name for name, _ in taught(doc, e)} | ({e['register_class']} if supported(e['register_class']) else set()),
            key=class_order)} for e in doc['educators']]}


def class_order(name):
    found = CLASS.fullmatch(name)
    return (0 if found[1] == 'R' else int(found[1]), found[2])


def supported(name):
    return school.grade_of(name) in GRADES


def names_of(doc, codes):
    named = {e['code']: e['name'] for e in doc['educators']}
    return [named[c] for c in codes if c in named]


def short_of(entries):
    """The planner short code for one period of a class (Afrikaans and isiZulu together are FAL)."""
    shorts = {SUBJECTS.get(e['subject']) for e in entries if e['subject'] not in BREAKS}
    shorts.discard(None)
    return shorts.pop() if len(shorts) == 1 else None


def slots_for(doc, bells, weekday, period):
    """Planner half-hour slots inside one of the school's periods (by the middle of each bell)."""
    rows = doc['periods']['friday' if weekday == 4 else 'regular']
    if period >= len(rows) or not rows[period]:
        return []
    start, end = (int(t[:2]) * 60 + int(t[3:]) for t in rows[period])
    found = []
    for bell in bells:
        if bell['activity']:
            continue
        middle = sum(int(t[:2]) * 60 + int(t[3:]) for t in (bell['start'], bell['end'])) / 2
        if start < middle < end:
            found.append(bell['slot'])
    return found


def class_periods(doc, name):
    """(week, weekday, period, short code, entries) for every lesson of a class."""
    for week in ('A', 'B'):
        for weekday, day in enumerate(doc['classes'][name][week]):
            for period, entries in enumerate(day):
                short = short_of(entries)
                if short:
                    yield week, weekday, period, short, entries


def taught(doc, educator):
    """(class, short code) pairs the educator teaches in supported grades, from their own timetable."""
    pairs = set()
    for week in ('A', 'B'):
        for day in educator.get(week, []):
            for cell in day:
                for item in cell:
                    short = SUBJECTS.get(item['subject'])
                    for name in item['classes']:
                        if short and supported(name) and name in doc['classes']:
                            pairs.add((name, short))
    return pairs


def my_periods(doc, educator):
    """{(class, short code): {(week, weekday, period)}} from the educator's own timetable."""
    found = {}
    for week in ('A', 'B'):
        for weekday, day in enumerate(educator.get(week, [])):
            for period, cell in enumerate(day):
                for item in cell:
                    short = SUBJECTS.get(item['subject'])
                    for name in item['classes']:
                        if short and supported(name):
                            found.setdefault((name, short), set()).add((week, weekday, period))
    return found


def class_educators(doc, name):
    """{short code: [educator names]} for one class, in the order they first appear."""
    found = {}
    for _, _, _, short, entries in class_periods(doc, name):
        for item in entries:
            for code in item['teachers']:
                found.setdefault(short, [])
                if code not in found[short]:
                    found[short].append(code)
    return {short: names_of(doc, codes) for short, codes in found.items()}


def merge_names(saved, doc):
    """The educator list after a school timetable file is added: saved names first, then new ones."""
    names = list(saved)
    for item in doc['educators']:
        if item['name'] not in names:
            names.append(item['name'])
    return names[:MAX_EDUCATORS]


def check_names(value):
    if not isinstance(value, list) or len(value) > MAX_EDUCATORS:
        raise ValueError(f'Keep the educator list to {MAX_EDUCATORS} names or fewer.')
    names = []
    for name in value:
        if not isinstance(name, str) or not name.strip() or len(name.strip()) > MAX_NAME:
            raise ValueError(f'Give each educator a name of up to {MAX_NAME} characters.')
        name = ' '.join(name.split())
        if name.casefold() in {n.casefold() for n in names}:
            raise ValueError(f'{name} is on the list twice.')
        names.append(name)
    return names


def check_subject_educators(value):
    if value is None:
        return []
    if not isinstance(value, list) or len(value) > 6 or any(not isinstance(n, str) or not n.strip() or len(n) > MAX_NAME for n in value):
        raise ValueError('Choose up to six educators for a subject.')
    return list(dict.fromkeys(' '.join(n.split()) for n in value))


def fill_educators(planner, doc, replace=False):
    """Activity records with the school timetable's educators for each subject of a known class.

    Only the 'educators' field changes. Subjects that already name educators keep them unless
    replace is true."""
    records = []
    for item in planner.subjects.values():
        name = item.get('group')
        if item.get('grid') != 'Class' or name not in doc['classes'] or not supported(name):
            continue
        short = next((s for s in SUBJECTS.values() if s in school.names_of(item)
                      or any(a in school.names_of(item) for a in school.ALIASES.get(s, ()))), None)
        names = class_educators(doc, name).get(short)
        if not names or (item.get('educators') and not replace) or item.get('educators') == names:
            continue
        records.append({**item, 'id': item['code'], 'educators': names})
    return records


def own_code(subject):
    if subject in OWN:
        return OWN[subject]
    code = re.sub(r'[^A-Z0-9]', '', subject.upper())[:10] or 'OTHER'
    return code, ACTIVITY_NAMES.get(subject, subject)


def setup(store, conn, planner_class, value):
    """Set up a new workspace from the school timetable for one educator.

    Adds their classes with the CAPS subjects, ticks what they teach, names each subject's
    educators, and fills the class timetables and their own timetable (Club, meetings and
    so on). Refuses a workspace that already has classes or a timetable."""
    read = lambda: planner_class(store.seed, store.read(conn))
    planner = read()
    doc = planner.data['school_timetable'].get('current')
    if not doc:
        raise ValueError('Add the school timetable file first.')
    educator = next((e for e in doc['educators'] if e['code'] == value.get('educator')), None)
    if not educator:
        raise ValueError('Choose your name from the school timetable.')
    if any(item.get('grid') == 'Class' for item in planner.subjects.values()) or any(
            any(cell for days in grid.values() for day in days for cell in day)
            for grid in (*planner.grids['classes'].values(), planner.grids['own'])):
        raise ValueError('This workspace already has classes, so the school timetable was not applied.')
    pairs = taught(doc, educator)
    home = educator['register_class'] if supported(educator['register_class']) else ''
    names = sorted({name for name, _ in pairs} | ({home} if home else set()), key=class_order)
    mine = my_periods(doc, educator)
    # A subject I teach in only some of its periods (one isiZulu lesson of four) gets a second code
    # for my periods, so the other periods are not counted as mine.
    partly = {(name, short) for name, short in pairs
              if {(w, d, p) for w, d, p, s, _ in class_periods(doc, name) if s == short} - mine.get((name, short), set())}
    for name in names:
        teaches = sorted(short for cls, short in pairs if cls == name and (cls, short) not in partly)
        for record in school.add_class(read(), name, teaches):
            store.put(conn, 'activities', record)
        planner = read()
        for short in sorted(short for cls, short in partly if cls == name):
            main = next((i for i in planner.subjects.values() if i.get('group') == name and i.get('grid') == 'Class'
                         and (i.get('short_code') == short or short in school.names_of(i))), None)
            code = f'{name}-{short}-2'[:12]
            store.put(conn, 'activities', dict(
                id=code, code=code, short_code=short, name=main['name'] if main else NAMES.get(short, short), group=name,
                grid='Class', teaches=True, required=None, basis='', selected=True,
                colour=main.get('colour') if main else colours.pick(a.get('colour') for a in planner.subjects.values())))
            planner = read()
        caps = {short for short, _, _ in school.subjects_for(school.grade_of(name))}
        present = {short for *_, short, _ in class_periods(doc, name)}
        for short in sorted(present - caps):
            code = f'{name}-{short}'[:12]
            if code in planner.subjects:
                continue
            store.put(conn, 'activities', dict(
                id=code, code=code, short_code=short, name=NAMES.get(short, short), group=name, grid='Class',
                teaches=short in teaches, required=None, basis='', selected=True,
                colour=colours.pick(a.get('colour') for a in planner.subjects.values())))
            planner = read()
    for record in fill_educators(read(), doc, replace=True):
        store.put(conn, 'activities', record)
    planner = read()

    def code_for(name, short, when):
        if (name, short) in partly and when in mine.get((name, short), set()):
            return f'{name}-{short}-2'[:12]
        return next((item['code'] for item in planner.subjects.values()
                     if item.get('grid') == 'Class' and item.get('group') == name and not item['code'].endswith('-2')
                     and (item.get('short_code') == short or short in school.names_of(item))), None)

    empty = lambda: {r: [[None] * 14 for _ in range(5)] for r in ('A', 'B')}
    classes = {}
    for name in names:
        grid = classes.setdefault(name, empty())
        for week, weekday, period, short, _ in class_periods(doc, name):
            code = code_for(name, short, (week, weekday, period))
            for slot in slots_for(doc, planner.bells(weekday), weekday, period) if code else []:
                grid[week][weekday][slot - 1] = code
    busy = {(r, d, s) for name, grid in classes.items() for r in grid for d in range(5) for s in range(14)
            if grid[r][d][s] and planner.subjects[grid[r][d][s]].get('teaches')}
    own = empty()
    for week in ('A', 'B'):
        for weekday, day in enumerate(educator.get(week, [])):
            for period, cell in enumerate(day):
                for item in cell:
                    subject = item['subject']
                    known = [n for n in item['classes'] if n in doc['classes']]
                    if subject in BREAKS or (SUBJECTS.get(subject) and known) or (known and not any(map(supported, known))):
                        continue  # a class lesson, or a Grade 10-12 lesson the planner cannot hold
                    code, title = own_code(subject)
                    existing = planner.subjects.get(code)
                    if existing and not (existing.get('grid') == 'Other' and existing.get('group') == 'Mine'):
                        code = (code[:10] + '-2')
                    if code not in planner.subjects:
                        store.put(conn, 'activities', dict(
                            id=code, code=code, short_code=code, name=title, group='Mine', grid='Other', teaches=True,
                            required=None, basis='', selected=True,
                            colour=colours.pick(a.get('colour') for a in planner.subjects.values())))
                        planner = read()
                    for slot in slots_for(doc, planner.bells(weekday), weekday, period):
                        if (week, weekday, slot - 1) not in busy and own[week][weekday][slot - 1] is None:
                            own[week][weekday][slot - 1] = code
                    break
    record = {**planner.timetable, 'id': 'local', 'classes': classes, 'overlays': {}, 'own': own,
              'class_group': home or (names[0] if names else ''), 'revision': planner.timetable.get('revision', 0) + 1}
    record.pop('schedule', None)
    import grids
    record['schedule'] = grids.derive(record, planner.subjects)[0]
    store.put(conn, 'timetables', record)
    read().validate_timetable()
    conn.execute('CREATE TABLE IF NOT EXISTS registers (name TEXT PRIMARY KEY, roster TEXT)')
    for name in names:
        conn.execute('INSERT OR IGNORE INTO registers VALUES (?,?)', (name, '[]'))
    return {'educator': educator['name'], 'classes': names}
