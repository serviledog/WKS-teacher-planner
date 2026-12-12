"""CAPS starter frameworks: Annual Teaching Plan and Programme of Assessment workbooks.

The data in frameworks/caps.json was read from the DBE Annual Teaching Plans (Grades 1-9)
linked from education.gov.za on 9 December 2026. Each framework gives subject codes such as
G7-MAT; on import they are matched to the teacher's own classes (school.framework_targets)."""
import io
import json
import zipfile
from functools import lru_cache
from pathlib import Path

from dataset_io import DATASETS
from excel import DETAIL, HEADER, SUBTITLE, SUMMARY, TITLE, Sheet, workbook_bytes
from planner import LANGUAGE_FIELDS

DATA = Path(__file__).with_name('frameworks') / 'caps.json'
PHASES = {'FP': 'Foundation Phase', 'IP': 'Intermediate Phase', 'SP': 'Senior Phase'}
KINDS = {'atp': ('atp', 'ATP framework'), 'poa': ('assessments', 'POA framework'),
         'atp-structure': ('atp', 'ATP structure'), 'atp-blank': ('atp', 'ATP blank template')}
# The three ATP versions offered on the Annual Teaching Plan page and in the all-grades zip.
ATP_VERSIONS = (('atp-blank', '1'), ('atp-structure', '2'), ('atp', '3'))
# Columns kept in the structure version: where each topic sits, not what it teaches.
STRUCTURE = ('code', 'term', 'title', 'pacing', 'duration', 'strand', 'caps',
             'source_document', 'source_edition', 'source_pages')
SUBTITLES = {
    'atp': 'CAPS starter framework from the DBE Annual Teaching Plan',
    'poa': 'CAPS starter framework from the DBE Annual Teaching Plan',
    'atp-structure': 'Terms, strands and topics from the DBE Annual Teaching Plan, with the content left for you',
    'atp-blank': 'Blank ATP template with the same headings, ready to fill in',
}
EDITION = ('Most plans are the DBE 2023/24 Annual Teaching Plans, which DBE Circular S19 of 2025 kept for 2026. '
           'Natural Sciences, Natural Sciences and Technology, and Mathematics for Grades 4, 5, 8 and 9 use the '
           'new 2026 plans. No circular for 2027 had been published when these frameworks were made (9 December 2026).')
WEIGHTING = {
    'FP': 'Foundation Phase: all formal assessment is school-based (SBA counts 100%). There are no examinations.',
    'IP': 'Intermediate Phase: school-based assessment counts 80% and the end-of-year assessment 20%. '
          'Grades 4 to 6 write a mid-year controlled test and an end-of-year controlled test.',
    'SP': 'Senior Phase: school-based assessment counts 60% and the end-of-year examination 40%. '
          'Grades 7 to 9 write a mid-year controlled test and an end-of-year examination.',
}
WEIGHTING_SOURCE = 'DBE Circular S33 of 2022 (revised assessment weightings), kept for 2026 by Circular S19 of 2025.'
UNIT_NOTES = {
    '2-ENG': 'The DBE website links its Grade 2 English Home Language Term 3 plan to the First Additional '
             'Language document, so Term 3 has no topics here. Use your school’s copy of the Term 3 plan.',
}


@lru_cache(maxsize=1)
def data():
    """The frameworks this planner can offer: units downloaded from the curriculum library (curriculum.py), and the
    ones that came with the planner where nothing newer was downloaded. Only the phases the planner supports."""
    import curriculum
    base = json.loads(DATA.read_text(encoding='utf-8')) if DATA.is_file() else {'title': 'CAPS frameworks', 'units': []}
    units = {unit['id']: unit for unit in base['units'] if unit.get('phase') in PHASES}
    for unit in curriculum.installed().values():
        if unit.get('phase') in PHASES and unit.get('revision', 1) >= units.get(unit['id'], {}).get('revision', 1):
            units[unit['id']] = unit
    order = lambda unit: (int(unit['grade']), unit['id'])
    return {**base, 'units': sorted(units.values(), key=order)}


def catalogue():
    return [{'id': unit['id'], 'grade': unit['grade'], 'subject': unit['subject'], 'phase': unit['phase'],
             'codes': list(unit['codes'])} for unit in data()['units']]


def unit(framework):
    found = next((item for item in data()['units'] if item['id'] == framework), None)
    if not found:
        raise ValueError('Choose a grade and subject from the CAPS starter frameworks.')
    return found


def gaps(item):
    notes = [UNIT_NOTES[item['id']]] if item['id'] in UNIT_NOTES else []
    topic_terms = {topic['term'] for topic in item['topics']}
    task_terms = {task['term'] for task in item['tasks']}
    for term in range(1, 5):
        if term not in topic_terms and not (term == 3 and item['id'] == '2-ENG'):
            notes.append(f'Term {term}: no topics could be read from the ATP. Use the ATP itself for this term.')
    if not item['tasks']:
        notes.append('No formal assessment tasks could be read from the ATP. Use the ATP and your school’s '
                     'assessment programme for this subject.')
    else:
        for term in range(1, 5):
            if term not in task_terms:
                notes.append(f'Term {term}: no formal assessment task could be read from the ATP. Check the ATP.')
    return notes


WHAT_THIS_IS = {
    'atp': 'A starting point taken from the Department of Basic Education’s Annual Teaching Plan (ATP). '
           'It gives topics in teaching order, content and the formal assessment tasks. Check it against '
           'the ATP, then add your own resources, dates and marks.',
    'atp-structure': 'The outline of the Department of Basic Education’s Annual Teaching Plan (ATP): each term’s '
                     'strands (modules) and topics in teaching order, with the pacing and teaching time. The '
                     'content columns are empty for you to fill in. The full ATP version has the content.',
    'atp-blank': 'An empty Annual Teaching Plan workbook with the headings the planner imports. Fill in one row per '
                 'topic: the subject code, the term (1 to 4) and the topic title are needed; the rest is optional.',
}


def structure_record(record):
    kept = {key: record.get(key, '') for key in STRUCTURE}
    if len(str(kept['caps'] or '')) > 120:
        kept['caps'] = ''  # some ATPs put whole content blocks here; the structure keeps only short references
    return kept


def about_sheet(item, kind):
    sheet = Sheet('About this framework', [30, 100])
    sheet.bar(1, 1, 2, f"Grade {item['grade']} {item['subject']}: CAPS starter framework", TITLE)
    sheet.heights[1] = 31
    rows = [
        ('What this is', WHAT_THIS_IS.get(kind, WHAT_THIS_IS['atp'])),
        ('Phase', PHASES[item['phase']]),
        ('Subject codes', '; '.join(f'{code} = {name}' for code, name in item['codes'].items())),
        ('Importing', f"Use Import/Export → {'Assessments' if kind == 'poa' else 'Annual Teaching Plans'} "
                      f"→ Import workbook. Codes such as {next(iter(item['codes']))} are given to your Grade "
                      f"{item['grade']} classes when you import. Add the class under Settings → Subjects and "
                      'classes first. You can preview every row and skip any of them.'),
        ('Assessment weighting', WEIGHTING[item['phase']]),
        ('Weighting source', WEIGHTING_SOURCE),
        ('Marks', 'Where the ATP gives no mark total, Maximum marks is blank and the notes say so.'),
        ('Edition', EDITION),
    ]
    rows += [('Source', f"{source['title']}: {source['url']}") for source in item['sources']]
    rows += [('Gap', note) for note in gaps(item)]
    for row, (label, text) in enumerate(rows, 3):
        sheet.put(row, 1, label, HEADER)
        sheet.put(row, 2, text, DETAIL)
        sheet.heights[row] = 18 * max(1, -(-len(text) // 95))
    return sheet


def workbook(framework, kind):
    if kind not in KINDS:
        raise ValueError('Choose an ATP or a Programme of Assessment framework.')
    item = unit(framework)
    dataset, label = KINDS[kind]
    spec = DATASETS[dataset]
    records = item['tasks'] if kind == 'poa' else item['topics']
    skip = {'planning', 'lesson'}
    if kind != 'poa' and not any(key in record for record in records for key, _, _ in LANGUAGE_FIELDS):
        skip |= {key for key, _, _ in LANGUAGE_FIELDS}
    columns = [(key, name) for key, name in spec.columns if key not in skip]
    end = min(len(columns), 9)
    sheet = Sheet(spec.sheet, [max(15, min(34, len(name) + 8)) for _, name in columns], freeze_rows=4)
    sheet.bar(1, 1, end, f"Grade {item['grade']} {item['subject']}: {label}", TITLE)
    sheet.heights[1] = 31
    sheet.bar(2, 1, end, SUBTITLES[kind], SUBTITLE)
    sheet.heights[2] = 23
    sheet.bar(3, 1, end, 'Keep the headings on row 4. See the About this framework tab before importing.', SUMMARY)
    sheet.heights[3] = 27
    for col, (_, name) in enumerate(columns, 1):
        sheet.put(4, col, name, HEADER)
    sheet.heights[4] = 31
    if kind == 'atp-blank':
        records = []
    elif kind == 'atp-structure':
        records = [structure_record(record) for record in records]
    for row, record in enumerate(records, 5):
        sheet.heights[row] = 45
        values = {'status': 'Draft', **record} if kind == 'poa' else record
        for col, (key, _) in enumerate(columns, 1):
            value = values.get(key, '')
            sheet.put(row, col, '' if value is None else value, DETAIL)
    filename = f"Grade {item['grade']} {item['subject']} - {label}.xlsx"
    return workbook_bytes([sheet, about_sheet(item, kind)]), filename


def atp_versions_zip():
    """All three ATP versions for every grade and subject, in Grade/Subject folders."""
    buffer = io.BytesIO()
    root = 'CAPS ATP workbooks (Gr 1-9)'
    with zipfile.ZipFile(buffer, 'w', zipfile.ZIP_DEFLATED) as archive:
        for item in data()['units']:
            folder = f"{root}/Grade {item['grade']}/{item['subject']}"
            for kind, number in ATP_VERSIONS:
                blob, filename = workbook(item['id'], kind)
                archive.writestr(f'{folder}/{number} {filename}', blob)
        archive.writestr(f'{root}/Read me.txt', README)
    return buffer.getvalue(), f'{root}.zip'


README = """CAPS ATP workbooks, Grades 1 to 9

Each grade and subject folder has three Annual Teaching Plan workbooks in the planner's import format:

1 ATP blank template: the headings only, to write your own plan.
2 ATP structure: the terms, strands (modules) and topics in teaching order, with pacing and
  teaching time, and the content columns left empty.
3 ATP framework: the full starter ATP with the content, prerequisites, resources and informal
  assessment from the DBE Annual Teaching Plan.

To import one, open the planner, add the class under Settings -> Subjects and classes, then use
Import/Export -> Annual Teaching Plans -> Import workbook. Codes such as G7-MAT are given to your
Grade 7 classes, and you preview every row before anything is saved.

Each workbook's "About this framework" tab lists its sources and anything the ATP did not make clear.
"""
