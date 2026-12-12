"""Classes, their CAPS subjects and the school activities.

Weekly hours are from the CAPS instructional time tables (section 1.4 of each CAPS
document, e.g. CAPS Foundation Phase English Home Language, printed pages 6-7).
Grades 1-3 languages allow a range; the first value used here keeps the phase total."""
import re
import colours

def _rows(text):
    return [(short, name, float(hours)) for short, name, hours in (line.split('|') for line in text.strip().splitlines())]

_FP = 'ENG|English Home Language|{hl}\n{fal}MAT|Mathematics|7\n{bk}CA|Life Skills: Creative Arts|2\nPE|Life Skills: Physical Education|2\nPSW|Life Skills: Personal and Social Well-being|1'
_FAL = 'FAL|First Additional Language|{}\n'
_BK = 'BK|Life Skills: Beginning Knowledge|{}\n'
IP = """ENG|English Home Language|6
FAL|First Additional Language|5
MAT|Mathematics|6
NST|Natural Sciences and Technology|3.5
SS|Social Sciences|3
CA|Life Skills: Creative Arts|1.5
PE|Life Skills: Physical Education|1
PSW|Life Skills: Personal and Social Well-being|1.5"""
SP = """ENG|English Home Language|5
FAL|First Additional Language|4
MAT|Mathematics|4.5
NS|Natural Sciences|3
SS|Social Sciences|3
TEC|Technology|2
EMS|Economic and Management Sciences|2
LO|Life Orientation|2
CA|Creative Arts|2"""
FET = """ENG|English Home Language|4.5
FAL|First Additional Language|4.5
MAT|Mathematics|4.5
LO|Life Orientation|2"""

# Other codes the same subject may already be saved under.
ALIASES = {'ENG': ('ENG', 'ENG-HL'), 'MAT': ('MAT', 'MATHS'), 'CA': ('CA', 'CART'), 'TEC': ('TEC', 'TECH'),
           'NST': ('NST', 'NST6'), 'FAL': ('FAL', 'AFR-FAL', 'ZUL-FAL'), 'NS': ('NS',), 'LO': ('LO',)}

# short code, name, subjects its time counts towards, taken by me by default
ADDONS = (('LIB', 'Library', 'ENG', False), ('MUS', 'Music', 'CA', False), ('ASM', 'Assembly', 'KEEP', False))  # KEEP: the lesson underneath keeps its time
OWN = (('HW', 'Homework'), ('CLUB', 'Club time'))
CLASS_NAME = re.compile(r'(R|1[0-2]|[1-9])\s?([A-Z]{0,3})')


def grade_of(name):
    found = CLASS_NAME.fullmatch(str(name or ''))
    return found[1] if found else ''


def subjects_for(grade):
    if grade == 'R':
        return _rows(_FP.format(hl=10, fal='', bk=_BK.format(1)))
    number = int(grade)
    if number <= 3:
        return _rows(_FP.format(hl=8, fal=_FAL.format(2 if number < 3 else 3), bk=_BK.format(1 if number < 3 else 2)))
    return _rows(IP if number <= 6 else SP if number <= 9 else FET)


def names_of(item):
    return {item.get('template'), item.get('short_code'), item['code']} - {None, ''}


FRAMEWORK_CODE = re.compile(r'G([1-9])-([A-Z]{2,4})')
LIFE_SKILLS_PARTS = ('BK', 'PSW', 'CA', 'PE')


def framework_targets(subjects, code):
    """Saved subject codes that a CAPS starter framework code such as G7-MAT belongs to.

    None means the code is not a framework code (or is itself a saved code). The subjects
    of that grade's classes come first, the ones I teach before the rest; without a class of
    that grade, subjects chosen for the whole phase are used. An empty list means no match."""
    found = FRAMEWORK_CODE.fullmatch(code or '')
    if not found or code in subjects:
        return None
    grade, short = found[1], found[2]
    wanted = set(ALIASES.get(short, (short,)))

    def named(item, names=wanted):
        own = names_of(item)
        return bool(own & names) or short == 'FAL' and any(name.endswith('-FAL') for name in own)

    live = [item for item in subjects.values() if item.get('selected') is not False
            and item.get('grid', 'Class') == 'Class' and not item.get('addon')]
    classes = [item for item in live if grade_of(item.get('group')) == grade and named(item)]
    taught = [item for item in classes if item.get('teaches')]
    if classes:
        return sorted(item['code'] for item in taught or classes)
    number = int(grade)
    phase = 'FP' if number <= 3 else 'IP' if number <= 6 else 'SP'
    shared = [item for item in live if item.get('phase') == phase and not grade_of(item.get('group'))]
    matches = [item for item in shared if named(item)]
    if not matches and short in LIFE_SKILLS_PARTS and number <= 6:
        matches = [item for item in shared if named(item, {'LSK'})]
    return sorted(item['code'] for item in matches)


def add_class(planner, name, teaches=()):
    """Records to save so the class has every CAPS subject for its grade.

    Subjects already saved for this class (or by the older phase catalogue) are kept,
    with their codes, so plans and teaching plan topics stay linked."""
    grade = grade_of(name)
    if not grade:
        raise ValueError('Name a class by grade and letter, for example 6A or 7A.')
    existing = list(planner.subjects.values())
    number = 0 if grade == 'R' else int(grade)
    phase, phase_name = (('FP', 'Foundation') if number <= 3 else ('IP', 'Intermediate') if number <= 6
                         else ('SP', 'Senior') if number <= 9 else ('FET', 'Further Education and Training'))
    used = [a.get('colour') for a in existing]
    codes = {a['code'] for a in existing}
    records = []

    def create(code, **values):
        base, extra = code[:12], 1
        while base in codes:
            extra += 1
            base = f'{code[:10]}{extra}'
        codes.add(base)
        colour = values.pop('colour', None) or colours.pick(used)
        used.append(colour)
        records.append(dict(id=base, code=base, colour=colour, selected=True, basis='', **values))

    for short, title, hours in subjects_for(grade):
        wanted = set(ALIASES.get(short, (short,)))
        match = next((a for a in existing if a['grid'] == 'Class' and a.get('group') == name and names_of(a) & wanted), None)
        match = match or next((a for a in existing if a.get('phase') == phase and a.get('group') == phase_name and names_of(a) & wanted), None)
        if match:
            changed = {**match, 'id': match['code'], 'group': name, 'selected': match.get('selected') is not False}
            if short in teaches:
                changed['teaches'] = changed['selected'] = True
            if changed.get('required') is None:
                changed['required'], changed['basis'] = hours * 2, 'CAPS'
            if changed != match:
                records.append(changed)
            continue
        same = next((a.get('colour') for a in [*existing, *records] if names_of(a) & wanted and a.get('colour')), None)
        create(f'{name.replace(" ", "")}-{short}', short_code=short, name=title, group=name, grid='Class',
               teaches=short in teaches, required=hours * 2, colour=same)
        records[-1]['basis'] = 'CAPS'
    for short, title, towards, teaches in ADDONS:
        if not any(a.get('addon') and short in names_of(a) for a in existing):
            create(short, short_code=short, name=title, group='School', grid='Other', teaches=teaches,
                   required=None, addon=True, counts_towards=towards)
    for short, title in OWN:
        if not any(short in names_of(a) for a in existing):
            create(short, short_code=short, name=title, group='Mine', grid='Other', teaches=True, required=None)
    return records
