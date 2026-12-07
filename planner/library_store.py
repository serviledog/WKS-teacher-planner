"""Installed lesson libraries: loading, validation, import and source PDFs.

The library built into the application is always available. Imported libraries are
kept as one JSON file each in a ``libraries`` folder beside the planner database.
"""
import base64, binascii, hashlib, io, json, os, re, threading, zipfile
from datetime import datetime
from pathlib import Path

import catalogue
import school

ROOT = Path(__file__).resolve().parent
SCHEMA = 'wks.lesson-library.v1'
MAX_JSON = 15_000_000
SAFE_ID = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,99}')
MODULE_ID = re.compile(r'[A-Za-z0-9][A-Za-z0-9-]{0,79}')
SHA = re.compile(r'[0-9a-f]{64}')
GRADES = ('R', *map(str, range(1, 13)))
SCOPES = ('core', 'conditional_caps_content')
KINDS = ('teaching', 'practical', 'assessment_draft')
FIELD_LIMIT, TITLE_LIMIT = 3000, 140
WEEKLY_LIMITS = {'topic': 50, 'outline': 72, 'activities': 72, 'homework': 45}  # cells of the printed weekly plan
# Subject codes used by the original planner, before the school catalogue existed.
LEGACY_CODES = {'ENG': ('ENG-HL',), 'CART': ('CA', 'VA')}

BUNDLED = json.loads((ROOT / 'lesson-library.json').read_text(encoding='utf-8'))
FOLDER = None
LOCK = threading.RLock()
LIBRARIES, LESSONS, MODULES = {}, {}, {}


def _canonical(doc):
    return json.dumps(doc, sort_keys=True, ensure_ascii=False)


def _installed():
    found = {}
    if FOLDER and FOLDER.is_dir():
        for path in sorted(FOLDER.glob('*.json')):
            try:
                doc = json.loads(path.read_text(encoding='utf-8'))
                if not check(doc)[0] and path.stem == doc['id']:
                    found[doc['id']] = doc
            except (OSError, ValueError):
                continue  # A damaged file must not stop the planner from opening.
    return found


def reload():
    global LIBRARIES, LESSONS, MODULES
    with LOCK:
        libraries = {BUNDLED['id']: BUNDLED}
        for key, doc in _installed().items():
            if key != BUNDLED['id'] or doc['revision'] >= BUNDLED['revision']:
                libraries[key] = doc
        lessons = {l['id']: (lib, l) for lib in libraries.values() for l in lib['lessons']}
        modules = {m['id']: (lib, m) for lib in libraries.values() for m in lib['modules']}
        LIBRARIES, LESSONS, MODULES = libraries, lessons, modules


def configure(data_folder):
    global FOLDER
    FOLDER = Path(data_folder) / 'libraries'
    reload()


# --- Matching a library to a teacher's class ------------------------------

def _plain(name):
    return re.sub(r'[^a-z0-9]', '', name.lower().replace('&', 'and'))


def matches(code, activity, library):
    """Whether this timetable activity is a class the library was written for."""
    grade, subject = library['grade'], library['subject_template']
    groups = (activity.get('group') or '', activity.get('catalogue_group') or '')
    if not any(re.search(rf'(?:^|\b)(?:Grade\s*)?{grade}[A-Za-z]*(?:$|\b)', group, re.I) for group in groups):
        return False
    if activity.get('template'):
        return activity['template'] == subject
    short = activity.get('short_code') or ''
    if short and (short == subject or subject in school.ALIASES.get(short, ())):
        return True
    known = catalogue.library.get(subject)
    return bool(code in (subject, subject + grade) or subject in LEGACY_CODES.get(code, ())
                or known and _plain(activity.get('name', '')) == _plain(known['name']))


def libraries_for(planner, code):
    activity = planner.subjects.get(code)
    return [lib for lib in LIBRARIES.values() if activity and matches(code, activity, lib)]


def codes_with_libraries(planner):
    return [code for code in planner.subjects if libraries_for(planner, code)]


# --- Validation ------------------------------------------------------------

def lesson_fields(library, lessons):
    """The lesson-plan fields a teacher receives from one or more library lessons."""
    join = lambda key: '\n\n'.join(f'{l["title"]}\n{l[key]}' for l in lessons)
    activities = '\n\n'.join(
        l['title'] + '\n' + '\n'.join(f'{s["minutes"]} min — {s["title"]}: {s["instructions"]}' for s in l['stages'])
        + '\nSafety: ' + l['safety'] for l in lessons)
    resources = []
    for lesson in lessons:
        resources.append(lesson['resources'])
        sources = {s['id']: s for s in library(lesson)['sources']}
        for ref in lesson['sources']:
            if ref.get('source') != 'book':  # The textbook is already named in "resources".
                resources.append(sources[ref['document_id']]['title'] + ' · PDF pages '
                                 + ', '.join(map(str, ref['pdf_pages'])))
    return dict(
        title=' / '.join(l['title'] for l in lessons)[:TITLE_LIMIT],
        objectives='\n\n'.join(l['title'] + '\n' + '\n'.join('- ' + s for s in l['content_points']) for l in lessons),
        activities=activities, resources='\n'.join(dict.fromkeys(resources)),
        exercises=join('activities'), assessment=join('assessment'),
        differentiation='\n\n'.join(
            l['title'] + '\nSupport: ' + l['differentiation']['support']
            + '\nExtension: ' + l['differentiation']['extension'] for l in lessons),
        homework=join('homework'))


def _text(value, limit=FIELD_LIMIT, empty=False):
    return isinstance(value, str) and len(value) <= limit and (empty or bool(value.strip()))


def _whole(value, low=1, high=10_000):
    return type(value) is int and low <= value <= high


def _records(value):
    return isinstance(value, list) and all(isinstance(item, dict) for item in value)


def check(doc):
    """Return (errors, warnings). A library with any error cannot be imported."""
    errors, warnings = [], []
    bad = errors.append
    if not isinstance(doc, dict) or doc.get('schema') != SCHEMA:
        return [f'This is not a lesson library file (expected schema "{SCHEMA}").'], []
    if not (isinstance(doc.get('id'), str) and SAFE_ID.fullmatch(doc['id'])):
        bad('The library needs an id using letters, numbers, dots, dashes or underscores.')
    if not _whole(doc.get('revision')):
        bad('The library revision must be a whole number from 1.')
    if not _text(doc.get('title'), 200):
        bad('The library needs a title.')
    if not (isinstance(doc.get('subject_template'), str) and SAFE_ID.fullmatch(doc['subject_template'])):
        bad('The library needs a subject_template, such as MAT or NST.')
    if doc.get('grade') not in GRADES:
        bad('The grade must be text: "R" or "1" to "12".')
    for key in ('sources', 'modules', 'lessons', 'requirements', 'decisions'):
        if not _records(doc.get(key)):
            bad(f'"{key}" must be a list.')
    if errors:
        return errors, warnings

    def unique(items, label, pattern=SAFE_ID):
        found = {}
        for number, item in enumerate(items, 1):
            key = item.get('id')
            if not (isinstance(key, str) and pattern.fullmatch(key)):
                bad(f'{label} {number} has a missing or invalid id.')
            elif key in found:
                bad(f'{label} id "{key}" is used more than once.')
            else:
                found[key] = item
        return found

    sources = unique(doc['sources'], 'Source')
    for key, source in sources.items():
        if not _text(source.get('title'), 300):
            bad(f'Source {key}: add a title.')
        if source.get('sha256') is not None and not (isinstance(source['sha256'], str) and SHA.fullmatch(source['sha256'])):
            bad(f'Source {key}: sha256 must be 64 hexadecimal characters or null.')
        if source.get('original') is not None and not _text(source['original'], 1000, True):
            bad(f'Source {key}: original must be a file name or null.')

    def references(owner, refs):
        if not _records(refs) or not refs:
            return bad(f'{owner}: add at least one source reference.')
        for ref in refs:
            source = sources.get(ref.get('document_id')) if isinstance(ref.get('document_id'), str) else None
            pages = ref.get('pdf_pages')
            if source is None:
                bad(f'{owner}: refers to a source that is not listed.')
            elif not (isinstance(pages, list) and pages and all(_whole(p) for p in pages)):
                bad(f'{owner}: PDF page numbers are missing or invalid.')
            elif _whole(source.get('pdf_pages')) and max(pages) > source['pdf_pages']:
                bad(f'{owner}: cites page {max(pages)} of a {source["pdf_pages"]}-page document.')
            if not _text(ref.get('source'), 40):
                bad(f'{owner}: each reference needs a source label (caps, atp, book...).')

    modules = unique(doc['modules'], 'Module', MODULE_ID)
    sections = {}
    for key, module in modules.items():
        if not _whole(module.get('term'), 1, 4):
            bad(f'Module {key}: term must be 1 to 4.')
        if not _text(module.get('title'), 200):
            bad(f'Module {key}: add a title.')
        if module.get('scope') not in SCOPES:
            bad(f'Module {key}: scope must be {" or ".join(SCOPES)}.')
        weeks = module.get('atp_indicative_weeks')
        if weeks is not None and not (type(weeks) in (int, float) and 0 <= weeks <= 52):
            bad(f'Module {key}: atp_indicative_weeks must be a number or null.')
        if not _text(module.get('allocation_note', ''), 2000, True):
            bad(f'Module {key}: check allocation_note.')
        pages = module.get('caps_pdf_pages', [])
        if not (isinstance(pages, list) and all(_whole(p) for p in pages)):
            bad(f'Module {key}: caps_pdf_pages must be a list of page numbers.')
        if not _records(module.get('sections')) or not module['sections']:
            bad(f'Module {key}: add at least one section.')
            continue
        for section_id, section in unique(module['sections'], 'Section').items():
            if section_id in sections:
                bad(f'Section id "{section_id}" is used in two modules.')
            sections[section_id] = key
            if not _text(section.get('title'), 200):
                bad(f'Section {section_id}: add a title.')

    requirements = unique(doc['requirements'], 'Requirement')
    for key, requirement in requirements.items():
        references(f'Requirement {key}', requirement.get('sources'))

    lessons = unique(doc['lessons'], 'Lesson')
    if not lessons:
        bad('The library has no lessons.')
    covered = set()
    for key, lesson in lessons.items():
        name = f'Lesson {key}'
        module = modules.get(lesson.get('module_id')) if isinstance(lesson.get('module_id'), str) else None
        if module is None:
            bad(f'{name}: its module does not exist.')
        elif not (isinstance(lesson.get('section_id'), str) and sections.get(lesson['section_id']) == lesson['module_id']):
            bad(f'{name}: its section does not belong to its module.')
        elif lesson.get('term') != module.get('term'):
            bad(f'{name}: its term differs from its module.')
        if lesson.get('grade') != doc['grade'] or lesson.get('subject_template') != doc['subject_template']:
            bad(f'{name}: subject or grade differs from the library.')
        if not _text(lesson.get('title'), TITLE_LIMIT):
            bad(f'{name}: the title is missing or longer than {TITLE_LIMIT} characters.')
        if lesson.get('scope') not in SCOPES or lesson.get('kind') not in KINDS:
            bad(f'{name}: check scope and kind.')
        for field in ('activities', 'assessment', 'homework', 'safety', 'materials_note', 'resources'):
            if not _text(lesson.get(field), empty=True):
                bad(f'{name}: {field} is missing or longer than {FIELD_LIMIT} characters.')
        points = lesson.get('content_points')
        if not (isinstance(points, list) and points and all(_text(p) for p in points)):
            bad(f'{name}: add content_points.')
        support = lesson.get('differentiation')
        if not (isinstance(support, dict) and all(_text(support.get(k), empty=True) for k in ('support', 'extension'))):
            bad(f'{name}: differentiation needs support and extension.')
        stages = lesson.get('stages')
        if not (_records(stages) and stages and all(
                _whole(s.get('minutes'), 1, 600) and _text(s.get('title'), 200) and _text(s.get('instructions'))
                for s in stages)):
            bad(f'{name}: every stage needs minutes, a title and instructions.')
        elif lesson.get('estimated_minutes') != sum(s['minutes'] for s in stages):
            bad(f'{name}: stage minutes do not add up to estimated_minutes.')
        linked = lesson.get('requirement_ids')
        if not (isinstance(linked, list) and all(isinstance(r, str) and r in requirements for r in linked)):
            bad(f'{name}: refers to a requirement that does not exist.')
        else:
            covered.update(linked)
        references(name, lesson.get('sources'))
        if not errors:  # Only render lessons once everything they refer to is sound.
            for field, value in lesson_fields(lambda _: doc, [lesson]).items():
                if len(value) > FIELD_LIMIT:
                    bad(f'{name}: the combined {field} text is {len(value)} characters (limit {FIELD_LIMIT}).')

    for item in doc['decisions']:
        if not _text(item.get('text')):
            bad('Every decision needs text.')
    if errors:
        return errors, warnings

    for lesson in lessons.values():
        summary = lesson.get('weekly')
        if summary is None:
            continue
        if not isinstance(summary, dict) or set(summary) - set(WEEKLY_LIMITS) or any(
                not _text(summary.get(k, ''), limit, empty=True) for k, limit in WEEKLY_LIMITS.items()):
            bad(f'{lesson["id"]}: "weekly" holds topic (up to 50 characters), outline (72), activities (72) and homework (45).')
    if errors:
        return errors, warnings
    missing = sum('weekly' not in l for l in lessons.values())
    if missing:
        warnings.append(f'{missing} lesson(s) have no weekly summary; the planner will shorten the lesson text for the weekly plan.')
    long = sum(len(''.join(s['instructions'] for s in l['stages'])) > 1800 for l in lessons.values())
    if long:
        warnings.append(f'{long} lesson(s) have more than 1,800 characters of stage instructions. Daily plans read best when brief.')
    uncovered = len(set(requirements) - covered)
    if uncovered:
        warnings.append(f'{uncovered} curriculum requirement(s) have no lesson.')
    if len(requirements) > 5 and all(len(l['requirement_ids']) == 1 for l in lessons.values()) \
            and len(requirements) == len(lessons):
        warnings.append('Each requirement is copied from exactly one lesson, so coverage figures '
                        'do not independently check the curriculum.')
    for field, label in (('support', 'learner support'), ('extension', 'extension')):
        values = [l['differentiation'][field] for l in lessons.values()]
        if len(values) > 5 and len(set(values)) == 1:
            warnings.append(f'Every lesson has the same {label} text.')
    return errors, warnings


def _collisions(doc):
    """IDs must be unique across libraries because saved lessons refer to them."""
    errors = []
    others = [lib for key, lib in LIBRARIES.items() if key != doc['id']]
    for lib in others:
        for key, label in (('lessons', 'lesson'), ('modules', 'module')):
            shared = {i['id'] for i in doc[key]} & {i['id'] for i in lib[key]}
            if shared:
                errors.append(f'{len(shared)} {label} id(s) are already used by "{lib["title"]}" '
                              f'(for example {sorted(shared)[0]}). Remove that library or use new ids.')
        known = {s['id']: s.get('sha256') for s in lib['sources']}
        if any(s['id'] in known and s.get('sha256') != known[s['id']] for s in doc['sources']):
            errors.append(f'A source id is shared with "{lib["title"]}" but identifies a different file.')
    return errors


# --- Import and removal ----------------------------------------------------

def read_upload(body):
    """Accept library.json, or the ZIP that contains it."""
    data = body.get('data')
    if not isinstance(data, str):
        raise ValueError('Choose a library.json file or the library ZIP.')
    try:
        raw = base64.b64decode(data, validate=True)
        if raw[:2] == b'PK':
            with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                found = [i for i in archive.infolist() if i.filename.rsplit('/', 1)[-1] == 'library.json']
                if len(found) != 1:
                    raise ValueError('The ZIP must contain one file named library.json.')
                if found[0].file_size > MAX_JSON:
                    raise ValueError('library.json is larger than 15 MB.')
                with archive.open(found[0]) as member:
                    raw = member.read(MAX_JSON + 1)
        if len(raw) > MAX_JSON:
            raise ValueError('library.json is larger than 15 MB.')
        doc = json.loads(raw.decode('utf-8-sig'))
    except (binascii.Error, zipfile.BadZipFile, UnicodeDecodeError, json.JSONDecodeError, RecursionError,
            RuntimeError, NotImplementedError) as error:
        raise ValueError('The file could not be read as a lesson library.') from error
    return doc


def _tidy(doc):
    """Drop machine-specific paths: imported sources are found by their fingerprint."""
    if not isinstance(doc, dict) or not _records(doc.get('sources')):
        return doc
    sources = []
    for source in doc['sources']:
        source = dict(source)
        if isinstance(source.get('original'), str):
            source['original'] = re.split(r'[\\/]', source['original'])[-1]
        match = re.fullmatch(r'pdf-([0-9a-f]{64})', str(source.get('id')))
        if match and not source.get('sha256'):
            source['sha256'] = match.group(1)
        sources.append(source)
    return {**doc, 'sources': sources}


def review(doc, planners=()):
    """Describe what importing would do, without writing anything."""
    doc = _tidy(doc)
    errors, warnings = check(doc)
    if not errors and any(d.get('severity') == 'example' for d in doc['decisions']):
        errors = ['This is the format example from the chat kit, not a finished library.']
    if not errors:
        errors = _collisions(doc)
    if errors:
        return dict(ok=False, errors=errors[:25], error_count=len(errors), warnings=warnings)
    old = LIBRARIES.get(doc['id'])
    before = {l['id']: l for l in old['lessons']} if old else {}
    after = {l['id']: l for l in doc['lessons']}
    status = 'new' if not old else 'same' if _canonical(_tidy(old)) == _canonical(doc) else 'replace'
    if status == 'replace' and doc['revision'] <= old['revision']:
        warnings.append(f'The revision number ({doc["revision"]}) is not higher than the installed '
                        f'one ({old["revision"]}). Check that this is the newer file.')
    classes = []
    for planner in planners:
        for code, activity in planner.subjects.items():
            if matches(code, activity, doc):
                classes.append(f'{planner.year} · {activity.get("group", "")} · {activity.get("name", code)}')
    if not classes:
        warnings.append(f'None of your classes is a Grade {doc["grade"]} "{doc["subject_template"]}" class, '
                        'so this library will not appear until one is added under Settings → Subjects and activities.')
    missing = [s['title'] for s in doc['sources'] if not find_source(s)]
    if missing:
        warnings.append(f'{len(missing)} source PDF(s) were not found in the resource folder. '
                        'Lessons still load; their page links will not open.')
    return dict(
        ok=True, errors=[], warnings=warnings, status=status, id=doc['id'], title=doc['title'],
        grade=doc['grade'], subject=doc['subject_template'], revision=doc['revision'],
        installed_revision=old['revision'] if old else None,
        terms=[sum(l['term'] == t for l in doc['lessons']) for t in (1, 2, 3, 4)],
        added=[after[k]['title'] for k in after if k not in before],
        removed=[before[k]['title'] for k in before if k not in after],
        changed=[after[k]['title'] for k in after if k in before and after[k] != before[k]],
        classes=classes, decisions=[d['text'] for d in doc['decisions']],
        receipt=hashlib.sha256((_canonical(doc) + _canonical(old)).encode()).hexdigest())


def _keep_previous(path):
    if path.exists():
        folder = path.parent / 'previous'
        folder.mkdir(exist_ok=True)
        stamp = datetime.now().strftime('%Y%m%d-%H%M%S-%f')
        (folder / f'{path.stem}-{stamp}.json').write_bytes(path.read_bytes())


def _write(doc):
    if FOLDER is None:
        raise ValueError('The library folder is not available.')
    FOLDER.mkdir(parents=True, exist_ok=True)
    path = FOLDER / (doc['id'] + '.json')
    _keep_previous(path)
    temporary = path.with_suffix('.tmp')
    with open(temporary, 'w', encoding='utf-8') as handle:
        json.dump(doc, handle, ensure_ascii=False)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temporary, path)


def install(doc, receipt):
    with LOCK:
        result = review(doc)
        if not result['ok']:
            raise ValueError(result['errors'][0])
        if result['receipt'] != receipt:
            raise ValueError('The installed libraries changed. Check the file again.')
        if result['status'] != 'same':
            _write(_tidy(doc))
            reload()
    return dict(id=result['id'], status=result['status'])


def remove(key):
    with LOCK:
        if not (isinstance(key, str) and SAFE_ID.fullmatch(key)) or FOLDER is None \
                or not (FOLDER / (key + '.json')).is_file():
            raise ValueError('Only an imported library can be removed.')
        path = FOLDER / (key + '.json')
        _keep_previous(path)
        path.unlink()
        reload()
    return dict(removed=key)


def forget_imported():
    """Delete every imported library, including the kept previous copies."""
    with LOCK:
        if FOLDER and FOLDER.is_dir():
            for path in [*FOLDER.glob('*.json'), *FOLDER.glob('previous/*.json')]:
                path.unlink(missing_ok=True)
        reload()


# --- Backups ---------------------------------------------------------------

def export():
    return list(_installed().values())


def check_backup(docs):
    if not isinstance(docs, list):
        raise ValueError('The backup lesson libraries are invalid.')
    for doc in docs:
        if check(doc)[0] or _collisions(doc):
            raise ValueError('A lesson library in the backup is invalid or clashes with an installed one.')


def restore(docs):
    """Add libraries from a backup. Newer installed revisions are kept."""
    with LOCK:
        for doc in docs:
            current = LIBRARIES.get(doc['id'])
            if not current or doc['revision'] > current['revision']:
                _write(doc)
                reload()


def listing():
    installed = _installed()
    return [dict(id=key, title=lib['title'], grade=lib['grade'], subject=lib['subject_template'],
                 revision=lib['revision'], lessons=len(lib['lessons']), imported=key in installed,
                 sources=len(lib['sources']), sources_found=sum(bool(find_source(s)) for s in lib['sources']))
            for key, lib in LIBRARIES.items()]


# --- Source PDFs -----------------------------------------------------------

def resource_folder():
    setting = FOLDER / 'resource-folder.txt' if FOLDER else None
    if setting and setting.is_file():
        return setting.read_text(encoding='utf-8').strip()
    for source in BUNDLED['sources']:
        path = Path(source.get('original') or '')
        if path.is_absolute() and path.is_file():
            return str(path.parent.parent)
    return ''


def set_resource_folder(value):
    if not isinstance(value, str) or len(value) > 1000 or not Path(value).expanduser().is_dir() \
            or not Path(value).expanduser().is_absolute():
        raise ValueError('Enter the full path of an existing folder.')
    FOLDER.mkdir(parents=True, exist_ok=True)
    (FOLDER / 'resource-folder.txt').write_text(str(Path(value).expanduser()), encoding='utf-8')
    return dict(folder=resource_folder())


def find_source(source):
    """Candidate location only; source_path() confirms the fingerprint before serving."""
    sha = source.get('sha256')
    if not (isinstance(sha, str) and SHA.fullmatch(sha)):
        return None
    candidates = []
    # Absolute paths are trusted only for the library built into the application.
    if source in BUNDLED['sources']:
        candidates.append(Path(source.get('original') or ''))
    folder = resource_folder()
    if folder:
        for base in (Path(folder), Path(folder) / 'documents'):
            candidates += [base / f'pdf-{sha}' / 'original.pdf', base / f'{sha}.pdf']
    return next((p for p in candidates if p.is_absolute() and p.is_file()), None)


def source_path(document_id):
    source = next((s for lib in LIBRARIES.values() for s in lib['sources'] if s['id'] == document_id), None)
    if not source:
        raise ValueError('Unknown library source.')
    path = find_source(source)
    if not path:
        raise ValueError('This source PDF was not found. Set the resource folder under Settings → Lesson libraries.')
    if hashlib.sha256(path.read_bytes()).hexdigest() != source['sha256']:
        raise ValueError('The source PDF differs from the library edition. Restore the original or review a new edition.')
    return path


reload()
