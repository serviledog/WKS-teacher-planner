"""Run with:  python3 -m unittest discover -s tests -v   (from the app folder).

Every test uses a temporary folder. The real planner data is never touched.
"""
import base64, copy, io, json, os, re, subprocess, sys, tempfile, unittest, urllib.error, urllib.request, zipfile
from pathlib import Path

APP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP / 'planner'))
sys.dont_write_bytecode = True
import library_store as libs  # noqa: E402
FIXTURE = json.loads((Path(__file__).parent / 'fixtures' / 'nst6-library.json').read_text(encoding='utf-8'))

EXAMPLE = json.loads((APP / 'tests/fixtures/kit-example.json').read_text(encoding='utf-8'))


def maths(lessons=3, revision=1, key='TEST-MAT-G7'):
    """A small Grade 7 Mathematics library built from the chat kit's format."""
    doc = copy.deepcopy(EXAMPLE)
    doc.update(id=key, revision=revision, title='Test Grade 7 Mathematics', subject_template='MAT', grade='7',
               decisions=[{'id': 'test', 'severity': 'review', 'text': 'Test decision.'}])
    text = json.dumps(doc).replace('NST6-', 'TESTMAT7-')
    doc = json.loads(text)
    first, requirement = doc['lessons'][0], doc['requirements'][0]
    doc['lessons'], doc['requirements'] = [], []
    for n in range(1, lessons + 1):
        doc['requirements'].append({**requirement, 'id': f'TESTMAT7-R{n}'})
        doc['lessons'].append({**first, 'id': f'TESTMAT7-L{n}', 'title': f'Test lesson {n}', 'order': n,
                               'grade': '7', 'subject_template': 'MAT', 'requirement_ids': [f'TESTMAT7-R{n}']})
    return doc


def upload(doc, zipped=False):
    raw = json.dumps(doc).encode()
    if zipped:
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, 'w') as archive:
            archive.writestr('Maths/library.json', raw)
        raw = buffer.getvalue()
    return {'data': base64.b64encode(raw).decode()}


class Validation(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        libs.configure(self.folder.name)
        self.addCleanup(self.folder.cleanup)

    def test_bundled_and_kit_example_are_valid(self):
        self.assertEqual(libs.check(FIXTURE)[0], [])
        self.assertEqual(libs.check(EXAMPLE)[0], [])
        self.assertIn('format example', libs.review(EXAMPLE)['errors'][0])

    def test_problems_are_reported(self):
        for change, expected in [
            (lambda d: d['lessons'][0].update(estimated_minutes=59), 'do not add up'),
            (lambda d: d['lessons'][0].update(section_id='nowhere'), 'section does not belong'),
            (lambda d: d['lessons'][0]['sources'][0].update(pdf_pages=[9999]), 'cites page'),
            (lambda d: d['lessons'][0].update(homework='x' * 3001), 'homework'),
            (lambda d: d['lessons'][0].update(id='<img src=x>'), 'invalid id'),
            (lambda d: d.update(grade=7), 'grade'),
        ]:
            doc = maths(1)
            change(doc)
            result = libs.review(doc)
            self.assertFalse(result['ok'])
            self.assertIn(expected, ' '.join(result['errors']))

    def test_wrong_types_never_crash(self):
        doc = maths(1)
        for container in (doc, doc['lessons'][0], doc['modules'][0], doc['sources'][0], doc['lessons'][0]['sources'][0]):
            for key in list(container):
                saved = container[key]
                for value in (None, 7, [], {}, [{}], 'x'):
                    container[key] = value
                    libs.review(doc)
                container[key] = saved

    def test_ids_cannot_clash_with_another_library(self):
        libs.install(FIXTURE, libs.review(FIXTURE)['receipt'])
        copy_of_installed = copy.deepcopy(FIXTURE)
        copy_of_installed['id'] = 'SOMETHING-ELSE'
        self.assertIn('already used', libs.review(copy_of_installed)['errors'][0])

    def test_import_replace_remove(self):
        first = libs.review(libs.read_upload(upload(maths(3), zipped=True)))
        self.assertEqual((first['status'], first['terms']), ('new', [3, 0, 0, 0]))
        libs.install(maths(3), first['receipt'])
        second = libs.review(maths(2, revision=2))
        self.assertEqual((second['status'], len(second['removed'])), ('replace', 1))
        with self.assertRaises(ValueError):
            libs.install(maths(2, revision=2), first['receipt'])  # stale preview
        libs.install(maths(2, revision=2), second['receipt'])
        self.assertEqual(len(libs.LIBRARIES['TEST-MAT-G7']['lessons']), 2)
        self.assertEqual(len(list((libs.FOLDER / 'previous').glob('*.json'))), 1)
        libs.remove('TEST-MAT-G7')
        self.assertNotIn('TEST-MAT-G7', libs.LIBRARIES)
        with self.assertRaises(ValueError):
            libs.remove('NOT-INSTALLED')
        with self.assertRaises(ValueError):
            libs.remove('../planner')

    def test_imported_paths_are_not_trusted(self):
        doc = maths(1)
        doc['sources'][0]['original'] = '/etc/passwd'
        libs.install(doc, libs.review(doc)['receipt'])
        self.assertEqual(libs.LIBRARIES['TEST-MAT-G7']['sources'][0]['original'], 'passwd')

    def test_class_matching(self):
        def match(code, name, group, subject, grade, **extra):
            return libs.matches(code, dict(name=name, group=group, **extra), dict(subject_template=subject, grade=grade))
        # The teacher's existing subject codes.
        self.assertTrue(match('NST6', 'Natural Sciences & Technology', '6A', 'NST', '6'))
        self.assertTrue(match('MAT', 'Mathematics', '7A', 'MAT', '7'))
        self.assertTrue(match('NS', 'Natural Science', '7A', 'NS', '7'))
        self.assertTrue(match('TEC', 'Technology', '7A', 'TEC', '7'))
        self.assertTrue(match('ENG', 'English', '7A', 'ENG-HL', '7'))
        self.assertTrue(match('CART', 'Creative Arts', '7A', 'CA', '7'))
        # The school catalogue used by new users.
        self.assertTrue(match('SP-MAT', 'Mathematics', '7B', 'MAT', '7', template='MAT'))
        self.assertFalse(match('SP-MAT', 'Mathematics', '8A', 'MAT', '7', template='MAT'))
        self.assertFalse(match('MAT', 'Mathematics', '10A', 'MAT', '1'))
        self.assertFalse(match('MAT', 'Mathematics', '7A', 'NS', '7'))


class Server:
    def __init__(self, folder):
        self.process = subprocess.Popen(
            [sys.executable, '-B', str(APP / 'planner/run.py'), '--db', f'{folder}/planner.sqlite3',
             '--port', '0', '--no-browser'],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
            env=dict(os.environ, HOME=folder, XDG_DATA_HOME=folder))
        url = re.search(r'http://\S+', self.process.stdout.readline()).group(0)
        self.base, token = url.split('/open/')
        self.headers = {'Cookie': f'wks_staff_{self.base.rsplit(":", 1)[1]}={token}',
                        'Origin': self.base, 'Content-Type': 'application/json'}

    def call(self, path, body=None, expect=200):
        data = None if body is None else json.dumps(body).encode()
        try:
            with urllib.request.urlopen(urllib.request.Request(self.base + path, data, self.headers), timeout=30) as r:
                status, raw = r.status, r.read()
        except urllib.error.HTTPError as error:
            with error:
                status, raw = error.code, error.read()
        if status != expect:
            raise AssertionError(f'{path}: {status} {raw[:300]!r}')
        return json.loads(raw)

    def stop(self):
        self.process.terminate()
        self.process.wait(10)
        self.process.stdout.close()


class Planning(unittest.TestCase):
    """Import through the running application, schedule, move and restore."""

    def start(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        server = Server(folder.name)
        self.addCleanup(server.stop)
        return server

    def test_import_schedule_move_and_restore(self):
        s = self.start()
        s.call('/api/change/onboard', {'teacher': 'Test Teacher', 'group': '7A'})
        s.call('/api/change/teaching-choices', {'phases': ['SP'], 'revision': 0, 'assignments': [
            {'phase': 'SP', 'group': '7A', 'subjects': ['MAT']}]})
        state = s.call('/api/state')
        code = next(a['code'] for a in state['subjects'] if a.get('template') == 'MAT')
        schedule = state['timetable']['schedule']
        for rotation in schedule.values() if isinstance(schedule, dict) else schedule:
            for day in rotation:
                day[0]['class_code'] = code
        s.call('/api/change/timetables', {'revision': state['timetable'].get('revision', 0),
                                          'schedule': schedule, 'duties': state['timetable'].get('duties', {})})
        self.assertNotIn(code, s.call('/api/state')['library_subjects'])

        preview = s.call('/api/change/library-import-preview', upload(maths(3)))
        self.assertTrue(preview['ok'], preview['errors'])
        self.assertTrue(preview['classes'])
        s.call('/api/change/library-import-apply', {**upload(maths(3)), 'receipt': preview['receipt']})
        self.assertIn(code, s.call('/api/state')['library_subjects'])

        view = s.call(f'/api/subject-planner?code={code}&term=1')
        self.assertEqual(view['library']['id'], 'TEST-MAT-G7')
        self.assertEqual(view['library']['remaining'], 3)
        slots = [x['id'] for x in view['periods'] if not x['held'] and not x['buffer'] and not x['assessments']]
        ids = ['TESTMAT7-L1', 'TESTMAT7-L2']
        for lesson, slot in zip(ids, slots):  # one library lesson chosen in the lesson editor at a time
            request = {'code': code, 'term': 1, 'template_ids': [lesson], 'slots': [slot], 'mode': 'load',
                       'allow_overrun': True}
            proposal = s.call('/api/change/library-preview', request)
            s.call('/api/change/library-apply', {'request': request, 'receipt': proposal['receipt']})

        def plans():
            return {x['id']: x['plan'] for x in s.call(f'/api/subject-planner?code={code}&term=1')['periods'] if x['plan']}

        def full(key):
            week = s.call('/api/week?date=' + key[:10])
            return next(i['plan'] for d in week['days'] for i in d['items'] if i.get('id') == key)
        self.assertEqual([plans()[k]['title'] for k in slots[:2]], ['Test lesson 1', 'Test lesson 2'])
        self.assertEqual(plans()[slots[1]]['library'][0]['number'], 2)
        self.assertEqual(s.call(f'/api/subject-planner?code={code}&term=1')['library']['remaining'], 1)

        # A lesson from a different subject is refused.
        s.call('/api/change/library-preview', {**request, 'template_ids': ['NST6-T1-PHOTO-L01'], 'slots': slots[2:3]}, expect=400)

        # Not taught: later plans move on by one period and keep their library links.
        s.call('/api/change/reschedule', {'id': slots[0], 'target': slots[1], 'mode': 'shift',
                                          'reason': 'Not taught', 'reason_note': ''})
        self.assertEqual(plans()[slots[1]]['title'], 'Test lesson 1')
        self.assertEqual(full(slots[2])['library_ids'], ['TESTMAT7-L2'])

        # Undo puts them back.
        latest = s.call('/api/history')['entries']
        move = next(e for e in latest if e['label'].startswith('Shift'))
        s.call('/api/change/restore', {'entry': move['id'], 'latest': latest[0]['id'], 'scope': 'range'})
        self.assertEqual(plans()[slots[1]]['title'], 'Test lesson 2')

        # A held period is passed over when lessons move on.
        s.call('/api/change/subject-hold', {'code': code, 'term': 1, 'id': slots[2], 'held': True})
        held = {x['id']: x['held'] for x in s.call(f'/api/subject-planner?code={code}&term=1')['periods']}
        self.assertTrue(held[slots[2]])
        s.call('/api/change/reschedule', {'id': slots[0], 'target': slots[1], 'mode': 'shift',
                                          'reason': 'Not taught', 'reason_note': ''})
        self.assertNotIn(slots[2], plans())
        self.assertEqual(plans()[slots[3]]['title'], 'Test lesson 2')
        s.call('/api/change/subject-hold', {'code': code, 'term': 1, 'id': slots[2], 'held': False})

        # A backup carries the imported library to a new computer.
        backup = s.call('/exports/workspace')
        self.assertEqual([d['id'] for d in backup['libraries']], ['TEST-MAT-G7'])
        other = self.start()
        other.call('/api/change/restore-workspace', {'backup': backup, 'teacher': 'Test Teacher'})
        self.assertIn('TEST-MAT-G7', [x['id'] for x in other.call('/api/libraries')['libraries']])
        self.assertIn(code, other.call('/api/state')['library_subjects'])

        # Removing a library leaves saved lessons usable and the sequence editable.
        saved = full(slots[1])
        s.call('/api/change/library-remove', {'id': 'TEST-MAT-G7'})
        self.assertIn('Test lesson 1', json.dumps(s.call('/api/week?date=' + slots[1][:10])))
        s.call('/api/change/plans', {**saved, 'title': 'Edited afterwards',
                                     'library_ids': json.dumps(['TESTMAT7-L1'])})
        self.assertIn('Edited afterwards', json.dumps(s.call('/api/week?date=' + slots[1][:10])))
        # Every class taught appears in the Subject Planner, with or without a library.
        self.assertIn(code, [x['code'] for x in s.call('/api/subject-planner')['subjects']])


class Data(unittest.TestCase):
    start = Planning.start

    def test_remove_undo_forget_and_reset(self):
        s = self.start()
        s.call('/api/change/onboard', {'teacher': 'Test Teacher', 'group': '7A'})
        for title, day in (('Keep me', '2027-04-20'), ('Remove me', '2027-01-20')):
            s.call('/api/change/events', {'title': title, 'date': day, 'kind': 'School event'})
        info = s.call('/api/data')
        folder = Path(info['folder'])
        self.assertTrue((folder / 'planner.sqlite3').is_file())
        holidays = len([e for e in s.call('/api/state')['events'] if e['kind'] in ('Holiday', 'Staff day')])

        request = {'categories': ['events']}
        plan = s.call('/api/change/data-preview', request)
        self.assertEqual(plan['total'], 2)
        s.call('/api/change/data-remove', {**request, 'receipt': 'stale'}, expect=400)
        s.call('/api/change/data-remove', {**request, 'receipt': plan['receipt']})
        self.assertEqual(len(s.call('/api/state')['events']), holidays)  # holidays stay
        history = s.call('/api/history')['entries']
        s.call('/api/change/restore', {'entry': history[0]['id'], 'latest': history[0]['id'], 'scope': 'range'})
        self.assertEqual(len(s.call('/api/state')['events']), holidays + 2)

        # Removing registers also removes the copies held in History.
        s.call('/api/change/register', {'name': '7A', 'previous': [], 'rows': [
            ['1', 'Zzsurname', 'Zzname', '', '', '', '', '', '', '', '']]})
        request = {'categories': ['classes']}
        plan = s.call('/api/change/data-preview', request)
        self.assertTrue(plan['permanent'])
        s.call('/api/change/data-remove', {**request, 'receipt': plan['receipt']})
        self.assertEqual(s.call('/api/register')['classes'], {})
        self.assertNotIn(b'Zzsurname', (folder / 'planner.sqlite3').read_bytes())
        s.call('/api/change/data-preview', {'categories': ['classes'], 'term': 1}, expect=400)

        s.call('/api/change/data-reset', {'confirm': 'no'}, expect=400)
        done = s.call('/api/change/data-reset', {'confirm': 'DELETE', 'keep_backup': True})
        self.assertEqual(s.call('/api/workspace')['teacher'], '')
        self.assertEqual(len(s.call('/api/state')['events']), holidays)
        self.assertTrue((folder / done['backup']).is_file())
        s.call('/api/change/data-delete-backup', {'name': '../planner.sqlite3'}, expect=400)
        s.call('/api/change/data-delete-backup', {'name': done['backup']})
        self.assertFalse((folder / done['backup']).exists())


if __name__ == '__main__':
    unittest.main()
