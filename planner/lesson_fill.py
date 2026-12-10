"""Fill daily and weekly lesson plans from lesson libraries, with a review before anything is saved.

A range of periods (a day, a week or the rest of a term; one subject or all) is matched with the next
lessons in each class's sequence. The teacher can change the lesson for any period and choose Add, Skip,
Merge (fill blank fields only) or Overwrite. Later periods of the same class follow on from any change.
"""
import hashlib, json
from contextlib import closing
from datetime import date, timedelta

import library_store as libs
from lesson_library import term_slots, topic_id
from planner import LESSON_FIELDS, WEEKLY_FIELDS, Planner

CONTENT = ('title', *LESSON_FIELDS, *(name for name, _, _ in WEEKLY_FIELDS))
SHOWN = ('title', 'objectives', 'activities', 'homework')
DAILY = (('objectives', 'Objectives'), ('activities', 'Lesson steps'), ('assessment', 'Check'), ('homework', 'Homework'))


def term_of(p, day):
    return next((t for t in p.seed['terms'] if t['start'] <= day <= t['end']), None)


def bounds(p, request):
    try:
        day = date.fromisoformat(str(request.get('date')))
    except ValueError:
        raise ValueError('Choose a date.') from None
    scope = request.get('scope')
    if scope == 'day':
        return day, day
    if scope == 'week':
        monday = day - timedelta(days=day.weekday())
        return monday, monday + timedelta(days=4)
    if scope == 'term':
        term = term_of(p, day.isoformat())
        if not term:
            raise ValueError('This date is outside the school terms.')
        return day, date.fromisoformat(term['end'])
    raise ValueError('Choose a day, a week or the rest of the term.')


def library_for(p, code):
    """The library already used for this class, otherwise the first that matches it."""
    available = libs.libraries_for(p, code)
    used = [plan.get('library_basis') for key, plan in p.data['plans'].items() if key.endswith(':' + code)]
    return (next((lib for lib in available if lib['id'] in used), None)
            or (available[0] if available else None))


def sequence(p, code, term, library):
    """The term's core library lessons in the library's order, which follows the year plan."""
    return [l['id'] for l in library['lessons'] if l['term'] == term and l['scope'] == 'core']


def weekly(lesson):
    """The short summary for the weekly sheet: the library's own, or one made from the lesson."""
    given = lesson.get('weekly') or {}
    first = (lesson.get('content_points') or [''])[0]
    made = dict(topic=lesson['title'], outline=first, activities=lesson.get('activities', ''), homework=lesson.get('homework', ''))
    return {name: clip(given.get(key) or made[key], limit)
            for (name, _, limit), key in zip(WEEKLY_FIELDS, ('topic', 'outline', 'activities', 'homework'))}


def clip(text, limit):
    text = ' '.join(str(text or '').split())
    return text if len(text) <= limit else text[:limit - 1].rsplit(' ', 1)[0].rstrip(',;:') + '…'


def library_plan(p, code, term, lesson_id, slot_id):
    from library_browser import effective
    library = libs.LESSONS[lesson_id][0]
    lesson = effective(p, lesson_id)
    values = libs.lesson_fields(lambda _: library, [lesson])
    module = next((m for m in library['modules'] if m['id'] == lesson['module_id']), {})
    topics = [k for k, t in p.data['topics'].items() if t['code'] == code and str(t.get('term')) == str(term)]
    linked = topic_id(code, library, lesson['module_id'])
    topic = linked if linked in topics else next(
        (k for k in topics if p.data['topics'][k]['title'].strip().lower().startswith(str(module.get('title', '')).strip().lower() or '\0')), '')
    return dict(values, **weekly(lesson), topic=topic, library_ids=[lesson_id],
                library_revision=library['revision'], library_basis=library['id'],
                library_module=lesson['module_id'], library_section=lesson['section_id'])


def proposal(saved, incoming, action):
    if action == 'Overwrite':
        return {**saved, **incoming, 'status': 'Planned', 'reflection': saved.get('reflection', '')}
    if action == 'Merge':
        merged = {**saved}
        for key in (*CONTENT, 'topic'):
            if not str(saved.get(key) or '').strip() and incoming.get(key):
                merged[key] = incoming[key]
        if not saved.get('library_ids'):
            merged.update({k: incoming[k] for k in ('library_ids', 'library_revision', 'library_basis', 'library_module', 'library_section')})
        return merged
    return {**incoming, 'status': 'Planned'}


def build(p, request):
    start, end = bounds(p, request)
    codes = request.get('codes')
    allowed = libs.codes_with_libraries(p)
    if codes is not None and (not isinstance(codes, list) or any(c not in allowed for c in codes)):
        raise ValueError('Choose subjects that have a lesson library.')
    choices = request.get('choices') or {}
    decisions = request.get('decisions') or {}
    if not isinstance(choices, dict) or not isinstance(decisions, dict) or len(choices) > 2000 or len(decisions) > 2000:
        raise ValueError('The review choices are invalid.')
    rows, options, records = [], {}, {}
    terms = {t['number'] for t in p.seed['terms'] if t['start'] <= end.isoformat() and t['end'] >= start.isoformat()}
    for code in codes or allowed:
        library = library_for(p, code)
        if not library:
            continue
        for term in sorted(terms):
            order = sequence(p, code, term, library)
            position = {k: n for n, k in enumerate(order)}
            options[f'{code}:{term}'] = [[k, libs.LESSONS[k][1]['title']] for k in order]
            pointer = 0
            slots = term_slots(p, code, term)
            linked_at = {s['id']: [k for k in (s['plan'] or {}).get('library_ids', []) if k in position] for s in slots}
            for slot in slots:
                plan = slot['plan'] or {}
                linked = [k for k in plan.get('library_ids', []) if k in position]
                inside = start.isoformat() <= slot['date'] <= end.isoformat()
                if not inside:
                    if slot['date'] < start.isoformat() and linked:
                        pointer = max(pointer, position[linked[-1]] + 1)
                    continue
                if plan.get('rescheduled_to'):
                    continue
                note = ('Held for no teaching' if slot['held'] else 'Assessment in this period' if slot['assessments']
                        else 'Catch-up week' if slot['buffer'] else '')
                if slot['id'] in choices:
                    chosen = choices[slot['id']] or ''
                    if chosen and chosen not in position:
                        raise ValueError('Choose a lesson from this class’s sequence.')
                elif linked and not note:
                    chosen = linked[-1]
                else:
                    # Lessons already planned in another period of this term are not offered again.
                    taken = {k for key, ids in linked_at.items() if key != slot['id'] for k in ids}
                    while pointer < len(order) and order[pointer] in taken:
                        pointer += 1
                    chosen = '' if note else (order[pointer] if pointer < len(order) else '')
                available = ['Merge', 'Overwrite', 'Skip'] if plan else ['Add', 'Skip']
                suggested = 'Skip' if plan or note or not chosen else 'Add'
                action = decisions.get(slot['id'], suggested)
                if action not in available or (action != 'Skip' and not chosen):
                    action = suggested if suggested in available else 'Skip'
                if chosen and (action != 'Skip' or linked == [chosen]):
                    pointer = max(pointer, position[chosen] + 1)
                row = dict(id=slot['id'], date=slot['date'], start=slot['start'], end=slot['end'], code=code,
                           subject=p.subjects[code].get('short_code') or code, group=p.subjects[code]['group'], term=term,
                           lesson=chosen, action=action, suggested=suggested, choices=available, note=note,
                           saved=dict(title=plan.get('title', ''), status=plan.get('status', ''), library=linked[-1] if linked else '',
                                      fields=[[label, plan.get(k, '')] for k, label in (('title', 'Title'), *DAILY) if plan.get(k)]) if plan else None)
                if chosen:
                    incoming = library_plan(p, code, term, chosen, slot['id'])
                    row['incoming'] = dict(title=incoming['title'], minutes=libs.LESSONS[chosen][1]['estimated_minutes'],
                                           weekly=[[label, incoming[name]] for name, label, _ in WEEKLY_FIELDS],
                                           daily=[[label, incoming.get(k, '')] for k, label in DAILY])
                    if action != 'Skip':
                        draft = proposal(plan, incoming, action)
                        try:
                            record, _ = p.validate_change('plans', {k: v for k, v in draft.items() if k not in ('library_ids', 'library_revision', 'library_basis')} | {'id': slot['id']})
                        except ValueError as error:
                            row['error'] = str(error)
                        else:
                            record.update({k: draft[k] for k in ('library_ids', 'library_revision', 'library_basis') if k in draft})
                            if record == plan:
                                row['unchanged'] = True
                            else:
                                records[slot['id']] = (plan or None, record)
                rows.append(row)
    rows.sort(key=lambda r: (r['date'], r['start'], r['code']))
    return rows, options, records


def receipt(request, records):
    body = json.dumps([request, sorted((k, v) for k, v in records.items())], sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(body.encode()).hexdigest()


def preview(store, request):
    p = store.snapshot()
    rows, options, records = build(p, request)
    start, end = bounds(p, request)
    return dict(rows=rows, options=options, start=start.isoformat(), end=end.isoformat(),
                subjects=[dict(code=c, name=p.subjects[c]['name'], group=p.subjects[c]['group']) for c in libs.codes_with_libraries(p)],
                changes=len(records), errors=sum(1 for r in rows if r.get('error') and r['action'] != 'Skip'),
                receipt=receipt(request, records))


def apply(store, body):
    request, token = body.get('request'), body.get('receipt')
    if not isinstance(request, dict) or not isinstance(token, str):
        raise ValueError('Review the lessons first.')
    with closing(store.connect()) as conn, conn:
        conn.execute('BEGIN IMMEDIATE')
        p = Planner(store.seed, store.read(conn))
        rows, _, records = build(p, request)
        if any(r.get('error') and r['action'] != 'Skip' for r in rows):
            raise ValueError(next(r['error'] for r in rows if r.get('error') and r['action'] != 'Skip'))
        if receipt(request, records) != token:
            raise ValueError('The timetable or saved plans changed. Review the lessons again.')
        with store.journal(conn, f'Fill {len(records)} lesson plan{"s" if len(records) != 1 else ""} from lesson libraries'):
            for _, record in records.values():
                store.put(conn, 'plans', record)
    return dict(applied=len(records))
