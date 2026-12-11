"""Add CAPS starter frameworks to every subject of one class at once.

The offer lists each subject of the class that has a framework, with its ATP topics and
Programme of Assessment tasks. Rows already saved for that subject (same term and title)
are shown but never changed; only new rows are added, in one step that History can undo."""
from uuid import NAMESPACE_URL, uuid5

import frameworks
import school
from dataset_io import natural_key


def _matches(item, short):
    wanted = set(school.ALIASES.get(short, (short,)))
    names = school.names_of(item)
    return bool(names & wanted) or short == 'FAL' and any(name.endswith('-FAL') for name in names)


def _class_subjects(planner, group):
    order = [short for short, _, _ in school.subjects_for(school.grade_of(group))] if school.grade_of(group) else []
    items = [item for item in planner.subjects.values() if item.get('group') == group
             and item.get('grid', 'Class') == 'Class' and not item.get('addon') and item.get('selected') is not False]
    rank = lambda item: next((n for n, short in enumerate(order) if _matches(item, short)), len(order))
    return sorted(items, key=lambda item: (rank(item), item['code']))


def _framework_parts(grade, item):
    for unit in frameworks.data()['units']:
        if unit['grade'] != grade:
            continue
        for code in unit['codes']:
            if _matches(item, code.split('-', 1)[1]):
                return unit, code
    return None, None


def offer(planner, group):
    grade = school.grade_of(group)
    if not grade or not grade.isdigit() or not 1 <= int(grade) <= 9:
        return {'group': group, 'subjects': []}
    saved = {'topics': {natural_key('topics', item) for item in planner.data['topics'].values()},
             'assessments': {natural_key('assessments', item) for item in planner.data['assessments'].values()}}
    subjects = []
    for item in _class_subjects(planner, group):
        unit, code = _framework_parts(int(grade), item)
        if not unit:
            continue
        def rows(collection, records, fields):
            out = []
            for record in records:
                if record['code'] != code:
                    continue
                key = natural_key(collection, {**record, 'code': item['code'], 'term': str(record['term'])})
                out.append({**{name: record.get(name, '') for name in fields}, 'saved': key in saved[collection]})
            return out
        topics = rows('topics', unit['topics'], ('term', 'title', 'pacing'))
        tasks = rows('assessments', unit['tasks'], ('term', 'title', 'kind', 'marks'))
        subjects.append({'code': item['code'], 'name': item['name'], 'teaches': bool(item.get('teaches')),
                         'framework': unit['id'], 'topics': topics, 'tasks': tasks})
    return {'group': group, 'subjects': subjects}


def records(planner, group, choices):
    """Records to save for the chosen subjects: {code: {'atp': bool, 'poa': bool}}."""
    if not isinstance(choices, dict):
        raise ValueError('Choose the subjects to add.')
    grade = school.grade_of(group)
    if not grade:
        raise ValueError('Choose a class.')
    out = []
    for item in _class_subjects(planner, group):
        wanted = choices.get(item['code'])
        if not isinstance(wanted, dict):
            continue
        unit, code = _framework_parts(int(grade), item)
        if not unit:
            continue
        for kind, collection, source in (('atp', 'topics', unit['topics']), ('poa', 'assessments', unit['tasks'])):
            if wanted.get(kind) is not True:
                continue
            existing = {natural_key(collection, saved) for saved in planner.data[collection].values()}
            for number, record in enumerate(source):
                if record['code'] != code:
                    continue
                values = {key: str(value) for key, value in record.items() if value not in (None, '')}
                values['code'] = item['code']
                if natural_key(collection, values) in existing:
                    continue
                values['id'] = uuid5(NAMESPACE_URL, f"framework:{unit['id']}:{collection}:{item['code']}:{number}").hex
                if collection == 'assessments':
                    values.setdefault('status', 'Draft')
                record_out, _ = planner.validate_change(collection, values, validate_dependencies=False)
                out.append((collection, record_out))
    return out


def subject_frameworks(planner):
    """The starter framework id for each saved class subject that has one, e.g. {'MAT7': '7-MAT'}."""
    found = {}
    for item in planner.subjects.values():
        grade = school.grade_of(item.get('group'))
        if not grade or not grade.isdigit() or not 1 <= int(grade) <= 9 or item.get('grid', 'Class') != 'Class':
            continue
        unit, _ = _framework_parts(int(grade), item)
        if unit:
            found[item['code']] = unit['id']
    return found
