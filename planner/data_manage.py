"""Data management: what is on this computer, by grade and subject.

Each subject has Annual Teaching Plan topics (`atp`), Programme of Assessment tasks (`poa`) and lesson plans
(`plans`). A green tick shows the information, and adds it from the CAPS starter data when the subject has none.
Unticking hides it (the records stay and come back when ticked again). The red cross deletes what was saved,
after a copy of the planner is made; the starter data stays available to add again.
"""
from contextlib import closing

import data_admin, framework_import, school
from planner import Planner

KINDS = {'atp': 'topics', 'poa': 'assessments'}
LABELS = {'atp': 'Annual Teaching Plan', 'poa': 'Programme of Assessment', 'plans': 'Lesson plans'}
GENERAL = {'events': 'Calendar events you added', 'daily': 'Daily and weekly notes',
           'classes': 'Class registers and learner information', 'history': 'Change history (undo records)'}


def hidden(planner):
    items = planner.data['navigation'].get('hidden', {}).get('items', [])
    return {item for item in items if isinstance(item, str)}


def hidden_codes(planner, kind):
    return {item.split(':')[0] for item in hidden(planner) if item.endswith(':' + kind)}


def _subjects(planner):
    for code, item in planner.subjects.items():
        grade = school.grade_of(item.get('group'))
        if grade and item.get('grid', 'Class') == 'Class' and not item.get('addon'):
            yield code, item, grade


def tree(store):
    planner = store.snapshot()
    off = hidden(planner)
    by_grade = {}
    for code, item, grade in _subjects(planner):
        counts = {'atp': sum(1 for t in planner.data['topics'].values() if t.get('code') == code),
                  'poa': sum(1 for t in planner.data['assessments'].values() if t.get('code') == code),
                  'plans': len(data_admin._selected(planner, 'plans', 0, code))}
        available = {'atp': 0, 'poa': 0}
        if grade.isdigit() and 1 <= int(grade) <= 9:
            unit, short = framework_import._framework_parts(int(grade), item)
            if unit:
                available = {'atp': sum(1 for r in unit['topics'] if r['code'] == short),
                             'poa': sum(1 for r in unit['tasks'] if r['code'] == short)}
        if not any(counts.values()) and not any(available.values()) and item.get('selected') is False:
            continue
        nodes = [dict(key=f'{code}:{kind}', kind=kind, label=LABELS[kind], count=counts[kind],
                      available=available.get(kind, 0), hidden=f'{code}:{kind}' in off, builtin=kind in KINDS)
                 for kind in ('atp', 'poa', 'plans')]
        by_grade.setdefault(grade, []).append(dict(
            code=code, name=f'{item.get("group", "")} · {item.get("name", code)}', teaches=bool(item.get('teaches')),
            nodes=nodes))
    order = lambda grade: (0, int(grade)) if grade.isdigit() else (1, grade)
    counts = {key: len(data_admin._selected(planner, key, 0, '')) for key in ('events', 'daily')}
    with closing(store.connect()) as conn:
        counts['classes'] = conn.execute('SELECT count(*) FROM registers').fetchone()[0]
        counts['history'] = conn.execute('SELECT count(*) FROM history').fetchone()[0]
    return dict(grades=[dict(grade=g, subjects=sorted(by_grade[g], key=lambda s: s['name'])) for g in sorted(by_grade, key=order)],
                general=[dict(key=k, label=v, count=counts[k], permanent=k in ('classes', 'history')) for k, v in GENERAL.items()])


def _split(key):
    code, _, kind = key.rpartition(':')
    if kind not in LABELS or not code:
        raise ValueError('Choose information from the list.')
    return code, kind


def apply(store, value):
    lists = {}
    for name in ('add', 'show', 'hide', 'delete'):
        found = value.get(name, [])
        if not isinstance(found, list) or any(not isinstance(k, str) for k in found):
            raise ValueError('Choose information from the list.')
        lists[name] = list(dict.fromkeys(found))
    done = dict(added=0, shown=0, hidden=0, deleted=0)
    planner = store.snapshot()
    known = {code: (item, grade) for code, item, grade in _subjects(planner)}
    # Delete first (permanent items get a copy made by the caller), then hide, show, add.
    for key in lists['delete']:
        if key in GENERAL:
            request = dict(categories=[key])
            data_admin.remove(store, {**request, 'receipt': data_admin.preview(store, request)['receipt']})
            done['deleted'] += 1
            continue
        code, kind = _split(key)
        if code not in known:
            raise ValueError('That subject is no longer here.')
        category = {'atp': 'topics', 'poa': 'assessments', 'plans': 'plans'}[kind]
        request = dict(categories=[category], term=0, code=code)
        found = data_admin.preview(store, request)
        if found['total']:
            data_admin.remove(store, {**request, 'receipt': found['receipt']})
        done['deleted'] += found['total']
    off = hidden(store.snapshot())
    off = (off | {k for k in lists['hide'] if _split(k)[1] in KINDS}) - set(lists['show']) - set(lists['add'])
    off -= {k for k in lists['delete'] if k not in GENERAL}
    done.update(hidden=len(lists['hide']), shown=len(lists['show']))
    with closing(store.connect()) as conn, conn:
        conn.execute('BEGIN IMMEDIATE')
        with store.journal(conn, 'Data management'):
            store.put(conn, 'navigation', {'id': 'hidden', 'items': sorted(off)})
            planner = Planner(store.seed, store.read(conn))
            by_group = {}
            for key in lists['add']:
                code, kind = _split(key)
                if kind not in KINDS or code not in known:
                    continue
                by_group.setdefault(known[code][0].get('group'), {}).setdefault(code, {})[kind] = True
            for group, choices in by_group.items():
                for collection, record in framework_import.records(planner, group, choices):
                    store.put(conn, collection, record)
                    done['added'] += 1
    return done


def describe(value):
    """A short note for the copy saved before a data management change."""
    parts = [f'{label} {len(value.get(name, []))}' for name, label in
             (('add', 'add'), ('show', 'show'), ('hide', 'hide'), ('delete', 'delete')) if isinstance(value.get(name), list) and value.get(name)]
    return 'Data management: ' + (', '.join(parts) or 'no changes')
