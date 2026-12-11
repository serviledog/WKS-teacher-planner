"""School pack: one ZIP from the school with whatever it wants to hand out to its educators.

A pack may hold the school timetable file (educators and class timetables), ATP and Programme of Assessment
workbooks, the school calendar workbook, class lists, lesson libraries and the school badge. A contents file
(school-pack.json) is optional: without it every file is recognised by what is inside it.

Opening a pack keeps a copy in <data folder>/school-packs/<id>.zip so the preview and the import read the same
bytes. Every file is added through the importer the planner already has, so each one is previewed first,
never overwrites saved work without the usual review (pack imports take the preview's suggested action:
Add new rows, Merge or Skip saved ones, never Overwrite) and can be undone in History.
"""
import base64
import hashlib
import io
import json
import posixpath
import re
import zipfile
from contextlib import closing
from datetime import date, datetime, timedelta
from pathlib import Path
from xml.etree import ElementTree as ET

import branding
import library_store
import school
import school_timetable as st
from dataset_io import dataset_workbook, import_dataset
from excel import DETAIL, HEADER, Sheet, workbook_bytes
from plan_io import MAX_UPLOAD_BYTES, Q, worksheet_records

KIND = 'wks-school-pack'
MANIFEST = 'school-pack.json'
MAX_PACK = 60_000_000
MAX_FILES = 500
MAX_LIBRARY = 20_000_000
MAX_BADGE = 2_000_000
SAFE_ID = re.compile(r'[0-9a-f]{20}')
TYPES = {
    'timetable': 'School timetable',
    'calendar': 'School calendar',
    'atp': 'Annual Teaching Plans',
    'poa': 'Programmes of Assessment',
    'classlist': 'Class lists',
    'library': 'Lesson libraries',
    'badge': 'School badge',
}
ORDER = list(TYPES)
DATASET = {'atp': 'atp', 'poa': 'assessments', 'calendar': 'calendar'}
SHEETS = {'ATP Topics': 'atp', 'Assessments': 'poa', 'School Events': 'calendar'}
REGISTER_COLUMNS = ('Student number', 'Surname', 'Names', 'Gender', 'DOB', 'Parent 1 name', 'Parent 1 email',
                    'Parent 1 phone', 'Parent 2 name', 'Parent 2 email', 'Parent 2 phone')
CLASS_IN_NAME = re.compile(r'(?<![0-9A-Za-z])(R|1[0-2]|[1-9])\s?([A-Z]{1,2})(?![A-Za-z0-9])')
CODE = re.compile(r'^(?:G(R|1[0-2]|[1-9])|(R|1[0-2]|[1-9])([A-Z]{1,3}))-([A-Z][A-Z0-9-]*)$')


# ---- where packs are kept -----------------------------------------------------------------------------------

def folder(server):
    return Path(server.store.path).resolve().parent / 'school-packs'


def _path(server, pack_id):
    if not (isinstance(pack_id, str) and SAFE_ID.fullmatch(pack_id)):
        raise ValueError('Open the school pack again.')
    path = folder(server) / f'{pack_id}.zip'
    if not path.is_file():
        raise ValueError('Open the school pack again.')
    return path


def decode(value, limit, message):
    if not isinstance(value, str) or len(value) > 4 * (limit // 3) + 8:
        raise ValueError(message)
    try:
        return base64.b64decode(value, validate=True)
    except ValueError as exc:
        raise ValueError(message) from exc


def _archive(raw):
    if not raw or len(raw) > MAX_PACK:
        raise ValueError('Choose a school pack ZIP of 60 MB or less.')
    try:
        archive = zipfile.ZipFile(io.BytesIO(raw))
        infos = [i for i in archive.infolist() if not i.is_dir()]
    except zipfile.BadZipFile as exc:
        raise ValueError('Choose the school pack: a .zip file.') from exc
    if len(infos) > MAX_FILES or sum(i.file_size for i in infos) > 4 * MAX_PACK:
        raise ValueError('This ZIP is too large to be a school pack.')
    return archive


def _files(archive):
    """Usable files in the ZIP: no folders, hidden files or Mac resource copies."""
    found = []
    for info in archive.infolist():
        name = info.filename.replace('\\', '/')
        parts = name.split('/')
        if info.is_dir() or name.startswith('/') or '..' in parts or any(p.startswith('.') for p in parts) \
                or parts[0] == '__MACOSX' or name == MANIFEST:
            continue
        found.append(info)
    return found


def open_pack(server, raw):
    """Keep the pack and describe what is in it."""
    archive = _archive(raw)
    pack_id = hashlib.sha256(raw).hexdigest()[:20]
    place = folder(server)
    place.mkdir(parents=True, exist_ok=True)
    target = place / f'{pack_id}.zip'
    if not target.is_file():
        temporary = target.with_suffix('.tmp')
        temporary.write_bytes(raw)
        temporary.replace(target)
    return {'id': pack_id, **describe(archive)}


def reopen(server, pack_id):
    return {'id': pack_id, **describe(read_pack(server, pack_id))}


def read_pack(server, pack_id):
    return _archive(_path(server, pack_id).read_bytes())


# ---- recognising files --------------------------------------------------------------------------------------

def _manifest(archive):
    try:
        info = archive.getinfo(MANIFEST)
    except KeyError:
        return {}
    if info.file_size > 2_000_000:
        return {}
    try:
        doc = json.loads(archive.read(info).decode('utf-8'))
    except (ValueError, UnicodeError):
        return {}
    return doc if isinstance(doc, dict) and doc.get('kind') == KIND else {}


def sheet_names(blob):
    try:
        with zipfile.ZipFile(io.BytesIO(blob)) as book:
            root = ET.fromstring(book.read('xl/workbook.xml'))
    except (zipfile.BadZipFile, KeyError, ET.ParseError):
        return []
    return [s.attrib.get('name', '') for s in root.findall(f'{Q}sheets/{Q}sheet')]


def _first_sheet(blob):
    names = sheet_names(blob)
    return names[0] if names else ''


def _codes(blob, sheet):
    """Subject codes used in a planner workbook's rows."""
    try:
        rows = worksheet_records(blob, sheet, max_rows=4004)
    except ValueError:
        return []
    header = rows.get(4, {})
    column = next((key for key, label in header.items() if label == 'Subject code'), None)
    if not column:
        return []
    return sorted({str(row.get(column) or '').strip() for number, row in rows.items() if number > 4} - {''})


def _subjects_from_codes(codes):
    found = []
    for code in codes:
        match = CODE.match(code.upper())
        if not match:
            continue
        grade = match[1] or match[2]
        found.append({'grade': grade, 'class': '' if match[1] else match[2] + match[3], 'short': canonical(match[4])})
    unique = {json.dumps(item, sort_keys=True): item for item in found}
    return list(unique.values())


def canonical(short):
    """One name per subject: MATHS and MAT are both MAT, AFR-FAL is FAL, CART is CA."""
    text = str(short or '').upper().strip()
    for candidate in (text, text.split('-')[0], re.sub(r'\d+$', '', text)):
        for key, names in school.ALIASES.items():
            if candidate in names:
                return key
    return re.sub(r'\d+$', '', text.split('-')[0]) or text


def register_column(label):
    """Which class register column a heading means: the planner's own headings or a school system's (e.g. D6+)."""
    text = re.sub(r'[^a-z0-9 ]+', ' ', str(label or '').lower())
    text = ' '.join(text.split())
    if not text:
        return None
    for index, name in enumerate(REGISTER_COLUMNS):
        if text == name.lower() or (index == 4 and text.startswith('dob')):
            return index
    if re.fullmatch(r'(learner |student |pupil )?(admission|accession|adm|learner|student|pupil|school)( no| number| nr| num)?|admin no|learner id|student id', text):
        return 0
    if text in ('surname', 'last name', 'family name', 'learner surname', 'pupil surname'):
        return 1
    if text in ('names', 'name', 'first name', 'first names', 'given name', 'given names', 'forename', 'forenames',
                'learner name', 'learner first name', 'preferred name', 'full names'):
        return 2
    if text in ('gender', 'sex'):
        return 3
    if text in ('class', 'register class', 'reg class', 'class name', 'classroom', 'register', 'form class', 'grade class',
                'class group', 'register group'):
        return 'class'
    if text in ('date of birth', 'birth date', 'birthdate', 'birthday', 'born'):
        return 4
    parent = 5 if re.match(r'(father|parent 1|parent1|guardian 1|guardian|contact 1|primary)', text) else \
        8 if re.match(r'(mother|parent 2|parent2|guardian 2|contact 2|secondary)', text) else None
    if parent is not None:
        if 'mail' in text:
            return parent + 1
        if re.search(r'cell|phone|mobile|tel|contact no|number', text):
            return parent + 2
        if re.search(r'name|surname|$', text) and not re.search(r'title|id|work|occupation|address', text):
            return parent
    return None


def _table_rows(blob, name):
    """Rows of a class list as {column key: text}: CSV, or every sheet of a workbook."""
    if name.lower().endswith('.csv'):
        import csv
        text = blob.decode('utf-8-sig', errors='replace')
        dialect = csv.Sniffer().sniff(text[:4000], delimiters=',;\t') if text.strip() else csv.excel
        return [{n: dict(enumerate(row)) for n, row in enumerate(csv.reader(io.StringIO(text), dialect), 1) if n <= 400}]
    tables = []
    for sheet in sheet_names(blob):
        try:
            tables.append(worksheet_records(blob, sheet, max_rows=400))
        except ValueError:
            continue
    return tables


def _register_table(blob, name):
    """(rows, header row number, {column key: register column index}) for a class list, or None."""
    for rows in _table_rows(blob, name):
        for number in sorted(rows)[:8]:
            columns = {}
            for key, label in rows[number].items():
                index = register_column(label)
                if index is not None and index not in columns.values():
                    columns[key] = index
            if 1 in columns.values() and 2 in columns.values():
                return rows, number, columns
    return None


def _excel_date(value):
    text = str(value or '').strip()
    if re.fullmatch(r'\d{4,5}(\.0+)?', text):
        return (date(1899, 12, 30) + timedelta(days=int(float(text)))).isoformat()
    found = re.fullmatch(r'(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})', text)
    if found:  # South African systems write day/month/year
        try:
            return date(int(found[3]), int(found[2]), int(found[1])).isoformat()
        except ValueError:
            return text
    return text[:10] if re.match(r'\d{4}-\d{2}-\d{2}', text) else text


def register_groups(blob, name='class list.xlsx', group=''):
    """{class: learners}. A file with a Class column (a whole-grade export) is split by class; otherwise every
    learner is in the class the file is named after."""
    found = _register_table(blob, name)
    if not found:
        raise ValueError('This class list has no Surname and Names columns.')
    rows, header, columns = found
    key = next((k for k, index in columns.items() if index == 'class'), None)
    learners = register_rows(blob, name, with_class=key is not None)
    if key is None:
        return {group: learners}
    groups = {}
    for values in learners:
        label = re.sub(r'\s+', '', values.pop().upper())
        label = re.sub(r'^(GR(ADE)?|GRAAD)', '', label)
        groups.setdefault(label if school.grade_of(label) else group, []).append(values)
    return groups


def register_rows(blob, name='class list.xlsx', with_class=False):
    found = _register_table(blob, name)
    if not found:
        raise ValueError('This class list has no Surname and Names columns.')
    rows, header, columns = found
    learners = []
    for number in sorted(rows):
        if number <= header:
            continue
        values = [''] * len(REGISTER_COLUMNS)
        for key, index in columns.items():
            if index == 'class':
                continue
            value = rows[number].get(key)
            values[index] = (_excel_date(value) if index == 4 else str(value if value is not None else '').strip())[:200]
        if values[3]:
            values[3] = {'m': 'Male', 'f': 'Female'}.get(values[3].lower()[:1], values[3]) if len(values[3]) <= 1 else values[3]
        if values[1] and values[2]:
            klass = next((str(rows[number].get(k) or '') for k, index in columns.items() if index == 'class'), '')
            learners.append(values + [klass] if with_class else values)
    return learners


def _learners(count):
    return f"{count} learner{'' if count == 1 else 's'}"


def _class_of(path, meta):
    if isinstance(meta.get('class'), str) and school.grade_of(meta['class'].strip().upper()):
        return meta['class'].strip().upper()
    stem = posixpath.splitext(posixpath.basename(path))[0]
    found = CLASS_IN_NAME.search(stem.upper())
    return found[1] + found[2] if found else ''


def _library_doc(data):
    """A lesson library from a .json file or a library ZIP, or None."""
    if data[:2] == b'PK':
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as inner:
                found = [i for i in inner.infolist() if i.filename.rsplit('/', 1)[-1] == 'library.json']
                if len(found) != 1 or found[0].file_size > MAX_LIBRARY:
                    return None
                data = inner.read(found[0])
        except zipfile.BadZipFile:
            return None
    try:
        doc = json.loads(data.decode('utf-8'))
    except (ValueError, UnicodeError):
        return None
    return doc if isinstance(doc, dict) and isinstance(doc.get('lessons'), list) and doc.get('subject_template') else None


def detect(path, data, meta=None):
    """What one file in the pack is: its type, a title, and the grades, classes and subjects it is for."""
    meta = meta or {}
    name = posixpath.basename(path)
    lower = name.lower()
    item = {'path': path, 'name': name, 'size': len(data), 'type': '', 'title': str(meta.get('title') or '')[:120],
            'subjects': [], 'classes': [], 'learners': False, 'note': ''}
    if lower.endswith('.json'):
        try:
            doc = json.loads(data.decode('utf-8')) if len(data) <= MAX_LIBRARY else None
        except (ValueError, UnicodeError):
            doc = None
        if isinstance(doc, dict) and doc.get('kind') == st.KIND:
            item.update(type='timetable', title=item['title'] or str(doc.get('title') or 'School timetable')[:120])
            try:
                checked = st.check(doc)
                item['note'] = f"{len(checked['educators'])} educators, {len(checked['classes'])} classes"
            except ValueError as exc:
                item.update(type='', note=str(exc))
            return item
    if lower.endswith(('.json', '.zip')):
        doc = _library_doc(data)
        if doc:
            item.update(type='library', title=item['title'] or str(doc.get('title') or name)[:120],
                        subjects=[{'grade': str(doc.get('grade', '')), 'class': '',
                                   'short': canonical(doc.get('subject_template'))}],
                        note=f"Revision {doc.get('revision', '?')}, {len(doc['lessons'])} lessons")
            return item
    if lower.endswith(('.png', '.jpg', '.jpeg', '.gif', '.webp')) and len(data) <= MAX_BADGE:
        if meta.get('type') == 'badge' or re.search(r'badge|crest|logo|emblem|wapen|embleem', lower):
            item.update(type='badge', title=item['title'] or 'School badge')
            return item
    if lower.endswith('.xlsx') and len(data) <= MAX_UPLOAD_BYTES:
        sheets = sheet_names(data)
        for sheet, kind in SHEETS.items():
            if sheet in sheets:
                codes = _codes(data, sheet) if kind != 'calendar' else []
                item.update(type=kind, subjects=_subjects_from_codes(codes),
                            title=item['title'] or posixpath.splitext(name)[0])
                if kind != 'calendar' and not item['subjects'] and codes:
                    item['note'] = 'Subject codes: ' + ', '.join(codes[:6])
                return item
    if lower.endswith(('.xlsx', '.csv')) and len(data) <= MAX_UPLOAD_BYTES and _register_table(data, name):
        try:
            groups = register_groups(data, name, _class_of(path, meta))
        except ValueError:
            groups = {}
        classes = sorted(g for g in groups if g)
        count = sum(len(v) for v in groups.values())
        item.update(type='classlist', classes=classes, learners=True,
                    title=item['title'] or (f"Class list {', '.join(classes)}" if 0 < len(classes) <= 3
                                            else f'Class lists ({len(classes)} classes)' if classes else posixpath.splitext(name)[0]),
                    note=_learners(count) + ('' if classes else '. Name the file after its class, for example 7A.xlsx.'))
        return item
    item['note'] = item['note'] or 'Not a file the planner can add.'
    return item


def describe(archive):
    manifest = _manifest(archive)
    meta = {str(m.get('path')): m for m in manifest.get('items', []) if isinstance(m, dict)}
    items, timetable = [], None
    for info in _files(archive):
        name = info.filename.replace('\\', '/')
        if info.file_size > MAX_LIBRARY:
            items.append({'path': name, 'name': posixpath.basename(name), 'size': info.file_size, 'type': '',
                          'title': posixpath.basename(name), 'subjects': [], 'classes': [], 'learners': False,
                          'note': 'This file is too large to add.'})
            continue
        data = archive.read(info)
        item = detect(name, data, meta.get(name))
        if item['type'] == 'timetable' and timetable is None:
            try:
                timetable = st.check(json.loads(data.decode('utf-8')))
            except (ValueError, UnicodeError):
                timetable = None
        items.append(item)
    items.sort(key=lambda i: (ORDER.index(i['type']) if i['type'] in ORDER else 99, i['title'].lower()))
    educators = []
    if timetable:
        for person in st.summary(timetable)['educators']:
            educator = next(e for e in timetable['educators'] if e['code'] == person['code'])
            educators.append({**person, 'teaches': sorted({f'{c}|{canonical(s)}' for c, s in st.taught(timetable, educator)})})
    return {'title': str(manifest.get('title') or '')[:120], 'school': str(manifest.get('school') or '')[:120],
            'year': str(manifest.get('year') or '')[:10], 'made': str(manifest.get('made') or '')[:20],
            'types': TYPES, 'items': items, 'educators': educators, 'timetable': timetable}


def mine(planner):
    """(class|subject) pairs this workspace teaches, for choosing the pack files that are the teacher's."""
    pairs = set()
    for activity in planner.subjects.values():
        if activity.get('grid') == 'Class' and activity.get('teaches') and activity.get('group'):
            pairs.add(f"{activity['group']}|{canonical(activity.get('short_code') or activity['code'].split('-')[-1])}")
    return sorted(pairs)


# ---- preview and import -------------------------------------------------------------------------------------

def _chosen(archive, paths):
    if not isinstance(paths, list) or not paths or len(paths) > MAX_FILES or not all(isinstance(p, str) for p in paths):
        raise ValueError('Tick at least one file in the school pack.')
    known = {i.filename.replace('\\', '/'): i for i in _files(archive)}
    chosen = []
    for path in dict.fromkeys(paths):
        if path not in known:
            raise ValueError('The school pack changed. Open it again.')
        data = archive.read(known[path])
        chosen.append((path, data, detect(path, data)))
    return chosen


def _registers(conn):
    conn.execute('CREATE TABLE IF NOT EXISTS registers (name TEXT PRIMARY KEY, roster TEXT)')
    return {name: json.loads(roster) for name, roster in conn.execute('SELECT name, roster FROM registers')}


def _receipt(*parts):
    return hashlib.sha256(json.dumps(parts, sort_keys=True, default=str).encode()).hexdigest()


def preview_one(server, store, path, data, item, only=None):
    kind = item['type']
    result = {'path': path, 'type': kind, 'title': item['title'], 'ok': False, 'summary': '', 'receipt': '',
              'warnings': []}
    try:
        if kind in DATASET:
            found = import_dataset(store, DATASET[kind], data)
            if found['errors']:
                result['summary'] = found['errors'][0]
                return result
            adds = sum(r['default'] == 'Add' for r in found['changes'])
            merges = sum(r['default'] == 'Merge' for r in found['changes'])
            kept = sum(r['default'] == 'Skip' for r in found['changes']) + found['unchanged']
            parts = [f'{adds} new' if adds else '', f'{merges} to merge with saved rows' if merges else '',
                     f'{kept} already saved' if kept else '']
            result.update(ok=bool(adds or merges), receipt=found['receipt'],
                          summary=', '.join(p for p in parts if p) or 'Nothing to add.')
        elif kind == 'classlist':
            groups = {g: v for g, v in register_groups(data, path, item['classes'][0] if len(item['classes']) == 1 else '').items()
                      if g and v and (only is None or g in only)}
            if not groups:
                result['summary'] = ('None of your classes is in this file.' if only is not None and item['classes'] else
                                     'The class is not known. Name the file after its class, for example 7A.xlsx.')
                return result
            with closing(store.connect()) as conn:
                saved = {g: v for g, v in _registers(conn).items() if v}  # an empty register may be filled
            new = {g: v for g, v in groups.items() if g not in saved}
            kept = sorted(g for g in groups if g in saved)
            parts = [f"Adds {', '.join(f'{g} ({_learners(len(v))})' for g, v in sorted(new.items()))}" if new else '',
                     f"{', '.join(kept)} already {'has a class list' if len(kept) == 1 else 'have class lists'} and {'is' if len(kept) == 1 else 'are'} kept as {'it is' if len(kept) == 1 else 'they are'}" if kept else '']
            result.update(ok=bool(new), summary='. '.join(p for p in parts if p) + '.',
                          receipt=_receipt(path, sorted(new), new) if new else '')
            if new:
                result['warnings'].append('Class lists hold learners’ personal information. Keep this computer private.')
        elif kind == 'library':
            doc = _library_doc(data)
            found = library_store.review(doc, [server.previous.snapshot(), server.store.snapshot()])
            if not found['ok']:
                result['summary'] = found['errors'][0]
                return result
            status = {'new': 'New library', 'replace': f"Newer revision {found['revision']} (you have {found['installed_revision']})",
                      'same': 'Already installed'}[found['status']]
            result.update(ok=found['status'] != 'same', receipt=found['receipt'],
                          summary=f"{status}: {sum(found['terms'])} lessons.", warnings=found['warnings'][:3])
        elif kind == 'timetable':
            doc = st.check(json.loads(data.decode('utf-8')))
            result.update(ok=True, receipt=_receipt(path, doc),
                          summary=f"{len(doc['educators'])} educators and {len(doc['classes'])} class timetables. "
                                  'Your own timetable is not changed.')
        elif kind == 'badge':
            result.update(ok=True, receipt=_receipt(path, hashlib.sha256(data).hexdigest()),
                          summary='Replaces the badge in the sidebar and on printed pages.')
        else:
            result['summary'] = item['note'] or 'Not a file the planner can add.'
    except ValueError as exc:
        result['summary'] = str(exc)
    return result


def preview(server, store, record):
    archive = read_pack(server, record.get('id'))
    only = _only(record)
    return {'items': [preview_one(server, store, path, data, item, only)
                      for path, data, item in _chosen(archive, record.get('items'))]}


def _only(record):
    """The classes whose class lists the teacher wants (None: every class in the ticked files)."""
    classes = record.get('classes')
    if classes is None:
        return None
    if not isinstance(classes, list) or len(classes) > 200 or not all(isinstance(c, str) for c in classes):
        raise ValueError('Open the school pack again.')
    return set(classes)


def apply(server, store, record):
    """Add the ticked files whose preview the teacher saw. Each file is its own step: one failing stops nothing else."""
    archive = read_pack(server, record.get('id'))
    receipts = record.get('receipts')
    if not isinstance(receipts, dict):
        raise ValueError('Preview the school pack before adding it.')
    done, only = [], _only(record)
    for path, data, item in _chosen(archive, list(receipts)):
        result = {'path': path, 'title': item['title'], 'type': item['type'], 'ok': False, 'summary': ''}
        try:
            check = preview_one(server, store, path, data, item, only)
            if not check['ok'] or check['receipt'] != receipts[path]:
                raise ValueError(check['summary'] if not check['ok'] else 'This file or your planner changed. Preview again.')
            kind = item['type']
            if kind in DATASET:
                found = import_dataset(store, DATASET[kind], data)
                decisions = {str(r['row']): r['default'] for r in found['changes']}
                done_rows = import_dataset(store, DATASET[kind], data, found['receipt'], decisions)
                result['summary'] = f"Added or merged {done_rows['applied']} rows."
            elif kind == 'classlist':
                groups = {g: v for g, v in register_groups(data, path, item['classes'][0] if len(item['classes']) == 1 else '').items()
                          if g and v and (only is None or g in only)}
                added = []
                with closing(store.connect()) as conn, conn:
                    conn.execute('BEGIN IMMEDIATE')
                    saved = _registers(conn)
                    delta = []
                    for group, learners in sorted(groups.items()):
                        if saved.get(group):
                            continue
                        roster = json.dumps(learners)
                        before = json.dumps(saved[group]) if group in saved else None
                        conn.execute('INSERT OR REPLACE INTO registers VALUES (?,?)', (group, roster))
                        delta.append(['registers', group, before, roster])
                        added.append(f'{group} ({_learners(len(learners))})')
                    if delta:
                        conn.execute('INSERT INTO history(label,delta) VALUES (?,?)',
                                     ('Add class lists from the school pack', json.dumps(delta)))
                result['summary'] = ('Added the class list for ' if len(added) == 1 else 'Added the class lists for ') + ', '.join(added) + '.'
            elif kind == 'library':
                found = library_store.install(_library_doc(data), check['receipt'])
                result['summary'] = 'Library installed.' if found['status'] != 'same' else 'Already installed.'
            elif kind == 'timetable':
                found = store.change('school-timetable', {'file': json.loads(data.decode('utf-8'))})
                result['summary'] = f"Added the school timetable ({found['educators']} educators)."
            elif kind == 'badge':
                import workspace
                with closing(workspace.connection(server)) as conn, conn:
                    branding.create(conn)
                    info = branding.save(conn, {'badge': base64.b64encode(data).decode()})
                for each in (server.store, server.previous):
                    each.seed['school'] = info['name']
                    each.seed['badge'] = branding.version(info['badge'])
                result['summary'] = 'School badge added.'
            result['ok'] = True
        except ValueError as exc:
            result['summary'] = str(exc)
        done.append(result)
    return {'items': done}


# ---- making a pack ------------------------------------------------------------------------------------------

def _safe_name(name, fallback):
    name = re.sub(r'[\\/:*?"<>|\x00-\x1f]+', ' ', str(name or '')).strip(' .')[:120]
    return name or fallback


def make(server, store, planner, record, day):
    """Build a school pack from files the administrator added and, if ticked, what is saved in this planner."""
    title = _safe_name(record.get('title'), 'School pack')
    include = record.get('include') or []
    uploads = record.get('files') or []
    if not isinstance(include, list) or not isinstance(uploads, list) or len(uploads) > MAX_FILES:
        raise ValueError('Choose the files for the school pack again.')
    entries = []

    def add(folder_name, name, data):
        path = f'{folder_name}/{_safe_name(name, "file")}'
        while any(e[0] == path for e in entries):
            stem, ext = posixpath.splitext(path)
            path = f'{stem} (2){ext}'
        entries.append((path, data))

    for upload in uploads:
        if not isinstance(upload, dict):
            raise ValueError('Choose the files for the school pack again.')
        name = _safe_name(upload.get('name'), 'file')
        data = decode(upload.get('data'), MAX_LIBRARY, f'{name} could not be read.')
        item = detect(name, data)
        if not item['type']:
            raise ValueError(f'{name}: {item["note"]}')
        add(TYPES[item['type']], name, data)
    if 'timetable' in include:
        doc = planner.data['school_timetable'].get('current')
        if not doc:
            raise ValueError('This planner has no school timetable file. Add it under Settings → Educators first.')
        add(TYPES['timetable'], f"{doc['title'] or 'School timetable'}.json",
            json.dumps(doc, ensure_ascii=False, indent=1).encode('utf-8'))
    for kind in ('calendar', 'atp', 'poa'):
        if kind in include:
            blob, _ = dataset_workbook(planner, DATASET[kind], True, day)
            add(TYPES[kind], {'calendar': 'School calendar.xlsx', 'atp': 'Annual Teaching Plans.xlsx',
                              'poa': 'Programme of Assessment.xlsx'}[kind], blob)
    if 'classlist' in include:
        with closing(store.connect()) as conn:
            registers = _registers(conn)
        for group, rows in sorted(registers.items(), key=lambda kv: (school.grade_of(kv[0]) == '', kv[0])):
            sheet = Sheet('Class register', [23] * len(REGISTER_COLUMNS), freeze_rows=1)
            for col, label in enumerate(REGISTER_COLUMNS, 1):
                sheet.put(1, col, label, HEADER)
            for row, values in enumerate(rows, 2):
                for col, value in enumerate(values, 1):
                    sheet.put(row, col, value, DETAIL)
            add(TYPES['classlist'], f'{group}.xlsx', workbook_bytes([sheet]))
    if 'library' in include:
        for listed in library_store.listing():
            doc = library_store.LIBRARIES.get(listed['id'])
            if doc:
                add(TYPES['library'], f"{listed['id']}.json", json.dumps(doc, ensure_ascii=False).encode('utf-8'))
    if 'badge' in include:
        import workspace
        with closing(workspace.connection(server)) as conn:
            branding.create(conn)
            info = branding.read(conn)
        if info.get('badge'):
            ext = {'image/png': 'png', 'image/jpeg': 'jpg', 'image/gif': 'gif', 'image/webp': 'webp'}.get(info.get('badge_type'), 'png')
            add(TYPES['badge'], f'School badge.{ext}', info['badge'])
    if not entries:
        raise ValueError('Add at least one file, or tick something from this planner.')
    items = []
    for path, data in entries:
        item = detect(path, data)
        items.append({'path': path, 'type': item['type'], 'title': item['title'],
                      **({'class': item['classes'][0]} if item['classes'] else {})})
    manifest = {'kind': KIND, 'version': 1, 'title': title, 'school': store.seed.get('school', ''),
                'year': str(planner.year), 'made': datetime.now().strftime('%Y-%m-%d %H:%M'), 'items': items}
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w', zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(MANIFEST, json.dumps(manifest, ensure_ascii=False, indent=1))
        for path, data in entries:
            archive.writestr(path, data)
    blob = buffer.getvalue()
    if len(blob) > MAX_PACK:
        raise ValueError('The school pack would be larger than 60 MB. Leave some files out.')
    return {'name': f'{title}.zip', 'data': base64.b64encode(blob).decode(), 'items': items,
            'learners': any(i['type'] == 'classlist' for i in items)}
