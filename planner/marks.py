"""Marks and moderation for a Programme of Assessment task, as in the school's moderation workbook.

One record per task in the `marks` collection (id `task:<assessment id>`): the mark sheet's sections and maxima,
each learner's section marks (a number, or AB for a learner absent with a valid reason), the subject minimum,
who moderates, the pre-moderation checklist, the post-moderation sample and the letter date. Learners come from the
class register of the task's class and are matched by student number (else surname and names), so re-importing a
class list keeps their marks. One more record, id `settings`, keeps the school's phone, e-mail, principal and each
subject's minimum. Changes go through `save` (`/api/change/marks`) and can be undone in History."""
from contextlib import closing
from datetime import date
import json
import re
import statistics

from planner import Planner, iso_date

MAX_SECTIONS = 10
TEXT_LIMIT = 3000
NOTE_LIMIT = 300
NAME_LIMIT = 500
ABSENT = 'AB'

# CAPS seven-point scale (National Protocol for Assessment).
LEVELS = ((80, 7, 'Outstanding'), (70, 6, 'Meritorious'), (60, 5, 'Substantial'), (50, 4, 'Adequate'),
          (40, 3, 'Moderate'), (30, 2, 'Elementary'), (0, 1, 'Not achieved'))
BANDS = ('80-100', '70-79', '60-69', '50-59', '40-49', '30-39', '0-29')

PRE_MODERATION = (
    ('Technical criteria', (
        'Is the assessment neatly typed and professionally presented?',
        'Does the cover page give the date, time, subject, task and instructions?',
        'Are instructions clear and unambiguous?',
        'Is question numbering consistent and correct?',
        'Are mark allocations clear and correctly totalled?',
        'Are diagrams accurate, clear and correctly labelled?')),
    ('Content', (
        'Does the task align with CAPS and the work taught?',
        'Are the intended topics adequately represented?',
        'Are the required cognitive levels represented appropriately?',
        'Is a cognitive analysis grid included?',
        'Has the assessment scope been provided, where applicable?')),
    ('Quality of individual questions', (
        'Has inappropriate reuse of previous assessment questions been avoided?',
        'Are questions accurate and free from subject errors?')),
    ('Marking guideline', (
        'Is the memorandum or rubric clear, accurate and neatly presented?',
        'Are valid alternative responses allowed for?',
        'Is the marking guideline complete, with all marks allocated?')),
)
PRE_QUESTIONS = [q for _, items in PRE_MODERATION for q in items]
POST_QUESTIONS = (
    'Were question marks added correctly?',
    'Were totals accurately transcribed to the mark sheet?',
    'Is marking consistent with the memorandum or rubric?',
    'Are original and moderated marks consistent, with changes explained?',
    'Does the diagnostic analysis include a suitable support plan?',
)
PRE_ANSWERS = ('', 'yes', 'no', 'na')
POST_ANSWERS = ('', 'yes', 'no')

EMPHASIS = {
    'test': 'accurate recall, careful reading of questions, recognition of instruction verbs and selecting information that directly answers each question',
    'examination': 'systematic revision, time management, careful interpretation of questions and constructing complete responses under timed conditions',
    'investigation': 'understanding the investigative process, following a logical method, recording evidence accurately and drawing conclusions that are supported by the results',
    'oral': 'thorough preparation, clear organisation of ideas, confident delivery, appropriate pace and volume, and purposeful engagement with the audience',
    'practical': 'correct procedures, technical accuracy, safe and effective use of equipment, and applying theoretical understanding during the task',
    'assignment': 'interpreting the task and rubric, planning the work carefully, developing complete responses and checking that every requirement has been addressed',
    'research project': 'formulating a clear focus, selecting reliable information, distinguishing evidence from unsupported claims and organising findings coherently',
    'project': 'formulating a clear focus, selecting reliable information, distinguishing evidence from unsupported claims and organising findings coherently',
    'writing': 'planning ideas, organising them logically, developing sufficient detail, selecting appropriate language, and improving accuracy through drafting and editing',
}
DEFAULT_EMPHASIS = 'secure understanding of the foundational concepts, supported practice and the accurate application of essential skills'

LETTER_BODY = ('This letter provides an update on {name}’s performance in the assessment below. The result is below the '
               'minimum requirement for this subject and identifies a need for additional support.')
LETTER_PLAN = ('We will review the marked work to identify the knowledge or skills that need attention, provide focused '
               'practice and check progress through a follow-up activity. Your encouragement and regular practice at '
               'home can support this work.')
LETTER_CONTACT = ('Please contact {educator} through the school office{phone}{email} to discuss the support plan or '
                  'circumstances that may have affected this assessment.')
LETTER_SLIP = ('I, the parent/guardian of {name} {surname}, acknowledge receiving this letter and will work with the '
               'school on the agreed follow-up.')


def level(fraction):
    """CAPS level and descriptor for a result between 0 and 1."""
    percent = fraction * 100
    for floor, number, name in LEVELS:
        if percent >= floor - 1e-9:
            return number, name
    return 1, 'Not achieved'


def default_minimum(subject_name):
    """Home Language 50%; every other subject 40% (CAPS promotion levels)."""
    return 50 if 'home language' in (subject_name or '').casefold() or re.search(r'\bHL\b', subject_name or '') else 40


def learner_key(row):
    number = str(row[0]).strip() if row and row[0] is not None else ''
    if number:
        return 'n:' + number
    return 'p:' + '|'.join(str(x or '').strip().casefold() for x in row[1:3])


def _percent(value, decimals=0):
    """Text such as 53.4% from a fraction, rounded half up like the workbook."""
    scaled = round(value * 100 * 10 ** decimals + 1e-9)
    text = f'{scaled / 10 ** decimals:.{decimals}f}'
    return text + '%'


def _number(value):
    return int(value) if float(value).is_integer() else round(float(value), 2)


def _registers(conn):
    if not conn.execute("SELECT 1 FROM sqlite_master WHERE name='registers'").fetchone():
        return {}
    return {name: json.loads(roster) for name, roster in conn.execute('SELECT name, roster FROM registers')}


def _settings(p):
    saved = p.data['marks'].get('settings') or {}
    return {'phone': saved.get('phone', ''), 'email': saved.get('email', ''), 'principal': saved.get('principal', ''),
            'minimums': dict(saved.get('minimums') or {})}


def _task(p, task_id):
    task = p.data['assessments'].get(task_id)
    if not task:
        raise ValueError('This assessment is no longer in your Programme of Assessment. Reload the page.')
    return task


def _blank(p, task):
    subject = p.subjects.get(task.get('code'), {})
    settings = _settings(p)
    minimum = settings['minimums'].get(task.get('code'))
    if minimum is None:
        minimum = default_minimum(subject.get('name'))
    marks = task.get('marks')
    sections = [{'name': '', 'max': _number(marks)}] if isinstance(marks, (int, float)) and marks > 0 else []
    return {'id': f"task:{task['id']}", 'task': task['id'], 'code': task.get('code', ''), 'sections': sections,
            'minimum': minimum, 'educator': '', 'moderator': '', 'dh_moderator': '',
            'excluded': [], 'marks': {}, 'pre': {'answers': [''] * len(PRE_QUESTIONS), 'comments': [''] * len(PRE_QUESTIONS),
                                                  'overall': ''},
            'post': {'moderated': {}, 'notes': {}, 'answers': [''] * len(POST_QUESTIONS),
                     'comments': [''] * len(POST_QUESTIONS), 'learner_support': '', 'educator': ''},
            'letter_date': '', 'saved': ''}


STAFF = ('educator', 'moderator', 'dh_moderator')


def staff_defaults(p, task):
    """The subject's educators and moderators (Settings → Educators and moderators); a task may name others."""
    subject = p.subjects.get(task.get('code'), {})
    return {'educator': ', '.join(subject.get('educators') or []) or p.seed.get('teacher', ''),
            'moderator': subject.get('moderator', ''), 'dh_moderator': subject.get('dh_moderator', '')}


def record_for(p, task):
    saved = p.data['marks'].get(f"task:{task['id']}")
    blank = _blank(p, task)
    merged = {**blank, **(saved or {})}
    merged['pre'] = {**blank['pre'], **((saved or {}).get('pre') or {})}
    merged['post'] = {**blank['post'], **((saved or {}).get('post') or {})}
    for field, name in staff_defaults(p, task).items():
        merged[field] = merged.get(field) or name
    return merged, bool(saved)


def compute(p, registers, task, record):
    """Everything the workbook works out, from the saved record and the class register."""
    subject = p.subjects.get(task.get('code'), {})
    group = subject.get('group', '')
    sections = record['sections']
    total_max = sum(s['max'] for s in sections)
    minimum = record['minimum'] / 100 if record.get('minimum') not in (None, '') else None
    excluded = set(record.get('excluded') or [])
    roster = registers.get(group, [])
    rows = sorted((r for r in roster if len(r) > 2 and (r[1] or r[2])),
                  key=lambda r: (str(r[1] or '').casefold(), str(r[2] or '').casefold(), str(r[0] or '')))
    learners, everyone = [], []
    for row in rows:
        key = learner_key(row)
        entry = {'key': key, 'number': str(row[0] or ''), 'surname': str(row[1] or ''), 'name': str(row[2] or ''),
                 'excluded': key in excluded}
        everyone.append(entry)
        if entry['excluded']:
            continue
        values = list((record['marks'].get(key) or []))[:len(sections)]
        values += [None] * (len(sections) - len(values))
        entry['values'] = values
        numbers = [v for v in values if isinstance(v, (int, float))]
        if any(v == ABSENT for v in values):
            entry['status'] = 'absent'
        elif sections and len(numbers) == len(sections):
            entry['status'] = 'complete'
        elif numbers:
            entry['status'] = 'incomplete'
        else:
            entry['status'] = 'blank'
        if entry['status'] == 'complete' and total_max:
            entry['total'] = _number(sum(numbers))
            entry['fraction'] = sum(numbers) / total_max
            entry['level'], entry['descriptor'] = level(entry['fraction'])
            entry['below'] = minimum is not None and round(entry['fraction'], 10) < minimum
            if entry['key'] in record['post'].get('moderated', {}):
                entry['moderated'] = record['post']['moderated'][entry['key']]
        learners.append(entry)
    for number, entry in enumerate(learners, 1):
        entry['no'] = number
    done = [x for x in learners if x['status'] == 'complete']
    for entry in done:
        entry['rank'] = 1 + sum(1 for other in done if other['total'] > entry['total'])
    ranked = sorted(done, key=lambda x: (x['rank'], x['surname'].casefold(), x['name'].casefold()))
    met = [x for x in done if minimum is not None and not x['below']]
    below = [x for x in learners if x.get('below')]
    fractions = [x['fraction'] for x in done]
    stats = {'learners': len(learners), 'completed': len(done), 'met': len(met) if minimum is not None else None,
             'below': len(below), 'absent': sum(x['status'] == 'absent' for x in learners),
             'not_marked': sum(x['status'] in ('blank', 'incomplete') for x in learners),
             'mean': statistics.fmean(fractions) if fractions else None,
             'median': statistics.median(fractions) if fractions else None,
             'pass_rate': (len(met) / len(done)) if done and minimum is not None else None,
             'total': _number(total_max) if total_max else 0}
    bands = [0] * 7
    for x in done:
        bands[7 - x['level']] += 1
    stats['bands'] = bands
    section_rows = []
    for i, s in enumerate(sections):
        average = statistics.fmean(x['values'][i] / s['max'] for x in done) if done and s['max'] else None
        section_rows.append({'name': s['name'] or f'Section {i + 1}', 'max': s['max'], 'average': average,
                             'weak': average is not None and minimum is not None and average < minimum})
    sample_positions = []
    n = len(ranked)
    if n:
        sample_positions = list(range(1, n + 1)) if n < 4 else [round(1 + k * (n - 1) / 3 + 1e-9) for k in range(4)]
    sample = [ranked[i - 1] for i in dict.fromkeys(sample_positions)]
    letters = [x for x in learners if x.get('below')]
    return {'group': group, 'subject': subject.get('name', task.get('code', '')), 'learners': learners,
            'everyone': everyone, 'ranked': ranked, 'stats': stats, 'sections': section_rows, 'sample': sample,
            'letters': letters, 'minimum': minimum, 'diagnostic': diagnostic(task, stats, minimum),
            'remediation': remediation(task, stats, minimum)}


def _kind(task):
    return (task.get('kind') or '').strip()


def diagnostic(task, stats, minimum):
    if minimum is None:
        return 'Enter the subject minimum to complete the interpretation.'
    done = stats['completed']
    if not done:
        return 'No completed learner results are available yet. Complete all section marks for each learner who wrote the assessment.'
    met, below, rate = stats['met'], stats['below'], stats['pass_rate']
    text = (f"Completed results were available for {done} of the {stats['learners']} learners. "
            f"{met} learner{' met' if met == 1 else 's met'} the {_percent(minimum)} subject requirement, while "
            f"{'no learners were below it' if below == 0 else str(below) + (' learner was below it' if below == 1 else ' learners were below it')}. "
            f"The assessed pass rate was {_percent(rate)}. ")
    if rate >= 0.85:
        text += 'This is a strong overall result and indicates that most learners demonstrated secure understanding of the assessed work.'
    elif rate >= 0.7:
        text += 'This is an encouraging result, although focused support is still needed for the learners who did not meet the requirement.'
    elif rate >= 0.5:
        text += 'The results are mixed. While at least half of the assessed learners met the requirement, a significant group still requires support.'
    else:
        text += 'The overall result is a concern and suggests that important knowledge or skills should be retaught before the class progresses.'
    missing = stats['learners'] - done
    if missing:
        absent = stats['absent']
        text += (f" {missing} learner{' was' if missing == 1 else 's were'} excluded because no complete result was available"
                 + (f" ({absent} marked absent)." if absent else '.'))
    mean, median = stats['mean'], stats['median']
    text += f"\n\nThe class mean was {_percent(mean, 1)} and the median was {_percent(median, 1)}. "
    if abs(mean - median) <= 0.02:
        text += 'These figures are close, suggesting that the mean gives a reasonably representative picture of typical class performance.'
    elif mean > median:
        text += "The higher mean suggests that a smaller group of strong results lifted the class average; the median may therefore better represent the typical learner's performance."
    else:
        text += "The higher median suggests that a smaller group of low results reduced the class average. These learners' section marks should be examined to identify their particular difficulties."
    strong = stats['bands'][0] + stats['bands'][1]
    text += '\n\n' + ('No learners achieved 70% or more. Consolidation of the essential knowledge and skills should therefore take priority over extension work.'
                      if strong == 0 else 'One learner achieved 70% or more and may benefit from appropriate extension work.'
                      if strong == 1 else f'{strong} learners achieved 70% or more, indicating a group that demonstrated strong mastery and may benefit from extension work.')
    share = below / done
    text += ' ' + ('No formal remediation is indicated, although common errors and weaker sections should still be reviewed.' if below == 0
                   else 'The learners below the requirement form a relatively small group and should receive focused support based on their individual section marks.' if share <= 0.2
                   else 'Planned small-group support is recommended, concentrating on the concepts and skills that caused the greatest difficulty.' if share <= 0.4
                   else 'A substantial proportion of the class did not meet the requirement. Whole-class reteaching of the weakest content should be combined with targeted support for individual learners.')
    return text


def remediation(task, stats, minimum):
    done, below = stats['completed'], stats['below']
    if not done or minimum is None:
        return ''
    strong = stats['bands'][0] + stats['bands'][1]
    if below == 0:
        return (f'No formal remediation is indicated by this assessment, as all assessed learners met the {_percent(minimum)} subject requirement. '
                'The class should nevertheless review common errors and consolidate any sections in which performance was less secure. '
                + ('Extension is not yet a priority; the immediate focus should remain on strengthening and applying the essential knowledge and skills.' if strong == 0
                   else 'The learner who achieved 70% or more should be given suitable extension that requires deeper application rather than simply additional routine work.' if strong == 1
                   else f'The {strong} learners who achieved 70% or more should receive suitable extension opportunities that encourage deeper application and independent thinking.'))
    share = below / done
    kind = _kind(task)
    text = (f"Remedial action is required for {below} learner{' who did not meet ' if below == 1 else 's who did not meet '}"
            f"the {_percent(minimum)} subject requirement. This represents {_percent(share)} of the assessed group. ")
    text += ('The difficulty appears to be limited to a small number of learners, so individual intervention should be sufficient. Their section marks should be reviewed separately to identify the particular concepts or skills requiring attention.' if share <= 0.15
             else 'A planned small-group intervention is recommended. Learners should be grouped according to the difficulties evident in their section marks rather than receiving the same general revision.' if share <= 0.35
             else 'A combination of whole-class consolidation and targeted small-group support is recommended. Common misconceptions should be addressed with the class before learners receive additional support according to their specific needs.' if share <= 0.5
             else 'A substantial proportion of the assessed group did not meet the requirement. The weakest content should be explicitly retaught to the whole class, followed by differentiated support for learners who continue to experience difficulty.')
    text += (f"\n\nFor this {kind.lower() or 'assessment'}, the intervention should place particular emphasis on "
             f"{EMPHASIS.get(kind.casefold(), DEFAULT_EMPHASIS)}.")
    text += ('\n\nIntervention should begin with the weakest sections identified in the mark sheet. The teacher should model the '
             'required knowledge or process, provide guided practice with feedback, and then allow learners to attempt a '
             'similar task independently. A short follow-up assessment should be used to determine whether the difficulty '
             'has been resolved or whether further support is necessary.')
    return text


def letter(view, entry):
    """The parent letter for one learner below the minimum, as paragraphs and a details table."""
    record, task, settings = view['record'], view['task'], view['settings']
    phone = f" on {settings['phone']}" if settings['phone'] else ''
    email = f"{' or' if phone else ''} at {settings['email']}" if settings['email'] else ''
    educator = record.get('educator') or 'the educator'
    total = view['result']['stats']['total']
    title = task.get('title', '')
    return {'date': view['letter_date'], 'learner': f"{entry['name']} {entry['surname']}".strip(),
            'grade': view['result']['group'],
            'body': LETTER_BODY.format(name=entry['name'] or entry['surname']),
            'details': [('Subject', view['result']['subject']),
                        ('Assessment', f"{_kind(task)} — {title}" if _kind(task) and title else title or _kind(task)),
                        ('Assessment date', view['assessment_date']),
                        ('Learner result', f"{_percent(entry['fraction'], 1)}  ({entry['total']} / {total})"),
                        ('Subject minimum', _percent(view['result']['minimum'])),
                        ('Class average', _percent(view['result']['stats']['mean'], 1))],
            'plan': LETTER_PLAN,
            'contact': LETTER_CONTACT.format(educator=educator, phone=phone, email=email),
            'educator': record.get('educator', ''), 'principal': settings['principal'],
            'slip': LETTER_SLIP.format(name=entry['name'], surname=entry['surname'])}


def long_date(value):
    if not value:
        return ''
    day = date.fromisoformat(value)
    return f'{day.day} {day:%B %Y}'


def view(store, task_id, today=None):
    """The task, its saved marks and everything worked out from them."""
    with closing(store.connect()) as conn:
        p = Planner(store.seed, store.read(conn))
        registers = _registers(conn)
    task = _task(p, task_id)
    record, saved = record_for(p, task)
    settings = _settings(p)
    result = compute(p, registers, task, record)
    letter_day = record.get('letter_date') or (today or date.today()).isoformat()
    when = task.get('start') or ''
    data = {'task': task, 'record': record, 'saved': saved, 'settings': settings, 'result': result,
            'staff': staff_defaults(p, task),
            'school': p.seed.get('school', ''), 'letter_date': long_date(letter_day),
            'assessment_date': long_date(when) if when else '',
            'pre_groups': [[g, list(q)] for g, q in PRE_MODERATION], 'post_questions': list(POST_QUESTIONS)}
    data['letters'] = [letter(data, x) for x in result['letters']]
    return data


def overview(store):
    """Every POA task with how far its marks have got, for the Marks page."""
    with closing(store.connect()) as conn:
        p = Planner(store.seed, store.read(conn))
        registers = _registers(conn)
    tasks = []
    for task in p.data['assessments'].values():
        record, saved = record_for(p, task)
        subject = p.subjects.get(task.get('code'), {})
        result = compute(p, registers, task, record) if saved else None
        tasks.append({'id': task['id'], 'title': task.get('title', ''), 'code': task.get('code', ''),
                      'subject': subject.get('name', task.get('code', '')), 'group': subject.get('group', ''),
                      'term': task.get('term'), 'kind': task.get('kind', ''), 'start': task.get('start', ''),
                      'learners': len(registers.get(subject.get('group', ''), [])),
                      'completed': result['stats']['completed'] if result else 0,
                      'below': result['stats']['below'] if result else 0, 'started': saved})
    tasks.sort(key=lambda t: (t['term'] or 9, t['group'], t['subject'], t['start'] or '9999', t['title']))
    return {'tasks': tasks, 'settings': _settings(p)}


def _text(value, limit, label):
    if value is None:
        return ''
    if not isinstance(value, str) or len(value) > limit:
        raise ValueError(f'Keep {label} to {limit} characters.')
    return value.strip()


def _mark(value, maximum):
    if value in (None, ''):
        return None
    if isinstance(value, str):
        if value.strip().upper() == ABSENT:
            return ABSENT
        try:
            value = float(value.replace(',', '.'))
        except ValueError:
            raise ValueError('Enter a mark as a number, or AB for absent.') from None
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value != value:
        raise ValueError('Enter a mark as a number, or AB for absent.')
    if value < 0 or value > maximum:
        raise ValueError(f'Each mark must be from 0 to the section maximum ({_number(maximum)}).')
    if round(value * 2) != value * 2:
        raise ValueError('Marks may be whole or half marks.')
    return _number(value)


def _answers(values, allowed, count):
    values = list(values or [])
    if len(values) > count or any(v not in allowed for v in values):
        raise ValueError('Choose one answer for each question.')
    return values + [''] * (count - len(values))


def _comments(values, count):
    values = list(values or [])
    if len(values) > count:
        raise ValueError('Too many comments.')
    return [_text(v, NOTE_LIMIT, 'each comment') for v in values] + [''] * (count - len(values))


def save(store, value):
    """Save part of a task's marks record (or the school settings for letters and minimums)."""
    if not isinstance(value, dict):
        raise ValueError('Unknown change.')
    with closing(store.connect()) as conn, conn:
        conn.execute('BEGIN IMMEDIATE')
        p = Planner(store.seed, store.read(conn))
        if value.get('settings'):
            current = _settings(p)
            minimums = value.get('minimums', current['minimums'])
            if not isinstance(minimums, dict) or any(not isinstance(k, str) or not isinstance(v, (int, float)) or isinstance(v, bool)
                                                     or not 0 <= v <= 100 for k, v in minimums.items()):
                raise ValueError('Each subject minimum must be a percentage from 0 to 100.')
            record = {'id': 'settings', 'phone': _text(value.get('phone', current['phone']), 40, 'the phone number'),
                      'email': _text(value.get('email', current['email']), 120, 'the e-mail address'),
                      'principal': _text(value.get('principal', current['principal']), NAME_LIMIT, 'the name'),
                      'minimums': minimums}
            with store.journal(conn, 'Update letter details and subject minimums'):
                store.put(conn, 'marks', record)
            return {'id': 'settings'}
        task = _task(p, value.get('task'))
        record, _ = record_for(p, task)
        registers = _registers(conn)
        if 'sections' in value:
            sections = value['sections']
            if not isinstance(sections, list) or not 1 <= len(sections) <= MAX_SECTIONS:
                raise ValueError(f'Use between 1 and {MAX_SECTIONS} sections.')
            clean = []
            for s in sections:
                if not isinstance(s, dict):
                    raise ValueError('Each section needs a name and a maximum mark.')
                maximum = s.get('max')
                try:
                    maximum = float(maximum)
                except (TypeError, ValueError):
                    raise ValueError('Each section needs a maximum mark.') from None
                if not 0 < maximum <= 1000 or round(maximum * 2) != maximum * 2:
                    raise ValueError('Each section maximum must be from 0.5 to 1000.')
                clean.append({'name': _text(s.get('name', ''), 60, 'each section name'), 'max': _number(maximum)})
            record['sections'] = clean
        for field in ('educator', 'moderator', 'dh_moderator'):
            if field in value:
                record[field] = _text(value[field], NAME_LIMIT, 'each name')
        if 'minimum' in value:
            minimum = value['minimum']
            if isinstance(minimum, bool) or not isinstance(minimum, (int, float)) or not 0 <= minimum <= 100:
                raise ValueError('The subject minimum must be a percentage from 0 to 100.')
            record['minimum'] = _number(minimum)
        if 'letter_date' in value:
            record['letter_date'] = iso_date(value['letter_date'], p.year, optional=True) if value['letter_date'] else ''
            if value['letter_date'] and not record['letter_date']:
                raise ValueError('Enter a valid letter date.')
        group = p.subjects.get(task.get('code'), {}).get('group', '')
        known = {learner_key(r) for r in registers.get(group, []) if len(r) > 2}
        if 'excluded' in value:
            excluded = value['excluded']
            if not isinstance(excluded, list) or any(k not in known for k in excluded):
                raise ValueError('The class list has changed. Reload the page.')
            record['excluded'] = sorted(set(excluded))
        if 'marks' in value:
            marks = value['marks']
            if not isinstance(marks, dict):
                raise ValueError('Unknown change.')
            for key, values in marks.items():
                if key not in known:
                    raise ValueError('The class list has changed. Reload the page.')
                if not isinstance(values, list) or len(values) > len(record['sections']):
                    raise ValueError('Each learner has one mark per section.')
                cleaned = [_mark(v, s['max']) for v, s in zip(values, record['sections'])]
                if any(v is not None for v in cleaned):
                    record['marks'][key] = cleaned
                else:
                    record['marks'].pop(key, None)
        # Marks beyond a removed section are dropped; marks above a lowered maximum are refused.
        for key, values in list(record['marks'].items()):
            values = list(values)[:len(record['sections'])]
            for v, s in zip(values, record['sections']):
                if isinstance(v, (int, float)) and v > s['max']:
                    raise ValueError(f"A saved mark is higher than the new maximum for {s['name'] or 'a section'}. Change the mark first.")
            record['marks'][key] = values
        if 'pre' in value:
            pre = value['pre'] if isinstance(value['pre'], dict) else {}
            record['pre'] = {'answers': _answers(pre.get('answers'), PRE_ANSWERS, len(PRE_QUESTIONS)),
                             'comments': _comments(pre.get('comments'), len(PRE_QUESTIONS)),
                             'overall': _text(pre.get('overall', ''), TEXT_LIMIT, 'the comments')}
        if 'post' in value:
            post = value['post'] if isinstance(value['post'], dict) else {}
            total = sum(s['max'] for s in record['sections'])
            moderated = {}
            for key, mark in (post.get('moderated') or {}).items():
                if key not in known:
                    raise ValueError('The class list has changed. Reload the page.')
                cleaned = _mark(mark, total)
                if cleaned == ABSENT:
                    raise ValueError('Enter the moderated total as a number.')
                if cleaned is not None:
                    moderated[key] = cleaned
            notes = {k: _text(v, NOTE_LIMIT, 'each comment') for k, v in (post.get('notes') or {}).items() if k in known and v}
            record['post'] = {'moderated': moderated, 'notes': notes,
                              'answers': _answers(post.get('answers'), POST_ANSWERS, len(POST_QUESTIONS)),
                              'comments': _comments(post.get('comments'), len(POST_QUESTIONS)),
                              'learner_support': _text(post.get('learner_support', ''), TEXT_LIMIT, 'the recommendations'),
                              'educator': _text(post.get('educator', ''), TEXT_LIMIT, 'the recommendations')}
        record['saved'] = date.today().isoformat()
        for field, name in staff_defaults(p, task).items():
            if record.get(field) == name:
                record[field] = ''  # Follows the subject's names, also when they change later.
        with store.journal(conn, 'Update marks: ' + (task.get('title') or 'assessment')):
            store.put(conn, 'marks', record)
    return {'id': record['id']}
