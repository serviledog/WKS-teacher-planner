"""Changing the timetable during the year.

A new timetable applies from a chosen date. Earlier dates keep the timetable that was in
force, so lessons already taught stay as they were. Plans for lessons from that date on
follow the new periods in the same order, term by term, unless the teacher keeps them on
their dates. Nothing is saved until the reviewed change is applied.
"""
import hashlib
import json
from contextlib import closing
from datetime import date, timedelta

from planner import Planner

MODES = ('move', 'keep')
UNPLACED = 100  # Slot numbers from here on are never real periods: the plan waits in its week.


def default_start(p, today=None):
    """Tomorrow during the school year; '' (the whole year) before it starts or after it ends."""
    tomorrow = ((today or date.today()) + timedelta(days=1)).isoformat()
    first, last = p.seed['terms'][0]['start'], p.seed['terms'][-1]['end']
    return tomorrow if first < tomorrow <= last else ''


def lessons(p, start, skip):
    """{(code, term): [lesson ids in teaching order]} from ISO date start, leaving out ids in skip."""
    found = {}
    day, last = date.fromisoformat(start), date.fromisoformat(p.seed['terms'][-1]['end'])
    while day <= last:
        key = day.isoformat()
        term = p.term(key)
        if term and not p.non_teaching(key):
            for item in sorted(p.lesson_on(key), key=lambda i: i['start']):
                if item['kind'] == 'lesson' and item['id'] not in skip:
                    found.setdefault((item['code'], term['number']), []).append(item)
        day += timedelta(days=1)
    return found


def spread(planned, count):
    """New positions for plans at old positions, keeping their order and, where they fit, their place."""
    placed, previous = [], -1
    fitting = planned[:count]
    for k, old in enumerate(fitting):
        position = max(previous + 1, min(old, count - (len(fitting) - k)))
        placed.append(position)
        previous = position
    return placed


def build(p, request):
    if not isinstance(request, dict) or not isinstance(request.get('timetable'), dict):
        raise ValueError('Save the timetable again.')
    mode = request.get('mode', 'move')
    if mode not in MODES:
        raise ValueError('Choose what happens to your planned lessons.')
    start = request.get('from', default_start(p))
    if not isinstance(start, str):
        raise ValueError('Choose the date the new timetable applies from.')
    first, last = p.seed['terms'][0]['start'], p.seed['terms'][-1]['end']
    if start and not first <= start <= last:
        raise ValueError('Choose a date in this school year.')
    begin = start or first
    plans, moves = p.data['plans'], p.data['moves']
    # Moved lessons on or after the change date are released: their plans follow the new periods.
    released = {k for k, m in moves.items() if k[:10] >= begin and m['date'] >= begin} if mode == 'move' else set()
    record, _ = p.validate_change('timetables', {**request['timetable'], 'from': start, 'released': sorted(released)})
    data = {**p.data, 'timetables': {'local': record}, 'moves': {k: v for k, v in moves.items() if k not in released}}
    new = Planner(p.seed, data)
    kept = set(data['moves'])
    mapping, rows = follow(p, new, begin, kept, mode)
    changes = records(p, record, released, {old: target['id'] for old, target in mapping.items()})
    return dict(start=start, begin=begin, mode=mode, rows=rows, released=len(released), changes=changes)


def follow(p, new, begin, kept, mode='move'):
    """Plans from begin on follow the periods of planner new (in order per class and term), or stay on their dates.

    Returns ({old plan id: new lesson item}, rows for the review)."""
    plans = p.data['plans']
    before, after = lessons(p, begin, kept), lessons(new, begin, kept)
    mapping, rows = {}, []
    if mode == 'move':
        for (code, term), old in sorted(before.items(), key=lambda x: (x[0][1], x[0][0])):
            slots = [i for i in after.get((code, term), []) if i['id'] not in plans or i['id'] in {o['id'] for o in old}]
            planned = [n for n, item in enumerate(old) if item['id'] in plans]
            if not planned:
                continue
            positions = spread(planned, len(slots))
            for n, position in zip(planned, positions):
                mapping[old[n]['id']] = slots[position]
            for n in planned[len(positions):]:
                item = old[n]
                mapping[item['id']] = dict(item, id=f"{item['date']}:{UNPLACED + item['slot']}:{code}", unplaced=True)
            subject = p.subjects[code]
            moved = [dict(title=plans[old[n]['id']].get('title') or 'Untitled plan',
                          was=dict(date=old[n]['date'], start=old[n]['start']),
                          now=None if mapping[old[n]['id']].get('unplaced') else
                          dict(date=mapping[old[n]['id']]['date'], start=mapping[old[n]['id']]['start']))
                     for n in planned]
            rows.append(dict(code=code, term=term, name=subject['name'], group=subject['group'], lessons=moved,
                             moving=sum(1 for m in moved if m['now'] and m['now'] != m['was']),
                             staying=sum(1 for m in moved if m['now'] == m['was']),
                             unplaced=sum(1 for m in moved if not m['now'])))
        mapping = {old: target for old, target in mapping.items() if target['id'] != old}
    else:
        visible = {i['id'] for found in after.values() for i in found}
        for (code, term), old in sorted(before.items(), key=lambda x: (x[0][1], x[0][0])):
            lost = [i for i in old if i['id'] in plans and i['id'] not in visible]
            if lost:
                subject = p.subjects[code]
                rows.append(dict(code=code, term=term, name=subject['name'], group=subject['group'], moving=0,
                                 staying=sum(1 for i in old if i['id'] in plans) - len(lost), unplaced=len(lost),
                                 lessons=[dict(title=plans[i['id']].get('title') or 'Untitled plan',
                                               was=dict(date=i['date'], start=i['start']), now=None) for i in lost]))
    return mapping, rows


def records(p, timetable, released, mapping, base=None):
    """[(collection, id, record or None)] for the timetable (or the base changes given), moved plans and
    everything that points at them."""
    plans = p.data['plans']
    out = (base if base is not None else [('timetables', 'local', timetable)]) + [('moves', key, None) for key in sorted(released)]
    final = {k: v for k, v in plans.items() if k not in mapping}
    for old, target in mapping.items():
        final[target] = {**plans[old], 'id': target}
    for key, plan in final.items():
        if plan.get('rescheduled_to') in mapping:
            final[key] = {**plan, 'rescheduled_to': mapping[plan['rescheduled_to']]}
    out += [('plans', key, None) for key in sorted(set(plans) - set(final))]
    out += [('plans', key, plan) for key, plan in sorted(final.items()) if plans.get(key) != plan]
    for key, task in sorted(p.data['assessments'].items()):
        if task.get('lesson') in mapping:
            out.append(('assessments', key, {**task, 'lesson': mapping[task['lesson']]}))
    for key, sequence in sorted(p.data['lesson_sequences'].items()):
        held = sequence.get('held_slots')
        if held and any(k in mapping for k in held):
            out.append(('lesson_sequences', key, {**sequence, 'held_slots': [mapping.get(k, k) for k in held]}))
    return out


def receipt(request, changes):
    return hashlib.sha256(json.dumps([request, changes], sort_keys=True, default=str).encode()).hexdigest()


def preview(store, request):
    p = store.snapshot()
    result = build(p, request)
    first = p.seed['terms'][0]['start']
    today = date.today().isoformat()
    return dict(start=result['start'], suggested=default_start(p), mode=result['mode'], rows=result['rows'],
                released=result['released'], first=first, last=p.seed['terms'][-1]['end'],
                past=bool(not result['start'] and first <= today),
                plans=sum(len(r['lessons']) for r in result['rows']),
                receipt=receipt(request, [result['changes'], result['rows']]))


def apply(store, body):
    request, token = body.get('request'), body.get('receipt')
    if not isinstance(request, dict) or not isinstance(token, str):
        raise ValueError('Review the timetable change first.')
    with closing(store.connect()) as conn, conn:
        conn.execute('BEGIN IMMEDIATE')
        p = Planner(store.seed, store.read(conn))
        result = build(p, request)
        if receipt(request, [result['changes'], result['rows']]) != token:
            raise ValueError('Your plans or timetable changed meanwhile. Review the change again.')
        start = result['start']
        label = 'Change the timetable' + (f' from {start}' if start else ' for the whole year')
        with store.journal(conn, label):
            for collection, key, record in result['changes']:
                if record is None:
                    conn.execute('DELETE FROM records WHERE collection=? AND id=?', (collection, key))
                else:
                    store.put(conn, collection, record)
    return dict(start=start, moved=sum(r['moving'] for r in result['rows']),
                unplaced=sum(r['unplaced'] for r in result['rows']))
