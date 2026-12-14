"""Timetable, calendar and persistence for the local WKS staff planner."""

import colours
import grids
import school
from contextlib import closing, contextmanager
from datetime import date, timedelta
import json
import re
import sqlite3
from uuid import uuid4


COLLECTIONS = ('plans', 'assessments', 'events', 'topics', 'moves', 'rotation',
               'daily', 'activities', 'timetables', 'navigation', 'catalogue', 'reference', 'lesson_sequences', 'checklist', 'library_edits', 'swaps',
               'school_timetable', 'educators', 'marks')
NAVIGATION_TABS = ('today','week','daily','weekly','timetable','subject-planner','library','checklist','curriculum','assessments','marks','calendar','report-year','start','learners','reports','data','admin','settings')
REPORT_TABS = ()
SCHOOL_LABELS = {'school-timetable': 'Add the school timetable', 'school-setup': 'Set up from the school timetable',
                 'educators': 'Update the educator list', 'fill-educators': "Fill in subjects' educators",
                 'subject-staff': 'Update subject educators and moderators'}
HIDDEN_TABS = ('start', 'admin')  # Reached from the sidebar's help links; a teacher can add it to the sidebar.
# Since 14 Dec 2026 the sidebar shows the hubs only (Today, My Week, Classes, Calendar, ...); the pages inside a hub
# are reached from the hub's tabs at the top of the page. A teacher can still add any of them to the sidebar.
HUB_PAGES = ('daily', 'weekly', 'timetable', 'library', 'checklist', 'curriculum', 'assessments', 'marks', 'report-year')
NAVIGATION_LAYOUT = 2
LESSON_FIELDS = ('objectives', 'activities', 'resources', 'assessment', 'differentiation',
                 'homework', 'reflection', 'exercises')
WEEKLY_FIELDS = (('weekly_topic', 'Topic', 50), ('weekly_outline', 'Outline', 72),
                 ('weekly_activities', 'Activities', 72), ('weekly_homework', 'Homework', 45))
DAY_COMMITMENTS = (
    ('morning_duty', 'Morning duty or sport', 'Morning'),
    ('tea_duty', 'Tea break duty or sport', 'Tea duty'),
    ('lunch_duty', 'Lunch break duty or sport', 'Lunch duty'),
    ('after_school', 'After-school duty or sport', 'After school'),
    ('staff_meetings', 'Staff meetings', 'Staff meeting'),
)
COMMITMENT_LIMIT = 160
DUTY_LABELS = {'before_school': 'Before school', 'tea_break': 'Tea break',
               'lunch_break': 'Lunch break', 'after_school': 'After school'}
LANGUAGE_FIELDS = (
    ('listening_speaking', 'Listening and Speaking', 3000),
    ('reading_viewing', 'Reading and Viewing', 3000),
    ('writing_presenting', 'Writing and Presenting', 3000),
    ('language_structures', 'Language Structures and Conventions', 3000),
)
TOPIC_FIELDS = (
    ('duration', 'Duration or teaching time', 80),
    ('strand', 'Strand or theme', 140), ('caps', 'CAPS topic or reference', 240),
    ('concepts', 'Core concepts and content', 3000), ('skills', 'Skills and values', 3000),
    ('prerequisites', 'Prerequisite knowledge', 3000), ('objectives', 'Learning objectives', 3000),
    ('activities', 'Teaching and learning activities', 3000), ('resources', 'Resources', 3000),
    ('informal', 'Informal assessment', 3000), ('formal', 'Formal assessment or SBA', 3000),
    ('detail', 'Teacher notes', 3000),
    ('source_document', 'Source document', 240), ('source_edition', 'Source edition or year', 80),
    ('source_pages', 'Source pages', 80),
    *LANGUAGE_FIELDS,
)
PLAN_STATUS = ('Planned', 'Partly taught', 'Taught', 'Deferred')
ASSESSMENT_STATUS = ('Draft', 'Scheduled', 'Completed')
ASSESSMENT_PROGRAMME_FIELDS = (
    ('content', 'Assessment content and scope', 3000),
    ('mark_allocation', 'Mark allocation', 3000),
    ('suggested_window', 'Suggested timing', 240),
    ('source', 'Assessment source', 320),
)
EVENT_TYPES = ('School event', 'Closure', 'Holiday', 'Staff day')
# Holidays and staff days come from the published calendar and are read-only.
PUBLISHED_EVENT_TYPES = ('Holiday', 'Staff day')
# Only these close the school; every other type is an event on a normal school day.
CLOSED_EVENT_TYPES = ('Closure', 'Holiday', 'Staff day')
# Types offered in the event form. Teachers may type their own (up to 40 characters).
EVENT_KINDS = ('School event', 'Assessment or test', 'Examinations', 'Tour or excursion', 'Camp',
               'Sports match or event', 'Cultural event', 'Meeting', 'Parents\' evening', 'Staff development',
               'Fundraiser', 'Service or assembly', 'Closure')


def event_kind(text):
    """A teacher's event type: one of the offered types, matched without case, or their own wording."""
    if not isinstance(text, str):
        raise ValueError('Choose an event type.')
    text = ' '.join(text.split())
    if not text:
        return 'School event'
    if len(text) > 40:
        raise ValueError('Keep the event type to 40 characters.')
    match = next((kind for kind in (*EVENT_KINDS, *PUBLISHED_EVENT_TYPES) if kind.casefold() == text.casefold()), text)
    if match in PUBLISHED_EVENT_TYPES:
        raise ValueError('Holidays and staff days come from the published school calendar. Use Closure instead.')
    return match


def event_closes(event):
    return event.get('kind') in CLOSED_EVENT_TYPES
EVENT_AUDIENCES = ('Teacher only', 'Teacher and learner')


def iso_date(value, year, optional=False):
    if optional and not value:
        return ''
    try:
        parsed = date.fromisoformat(value)
        if parsed.isoformat() == value and parsed.year == year:
            return value
    except (ValueError, TypeError):
        pass
    raise ValueError(f'Enter a valid date in {year}.')


def minutes(start, end):
    def as_minutes(value):
        hour, minute = map(int, value.split(':'))
        return hour * 60 + minute
    return as_minutes(end) - as_minutes(start)


def monday_for(raw_date):
    day = date.fromisoformat(raw_date)
    return day - timedelta(days=day.weekday())


class Store:
    def __init__(self, path, seed):
        self.path = path
        self.seed = seed

    def connect(self):
        return sqlite3.connect(self.path, timeout=5)

    def setup_school(self):
        """Give classes set up before Library, Music and Assembly existed their full subject list.

        Only adds; it is listed in History and can be undone."""
        with closing(self.connect()) as conn, conn:
            conn.execute('BEGIN IMMEDIATE')
            planner = Planner(self.seed, self.read(conn))
            if any(item.get('addon') for item in planner.subjects.values()):
                return
            classes = sorted({item['group'] for item in planner.subjects.values() if grids.kind(item) == 'subject'})
            if not classes:
                return
            with self.journal(conn, 'Add CAPS subjects for ' + ', '.join(classes)):
                for name in classes:
                    for record in school.add_class(Planner(self.seed, self.read(conn)), name):
                        self.put(conn, 'activities', record)

    def initialize(self):
        with closing(self.connect()) as conn, conn:
            conn.execute('BEGIN IMMEDIATE')
            conn.execute('''CREATE TABLE IF NOT EXISTS records (
                collection TEXT NOT NULL, id TEXT NOT NULL, value TEXT NOT NULL,
                PRIMARY KEY (collection, id)
            )''')
            if not conn.execute("SELECT 1 FROM records WHERE collection='settings'").fetchone():
                self.put(conn, 'settings', {'id': 'local', **self.seed['settings']})
                for collection in COLLECTIONS:
                    for item in self.seed.get(collection, []):
                        self.put(conn, collection, item)

            conn.execute("CREATE TABLE IF NOT EXISTS history (id INTEGER PRIMARY KEY, stamp TEXT DEFAULT CURRENT_TIMESTAMP, label TEXT NOT NULL, delta TEXT NOT NULL)")
            programme = self.seed.get('assessment_programme')
            if programme and conn.execute('PRAGMA user_version').fetchone()[0] == 0:
                existing = self.read(conn)['assessments']
                def identity(item):
                    return item['code'], item['term'], re.sub(r'[^\w]', '', item['title'].casefold())
                keys = {identity(task) for task in existing.values()}
                for task in programme:
                    if task['id'] not in existing and identity(task) not in keys:
                        self.put(conn, 'assessments', task)
                conn.execute('PRAGMA user_version = 1')

            exams = self.seed.get('proposed_exams_2027')
            if exams and self.seed.get('year') == 2027 and conn.execute('PRAGMA user_version').fetchone()[0] < 2:
                records = self.read(conn)
                for event in exams['events']:
                    if event['id'] not in records['events']:
                        self.put(conn, 'events', event)
                for update in exams['tasks']:
                    task = records['assessments'].get(update['id'])
                    if not task and update['id'] == 'poa-cart-t4-test':
                        task = next(t for t in programme if t['id'] == update['id'])
                    if task and task['status'] == 'Draft' and not (task['start'] or task['end']):
                        self.put(conn, 'assessments', {**task, **update,
                            'notes': ' '.join(filter(None, [task.get('notes'), update['notes']]))})
                conn.execute('PRAGMA user_version = 2')

    def read(self, conn):
        state = {name: {} for name in COLLECTIONS}
        for collection, key, value in conn.execute('SELECT collection, id, value FROM records'):
            if collection == 'settings':
                state[collection] = json.loads(value)
            else:
                state[collection][key] = json.loads(value)
        return state

    @staticmethod
    def put(conn, collection, item):
        conn.execute(
            '''INSERT INTO records VALUES (?, ?, ?) ON CONFLICT(collection, id)
               DO UPDATE SET value=excluded.value''',
            (collection, item['id'], json.dumps(item, ensure_ascii=False)),
        )

    def snapshot(self):
        with closing(self.connect()) as conn:
            return Planner(self.seed, self.read(conn))

    @staticmethod
    def rows(conn):
        result={(c,k): v for c,k,v in conn.execute("SELECT collection,id,value FROM records")}
        if conn.execute("SELECT 1 FROM sqlite_master WHERE name='registers'").fetchone():
            result.update({('registers',n):r for n,r in conn.execute('SELECT name,roster FROM registers')})
        return result

    @contextmanager
    def journal(self, conn, label):
        before = self.rows(conn)
        yield
        after = self.rows(conn)
        diff = [[c,k,before.get((c,k)),after.get((c,k))] for c,k in sorted(before.keys() | after.keys())
                if before.get((c,k)) != after.get((c,k))]
        if diff:
            conn.execute("INSERT INTO history(label,delta) VALUES (?,?)", (label,json.dumps(diff)))

    def history(self, conn, selected=0, lesson=''):
        entries = []
        later = []
        for n,stamp,label,raw in conn.execute("SELECT id,stamp,label,delta FROM history ORDER BY id DESC"):
            delta = json.loads(raw)
            if selected and n == selected:
                keys = {(c,k) for c,k,_,_ in delta}
                # Only independently edited lesson plans can safely bypass intervening changes.
                independent = all(all(c == 'plans' for c,k in group) and keys.isdisjoint(group) for group in later) and all(c=='plans' for c,k in keys)
                return dict(id=n,changes=delta,alone=not later or independent)
            later.append({(c,k) for c,k,_,_ in delta})
            if not lesson or any(k==lesson and c in ('plans','moves') for c,k,_,_ in delta):
                entries.append(dict(id=n,date=stamp,label=label,count=len(delta)))
        if selected:
            raise ValueError("Change history entry was not found.")
        return dict(entries=entries)

    def restore(self,conn,data):
        n = int(data.get('entry',0))
        if conn.execute('SELECT max(id) FROM history').fetchone()[0] != data.get('latest'):
            raise ValueError("History has changed. Reopen history and review the changes again.")
        preview = self.history(conn,n)
        single = data.get('scope')=='one'
        if single and not preview['alone']:
            raise ValueError("Later changes must be reverted together with this change.")
        for (raw,) in conn.execute("SELECT delta FROM history WHERE id "+('=' if single else '>=')+" ? ORDER BY id DESC",(n,)).fetchall():
            for c,k,before,after in json.loads(raw):
                if c=='registers':
                    row=conn.execute('SELECT roster FROM registers WHERE name=?',(k,)).fetchone()
                    if (row[0] if row else None)!=after:raise ValueError('The class register changed. Nothing was reverted.')
                    if before is None:conn.execute('DELETE FROM registers WHERE name=?',(k,))
                    else:conn.execute('INSERT OR REPLACE INTO registers VALUES (?,?)',(k,before))
                    continue
                row = conn.execute("SELECT value FROM records WHERE collection=? AND id=?",(c,k)).fetchone()
                if (row[0] if row else None) != after:
                    raise ValueError("A saved record has changed outside this history. Nothing was reverted.")
                if before is None:
                    conn.execute("DELETE FROM records WHERE collection=? AND id=?",(c,k))
                else:
                    conn.execute("INSERT OR REPLACE INTO records VALUES (?,?,?)",(c,k,before))
        return {'id':n}

    def school_change(self, conn, planner, collection, data):
        """Settings → Educators: the school timetable file, the educator list and each subject's educators."""
        import school_timetable as st
        saved = planner.data['educators'].get('list', {}).get('names')
        doc = planner.data['school_timetable'].get('current')
        if collection == 'school-timetable':
            doc = st.check(data.get('file'))
            self.put(conn, 'school_timetable', doc)
            names = st.merge_names(saved or [], doc)
            self.put(conn, 'educators', {'id': 'list', 'names': names})
            return {'title': doc['title'], 'educators': len(doc['educators'])}
        if collection == 'school-setup':
            return st.setup(self, conn, Planner, data)
        if collection == 'educators':
            names = st.check_names(data.get('names'))
            renamed = data.get('renamed') or {}
            if not isinstance(renamed, dict) or any(not isinstance(k, str) or not isinstance(v, str) for k, v in renamed.items()):
                raise ValueError('Reload Settings and try again.')
            self.put(conn, 'educators', {'id': 'list', 'names': names})
            changed = 0
            for item in planner.subjects.values():
                chosen = item.get('educators') or []
                updated = {'educators': list(dict.fromkeys(' '.join(renamed.get(n, n).split()) for n in chosen))}
                for field in ('moderator', 'dh_moderator'):
                    if item.get(field):
                        updated[field] = ' '.join(renamed.get(item[field], item[field]).split())
                if any(updated[k] != item.get(k, []) for k in updated) and item['code'] in planner.data['activities']:
                    self.put(conn, 'activities', {**item, 'id': item['code'], **updated})
                    changed += 1
            return {'names': len(names), 'subjects': changed}
        if collection == 'fill-educators':
            if not doc:
                raise ValueError('Add the school timetable file first.')
            records = st.fill_educators(planner, doc, replace=data.get('replace') is True)
            for record in records:
                self.put(conn, 'activities', record)
            return {'changed': len(records)}
        if collection == 'subject-staff':
            import subject_staff
            records, names = subject_staff.records(planner, subject_staff.check(data.get('subjects')))
            for record in records:
                self.put(conn, 'activities', record)
            if names:
                base = saved if saved is not None else [e['name'] for e in (doc or {}).get('educators', [])]
                merged, known = list(base), {n.casefold() for n in base}
                for person in names:
                    if person.casefold() not in known:
                        merged.append(person)
                        known.add(person.casefold())
                if merged != saved:
                    self.put(conn, 'educators', {'id': 'list', 'names': st.check_names(merged)})
            return {'changed': len(records)}
        raise ValueError('Unknown change.')

    def change(self, collection, data):
        if not isinstance(data, dict):
            raise ValueError('Use the planner to submit a change.')
        with closing(self.connect()) as conn, conn:
            conn.execute('BEGIN IMMEDIATE')
            label = ('Revert change #' + str(data.get('entry')) if collection == 'restore' else
                     'Add CAPS starter frameworks for ' + str(data.get('group', ''))[:12] if collection == 'add-frameworks' else
                     str(data.get('mode','Move')).capitalize() + ' lesson plans' if collection == 'reschedule' else
                     'Change the subject of a lesson' if collection == 'swap-period' else
                     SCHOOL_LABELS[collection] if collection in SCHOOL_LABELS else
                     ('Remove ' if data.get('delete') else 'Update ') + collection)
            with self.journal(conn,label):
                if collection == 'restore':
                    return self.restore(conn,data)
                planner = Planner(self.seed, self.read(conn))
                if collection == 'subject-colours':
                    chosen = data.get('set')
                    if chosen not in colours.SETS:
                        raise ValueError('Choose a lesson colour set.')
                    records = [item for item in planner.subjects.values() if item.get('selected') is not False]
                    for item, colour in zip(records, colours.assign(len(records), chosen)):
                        self.put(conn, 'activities', {**item, 'id': item['code'], 'colour': colour})
                    return {'changed': len(records)}
                if collection == 'add-frameworks':
                    import framework_import
                    found = framework_import.records(planner, str(data.get('group', '')), data.get('choices'))
                    for kind, record in found:
                        self.put(conn, kind, record)
                    return {'topics': sum(kind == 'topics' for kind, _ in found),
                            'assessments': sum(kind == 'assessments' for kind, _ in found)}
                if collection in SCHOOL_LABELS:
                    return self.school_change(conn, planner, collection, data)
                if collection == 'add-class':
                    name = str(data.get('name', '')).strip().upper()
                    teaches = data.get('teaches') if isinstance(data.get('teaches'), list) else []
                    records = school.add_class(planner, name, teaches)
                    for record in records:
                        self.put(conn, 'activities', record)
                    updated = Planner(self.seed, self.read(conn))
                    if data.get('home') or not school.grade_of(updated.timetable.get('class_group', '')):
                        self.put(conn, 'timetables', {**updated.timetable, 'id': 'local', 'class_group': name})
                    return {'name': name, 'changed': len(records)}
                if collection == 'home-class':
                    name = data.get('name')
                    if not school.grade_of(name):
                        raise ValueError('Choose one of your classes.')
                    self.put(conn, 'timetables', {**planner.timetable, 'id': 'local', 'class_group': name,
                                                  'revision': planner.timetable['revision'] + 1})
                    return {'name': name}
                if collection in ('hide-activity', 'delete-activity'):
                    code = data.get('code')
                    item = planner.subjects.get(code)
                    if not item:
                        raise ValueError('That subject or activity no longer exists.')
                    if planner.on_timetable(code):
                        self.put(conn, 'timetables', planner.without(code))
                        planner = Planner(self.seed, self.read(conn))
                    if collection == 'hide-activity':
                        self.put(conn, 'activities', {**item, 'id': code, 'selected': data.get('show') is True})
                        return {'code': code}
                    planner.validate_change('activities', {'id': code, 'code': code, 'delete': True})
                    conn.execute("DELETE FROM records WHERE collection='activities' AND id=?", (code,))
                    if item['code'] in {a['code'] for a in self.seed['subjects']}:
                        raise ValueError('This subject is part of the school setup. Hide it instead.')
                    return {'code': code}
                if collection == 'reattach':
                    original, record = planner.reattach(data)
                    self.put(conn, 'plans', record)
                    conn.execute("DELETE FROM records WHERE collection='plans' AND id=?", (original,))
                    return record
                if collection == 'lesson-outcome':
                    key = data.get('id')
                    outcome = data.get('reason')
                    if not isinstance(key, str):
                        raise ValueError('Choose a scheduled lesson.')
                    status = {'Taught': 'Taught', 'Not taught': 'Deferred', 'Partly taught': 'Partly taught',
                              'Other': 'Deferred'}.get(outcome) if isinstance(outcome, str) else None
                    planner.original(key)
                    previous = planner.data['plans'].get(key)
                    if not status or not previous or previous.get('rescheduled_to'):
                        raise ValueError('Choose an outcome for a saved lesson plan.')
                    note = data.get('reason_note', '')
                    planner.move_reason({'reason': '' if outcome == 'Taught' else outcome, 'reason_note': note})
                    self.put(conn, 'plans', {**previous, 'status': status, 'outcome_note': note.strip()})
                    return {'id': key}
                if collection == 'swap-period':
                    swaps, key = planner.swap_period(data)
                    for record in swaps:
                        if record.get('delete'):
                            conn.execute("DELETE FROM records WHERE collection='swaps' AND id=?", (record['id'],))
                        else:
                            self.put(conn, 'swaps', record)
                    bring = data.get('bring')
                    if bring:
                        # Moving a lesson into another subject's period: that period becomes this subject's, then the plan moves in.
                        planner = Planner(self.seed, self.read(conn))
                        records, key = planner.reschedule_plans({**data, 'id': bring, 'target': key, 'mode': 'replace'})
                        for record in records:
                            self.put(conn, 'plans', record)
                    return {'id': key}
                if collection == 'reschedule':
                    records, target = planner.reschedule_plans(data)
                    for record in records:
                        if record.get('delete'):
                            conn.execute("DELETE FROM records WHERE collection='plans' AND id=?", (record['id'],))
                        else:
                            self.put(conn, 'plans', record)
                    return {'id': target}
                if collection == 'timetables' and ('from' in data or 'released' in data):
                    raise ValueError('Review the timetable change first.')
                record, remove = planner.validate_change(collection, data)
                if remove:
                    conn.execute('DELETE FROM records WHERE collection=? AND id=?', (collection, record['id']))
                else:
                    self.put(conn, collection, record)
                return record


class Planner:
    def __init__(self, seed, data):
        reference=data.get('reference',{}).get('local',{})
        seed={**seed,**{k:reference[k] for k in ('sources','atp_corrections') if k in reference}}
        self.seed = seed
        self.data = data
        self.year = seed['year']
        self.atp_reference = {self.topic_identity(topic): topic for topic in reference.get('topics',seed.get('topics', ()))}
        self.atp_corrections = seed.get('atp_corrections', {})
        self.subjects = {item['code']: item for item in seed['subjects']}
        self.subjects.update(data['activities'])
        record = data['timetables'].get('local', {
            'id': 'local', 'revision': 0, 'schedule': seed['schedule'],
        })
        self.grids = grids.load(record, self.subjects)
        schedule, self.clashes = grids.derive(self.grids, self.subjects)
        # Older records keep their saved schedule until the timetable is next saved.
        self.timetable = {**record, **self.grids, **({'schedule': schedule} if 'classes' in record else {})}
        # Earlier timetables, each in force up to and including its 'until' date.
        self.versions = []
        for version in sorted(record.get('previous', []), key=lambda v: v['until']):
            earlier = grids.load(version, self.subjects)
            self.versions.append((version['until'], earlier, grids.derive(earlier, self.subjects)[0]))

    def pattern(self, day=None):
        """(grids, schedule) of the timetable in force on this ISO date; the current one by default."""
        for until, earlier, schedule in self.versions:
            if day and day <= until:
                return earlier, schedule
        return self.grids, self.timetable['schedule']

    def term(self, day):
        return next((term for term in self.seed['terms'] if term['start'] <= day <= term['end']), None)

    def rotation_for(self, day):
        """Week A or B. Each term starts on the week chosen for it (term_starts) and the weeks then alternate;
        a week override changes that week only, or (follow) restarts the alternation from that week to the
        end of its term. Workspaces without term_starts alternate from one anchor Monday through the year."""
        monday = day - timedelta(days=day.weekday())
        key = monday.isoformat()
        override = self.data['rotation'].get(key)
        if override and not override.get('follow'):
            return override['rotation']
        settings = self.data['settings']
        starts = settings.get('term_starts')
        if not starts:
            if override:
                return override['rotation']
            anchor = date.fromisoformat(settings['anchor'])
            return 'A' if ((monday - anchor).days // 7) % 2 == 0 else 'B'
        term = self.term_of_week(monday)
        start = date.fromisoformat(term['start'])
        base, letter = start - timedelta(days=start.weekday()), starts.get(str(term['number']), 'A')
        friday = (date.fromisoformat(term['end'])).isoformat()
        for when, item in sorted(self.data['rotation'].items()):
            if item.get('follow') and base.isoformat() <= when <= key and when <= friday:
                base, letter = date.fromisoformat(when), item['rotation']
        return letter if ((monday - base).days // 7) % 2 == 0 else ('B' if letter == 'A' else 'A')

    def term_of_week(self, monday):
        """The term a week belongs to: the term it overlaps, else the last term that started before it."""
        friday = (monday + timedelta(days=4)).isoformat()
        terms = self.seed['terms']
        return next((t for t in terms if t['start'] <= friday and monday.isoformat() <= t['end']), None) \
            or next((t for t in reversed(terms) if t['start'] <= friday), terms[0])

    def events(self, day):
        return [event for event in self.data['events'].values() if event['date'] <= day <= event.get('end', event['date'])]

    def non_teaching(self, day):
        parsed = date.fromisoformat(day)
        if parsed.weekday() > 4:
            return 'Weekend'
        event = next((event for event in self.events(day) if event_closes(event)), None)
        if event:
            return event['title']
        return '' if self.term(day) else 'School break'

    def bells(self, weekday):
        return self.seed['bells']['friday' if weekday == 4 else 'regular']

    def duty_periods(self, weekday):
        bells = self.bells(weekday)
        periods = {'before_school': {'boundary': bells[0]['start']}}
        for bell in bells:
            key = {'Tea break': 'tea_break', 'Lunch': 'lunch_break'}.get(bell['activity'])
            if key:
                periods[key] = {'start': bell['start'], 'end': bell['end']}
        periods['after_school'] = {'boundary': bells[-1]['end']}
        return {key: {'label': DUTY_LABELS[key], **period} for key, period in periods.items()}

    def class_group(self):
        return self.grids['class_group']

    def on_timetable(self, code):
        entered = [*self.grids['classes'].values(), *self.grids['overlays'].values(), self.grids['own']]
        in_grid = any(code in day for grid in entered for days in grid.values() for day in days)
        duties = [self.timetable.get('duties', {}), *self.timetable.get('term_duties', {}).values()]
        return in_grid or any(a.get('code') == code for d in duties for week in d.values() for day in week for a in day.values())

    def without(self, code):
        """The saved timetable record with one subject or activity cleared from it."""
        clear = lambda grid: {r: [[None if c == code else c for c in day] for day in days] for r, days in grid.items()}
        entered = {'classes': {n: clear(g) for n, g in self.grids['classes'].items()},
                   'overlays': {n: clear(g) for n, g in self.grids['overlays'].items()},
                   'own': clear(self.grids['own']), 'class_group': self.class_group()}
        strip = lambda duties: {r: [{k: a for k, a in day.items() if a.get('code') != code} for day in week] for r, week in duties.items()}
        return {**self.timetable, **entered, 'id': 'local', 'schedule': grids.derive(entered, self.subjects)[0],
                'duties': strip(self.timetable.get('duties', {})),
                'term_duties': {k: strip(v) for k, v in self.timetable.get('term_duties', {}).items()},
                'revision': self.timetable['revision'] + 1}

    def in_class(self, subject):
        """Whether a subject belongs to the class timetable (and so occupies that class)."""
        return subject['grid'] == 'Class' and (not self.class_group() or subject['group'] == self.class_group())

    def term_duties(self, term):
        saved = self.timetable.get('term_duties', {})
        return saved[str(term)] if str(term) in saved else self.timetable.get('duties', {})

    def duties_for(self, rotation, weekday, term=None):
        saved = self.term_duties(term).get(rotation)
        if not saved:
            return []
        result = []
        for key, period in self.duty_periods(weekday).items():
            assignment = saved[weekday].get(key)
            if assignment:
                result.append({'kind': 'duty', 'period': key, 'label': period['label'],
                               'name': assignment.get('name') or self.subjects[assignment['code']]['name'],
                               'start': period.get('start') or assignment.get('start', ''),
                               'end': period.get('end') or assignment.get('end', '')})
        return result

    def validate_duties(self, duties, subjects):
        if not isinstance(duties, dict) or set(duties) - {'A', 'B'}:
            raise ValueError('Use Week A or Week B for recurring duties.')
        result = {}
        for rotation, days in duties.items():
            if not isinstance(days, list) or len(days) != 5:
                raise ValueError('Include Monday to Friday in each duty rotation.')
            result[rotation] = []
            for weekday, assignments in enumerate(days):
                periods = self.duty_periods(weekday)
                if not isinstance(assignments, dict) or set(assignments) - periods.keys():
                    raise ValueError('Choose a duty period available on that day.')
                normalized = {}
                for key, assignment in assignments.items():
                    if not isinstance(assignment, dict) or set(assignment) - {'code', 'name', 'start', 'end'}:
                        raise ValueError('Name the duty.')
                    code, name = assignment.get('code'), assignment.get('name', '')
                    if not isinstance(name, str) or len(name.strip()) > 60:
                        raise ValueError('Use up to 60 characters for a duty.')
                    if not name.strip() and (not isinstance(code, str) or code not in subjects):
                        raise ValueError('Name the duty.')
                    period = periods[key]
                    start, end = assignment.get('start', ''), assignment.get('end', '')
                    if not isinstance(start, str) or not isinstance(end, str):
                        raise ValueError('Enter valid duty times.')
                    if 'boundary' in period and (start or end):
                        valid = all(re.fullmatch(r'(?:[01][0-9]|2[0-3]):[0-5][0-9]', time) for time in (start, end))
                        fits = end <= period['boundary'] if key == 'before_school' else start >= period['boundary']
                        if not valid or start >= end or not fits:
                            day = ('Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday')[weekday]
                            raise ValueError(f"Week {rotation}, {day}, {period['label']}: enter both times outside the school day.")
                    kept = {'name': name.strip()} if name.strip() else {'code': code}
                    normalized[key] = {**kept, 'start': start, 'end': end} if 'boundary' in period else kept
                result[rotation].append(normalized)
        return result

    def template(self, rotation, weekday, view, day=None, swaps=True):
        if weekday > 4:
            return []
        layout, schedule = self.pattern(day)
        blocks = schedule[rotation][weekday]
        result = []
        overlays = layout['overlays']
        shown = (view.partition(':')[2] or self.class_group()) if view.startswith('class') else ''
        grid = layout['classes'].get(shown)
        for bell in self.bells(weekday):
            slot = bell['slot'] - 1
            block = blocks[slot]
            if bell['activity']:
                codes = []
            elif view.startswith('class'):
                codes = [grid[rotation][weekday][slot]] if grid else []
                codes = [code for code in codes if code in self.subjects]
            else:
                codes = [code for code in dict.fromkeys((block['class_code'], block['other_code']))
                         if code in self.subjects and self.subjects[code]['teaches']]
            joined = ''
            if len(codes) > 1 and len({self.subjects[c].get('short_code') or c for c in codes}) == 1:
                # One lesson for two classes together (6A and 7A for isiZulu) shows once.
                joined = '/'.join(dict.fromkeys(self.subjects[c]['group'] for c in codes))
                codes = codes[:1]
            rows = [self.subjects[code] for code in codes] or [None]
            for subject in rows:
                group = shown or joined or (subject['group'] if subject else '')
                extra = overlays.get(group, {}).get(rotation)
                extra = self.subjects.get(extra[weekday][slot]) if extra and not bell['activity'] else None
                if extra and subject and extra['code'] == subject['code']:
                    extra = None
                if not subject and extra and view.startswith('class'):
                    subject, extra = extra, None
                if not subject:
                    subject = {'code': '', 'name': bell['activity'] or 'Open period', 'group': ''}
                    extra = None
                code = subject['code']
                kind = 'lesson' if code else ('fixed' if bell['activity'] else 'open')
                entry = {
                    'code': code, 'name': subject['name'], 'group': subject['group'], 'grid': subject.get('grid'),
                    'start': bell['start'], 'end': bell['end'], 'slot': bell['slot'],
                    'blocks': 1, 'kind': kind, 'extras': [extra] if extra else [],
                    'overlay_slots': [bell['slot']] if extra else [],
                }
                if joined:
                    entry['group'] = joined
                if view.startswith('class') and subject.get('educators'):
                    entry['educators'] = subject['educators']
                last = result[-1] if result else None
                if (code and last and last['code'] == code and last['blocks'] < 2
                        and last['end'] == entry['start']):
                    last['end'] = entry['end']
                    last['blocks'] += 1
                    last['extras'] += [x for x in entry['extras'] if x not in last['extras']]
                    last['overlay_slots'] += entry['overlay_slots']
                else:
                    result.append(entry)
        for entry in result:
            extras = entry.pop('extras')
            # Which half hours the half-hour activity takes, so the timetable can show it in its own colour there.
            if not extras or not entry['overlay_slots']:
                entry.pop('overlay_slots')
            if extras:
                short = lambda item: item.get('short_code') or item['code']
                entry['label'] = '/'.join([short(x) for x in extras] + [short(self.subjects[entry['code']])])
                entry['name'] = ' / '.join([x['name'] for x in extras] + [entry['name']])
                entry['overlay'] = [x['code'] for x in extras]
        if day and swaps:
            self.apply_swaps(result, day, view)
        return result

    def apply_swaps(self, result, day, view):
        """A period whose subject was changed for this one day (swaps record '<date>:<slot>')."""
        shown = (view.partition(':')[2] or self.class_group()) if view.startswith('class') else ''
        for entry in result:
            swap = self.data.get('swaps', {}).get(f"{day}:{entry['slot']}")
            if entry['kind'] != 'lesson' or not swap or swap['from'] != entry['code'] or swap['code'] not in self.subjects:
                continue
            subject = self.subjects[swap['code']]
            for name in ('label', 'overlay', 'overlay_slots'):
                entry.pop(name, None)
            if shown and subject['group'] != shown:
                entry.update(code='', name='Open period', group='', grid=None, kind='open')
                continue
            entry.update(code=subject['code'], name=subject['name'], group=subject['group'], grid=subject.get('grid'),
                         swapped_from=swap['from'])

    def swap_period(self, value):
        """Records for teaching another subject in one period on one day, and the lesson key it then has."""
        day = iso_date(str(value.get('date', '')), self.year)
        slot, code = value.get('slot'), value.get('code')
        if type(slot) is not int or not isinstance(code, str):
            raise ValueError('Choose a lesson and a subject.')
        if self.non_teaching(day):
            raise ValueError('Choose a normal teaching day.')
        parsed = date.fromisoformat(day)
        rotation = self.rotation_for(parsed)
        base = next((e for e in self.template(rotation, parsed.weekday(), 'teacher', day, swaps=False)
                     if e['kind'] == 'lesson' and e['slot'] == slot), None)
        current = next((e for e in self.template(rotation, parsed.weekday(), 'teacher', day)
                        if e['kind'] == 'lesson' and e['slot'] == slot), None)
        if not base or not current:
            raise ValueError('This lesson is no longer on the timetable. Reload the page.')
        subject = self.subjects.get(code)
        if not subject or not subject.get('teaches') or subject.get('selected') is False:
            raise ValueError('Choose one of the subjects you teach.')
        old_key, new_key = f"{day}:{slot}:{current['code']}", f"{day}:{slot}:{code}"
        if code == current['code']:
            return [], new_key
        if old_key in self.data['moves'] or new_key in self.data['moves']:
            raise ValueError('This lesson was moved to another time. Restore its original time first.')
        if any(task.get('planning') == 'Lesson plan' and task.get('lesson') == old_key for task in self.data['assessments'].values()):
            raise ValueError('This lesson has a scheduled assessment. Move the assessment to another lesson first.')
        record = ({'id': f"{day}:{slot}", 'delete': True} if code == base['code'] else
                  {'id': f"{day}:{slot}", 'date': day, 'slot': slot, 'from': base['code'], 'code': code})
        return [record], new_key

    def original(self, key):
        try:
            raw_date, raw_slot, code = key.split(':')
            day = date.fromisoformat(iso_date(raw_date, self.year))
            slot = int(raw_slot)
        except (ValueError, TypeError):
            raise ValueError('The original lesson could not be found.') from None
        for item in self.template(self.rotation_for(day), day.weekday(), 'teacher', day.isoformat()):
            if item['kind'] == 'lesson' and (item['slot'], item['code']) == (slot, code):
                return {**item, 'id': key, 'date': raw_date}
        raise ValueError('The original lesson could not be found for this rotation.')

    def positioned(self, entry, day, slot):
        bells = self.bells(date.fromisoformat(day).weekday())
        start = next((i for i, bell in enumerate(bells) if bell['slot'] == slot), len(bells))
        chosen = bells[start:start + entry['blocks']]
        if len(chosen) != entry['blocks'] or any(bell['activity'] for bell in chosen):
            raise ValueError('Choose a start time with enough consecutive teaching blocks.')
        return {**entry, 'date': day, 'slot': slot, 'start': chosen[0]['start'], 'end': chosen[-1]['end']}

    def lesson_on(self, day, view='teacher'):
        parsed = date.fromisoformat(day)
        lessons = []
        for item in self.template(self.rotation_for(parsed), parsed.weekday(), view, day):
            if item['kind'] != 'lesson':
                if item['kind'] == 'fixed':
                    lessons.append(item)
                continue
            key = f"{day}:{item['slot']}:{item['code']}"
            if key not in self.data['moves']:
                lessons.append({**item, 'id': key, 'date': day, 'plan': self.data['plans'].get(key)})
        for key, move in self.data['moves'].items():
            if move['date'] != day:
                continue
            try:
                entry = self.original(key)
                subject = self.subjects[entry['code']]
                if view == 'class' and not self.in_class(subject):
                    continue
                entry = self.positioned(entry, day, move['slot'])
            except ValueError:
                continue
            lessons.append({**entry, 'moved_from': key.split(':')[0], 'move_reason': move.get('reason', ''),
                            'move_note': move.get('reason_note', ''), 'plan': self.data['plans'].get(key)})
        for item in lessons:
            if item['kind'] == 'lesson':
                item['assessment_tasks'] = [
                    {'id': task['id'], 'title': task['title'], 'kind': task['kind'], 'marks': task['marks']}
                    for task in self.data['assessments'].values()
                    if task.get('planning') == 'Lesson plan' and task.get('lesson') == item['id']
                ]
        return sorted(lessons, key=lambda item: item['start'])

    def week(self, raw_date):
        day = date.fromisoformat(iso_date(raw_date, self.year))
        monday = day - timedelta(days=day.weekday())
        days = []
        for offset in range(5):
            day = monday + timedelta(days=offset)
            day_key = day.isoformat()
            closed = self.non_teaching(day_key)
            days.append({
                'date': day_key, 'events': self.events(day_key), 'closed': closed,
                'moved_lessons': self.moved_lessons_from(day_key),
                'class_items': self.lesson_on(day_key, 'class') if day.year == self.year else [],
                'items': self.lesson_on(day_key) if day.year == self.year else [],
                'bells': self.bells(offset),
                'duties': self.duties_for(self.rotation_for(day), offset, (self.term(day.isoformat()) or {}).get('number'))
                if day.year == self.year and not closed else [],
            })
        term = next((self.term(item['date']) for item in days if self.term(item['date'])), None)
        week_number = None
        if term:
            start = date.fromisoformat(term['start'])
            start_monday = start - timedelta(days=start.weekday())
            week_number = (monday - start_monday).days // 7 + 1
        key = monday.isoformat()
        end = days[-1]['date']
        visible = {item['id'] for day in days for item in day['items'] if 'id' in item}
        unplaced = [plan for plan in self.data['plans'].values()
                    if key <= plan['id'][:10] <= end and plan['id'] not in visible
                    and plan['id'] not in self.data['moves']]
        return {
            'monday': key, 'days': days, 'rotation': self.rotation_for(monday),
            'overridden': key in self.data['rotation'], 'term': term['number'] if term else None,
            'week_number': week_number, 'unplaced': unplaced,
        }

    def public_state(self):
        info = {key: self.seed[key] for key in (
            'school', 'teacher', 'year', 'default_date', 'workbook', 'terms', 'sources', 'bells',
        )}
        info.update({name: list(self.data[name].values()) for name in COLLECTIONS
                     if name not in ('activities','timetables','navigation','catalogue','reference','checklist','library_edits',
                                     'school_timetable','educators','marks')})
        import school_timetable
        school_file = self.data['school_timetable'].get('current')
        info['school_timetable'] = school_timetable.summary(school_file)
        saved_names = self.data['educators'].get('list', {}).get('names')
        info['educators'] = saved_names if saved_names is not None else [e['name'] for e in (school_file or {}).get('educators', [])]
        saved = self.data['navigation'].get('local', {})
        # A sidebar saved before the hub layout starts again from the new defaults (once, until the teacher saves it).
        saved_tabs = saved.get('tabs', []) if saved.get('layout') == NAVIGATION_LAYOUT else []
        configured = [tab for tab in saved_tabs if tab['key'] in (*NAVIGATION_TABS, *REPORT_TABS)]
        configured_keys = {tab['key'] for tab in configured}
        # A tab added in a later version goes after the tab before it, not at the end of a saved sidebar.
        tabs = list(configured)
        order = (*NAVIGATION_TABS, *REPORT_TABS)
        for number, key in enumerate(order):
            if key in configured_keys:
                continue
            placed = [tab['key'] for tab in tabs]
            after = next((k for k in reversed(order[:number]) if k in placed), None)
            tabs.insert(placed.index(after) + 1 if after else 0, {'key': key, 'visible': key in NAVIGATION_TABS and key not in (*HIDDEN_TABS, *HUB_PAGES)})
        info['navigation'] = tabs
        info['teaching_choices']=self.data['catalogue'].get('local',{'phases':[],'revision':0})
        info['subjects'] = list(self.subjects.values())
        info['weekly_fields'] = WEEKLY_FIELDS
        info['day_commitment_fields'] = [(key, label, COMMITMENT_LIMIT) for key, label, _ in DAY_COMMITMENTS]
        info['topic_fields'] = TOPIC_FIELDS
        import data_manage
        off_topics, off_tasks = data_manage.hidden_codes(self, 'atp'), data_manage.hidden_codes(self, 'poa')
        info['topics'] = [t for t in self.ordered_topics() if t.get('code') not in off_topics]
        info['assessments'] = [t for t in info['assessments'] if t.get('code') not in off_tasks]
        info['events'] = [self.event_details(event) for event in info['events']]
        info['event_kinds'] = EVENT_KINDS
        info['badge'] = self.seed.get('badge', '')
        info['timetable'] = self.timetable
        info['duty_periods'] = [self.duty_periods(weekday) for weekday in (0, 4)]
        info['duty_patterns'] = {term: {rotation: [self.duties_for(rotation, day, term) for day in range(5)]
                                        for rotation in ('A', 'B')} for term in (1, 2, 3, 4)}
        info['term_duties'] = {term: self.term_duties(term) for term in (1, 2, 3, 4)}
        info['colour_sets'] = colours.SETS
        info['settings'] = self.data['settings']
        classes = sorted({item['group'] for item in self.subjects.values()
                          if grids.kind(item) == 'subject' and item.get('selected') is not False},
                         key=lambda name: (0 if name[0] == 'R' else int(re.match(r'\d+', name)[0]), name))
        info['classes'] = classes
        info['caps'] = [[grade, school.subjects_for(grade)] for grade in ('R', *map(str, range(1, 13)))]
        info['grids'] = self.grids
        info['next_colour'] = colours.pick(item.get('colour') for item in self.subjects.values())
        info['patterns'] = {
            rotation: {view: [self.template(rotation, weekday, view) for weekday in range(5)]
                       for view in ('class', 'teacher', *('class:' + name for name in classes))}
            for rotation in ('A', 'B')
        }
        totals = grids.counts(self.grids, self.subjects)
        length = lambda weekday, slot: next((minutes(bell['start'], bell['end'])
                                             for bell in self.bells(weekday) if bell['slot'] == slot + 1), 0)
        allocations = {code: {rot: {'blocks': len(cells), 'minutes': sum(length(*cell) for cell in cells)}
                              for rot, cells in found.items()} for code, found in totals.items()}
        info['allocations'] = allocations
        return info

    @staticmethod
    def topic_identity(topic):
        return f"{topic.get('code', '')}|{topic.get('term', '')}|{topic.get('title', '').casefold()}"

    def topic_details(self, topic):
        edition, filename = self.seed['sources'].get(topic.get('source'), ('', ''))
        details = {
            'source_document': filename, 'source_edition': edition,
            'source_pages': str(topic['page']) if topic.get('page') else '', **topic,
        }
        identity = self.topic_identity(topic)
        reference = self.atp_reference.get(identity)
        if not reference or details['source_edition'] != reference.get('source_edition'):
            return details
        if topic.get('code') == 'ENG':
            for key, _, _ in LANGUAGE_FIELDS:
                if key in reference:
                    details.setdefault(key, reference[key])
            # A cross-term oral task is first timetabled in the poetry block.
            if identity == 'ENG|1|read aloud' and details.get('pacing') in ('Terms 1–2', 'Start in Term 1, record in Term 2'):
                details['pacing'] = reference['pacing']
        for field, (old, revised) in self.atp_corrections.get(identity, {}).items():
            if details.get(field, '') == old:
                details[field] = revised
        return details

    def ordered_topics(self):
        def order(topic):
            pacing = topic.get('pacing', '').strip()
            start = re.match(r'^(?:weeks?|units?)\s*(\d+)', pacing, re.IGNORECASE)
            position = int(start[1]) if start else 0 if re.match(r'^before\b', pacing, re.IGNORECASE) else float('inf')
            return topic['code'], topic['term'], position

        return sorted((self.topic_details(topic) for topic in self.data['topics'].values()), key=order)

    @staticmethod
    def event_details(event):
        return event if event['kind'] in PUBLISHED_EVENT_TYPES else {'audience': EVENT_AUDIENCES[0], **event}

    def reschedule_plans(self, value):
        source_id = value.get('id')
        target_id = value.get('target')
        mode = value.get('mode')
        reason, note = self.move_reason(value)
        if not isinstance(source_id, str) or not isinstance(target_id, str) or mode not in ('replace', 'shift', 'merge'):
            raise ValueError('Choose how to handle the destination plan.')
        source = self.original(source_id)
        target = self.original(target_id)
        if (source_id == target_id or source['code'] != target['code'] or source['group'] != target['group']
                or source_id in self.data['moves'] or target_id in self.data['moves']
                or self.non_teaching(target['date'])):
            raise ValueError('Choose another regular lesson for the same subject and class.')
        plans = self.data['plans']
        if 'expected_target' in value and value['expected_target'] != plans.get(target_id):
            raise ValueError('The destination plan changed. Reopen the move editor and review it again.')
        original = plans.get(source_id)
        if not original or original.get('rescheduled_to'):
            raise ValueError('Save a lesson plan before transferring it to another lesson.')
        if plans.get(target_id, {}).get('rescheduled_to'):
            raise ValueError('Choose a destination that has not already been rescheduled.')
        new_plan = {**original, 'id': target_id, 'status': 'Planned', 'outcome_note': ''}
        updates = []
        linked = {task.get('lesson') for task in self.data['assessments'].values()
                  if task.get('planning') == 'Lesson plan'}
        affected = {source_id, target_id}
        if mode == 'merge':
            if value.get('expected_source') != original or 'expected_target' not in value:
                raise ValueError('The source changed. Reopen the lesson and compare again.')
            draft = value.get('draft')
            if not isinstance(draft,dict):
                raise ValueError('Review and save the merged draft first.')
            validated,_ = self.validate_change('plans',{**draft,'id':target_id,'status':'Planned','auto_weekly':'true'})
            new_plan = {**validated,'merged':True, 'library_ids':list(dict.fromkeys(original.get('library_ids',[])+plans.get(target_id,{}).get('library_ids',[])))}
            for name,_,_ in WEEKLY_FIELDS:
                new_plan[name] = ''
        if mode == 'shift':
            if (target['date'], target['slot']) < (source['date'], source['slot']):
                raise ValueError('Choose a later lesson to shift future plans.')
            # Periods held for no teaching (Subject Planner) are passed over.
            held = {k for record in self.data['lesson_sequences'].values()
                    if record.get('code') == target['code'] for k in record.get('held_slots', [])}
            carry = new_plan
            day = date.fromisoformat(target['date'])
            last = date(self.year, 12, 31)
            while carry and day <= last:
                day_key = day.isoformat()
                if not self.non_teaching(day_key):
                    for item in self.lesson_on(day_key):
                        key = item.get('id')
                        if (not key or key in self.data['moves'] or item['code'] != target['code']
                                or item['group'] != target['group'] or (day_key, item['slot']) < (target['date'], target['slot'])):
                            continue
                        previous = plans.get(key)
                        if previous and previous.get('rescheduled_to'):
                            continue
                        if key in linked and key != target_id:
                            continue
                        if key in held and key != target_id:
                            continue
                        affected.add(key)
                        updates.append({**carry, 'id': key})
                        carry = previous
                        if not carry:
                            break
                day += timedelta(days=1)
            if carry:
                raise ValueError('No empty lesson remains for this subject and class after the destination this year. Nothing changed. Clear a later revision plan, merge two later plans and clear the vacated plan, or move this lesson to a free period.')
        else:
            updates.append(new_plan)
        if affected & linked:
            raise ValueError('An affected lesson has a scheduled assessment. Move that lesson to a free period or adjust the assessment first.')
        source_status = 'Partly taught' if reason == 'Partly taught' else 'Deferred'
        return [*updates, {**original, 'status': source_status, 'rescheduled_to': target_id,
                           'reschedule_reason': reason, 'reschedule_note': note}], target_id

    @staticmethod
    def move_reason(value):
        reason = value.get('reason', '')
        note = value.get('reason_note', '')
        if reason not in ('', 'Not taught', 'Partly taught', 'Other') or not isinstance(note, str) or len(note) > 250:
            raise ValueError('Check the move reason and note.')
        if reason == 'Other' and not note.strip():
            raise ValueError('Enter a reason for the move.')
        return reason, note.strip()

    def moved_lessons_from(self, day):
        result = []
        for key, move in self.data['moves'].items():
            if key.split(':')[0] != day:
                continue
            try:
                original = self.original(key)
                target = self.positioned(original, move['date'], move['slot'])
            except ValueError:
                continue
            result.append({**original, 'target_date': move['date'], 'target_start': target['start'],
                           'reason': move.get('reason', ''), 'reason_note': move.get('reason_note', '')})
        return result

    def validate_move(self, key, day, slot, allow_closed=False):
        original = self.original(key)
        target = self.positioned(original, day, slot)
        if not allow_closed and self.non_teaching(day):
            raise ValueError('Choose a normal teaching day.')
        subject = self.subjects[original['code']]
        busy = self.lesson_on(day)
        if self.in_class(subject):
            busy += self.lesson_on(day, 'class')
        for item in busy:
            if item.get('id') == key:
                continue
            if item['start'] < target['end'] and target['start'] < item['end']:
                raise ValueError(f"This overlaps {item['name']} at {item['start']}–{item['end']}.")
        return original

    def versions_before(self, start):
        """The timetables in force before ISO date start, ending the day before it ('' = none)."""
        if not start or start <= self.seed['terms'][0]['start']:
            return []
        cut = (date.fromisoformat(start) - timedelta(days=1)).isoformat()
        kept = []
        for version in sorted(self.timetable.get('previous', []), key=lambda v: v['until']):
            kept.append({**version, 'until': min(version['until'], cut)})
            if version['until'] >= cut:
                return kept
        current = {key: self.grids[key] for key in ('classes', 'overlays', 'own', 'class_group')}
        return kept + [{**current, 'until': cut}]

    def validate_timetable(self, entered=None, activities=None, released=()):
        """Check the entered grids (by default the saved ones) against the subject list."""
        entered = entered or self.grids
        previous = entered.get('previous', self.timetable.get('previous', []))
        proposed_data = {**self.data, 'timetables': {'local': {**entered, 'schedule': self.seed['schedule'], 'revision': 0,
                                                               'previous': previous}},
                         'moves': {k: v for k, v in self.data['moves'].items() if k not in released}}
        if activities is not None:
            proposed_data['activities'] = activities
        proposed = Planner(self.seed, proposed_data)
        for duties in [self.timetable.get('duties', {}), *self.timetable.get('term_duties', {}).values()]:
            self.validate_duties(duties, proposed.subjects)
        names = {'classes': entered['classes'], 'overlays': entered['overlays'], 'own': {'': entered['own']}}
        for part, group in names.items():
            if not isinstance(group, dict):
                raise ValueError('The timetable has invalid data.')
            for name, grid in group.items():
                if (not isinstance(grid, dict) or set(grid) != {'A', 'B'}
                        or any(not isinstance(days, list) or len(days) != 5 for days in grid.values())
                        or any(not isinstance(day, list) or len(day) != 14 for days in grid.values() for day in days)):
                    raise ValueError('A timetable must include Week A and Week B, Monday to Friday.')
                for rotation, days in grid.items():
                    for weekday, blocks in enumerate(days):
                        bells = {bell['slot']: bell for bell in self.bells(weekday)}
                        for slot, code in enumerate(blocks, 1):
                            if code is None:
                                continue
                            if not isinstance(code, str) or code not in proposed.subjects:
                                raise ValueError('Choose a subject from your subject list.')
                            if slot not in bells or bells[slot]['activity']:
                                raise ValueError(f'Week {rotation}, {grids.DAYS[weekday]}, slot {slot} is reserved or outside teaching hours.')
        for rotation, weekday, slot, codes in proposed.clashes:
            start = next(bell['start'] for bell in self.bells(weekday) if bell['slot'] == slot + 1)
            described = ' and '.join(f"{proposed.subjects[c]['name']} ({proposed.subjects[c]['group']})" for c in codes)
            raise ValueError(f'Week {rotation}, {grids.DAYS[weekday]} at {start}: you would be teaching {described} at once.')
        for key, move in proposed.data['moves'].items():
            try:
                original = self.original(key)
                updated = proposed.validate_move(key, move['date'], move['slot'], allow_closed=True)
                if original['blocks'] != updated['blocks']:
                    raise ValueError('The original lesson has changed length.')
            except ValueError as exc:
                raise ValueError(
                    f'Resolve the moved lesson from {key[:10]} in My Week before changing the timetable. {exc}'
                ) from None

    def reattach(self, value):
        if not isinstance(value, dict):
            raise ValueError('Choose a saved plan and an available lesson.')
        source, target = value.get('id'), value.get('target')
        if not isinstance(source, str) or not isinstance(target, str):
            raise ValueError('Choose a saved plan and an available lesson.')
        plan = self.data['plans'].get(source)
        if not plan or source in self.data['moves'] or target in self.data['plans']:
            raise ValueError('The old plan or the destination is no longer available.')
        if monday_for(source[:10]) != monday_for(target[:10]):
            raise ValueError('Choose a lesson in the same timetable week.')
        try:
            self.original(source)
        except ValueError:
            pass
        else:
            raise ValueError('This plan is still attached to a lesson.')
        lesson = self.original(target)
        effective_date = self.data['moves'].get(target, lesson)['date']
        if lesson['code'] != source.rsplit(':', 1)[-1] or self.non_teaching(effective_date):
            raise ValueError('Choose an available teaching lesson for the same subject.')
        return source, {**plan, 'id': target}

    def validate_change(self, collection, value, *, validate_dependencies=True):
        if collection not in (*COLLECTIONS, 'settings') or not isinstance(value, dict):
            raise ValueError('Unknown change.')
        if collection == 'catalogue':raise ValueError('Use My teaching subjects to update the catalogue.')
        if collection == 'checklist':raise ValueError('Change sections on the ATP Checklists page.')
        if collection == 'library_edits':raise ValueError('Edit library lessons on the Lesson Library page.')
        if collection == 'marks':raise ValueError('Change marks on the Marks and moderation page.')
        if collection == 'swaps':raise ValueError('Change a lesson\'s subject in the lesson editor.')
        if collection in ('school_timetable', 'educators'):raise ValueError('Change educators in Settings → Educators.')
        if collection == 'navigation':
            tabs = value.get('tabs')
            if not isinstance(tabs, list) or len(tabs) > len(NAVIGATION_TABS) + len(REPORT_TABS):
                raise ValueError('Reload Settings and try saving the sidebar tabs again.')
            configured = {}
            for tab in tabs:
                if (not isinstance(tab, dict) or tab.get('key') not in (*NAVIGATION_TABS, *REPORT_TABS)
                        or not isinstance(tab.get('visible'), bool) or tab['key'] in configured):
                    raise ValueError('Each sidebar tab needs one position and a visibility choice.')
                configured[tab['key']] = tab['visible']
            if not all(key in configured for key in NAVIGATION_TABS):
                raise ValueError('Reload Settings and try saving the sidebar tabs again.')
            for key in REPORT_TABS:
                configured.setdefault(key, False)
            return {'id': 'local', 'layout': NAVIGATION_LAYOUT, 'tabs': [{'key': key, 'visible': visible}
                                            for key, visible in configured.items()]}, False

        def field(name, limit=3000, required=False):
            raw = value.get(name, '')
            if not isinstance(raw, str) or len(raw) > limit:
                raise ValueError(f'Check the length of {name}.')
            raw = raw.strip()
            if required and not raw:
                raise ValueError(f'Enter {name}.')
            return raw

        def choice(name, options):
            raw = field(name, 200, True)
            if raw not in options:
                raise ValueError(f'Choose a valid {name}.')
            return raw

        def entered_date(name, optional=False):
            return iso_date(field(name, 20), self.year, optional)

        def integer(name, low, high):
            raw = field(name, 8, True)
            if not raw.isascii() or not raw.isdecimal() or not low <= int(raw) <= high:
                raise ValueError(f'Enter {name} between {low} and {high}.')
            return int(raw)

        key = field('id', 100)
        remove = value.get('delete') is True
        if collection == 'timetables':
            if value.get('revision') != self.timetable['revision']:
                raise ValueError('The timetable has changed in another tab. Reload before editing.')
            class_group = value.get('class_group', self.class_group())
            if not isinstance(class_group, str) or len(class_group) > 80:
                raise ValueError('Choose the class for the class timetable.')
            if 'classes' in value:
                entered = {'classes': value.get('classes'), 'overlays': value.get('overlays', {}),
                           'own': value.get('own') or grids.empty(), 'class_group': class_group}
            else:
                # A single schedule (Excel import): my lessons come from it; other teachers' stay.
                schedule = value.get('schedule')
                if (not isinstance(schedule, dict) or set(schedule) != {'A', 'B'}
                        or any(not isinstance(days, list) or len(days) != 5 for days in schedule.values())
                        or any(not isinstance(day, list) or len(day) != 14 for days in schedule.values() for day in days)):
                    raise ValueError('Provide both Week A and Week B, Monday to Friday.')
                entered = grids.from_schedule(schedule, self.subjects)
                for name, grid in self.grids['classes'].items():
                    target = entered['classes'].setdefault(name, grids.empty())
                    for r, d, s in grids.positions():
                        code = grid[r][d][s]
                        if code and name != class_group and not self.subjects.get(code, {}).get('teaches') and not target[r][d][s]:
                            target[r][d][s] = code
                entered.update(overlays=self.grids['overlays'], class_group=class_group)
            entered['previous'] = self.timetable.get('previous', [])
            entered['from'] = self.timetable.get('from', '')
            if 'from' in value:
                entered['from'] = iso_date(value['from'], self.year, optional=True)
                entered['previous'] = self.versions_before(entered['from'])
            self.validate_timetable(entered, released=value.get('released', ()))
            duties = self.validate_duties(value.get('duties', self.timetable.get('duties', {})), self.subjects)
            terms = value.get('term_duties', self.timetable.get('term_duties', {}))
            if not isinstance(terms, dict) or {str(k) for k in terms} - {'1', '2', '3', '4'}:
                raise ValueError('Duties belong to Terms 1 to 4.')
            return {'id': 'local', **entered, 'schedule': grids.derive(entered, self.subjects)[0], 'duties': duties,
                    'term_duties': {str(k): self.validate_duties(v, self.subjects) for k, v in terms.items()},
                    'revision': self.timetable['revision'] + 1}, False

        if collection == 'activities':
            code = field('code', 12, True).upper()
            if not re.fullmatch(r'[A-Z0-9][A-Z0-9-]{0,11}', code):
                raise ValueError('Use a code of up to 12 letters, digits or hyphens.')
            existing = self.subjects.get(code)
            if (key and (key != code or not existing)) or (not key and existing):
                raise ValueError('Choose a new activity code. Existing codes stay the same.')
            if remove:
                if self.on_timetable(code):
                    raise ValueError('This is still on the timetable. Choose "Delete and clear from timetable".')
                saved = {'plans': 'lesson plan', 'moves': 'moved lesson', 'topics': 'teaching plan topic', 'assessments': 'assessment'}
                linked = [f'{n} {label}{"s" if n > 1 else ""}' for coll, label in saved.items()
                          if (n := sum(r.get('code') == code or k.endswith(':' + code) for k, r in self.data[coll].items()))]
                if linked:
                    raise ValueError(f'{existing["name"]} has {", ".join(linked)}, so it cannot be deleted. Choose "Hide" to take it off your lists and keep that work.')
                return {'id': code}, True
            grid = choice('grid', ('Class', 'Other'))
            previous=existing or {}
            alias=(value.get('short_code') or previous.get('short_code') or code).strip().upper()
            if not re.fullmatch(r'[A-Z0-9][A-Z0-9-]{0,11}',alias):raise ValueError('Use up to 12 letters, digits or hyphens for the activity code.')
            colour=value.get('colour',previous.get('colour',''))
            if colour and not re.fullmatch(r'#[a-fA-F0-9]{6}',colour):raise ValueError('Choose a valid subject colour.')
            if not colour:colour=colours.pick(a.get('colour') for k,a in self.subjects.items() if k!=code)
            target = field('required', 8)
            hours = str(value.get('hours') or '').strip()
            if hours:
                if not re.fullmatch(r'\d{1,2}(?:\.\d{1,2})?', hours) or float(hours) * 4 % 1:
                    raise ValueError('Enter the weekly hours, for example 4 or 4.5.')
                target = str(float(hours) * 2)
            addon = value.get('addon', previous.get('addon', False)) in (True, 'true')
            towards = value.get('counts_towards', previous.get('counts_towards', ''))
            if not isinstance(towards, str) or len(towards) > 60:
                raise ValueError('Choose the subject this activity counts towards.')
            required = None
            if target:
                if not re.fullmatch(r'\d{1,3}(?:\.5|\.0)?', target):
                    raise ValueError('Enter a lesson target in steps of half a lesson.')
                required = float(target)
            record = dict(id=code, code=code, name=field('name', 100, True),
                          group=field('group', 80, True), grid=grid,
                          teaches=value.get('teaches') in (True, 'on', 'true') or (grid == 'Other' and not addon),
                          required=required,
                          basis=existing.get('basis', '') if existing and required == existing.get('required')
                          else 'Teacher target' if required is not None else '')
            record.update({k:previous[k] for k in ('template','phase','catalogue_group','selected') if k in previous})
            if addon:
                record.update(addon=True, counts_towards=towards.strip().upper())
            elif grid == 'Class' and towards.strip():
                # A subject that is part of another one (PE within Life Orientation).
                record['counts_towards'] = towards.strip().upper()
            record.update(short_code=alias,colour=colour)
            import school_timetable
            chosen = school_timetable.check_subject_educators(value.get('educators', previous.get('educators')))
            if chosen:
                record['educators'] = chosen
            import subject_staff
            for field in subject_staff.FIELDS:
                person = subject_staff.name(value.get(field, previous.get(field, '')))
                if person:
                    record[field] = person
            if grid == 'Other' and existing and existing.get('duty'):
                record['duty'] = True
            if validate_dependencies:
                self.validate_timetable(activities={**self.data['activities'], code: record})
            return record, False

        if collection == 'settings':
            current = self.data['settings']
            anchor = entered_date('anchor')
            if date.fromisoformat(anchor).weekday():
                raise ValueError('The Week A anchor must be a Monday.')
            delta = (date.fromisoformat(anchor) - date.fromisoformat(current['anchor'])).days // 7
            if delta % 2 and self.data['moves']:
                raise ValueError('Restore moved lessons before changing the rotation pattern.')
            record = {'id': 'local', 'anchor': anchor, 'confirmed': value.get('confirmed') is True}
            starts = value.get('term_starts', current.get('term_starts'))
            if starts is not None:
                if not isinstance(starts, dict) or set(starts) != {str(t['number']) for t in self.seed['terms']} \
                        or any(v not in ('A', 'B') for v in starts.values()):
                    raise ValueError('Choose Week A or Week B for the start of each term.')
                record['term_starts'] = dict(sorted(starts.items()))
            return record, False

        if collection == 'rotation':
            iso_date(key, self.year)
            if date.fromisoformat(key).weekday():
                raise ValueError('The override must start on a Monday.')
            end = (date.fromisoformat(key) + timedelta(days=6)).isoformat()
            if any(key <= move_id[:10] <= end or key <= move['date'] <= end
                   for move_id, move in self.data['moves'].items()):
                raise ValueError('Restore moved lessons in this week before changing its rotation.')
            if remove:
                return {'id': key}, True
            record = {'id': key, 'rotation': choice('rotation', ('A', 'B'))}
            if value.get('follow') in (True, 'true', 'Yes'):
                record['follow'] = True
            return record, False

        if remove:
            item = self.data[collection].get(key)
            if not item or (collection == 'events' and item['kind'] in ('Staff day', 'Holiday')):
                raise ValueError('This record cannot be removed.')
            if collection == 'moves':
                original = self.original(key)
                if not self.non_teaching(original['date']):
                    self.validate_move(key, original['date'], original['slot'])
            if collection == 'topics' and any(plan['topic'] == key for plan in self.data['plans'].values()):
                raise ValueError('This topic is linked to a lesson plan.')
            return {'id': key}, True

        if collection == 'plans':
            lesson = self.original(key)
            topic_id = field('topic', 100)
            topic = self.data['topics'].get(topic_id)
            if topic_id and (not topic or topic['code'] != lesson['code']):
                raise ValueError('Choose a topic for this subject.')
            previous = self.data['plans'].get(key, {})
            carry = {name: previous[name] for name in ('merged', 'rescheduled_to', 'reschedule_reason', 'reschedule_note', 'outcome_note', 'library_ids', 'library_revision', 'library_basis', 'library_module', 'library_section') if name in previous}
            if 'library_module' in value or 'library_section' in value:
                import library_store
                module, section = value.get('library_module', ''), value.get('library_section', '')
                if not isinstance(module, str) or not isinstance(section, str) or len(module) > 100 or len(section) > 120:
                    raise ValueError('Choose a topic and sub-topic from the lesson library.')
                found = library_store.MODULES.get(module)
                if module and not found and module != previous.get('library_module'):
                    raise ValueError('Choose a topic from the lesson library.')
                if section and found and section not in {x['id'] for x in found[1]['sections']}:
                    raise ValueError('Choose a sub-topic of the chosen topic.')
                if section and not module:
                    raise ValueError('Choose a topic before the sub-topic.')
                carry.update(library_module=module, library_section=section)
            if 'library_ids' in value:
                import lesson_library, library_store
                ids=value['library_ids']
                if isinstance(ids,str):
                    try:ids=json.loads(ids)
                    except ValueError:raise ValueError('Choose valid library lessons.')
                if not isinstance(ids,list) or not 1<=len(ids)<=10 or any(not isinstance(k,str) for k in ids):raise ValueError('Choose valid library lessons.')
                # A plan keeps its existing links even if that library has since been removed.
                if ids!=previous.get('library_ids'):
                    if not lesson_library.compatible(self,lesson['code'],ids):raise ValueError('Choose library lessons for the matching subject and grade.')
                    library=library_store.LESSONS[ids[0]][0]
                    carry.update(library_ids=ids,library_revision=library['revision'],library_basis=library['id'])
            return dict(id=key, topic=topic_id, title=field('title', 140), **carry,
                        status=choice('status', PLAN_STATUS),
                        **{name: field(name) if name in value else previous.get(name, '')
                           for name in LESSON_FIELDS},
                        **{name: '' if value.get('auto_weekly') == 'true'
                           and (value.get(base, previous.get(base, '')) != previous.get(base, '')
                                or (name == 'weekly_activities' and value.get('exercises', previous.get('exercises', '')) != previous.get('exercises', '')))
                           else field(name, limit) if name in value else previous.get(name, '')
                           for (name, _, limit), base in zip(WEEKLY_FIELDS, ('title', 'objectives', 'activities', 'homework'))}), False

        if collection == 'daily':
            iso_date(key, self.year)
            previous = self.data['daily'].get(key, {})
            fields = [('focus', 140), ('priorities', 3000), ('admin', 3000), ('reflection', 3000), ('next_week', 250)]
            fields.extend((name, COMMITMENT_LIMIT) for name, _, _ in DAY_COMMITMENTS)
            return dict(id=key, **{name: field(name, limit) if name in value else previous.get(name, '')
                                   for name, limit in fields}), False

        if collection == 'moves':
            if self.data['plans'].get(key, {}).get('rescheduled_to'):
                raise ValueError('Open the destination plan to move it again.')
            day = entered_date('date')
            slot = integer('slot', 1, 14)
            original = self.validate_move(key, day, slot)
            restore = day == original['date'] and slot == original['slot']
            reason, note = self.move_reason(value)
            return {'id': key, 'date': day, 'slot': slot, 'reason': reason, 'reason_note': note}, restore

        key = key or uuid4().hex
        if not re.fullmatch(r'[A-Za-z0-9-]+', key):
            raise ValueError('Invalid record ID.')
        title = field('title', 140, True)
        existing = self.data[collection].get(key)
        if collection == 'events':
            if existing and existing['kind'] in ('Holiday', 'Staff day'):
                raise ValueError('The published calendar entry is read-only.')
            audience = (existing or {}).get('audience', EVENT_AUDIENCES[0])
            if 'audience' in value:
                audience = choice('audience', EVENT_AUDIENCES)
            first, last = entered_date('date'), entered_date('end', True)
            if last and last < first:
                raise ValueError('The last day must be on or after the first day.')
            if last and (date.fromisoformat(last) - date.fromisoformat(first)).days > 92:
                raise ValueError('An event can last up to three months.')
            record = dict(id=key, title=title, date=first,
                          kind=event_kind(value.get('kind', '')), audience=audience, notes=field('notes'))
            if last and last != first:
                record['end'] = last
            return record, False

        code = field('code', 200, True)
        if code not in self.subjects:
            raise ValueError(f'{code} is not one of your subjects. Choose your subjects under Settings → Subjects and classes, '
                             'or restore a backup that has them, then try again.')
        term = integer('term', 1, 4)
        if collection == 'topics':
            if existing and code != existing['code'] and any(
                    plan['topic'] == key for plan in self.data['plans'].values()):
                raise ValueError('This topic is linked to a lesson. Keep its original subject.')
            previous = self.topic_details(existing or {})
            return dict(id=key, code=code, term=term, title=title, pacing=field('pacing', 80),
                        source=previous.get('source', ''), page=previous.get('page'),
                        **{name: existing[name] for name in ('library_module','library_revision') if existing and name in existing},
                        **{name: field(name, limit) if name in value else previous.get(name, '')
                           for name, _, limit in TOPIC_FIELDS}), False

        start, end = entered_date('start', True), entered_date('end', True)
        if end and (not start or end < start):
            raise ValueError('The end date must be on or after the start date.')
        status = choice('status', ASSESSMENT_STATUS)
        if status in ('Scheduled', 'Completed') and not start:
            raise ValueError('Set a start date for a scheduled or completed assessment.')
        planning = (choice('planning', ('Assessment only', 'Lesson plan', 'Due-date note'))
                    if value.get('planning') else (existing or {}).get('planning') or 'Assessment only')
        lesson = field('lesson', 100) if 'lesson' in value else (existing or {}).get('lesson', '')
        if planning == 'Lesson plan':
            if not start or self.non_teaching(start) or not any(
                    item.get('id') == lesson and item.get('code') == code for item in self.lesson_on(start)):
                raise ValueError('Choose a scheduled lesson for this subject on the assessment start date.')
        else:
            lesson = ''
        if planning == 'Due-date note' and not (end or start):
            raise ValueError('Set the assessment date or window end for the due-date note.')
        return dict(id=key, title=title, code=code, term=term, planning=planning, lesson=lesson, kind=field('kind', 80, True),
                    marks=integer('marks', 0, 999) if field('marks', 8) else '', start=start, end=end,
                    pre=entered_date('pre', True), post=entered_date('post', True),
                    status=status, notes=field('notes'),
                    **{key: field(key, limit) if key in value else (existing or {}).get(key, '')
                       for key, _, limit in ASSESSMENT_PROGRAMME_FIELDS}), False
