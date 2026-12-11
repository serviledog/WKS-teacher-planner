"""Print form projections used by the browser and by spreadsheet downloads."""

from datetime import date
from itertools import zip_longest
import re
from unicodedata import category, east_asian_width

from planner import DAY_COMMITMENTS, event_closes

DAYS = ('Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday')
REGULAR = ((1, 2), (3, 4), (6, 7), (8, 9), (11, 12), (13, 14))
FRIDAY = ((1, 2), (3, 4), (5, 6), (9, 10), (11, 12), ())
FIELDS = (
    ('objectives', 'Aim', 'Learning objectives'),
    ('activities', 'Teach', 'Lesson sequence'),
    ('assessment', 'Check', 'Assessment for learning'),
    ('resources', 'Prep', 'Preparation and resources'),
    ('differentiation', 'Support', 'Differentiation and support'),
    ('homework', 'HW', 'Homework'),
    ('reflection', 'Next', 'Reflection and next steps'),
    ('exercises', 'Exercises', 'Planned activities and exercises'),
)
DAY_FIELDS = (('focus', 'Focus'), ('priorities', 'Priorities'),
              ('admin', 'Admin'), ('reflection', 'Reflection'))
WEEK_COLUMN_WIDTHS = (13, 28, 3, 25, 3, 25, 3)
WEEK_LAYOUT = (
    ((0, 1), (1, 2), ('tea', 1), (2, 2)),
    ((0, 1), ('lunch', 1), (1, 2), (2, 2)),
)
FRIDAY_WEEK_LAYOUT = (
    ((0, 1), (1, 2), (2, 2), ('assembly', 1)),
    ((0, 1), (1, 2), (2, 3)),
)
BREAK_LABELS = {'tea': 'Tea Break', 'lunch': 'Lunch Break', 'assembly': 'Assembly / Tea Break', 'spacer': ''}


def format_date(raw, year=False):
    value = date.fromisoformat(raw)
    return f'{value.day} {value:%b %Y}' if year else f'{value.day} {value:%b}'


def time_range(entry):
    return f"{entry['start']}–{entry['end']}"


def timetable_headers(planner, weekday):
    groups = FRIDAY if weekday == 4 else REGULAR
    bell_by_slot = {bell['slot']: bell for bell in planner.bells(weekday)}
    starts = {group[0]: (i + 1, group) for i, group in enumerate(groups) if group}
    result = []
    slot = 1
    while slot <= 14:
        first = bell_by_slot.get(slot)
        if not first:
            result.append({'slot': slot, 'span': 15 - slot, 'label': 'School closed', 'time': '', 'fixed': True})
            break
        if slot in starts:
            number, group = starts[slot]
            span = len(group)
            label = f'Lesson {number}'
            last = bell_by_slot[group[-1]]
        else:
            span, label, last = 1, first['activity'], first
        result.append({'slot': slot, 'span': span, 'label': label, 'time': f"{first['start']}–{last['end']}",
                       'fixed': bool(first['activity'])})
        slot += span
    return result


def compact(text, length):
    line = ' '.join(str(text or '').split())
    width = 0
    for index, letter in enumerate(line):
        width += 2 if east_asian_width(letter) in ('W', 'F') else 1
        if width > length:
            return line[:max(0, index - 1)].rstrip() + '…'
    return line


def print_weight(character):
    if east_asian_width(character) in ('W', 'F') or character in 'WMwm@%':
        return 4
    if character in " iIlj.,:;!|’'":
        return 1
    if character.isupper() or category(character).startswith('S'):
        return 3
    return 2


def wrapped(text, width):
    remaining = ' '.join(str(text).split())
    lines = []
    while remaining:
        width_used = 0
        space = 0
        for index, character in enumerate(remaining):
            width_used += print_weight(character)
            if width_used > width * 2:
                end = space or index
                break
            if character == ' ':
                space = index
        else:
            end = len(remaining)
        lines.append(remaining[:end].rstrip())
        remaining = remaining[end:].lstrip()
    return lines


def shortened(line, width):
    available = width * 2 - print_weight('…')
    while line and sum(map(print_weight, line)) > available:
        line = line[:-1]
    return line.rstrip() + '…'


def overview(groups, budget, width):
    # Every supplied field has a line before longer fields receive extra space.
    groups = groups[:budget]
    limits = [1] * len(groups)
    remaining = budget - len(limits)
    # Give the outline and activities space before extending a long title.
    order = sorted(range(len(groups)), key=lambda index: groups[index][0].startswith('Topic:'))
    while remaining > 0:
        candidates = [index for index in order if limits[index] < len(groups[index])]
        if not candidates:
            break
        for index in candidates[:remaining]:
            limits[index] += 1
            remaining -= 1
    lines = []
    for group, limit in zip(groups, limits):
        lines.extend(group[:limit])
        if limit < len(group):
            lines[-1] = shortened(lines[-1], width)
    return lines


def lesson_overview(planner, entry):
    plan = entry['plan'] or {}
    topic = planner.data['topics'].get(plan.get('topic'), {})
    heading = entry.get('label') or planner.subjects[entry['code']].get('short_code') or entry['code']
    tasks = [task['title'] for task in entry.get('assessment_tasks', ())]
    title = plan.get('weekly_topic') or plan.get('title') or topic.get('title')
    values = [
        ('Assessment' if tasks else 'Topic', ' / '.join(tasks) if tasks else title),
        ('Outline', plan.get('weekly_outline') or plan.get('objectives')),
        ('Activities', plan.get('weekly_activities') or plan.get('exercises') or plan.get('activities')),
        ('Homework', (plan.get('weekly_homework') or plan.get('homework')) if plan.get('homework') else ''),
    ]
    target = plan.get('rescheduled_to', '').split(':')
    if len(target) == 3:
        try:
            destination = planner.original(plan['rescheduled_to'])
            values.insert(0, ('Move', f"Moved to {format_date(destination['date'])} at {destination['start']}"))
        except ValueError:
            values.insert(0, ('Move', f"Moved to {format_date(target[0])}, slot {target[1]}"))
    elif plan.get('status') in ('Partly taught', 'Deferred'):
        values.insert(0, ('Outcome', ' · '.join(filter(None, [plan['status'], plan.get('outcome_note')]))))
    return {
        'merged': bool(plan.get('merged')), 'attention': bool(plan.get('reflection')),
        'pending': plan.get('status') in ('Partly taught', 'Deferred'),
        'id': entry['id'], 'subject': entry['name'], 'heading': heading, 'label': entry.get('label'),
        'group': entry['group'], 'time': time_range(entry),
        'lines': [f'{label}: {value}' for label, value in values if value],
    }



def assessment_agenda(planner, day):
    for task in planner.data['assessments'].values():
        dates = []
        if task.get('planning') == 'Due-date note':
            dates.insert(0, (task['end'] or task['start'], 'Due'))
        elif task.get('planning') != 'Lesson plan':
            dates.insert(0, (task['start'], 'Task'))
            if task['end'] != task['start']:
                dates.append((task['end'], 'Ends'))
        for when, label in dates:
            if when == day:
                yield f"{label}: {task['title']}"


def weekly_positions(page, friday=False):
    layout = FRIDAY_WEEK_LAYOUT if friday else WEEK_LAYOUT
    return [dict(span=span, index=cell) if isinstance(cell, int)
            else dict(span=span, name=cell, label=BREAK_LABELS[cell]) for cell, span in layout[page]]


DUTY_NOTE_FIELDS = {'before_school': 'morning_duty', 'tea_break': 'tea_duty',
                    'lunch_break': 'lunch_duty', 'after_school': 'after_school'}


def weekly_notes(day_note, page, calendar, duties, *, for_editor=False):
    commitments = DAY_COMMITMENTS[:2] if page == 0 else DAY_COMMITMENTS[2:]
    keys = DAY_FIELDS[:2] if page == 0 else DAY_FIELDS[2:]
    assigned = {DUTY_NOTE_FIELDS[duty['period']]:
                f"{time_range(duty)} {duty['name']}" if duty['start'] else duty['name']
                for duty in duties}
    items = []
    for key, _, label in commitments:
        values = list(dict.fromkeys(value for value in (assigned.get(key), day_note.get(key)) if value))
        if values:
            items.append(f"{label}: {' | '.join(values)}")
    secondary = [f'{label}: {day_note[key]}' for key, label in keys if day_note.get(key)]
    secondary.extend(calendar if page == 0 else [])
    if for_editor:
        return items + secondary
    lines = [compact(item, 97) for item in items]
    if secondary:
        if len(lines) < 3:
            lines.append(compact(' | '.join(secondary), 97))
        else:
            lines[-1] = compact(' | '.join([lines[-1], *secondary]), 97)
    return lines


def weekly_form(planner, week):
    pages = [[], []]
    bells = [timetable_headers(planner, weekday) for weekday in (0, 4)]
    times = [[item['time'] for item in headers if not item['fixed']] for headers in bells]
    break_label_day = next((i for i, day in enumerate(week['days'][:4]) if not day['closed']), 0)
    for index, day in enumerate(week['days']):
        day_key = day['date']
        groups = FRIDAY if index == 4 else REGULAR
        day_note = planner.data['daily'].get(day_key, {})
        calendar = [item['title'] for item in day['events'] if not event_closes(item)]
        calendar.extend(assessment_agenda(planner, day_key))
        day_label = {'name': DAYS[index], 'date': format_date(day_key), 'id': day_key, 'closed': day['closed']}
        for page in range(2):
            band_cells = []
            for group in groups[page * 3:page * 3 + 3]:
                entries = [] if day['closed'] else [item for item in day['items']
                                                   if item['kind'] == 'lesson' and item['slot'] in group]
                bands = [lesson_overview(planner, entry) for entry in entries]
                dense = len(bands) > 1
                if len(bands) == 1:
                    dense = sum(len(wrapped(line, 29)) for line in bands[0]['lines']) > 8
                width = 32 if dense else 29
                budget = 4 if len(bands) > 1 else (9 if dense else 8)
                for band in bands:
                    groups_of_lines = [wrapped(line, width) for line in band['lines']]
                    band['screen_lines'] = [' '.join(line.split()) for line in band['lines']]
                    band['lines'] = overview(groups_of_lines, budget, width)
                moves = [f"{item['name']} moved to {format_date(item['target_date'])} at {item['target_start']}"
                         for item in day.get('moved_lessons', ()) if item['slot'] in group]
                band_cells.append({'available': bool(group), 'lessons': bands, 'dense': dense, 'moves': moves})
            notes = weekly_notes(day_note, page, calendar, day.get('duties', []))
            pages[page].append({
                **day_label, 'cells': band_cells,
                'positions': weekly_positions(page, friday=index == 4),
                'show_break_label': index == break_label_day,
                **({'next_week': day_note.get('next_week', '')} if index == 4 and page == 1 else {}),
                'notes': notes, 'summary': '\n'.join(notes),
                'scheduled_notes': weekly_notes({}, page, calendar, day.get('duties', []), for_editor=True),
            })
    first, last = week['days'][0]['date'], week['days'][-1]['date']
    friday_times = [friday if regular != friday else '' for regular, friday in zip_longest(*times, fillvalue='')]
    term_week = (f"Term {week['term']}, Week {week['week_number']}"
                 if week['term'] and week['week_number'] else 'Outside term')
    return {
        'title': 'Weekly Lesson Plan',
        'context': f"{term_week}  ·  Week {week['rotation']}  ·  {format_date(first)} – {format_date(last, True)}",
        'column_widths': WEEK_COLUMN_WIDTHS,
        'pages': [{'number': index + 1, 'start': index * 3 + 1,
                   'times': times[0][index * 3:index * 3 + 3],
                   'friday_times': friday_times[index * 3:index * 3 + 3],
                   'positions': weekly_positions(index), 'days': days}
                  for index, days in enumerate(pages)],
    }
