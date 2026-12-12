"""The timetable as it is entered: one grid per class, plus my own activities.

classes[name][rotation][weekday][slot]  the subject that class has
overlays[name][rotation][weekday][slot] a half-hour activity on top (Library, Music, Assembly)
own[rotation][weekday][slot]            activities of mine that belong to no class

My teaching timetable is worked out from these, so the two can never disagree."""
from copy import deepcopy
from school import grade_of, names_of

ROTATIONS = ('A', 'B')
DAYS = ('Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday')
SLOTS = 14
KEEP = 'KEEP'  # counts_towards of a half-hour activity that leaves the lesson underneath its time


def empty():
    return {r: [[None] * SLOTS for _ in range(5)] for r in ROTATIONS}


def kind(item):
    if item.get('addon'):
        return 'addon'
    if item['grid'] == 'Class' and grade_of(item['group']):
        return 'subject'
    return 'own'


def positions():
    return ((r, d, s) for r in ROTATIONS for d in range(5) for s in range(SLOTS))


def from_schedule(schedule, subjects):
    """Convert the older single-class grid."""
    classes, own = {}, empty()
    for r, d, s in positions():
        block = schedule[r][d][s]
        for code in (block['class_code'], block['other_code']):
            item = subjects.get(code)
            if not item:
                continue
            if kind(item) == 'subject':
                classes.setdefault(item['group'], empty())[r][d][s] = code
            else:
                own[r][d][s] = code
    return {'classes': classes, 'overlays': {}, 'own': own}


def load(record, subjects):
    grids = ({key: deepcopy(record.get(key, {})) for key in ('classes', 'overlays')} | {'own': deepcopy(record.get('own') or empty())}
             if 'classes' in record else from_schedule(record['schedule'], subjects))
    home = record.get('class_group', '')
    if not grade_of(home):
        filled = {name: sum(1 for r, d, s in positions() if grid[r][d][s]) for name, grid in grids['classes'].items()}
        home = max(filled, key=filled.get, default='')
    grids['class_group'] = home
    return grids


def derive(grids, subjects):
    """(schedule in the form the rest of the planner reads, clashes in my own time)."""
    schedule = {r: [[{'slot': s + 1, 'class_code': None, 'other_code': None} for s in range(SLOTS)] for _ in range(5)] for r in ROTATIONS}
    clashes = []
    teaches = lambda code: code in subjects and subjects[code]['teaches']
    for r, d, s in positions():
        mine = []
        for name, grid in grids['classes'].items():
            lesson = grid[r][d][s]
            extra = grids['overlays'].get(name, {}).get(r)
            extra = extra[d][s] if extra else None
            if lesson and teaches(lesson):
                mine.append(lesson)
            elif extra and teaches(extra):
                mine.append(extra)
        for name, grid in grids['overlays'].items():
            if name not in grids['classes'] and teaches(grid[r][d][s]):
                mine.append(grid[r][d][s])
        if grids['own'][r][d][s] in subjects:
            mine.append(grids['own'][r][d][s])
        mine = list(dict.fromkeys(mine))
        home = grids['classes'].get(grids['class_group'])
        block = schedule[r][d][s]
        block['class_code'] = home[r][d][s] if home and home[r][d][s] in subjects else None
        block['other_code'] = next((code for code in mine if code != block['class_code']), None)
        # The same subject in two classes at once is one combined lesson (6A and 7A for isiZulu).
        if len(mine) > 1 and len({subjects[c].get('short_code') or c for c in mine}) > 1:
            clashes.append((r, d, s, mine))
    return schedule, clashes


def counts(grids, subjects):
    """Half-hour blocks each subject or activity receives, per rotation.

    A half-hour activity counts towards its parent subject (Library towards English); one marked KEEP (Assembly)
    leaves the lesson underneath its time; any other takes its time from the lesson underneath. A class subject
    that is part of another (PE within Life Orientation) also counts towards that subject."""
    totals = {code: {r: [] for r in ROTATIONS} for code in subjects}
    def parent_of(code, name):
        item = subjects.get(code)
        wanted = set(filter(None, str((item or {}).get('counts_towards', '')).split(','))) - {KEEP}
        if not wanted:
            return None
        return next((key for key, other in subjects.items() if key != code and other['grid'] == 'Class'
                     and other['group'] == name and names_of(other) & wanted), None)

    def add(code, r, d, s, name=None):
        if code in totals:
            totals[code][r].append((d, s))
            parent = parent_of(code, name) if name and not subjects[code].get('addon') else None
            if parent:
                totals[parent][r].append((d, s))
    for name in set(grids['classes']) | set(grids['overlays']):
        for r, d, s in positions():
            lesson = grids['classes'].get(name, {}).get(r)
            lesson = lesson[d][s] if lesson else None
            extra = grids['overlays'].get(name, {}).get(r)
            extra = extra[d][s] if extra else None
            if not extra:
                add(lesson, r, d, s, name)
                continue
            add(extra, r, d, s)
            if KEEP in str(subjects.get(extra, {}).get('counts_towards', '')).split(','):
                add(lesson, r, d, s, name)
            else:
                add(parent_of(extra, name), r, d, s, name)
    for r, d, s in positions():
        add(grids['own'][r][d][s], r, d, s)
    return totals
