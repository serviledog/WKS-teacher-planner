"""Section checklist: each section of a class's year plan, with the date it was completed and a note.

Dates fill in by themselves once every lesson in a section has taken place: a lesson counts when its
period has passed and it was not marked Not taught or Partly taught (those move on to a later period).
The teacher can change a date, mark a section open or complete, and add a note; these are kept in the
`checklist` collection (id `<code>:<section>`) and can be undone in History."""
import re
from contextlib import closing
from datetime import datetime
from planner import Planner, iso_date
import library_store as libs
import lesson_fill
import lesson_library

STATES = ('auto', 'done', 'open')
NOTE_LIMIT = 300


def _lesson_count(duration):
    found = re.match(r'\s*(\d+)', duration or '')
    return int(found.group(1)) if found else 1


def _occurred(slot, today, now):
    """The period has passed and the lesson in it was not deferred."""
    plan = slot['plan']
    if not plan or plan.get('rescheduled_to') or plan.get('status') in ('Deferred', 'Partly taught') or slot['held']:
        return False
    return slot['date'] < today or (slot['date'] == today and slot['end'] <= now)


def _periods(p, code):
    """Every period of the class this year, in date order."""
    return [slot for term in (1, 2, 3, 4) for slot in lesson_library.term_slots(p, code, term)]


def _library_sections(p, code, library, periods, today, now):
    taught, planned = {}, {}
    for slot in periods:
        for key in (slot['plan'] or {}).get('library_ids', []):
            if _occurred(slot, today, now):
                taught[key] = max(taught.get(key, ''), slot['date'])
            elif slot['plan'] and not slot['plan'].get('rescheduled_to'):
                planned.setdefault(key, slot['date'])
    rows = []
    for module in library['modules']:
        if module.get('scope') != 'core':
            continue
        for section in module['sections']:
            lessons = [l for l in library['lessons'] if l['section_id'] == section['id'] and l['scope'] == 'core']
            if not lessons:
                continue
            items = []
            for lesson in lessons:
                summary = lesson_fill.weekly(lesson)
                items.append(dict(id=lesson['id'], title=summary['weekly_topic'], activities=summary['weekly_activities'],
                                  taught=taught.get(lesson['id'], ''), planned=planned.get(lesson['id'], ''),
                                  optional=bool(lesson.get('flexible'))))
            # Optional lessons that were never planned do not hold a section open.
            needed = [x for x in items if not x['optional'] or x['taught'] or x['planned']]
            done = bool(needed) and all(x['taught'] for x in needed)
            rows.append(dict(key=section['id'], term=module['term'], topic=module['title'], title=section['title'],
                             lessons=items, taught=sum(bool(x['taught']) for x in items),
                             auto=max(x['taught'] for x in needed) if done else ''))
    return rows


def _topic_sections(p, code, periods, today, now):
    """Without a lesson library, the class's Annual Teaching Plan units, linked through each plan's topic."""
    taught, planned = {}, {}
    for slot in periods:
        topic = (slot['plan'] or {}).get('topic')
        if not topic:
            continue
        if _occurred(slot, today, now):
            taught.setdefault(topic, []).append(slot['date'])
        elif not slot['plan'].get('rescheduled_to'):
            planned.setdefault(topic, slot['date'])
    topics = sorted((t for t in p.data['topics'].values() if t.get('code') == code),
                    key=lambda t: (int(t.get('term') or 0), _week(t.get('pacing')), t.get('title', '')))
    rows = []
    for topic in topics:
        dates = sorted(taught.get(topic['id'], []))
        needed = _lesson_count(topic.get('duration'))
        activities = [line for line in (topic.get('activities') or topic.get('objectives') or '').splitlines() if line.strip()]
        rows.append(dict(key=topic['id'], term=int(topic.get('term') or 0), topic=topic.get('strand') or '',
                         title=topic.get('title', ''), pacing=topic.get('pacing', ''), needed=needed,
                         lessons=[dict(id='', title=line.strip(), activities='', taught='', planned='', optional=False)
                                  for line in activities[:12]],
                         taught=len(dates), planned=planned.get(topic['id'], ''),
                         auto=dates[needed - 1] if len(dates) >= needed else ''))
    return rows


def _week(pacing):
    found = re.search(r'\d+', pacing or '')
    return int(found.group()) if found else 99


def overview(store, code='', term=0, now=None):
    p = store.snapshot()
    now = now or datetime.now()
    codes = lesson_library.taught_codes(p)
    if code not in codes:
        code = codes[0] if codes else ''
    if term not in (0, 1, 2, 3, 4):
        raise ValueError('Choose a term from 1 to 4, or the whole year.')
    today, now = now.date().isoformat(), now.strftime('%H:%M')
    result = dict(subjects=[dict(code=k, name=p.subjects[k]['name'], group=p.subjects[k]['group']) for k in codes],
                  code=code, term=term, today=today, terms=p.seed['terms'], sections=[], source='', title='')
    if not code:
        return result
    periods = _periods(p, code)
    library = lesson_fill.library_for(p, code)
    if library:
        rows = _library_sections(p, code, library, periods, today, now)
        result.update(source='library', title=library['title'])
    else:
        rows = _topic_sections(p, code, periods, today, now)
        result.update(source='topics' if rows else '', title='Annual Teaching Plan')
    saved = p.data['checklist']
    for row in rows:
        entry = saved.get(f'{code}:{row["key"]}', {})
        state = entry.get('state', 'auto')
        row['note'] = entry.get('note', '')
        row['state'] = state
        row['date'] = entry.get('date', '') if state == 'done' else '' if state == 'open' else row['auto']
    result['sections'] = [row for row in rows if not term or row['term'] == term]
    result['counts'] = {str(n): [sum(1 for r in rows if r['term'] == n and r['date']), sum(1 for r in rows if r['term'] == n)]
                        for n in (1, 2, 3, 4)}
    return result


def save(store, value):
    """Change one section's date, state or note."""
    code, key, state = value.get('code'), value.get('section'), value.get('state')
    note = value.get('note', '')
    if not isinstance(code, str) or not isinstance(key, str) or not key or len(key) > 120:
        raise ValueError('Choose a section.')
    if state not in STATES:
        raise ValueError('Choose whether the section is complete.')
    if not isinstance(note, str) or len(note) > NOTE_LIMIT:
        raise ValueError(f'Keep the note to {NOTE_LIMIT} characters.')
    with closing(store.connect()) as conn, conn:
        conn.execute('BEGIN IMMEDIATE')
        p = Planner(store.seed, store.read(conn))
        if code not in lesson_library.taught_codes(p):
            raise ValueError('This class is no longer on your timetable. Reload the page.')
        library = lesson_fill.library_for(p, code)
        known = ({s['id']: m['term'] for m in library['modules'] for s in m['sections']} if library else
                 {t['id']: int(t.get('term') or 0) for t in p.data['topics'].values() if t.get('code') == code})
        if key not in known:
            raise ValueError('This section is no longer in the plan. Reload the page.')
        when = iso_date(value.get('date', ''), p.year, optional=True) if state == 'done' else ''
        if state == 'done' and not when:
            raise ValueError('Enter the date the section was completed.')
        record_id = f'{code}:{key}'
        note = note.strip()
        with store.journal(conn, 'Update the section checklist'):
            if state == 'auto' and not note:
                conn.execute("DELETE FROM records WHERE collection='checklist' AND id=?", (record_id,))
            else:
                store.put(conn, 'checklist', dict(id=record_id, code=code, term=known[key], section=key,
                                                  state=state, date=when, note=note))
    return dict(id=record_id)
