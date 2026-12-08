"""School weeks: which weeks are Week A and Week B.

Each term starts on the week the teacher chooses (normally Week A) and the weeks then alternate. One week can
be changed on its own, or from that week to the end of its term. A change that alters any week's letter is
previewed first: planned lessons from that week on follow their class's new periods in the same order, as
when the timetable changes (timetable_change.follow), and History / undo reverses it."""
import hashlib
import json
from contextlib import closing
from datetime import date, timedelta

from planner import Planner
from timetable_change import follow, records


def _mondays(p):
    first = date.fromisoformat(p.seed['terms'][0]['start'])
    last = date.fromisoformat(p.seed['terms'][-1]['end'])
    monday = first - timedelta(days=first.weekday())
    while monday <= last:
        yield monday
        monday += timedelta(days=7)


def overview(p):
    """Each term's teaching weeks with their letter, and the letter each term starts on."""
    terms = []
    for term in p.seed['terms']:
        start = date.fromisoformat(term['start'])
        monday, weeks, number = start - timedelta(days=start.weekday()), [], 1
        while monday.isoformat() <= term['end']:
            key = monday.isoformat()
            item = p.data['rotation'].get(key)
            friday = min(monday + timedelta(days=4), date.fromisoformat(term['end']))
            weeks.append(dict(monday=key, number=number, first=max(monday, start).isoformat(), last=friday.isoformat(),
                              rotation=p.rotation_for(monday),
                              change='' if not item else 'follow' if item.get('follow') else 'week'))
            monday, number = monday + timedelta(days=7), number + 1
        terms.append(dict(number=term['number'], start=term['start'], end=term['end'],
                          starts=weeks[0]['rotation'] if weeks else 'A', weeks=weeks))
    return dict(terms=terms, by_term=bool(p.data['settings'].get('term_starts')))


def build(p, request):
    if not isinstance(request, dict):
        raise ValueError('Choose the weeks to change.')
    settings = dict(p.data['settings'])
    rotation = dict(p.data['rotation'])
    base = []
    starts = request.get('term_starts')
    if starts is not None or not settings.get('term_starts'):
        # The first change made here moves the workspace to term-by-term weeks, keeping each term's current start.
        current = {str(t['number']): t['starts'] for t in overview(p)['terms']}
        merged = {**current, **(starts if isinstance(starts, dict) else {})}
        record, _ = p.validate_change('settings', {**settings, 'term_starts': merged})
        settings = record
        base.append(('settings', 'local', record))
    week = request.get('week')
    if week is not None:
        if not isinstance(week, str) or week not in {m.isoformat() for m in _mondays(p)}:
            raise ValueError('Choose a school week.')
        letter = request.get('rotation', '')
        if letter:
            if letter not in ('A', 'B'):
                raise ValueError('Choose Week A or Week B.')
            # Moved lessons from this week on are released below, so the usual "restore moved lessons" rule
            # does not apply here.
            record = {'id': week, 'rotation': letter}
            if request.get('follow') is True:
                record['follow'] = True
            rotation[week] = record
            base.append(('rotation', week, record))
        elif week in rotation:
            rotation.pop(week)
            base.append(('rotation', week, None))
    new = Planner(p.seed, {**p.data, 'settings': settings, 'rotation': rotation})
    changed = [m.isoformat() for m in _mondays(p) if p.rotation_for(m) != new.rotation_for(m)]
    rows, released, mapping = [], set(), {}
    if changed:
        begin = changed[0]
        moves = p.data['moves']
        released = {k for k, m in moves.items() if k[:10] >= begin and m['date'] >= begin}
        new = Planner(p.seed, {**new.data, 'moves': {k: v for k, v in moves.items() if k not in released}})
        mapping, rows = follow(p, new, begin, set(new.data['moves']))
        mapping = {old: target for old, target in mapping.items() if target['id'] != old}
    changes = records(p, None, released, {old: target['id'] for old, target in mapping.items()}, base=base)
    return dict(changed=changed, rows=rows, changes=changes)


def receipt(request, result):
    return hashlib.sha256(json.dumps([request, result['changes'], result['rows']], sort_keys=True,
                                     default=str).encode()).hexdigest()


def preview(store, request):
    p = store.snapshot()
    result = build(p, request)
    return dict(changed=result['changed'], rows=result['rows'],
                plans=sum(len(r['lessons']) for r in result['rows']),
                moving=sum(r['moving'] for r in result['rows']),
                unplaced=sum(r['unplaced'] for r in result['rows']),
                receipt=receipt(request, result))


def apply(store, body):
    request, token = body.get('request'), body.get('receipt')
    if not isinstance(request, dict) or not isinstance(token, str):
        raise ValueError('Review the change first.')
    with closing(store.connect()) as conn, conn:
        conn.execute('BEGIN IMMEDIATE')
        p = Planner(store.seed, store.read(conn))
        result = build(p, request)
        if receipt(request, result) != token:
            raise ValueError('Your plans changed meanwhile. Review the change again.')
        with store.journal(conn, 'Change Week A and B'):
            for collection, key, record in result['changes']:
                if record is None:
                    conn.execute('DELETE FROM records WHERE collection=? AND id=?', (collection, key))
                else:
                    store.put(conn, collection, record)
    return dict(changed=len(result['changed']), moved=sum(r['moving'] for r in result['rows']),
                unplaced=sum(r['unplaced'] for r in result['rows']))
