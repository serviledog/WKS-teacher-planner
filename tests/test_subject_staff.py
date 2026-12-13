import base64, json, sys, tempfile, types, unittest
from pathlib import Path
APP = Path(__file__).resolve().parent.parent / 'planner'
sys.path.insert(0, str(APP))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import library_store, marks, school_pack, subject_staff  # noqa: E402
from planner import Store  # noqa: E402
from test_school_timetable import made_up_school  # noqa: E402


class SubjectStaff(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        seed = json.loads((APP / 'seed.json').read_text())
        self.store = Store(root / 'p.sqlite3', dict(seed))
        self.store.initialize()
        previous = Store(root / 'prev.sqlite3', dict(seed))
        previous.initialize()
        self.server = types.SimpleNamespace(store=self.store, previous=previous)
        old = library_store.FOLDER
        library_store.configure(root)
        self.addCleanup(library_store.configure, old.parent) if old else self.addCleanup(setattr, library_store, 'FOLDER', None)
        self.addCleanup(library_store.reload)
        self.store.change('add-class', {'name': '7A', 'teaches': ['MAT', 'ENG']})
        snapshot = self.store.snapshot()
        self.maths = next(s['code'] for s in snapshot.subjects.values() if s.get('group') == '7A' and s.get('short_code', '').startswith('MAT')
                          or s.get('code') == '7A-MAT')
        self.english = next(s['code'] for s in snapshot.subjects.values() if s.get('code') == '7A-ENG')

    def subject(self, code):
        return self.store.snapshot().subjects[code]

    def test_one_place_for_educators_and_moderators(self):
        self.store.change('subject-staff', {'subjects': {self.maths: {'educators': ['Mr A Teacher'], 'moderator': 'Mrs B Head',
                                                                       'dh_moderator': 'Mr C Deputy'}}})
        saved = self.subject(self.maths)
        self.assertEqual((saved['educators'], saved['moderator'], saved['dh_moderator']), (['Mr A Teacher'], 'Mrs B Head', 'Mr C Deputy'))
        self.assertIn('Mrs B Head', self.store.snapshot().data['educators']['list']['names'])
        # Saving the subject elsewhere keeps the moderators.
        self.store.change('activities', {**saved, 'required': str(saved.get('required', ''))})
        self.assertEqual(self.subject(self.maths)['moderator'], 'Mrs B Head')
        # Renaming an educator renames the moderator too.
        names = self.store.snapshot().data['educators']['list']['names']
        self.store.change('educators', {'names': [n.replace('Mrs B Head', 'Mrs B Principal') for n in names],
                                        'renamed': {'Mrs B Head': 'Mrs B Principal'}})
        self.assertEqual(self.subject(self.maths)['moderator'], 'Mrs B Principal')
        self.store.change('subject-staff', {'subjects': {self.maths: {'moderator': ''}}})
        self.assertNotIn('moderator', self.subject(self.maths))
        with self.assertRaises(ValueError):
            self.store.change('subject-staff', {'subjects': {'7Z-XYZ': {'moderator': 'X'}}})

    def test_marks_follow_the_subject_unless_a_task_names_someone(self):
        self.store.change('assessments', {'title': 'Test 1', 'code': self.maths, 'term': '1', 'kind': 'Test', 'marks': '50',
                                          'start': '2027-03-04', 'end': '2027-03-04', 'status': 'Scheduled'})
        task = next(iter(self.store.snapshot().data['assessments'].values()))['id']
        self.store.change('subject-staff', {'subjects': {self.maths: {'educators': ['Mr A Teacher'], 'moderator': 'Mrs B Head'}}})
        view = marks.view(self.store, task)
        self.assertEqual((view['record']['educator'], view['record']['moderator']), ('Mr A Teacher', 'Mrs B Head'))
        marks.save(self.store, {'task': task, 'educator': 'Mr A Teacher', 'moderator': 'Ms D Visitor', 'dh_moderator': ''})
        self.store.change('subject-staff', {'subjects': {self.maths: {'educators': ['Mr E New'], 'dh_moderator': 'Mr C Deputy'}}})
        record = marks.view(self.store, task)['record']
        self.assertEqual((record['educator'], record['moderator'], record['dh_moderator']), ('Mr E New', 'Ms D Visitor', 'Mr C Deputy'))

    def test_school_pack_fills_in_empty_names_only(self):
        self.store.change('school-timetable', {'file': made_up_school()})
        self.store.change('subject-staff', {'subjects': {self.maths: {'moderator': 'Mrs B Head', 'dh_moderator': 'Mr C Deputy'}}})
        made = school_pack.make(self.server, self.store, self.store.snapshot(), {'title': 'Pack', 'include': ['staff']}, '2027-01-13')
        blob = base64.b64decode(made['data'])
        rows = None
        import io, zipfile
        with zipfile.ZipFile(io.BytesIO(blob)) as archive:
            rows = subject_staff.read(archive.read('Educators and moderators/Educators and moderators.xlsx'))
        self.assertTrue(any(r['class'] == '7A' and r['short'] == 'MAT' and r['moderator'] == 'Mrs B Head' for r in rows))
        # A colleague's planner: English has no moderator yet, Maths names someone else.
        self.store.change('subject-staff', {'subjects': {self.maths: {'moderator': 'Mr Z Own', 'dh_moderator': ''}}})
        rows.append({'row': 99, 'class': '7', 'grade_only': True, 'short': 'ENG', 'educators': [], 'moderator': 'Mrs F Lang',
                     'dh_moderator': ''})
        changes = subject_staff.plan(self.store.snapshot(), rows)
        self.assertEqual(changes[self.maths], {'dh_moderator': 'Mr C Deputy'})
        self.assertEqual(changes[self.english], {'moderator': 'Mrs F Lang'})
        self.assertEqual(subject_staff.plan(self.store.snapshot(), rows, replace=True)[self.maths]['moderator'], 'Mrs B Head')
        opened = school_pack.open_pack(self.server, blob)
        item = next(i for i in opened['items'] if i['type'] == 'staff')
        record = {'id': opened['id'], 'items': [item['path']]}
        seen = school_pack.preview(self.server, self.store, record)['items'][0]
        self.assertTrue(seen['ok'])
        self.assertEqual(seen['saved'], 1)
        done = school_pack.apply(self.server, self.store, {'id': opened['id'], 'receipts': {item['path']: seen['receipt']}})
        self.assertTrue(done['items'][0]['ok'], done)
        self.assertEqual((self.subject(self.maths)['moderator'], self.subject(self.maths)['dh_moderator']), ('Mr Z Own', 'Mr C Deputy'))


if __name__ == '__main__':
    unittest.main()
