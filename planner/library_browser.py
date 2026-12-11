"""Lesson Library page: browse a library, keep the teacher's own edits of its lessons, and add lessons to a class.

A teacher's edit of a library lesson is a ``library_edits`` record (id = lesson id) in the workspace, so it is
backed up, undoable in History and kept when a newer revision of the library is imported. ``use`` says which
version (``edited`` or ``original``) is put into lesson plans.
"""
import hashlib, json
from contextlib import closing
from datetime import date

import library_store as libs
import lesson_library
from planner import Planner

TEXT_FIELDS = (('activities', 3000), ('assessment', 3000), ('homework', 3000), ('resources', 3000),
               ('safety', 1000), ('teacher_note', 3000))
LIST_FIELDS = ('content_points', 'objectives', 'success_criteria')
MAX_STAGES = 12


def effective(p, lesson_id):
    """The library lesson as it goes into plans: the teacher's edit when they chose it, else the original."""
    library, lesson = libs.LESSONS[lesson_id]
    edit = p.data.get('library_edits', {}).get(lesson_id) if p is not None else None
    if not edit or edit.get('use') != 'edited':
        return lesson
    merged = {**lesson, **edit['lesson']}
    merged.pop('weekly', None)  # The library's short weekly summary no longer matches an edited lesson.
    return merged


def _taught(p, library):
    codes = lesson_library.taught_codes(p)
    return [c for c in codes if libs.matches(c, p.subjects[c], library)]


def overview(store, library_id=''):
    p = store.snapshot()
    available = sorted(libs.LIBRARIES.values(), key=lambda l: (l['grade'], l['title']))
    chosen = next((l for l in available if l['id'] == library_id), None)
    if chosen is None and available:
        taught = [l for l in available if _taught(p, l)]
        chosen = (taught or available)[0]
    result = dict(libraries=[dict(id=l['id'], title=l['title'], subject=l['subject_template'], grade=l['grade'],
                                  lessons=len(l['lessons'])) for l in available],
                  library=chosen, edits={}, classes=[], planned={}, today=date.today().isoformat())
    if not chosen:
        return result
    ids = {l['id'] for l in chosen['lessons']}
    result['edits'] = {k: v for k, v in p.data['library_edits'].items() if k in ids}
    codes = _taught(p, chosen)
    result['classes'] = [dict(code=c, group=p.subjects[c]['group'], name=p.subjects[c]['name']) for c in codes]
    for key, plan in p.data['plans'].items():
        code = key.rsplit(':', 1)[-1]
        if code in codes and not plan.get('rescheduled_to'):
            for k in plan.get('library_ids', []):
                if k in ids:
                    result['planned'].setdefault(k, []).append(dict(code=code, group=p.subjects[code]['group'], date=key[:10]))
    return result


def _clean_lesson(original, value):
    if not isinstance(value, dict):
        raise ValueError('Enter the lesson.')
    out = {}
    title = value.get('title')
    if not isinstance(title, str) or not title.strip() or len(title) > libs.TITLE_LIMIT:
        raise ValueError(f'Enter a lesson title of at most {libs.TITLE_LIMIT} characters.')
    out['title'] = ' '.join(title.split())
    for name, limit in TEXT_FIELDS:
        raw = value.get(name, original.get(name, ''))
        if not isinstance(raw, str) or len(raw) > limit:
            raise ValueError(f'Shorten the {name.replace("_", " ")} to {limit} characters.')
        out[name] = raw.strip()
    for name in LIST_FIELDS:
        raw = value.get(name, original.get(name, []))
        if not isinstance(raw, list) or len(raw) > 30 or any(not isinstance(x, str) or len(x) > 600 for x in raw):
            raise ValueError('Keep each line under 600 characters.')
        out[name] = [' '.join(x.split()) for x in raw if x.strip()]
    if not out['content_points']:
        out['content_points'] = [out['title']]
    stages = value.get('stages', original.get('stages', []))
    if not isinstance(stages, list) or len(stages) > MAX_STAGES:
        raise ValueError(f'Use at most {MAX_STAGES} lesson steps.')
    clean = []
    for stage in stages:
        if not isinstance(stage, dict):
            raise ValueError('Check the lesson steps.')
        minutes, name, text = stage.get('minutes'), stage.get('title', ''), stage.get('instructions', '')
        if type(minutes) is not int or not 0 <= minutes <= 240:
            raise ValueError('Enter the minutes of each lesson step (0 to 240).')
        if not isinstance(name, str) or not isinstance(text, str) or len(name) > 80 or len(text) > 1500:
            raise ValueError('Shorten the lesson step.')
        if name.strip() or text.strip():
            clean.append(dict(minutes=minutes, title=name.strip() or 'Step', instructions=text.strip()))
    out['stages'] = clean
    diff = value.get('differentiation', original.get('differentiation', {}))
    if not isinstance(diff, dict) or any(not isinstance(diff.get(k, ''), str) or len(diff.get(k, '')) > 1500
                                         for k in ('support', 'extension')):
        raise ValueError('Shorten the support or extension notes.')
    out['differentiation'] = dict(support=diff.get('support', '').strip(), extension=diff.get('extension', '').strip())
    out['estimated_minutes'] = sum(s['minutes'] for s in clean) or original.get('estimated_minutes', 60)
    return out


def save_edit(store, value):
    """Save, switch or remove the teacher's version of one library lesson."""
    key = value.get('id')
    if not isinstance(key, str) or key not in libs.LESSONS:
        raise ValueError('This lesson is no longer in your libraries. Reload the page.')
    library, original = libs.LESSONS[key]
    action = value.get('action')
    with closing(store.connect()) as conn, conn:
        conn.execute('BEGIN IMMEDIATE')
        p = Planner(store.seed, store.read(conn))
        before = p.data['library_edits'].get(key)
        if action == 'remove':
            if not before:
                return dict(id=key, removed=False)
            with store.journal(conn, 'Remove my edit of a library lesson'):
                conn.execute("DELETE FROM records WHERE collection='library_edits' AND id=?", (key,))
            return dict(id=key, removed=True)
        if action == 'use':
            use = value.get('use')
            if use not in ('edited', 'original') or not before:
                raise ValueError('Choose the original or your edited version.')
            with store.journal(conn, 'Choose a library lesson version'):
                store.put(conn, 'library_edits', {**before, 'use': use})
            return dict(id=key, use=use)
        if action != 'save':
            raise ValueError('Use the Lesson Library page to edit lessons.')
        lesson = _clean_lesson(original, value.get('lesson'))
        record = dict(id=key, library=library['id'], based_on_revision=original.get('revision', 1),
                      library_revision=library['revision'], use='edited', saved=date.today().isoformat(), lesson=lesson)
        with store.journal(conn, 'Edit a library lesson'):
            store.put(conn, 'library_edits', record)
    return dict(id=key, use='edited')


# --- Adding ticked lessons to a class -------------------------------------

def _empty(plan):
    """A period with no plan, or with only a topic and sub-topic chosen, can take a lesson."""
    if not plan:
        return True
    content = ('title', 'objectives', 'activities', 'resources', 'assessment', 'differentiation', 'homework', 'exercises')
    return not plan.get('library_ids') and not any(str(plan.get(k) or '').strip() for k in content)


def _request(p, v):
    code, library_id, ids = v.get('code'), v.get('library'), v.get('lessons')
    library = libs.LIBRARIES.get(library_id)
    if not library or code not in _taught(p, library):
        raise ValueError('Choose a class that uses this library.')
    if not isinstance(ids, list) or not 1 <= len(ids) <= 300 or len(set(ids)) != len(ids):
        raise ValueError('Tick the lessons to add.')
    order = {l['id']: n for n, l in enumerate(library['lessons'])}
    if any(k not in order for k in ids):
        raise ValueError('Tick lessons from this library.')
    return code, library, sorted(ids, key=order.get)


def plan(p, v):
    """Assign the ticked lessons, in library order, to the first free periods from today in each lesson's term."""
    code, library, ids = _request(p, v)
    today = date.today().isoformat()
    planned = {k for key, rec in p.data['plans'].items() if key.endswith(':' + code) and not rec.get('rescheduled_to')
               for k in rec.get('library_ids', [])}
    rows, skipped, unplaced, requests = [], [], [], []
    for term in (1, 2, 3, 4):
        wanted = [k for k in ids if libs.LESSONS[k][1]['term'] == term]
        if not wanted:
            continue
        already = [k for k in wanted if k in planned]
        skipped += already
        wanted = [k for k in wanted if k not in planned]
        free = [s for s in lesson_library.term_slots(p, code, term)
                if s['date'] >= today and not s['held'] and not s['buffer'] and not s['assessments'] and _empty(s['plan'])]
        fits = wanted[:len(free)]
        unplaced += wanted[len(free):]
        if fits:
            requests.append(dict(code=code, term=term, template_ids=fits, slots=[s['id'] for s in free[:len(fits)]],
                                 mode='load', allow_replace=True, allow_conditional=True, allow_overrun=True))
            for k, s in zip(fits, free):
                rows.append(dict(lesson=k, title=effective(p, k)['title'], date=s['date'], start=s['start'], end=s['end']))
    changes, warnings = [], []
    for r in requests:
        c, w = lesson_library.prepare(p, r)
        changes += c
        warnings += [x for x in w if 'minutes' not in x]
    title = lambda k: effective(p, k)['title']
    return dict(rows=rows, skipped=[title(k) for k in skipped], unplaced=[title(k) for k in unplaced],
                warnings=list(dict.fromkeys(warnings)), group=p.subjects[code]['group']), changes


def _receipt(changes, v):
    return hashlib.sha256(json.dumps([v, changes], sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def add_preview(store, v):
    p = store.snapshot()
    result, changes = plan(p, v)
    return dict(result, receipt=_receipt(changes, v))


def add_apply(store, body):
    v, token = body.get('request'), body.get('receipt')
    if not isinstance(v, dict) or not isinstance(token, str):
        raise ValueError('Check the lessons to add first.')
    with closing(store.connect()) as conn, conn:
        conn.execute('BEGIN IMMEDIATE')
        p = Planner(store.seed, store.read(conn))
        result, changes = plan(p, v)
        if _receipt(changes, v) != token:
            raise ValueError('Your timetable or plans changed. Check the lessons to add again.')
        with store.journal(conn, 'Add library lessons to ' + result['group']):
            for collection, _, _, after in changes:
                store.put(conn, collection, after)
    return dict(added=len(changes))
