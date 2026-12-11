import base64, io, json, sys, tempfile, types, unittest, zipfile
from contextlib import closing
from pathlib import Path
APP = Path(__file__).resolve().parent.parent / 'planner'
sys.path.insert(0, str(APP))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import frameworks, library_store, school_pack  # noqa: E402
from excel import DETAIL, HEADER, Sheet, workbook_bytes  # noqa: E402
from planner import Store  # noqa: E402
from test_school_timetable import made_up_school  # noqa: E402

FIXTURE = Path(__file__).resolve().parent / 'fixtures' / 'nst6-library.json'


def class_list(rows, headings):
    sheet = Sheet('Learners', [20] * len(headings))
    for col, label in enumerate(headings, 1):
        sheet.put(1, col, label, HEADER)
    for r, values in enumerate(rows, 2):
        for col, value in enumerate(values, 1):
            sheet.put(r, col, value, DETAIL)
    return workbook_bytes([sheet])


def atp():
    made = frameworks.workbook('7-MAT', 'atp')
    return made[0] if isinstance(made, tuple) else made


def zip_of(files):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w') as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    return buffer.getvalue()


class SchoolPack(unittest.TestCase):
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

    def pack(self):
        seven = class_list([['1001', 'Example', 'Ann', 'F', '2014-03-02']],
                           ['Admission No', 'Surname', 'First Name', 'Gender', 'Date of Birth'])
        d6 = ('Accession No,Surname,First Names,Sex,Class\n'
              '2001,Sample,Ben,M,Gr 6A\n2002,Test,Cara,F,6A\n2003,Other,Dan,M,7B\n').encode()
        return zip_of({'Timetable/School timetable.json': json.dumps(made_up_school()),
                       'ATP/Grade 7 Maths ATP.xlsx': atp(),
                       'Class lists/7A.xlsx': seven,
                       'Class lists/D6 export.csv': d6,
                       'Libraries/nst6.json': FIXTURE.read_bytes(),
                       'Other/notes.txt': b'hello'})

    def test_files_are_recognised_by_their_contents(self):
        opened = school_pack.open_pack(self.server, self.pack())
        kinds = {i['path']: i['type'] for i in opened['items']}
        self.assertEqual(kinds['Timetable/School timetable.json'], 'timetable')
        self.assertEqual(kinds['ATP/Grade 7 Maths ATP.xlsx'], 'atp')
        self.assertEqual(kinds['Class lists/7A.xlsx'], 'classlist')
        self.assertEqual(kinds['Class lists/D6 export.csv'], 'classlist')
        self.assertEqual(kinds['Libraries/nst6.json'], 'library')
        self.assertFalse(kinds['Other/notes.txt'])
        aaa = next(e for e in opened['educators'] if e['code'] == 'AAA')
        self.assertIn('7A|MAT', aaa['teaches'])
        self.assertEqual(school_pack.reopen(self.server, opened['id'])['items'], opened['items'])

    def test_d6_style_headings(self):
        self.assertEqual(school_pack.register_column('Accession No'), 0)
        self.assertEqual(school_pack.register_column('First Names'), 2)
        self.assertEqual(school_pack.register_column('Sex'), 3)
        self.assertEqual(school_pack.register_column('Mother Cell'), 10)
        groups = school_pack.register_groups(b'Accession No,Surname,First Names,Sex,Class\n1,A,B,M,Gr 6A\n2,C,D,F,7B\n',
                                             'x.csv')
        self.assertEqual(sorted(groups), ['6A', '7B'])
        self.assertEqual(groups['6A'][0][3], 'Male')

    def test_my_files_are_added_and_nothing_is_overwritten(self):
        self.store.change('school-timetable', {'file': made_up_school()})
        self.store.change('school-setup', {'educator': 'AAA'})
        opened = school_pack.open_pack(self.server, self.pack())
        paths = [i['path'] for i in opened['items'] if i['type'] in ('atp', 'classlist', 'library')]
        record = {'id': opened['id'], 'items': paths, 'classes': ['6A', '7A']}
        seen = school_pack.preview(self.server, self.store, record)
        by = {r['path']: r for r in seen['items']}
        self.assertTrue(all(r['ok'] for r in seen['items']), seen)
        self.assertIn('6A (2 learners)', by['Class lists/D6 export.csv']['summary'])
        receipts = {r['path']: r['receipt'] for r in seen['items']}
        done = school_pack.apply(self.server, self.store, {'id': opened['id'], 'receipts': receipts, 'classes': ['6A', '7A']})
        self.assertTrue(all(r['ok'] for r in done['items']), done)
        with closing(self.store.connect()) as conn:
            registers = {n: json.loads(r) for n, r in conn.execute('SELECT name, roster FROM registers')}
        self.assertEqual(sorted(registers), ['6A', '7A'])  # 7B is not one of my classes
        self.assertEqual(registers['7A'][0][:4], ['1001', 'Example', 'Ann', 'Female'])
        planner = self.store.snapshot()
        self.assertTrue(any(t.get('code') == '7A-MAT' for t in planner.data['topics'].values()))
        self.assertIn('TEST-NST6', library_store.LIBRARIES)
        # A second time nothing is new and the saved class lists stay as they are.
        again = school_pack.preview(self.server, self.store, record)
        self.assertFalse(any(r['ok'] for r in again['items']))
        stale = school_pack.apply(self.server, self.store, {'id': opened['id'], 'receipts': receipts, 'classes': ['6A', '7A']})
        self.assertFalse(any(r['ok'] for r in stale['items']))

    def test_making_a_pack_from_this_planner(self):
        self.store.change('school-timetable', {'file': made_up_school()})
        made = school_pack.make(self.server, self.store, self.store.snapshot(),
                                {'title': 'Test pack', 'include': ['timetable', 'atp'],
                                 'files': [{'name': '7A.xlsx', 'data': base64.b64encode(
                                     class_list([['1', 'A', 'B']], ['Admission No', 'Surname', 'Names'])).decode()}]},
                                '2027-01-13')
        self.assertEqual(made['name'], 'Test pack.zip')
        self.assertTrue(made['learners'])
        opened = school_pack.open_pack(self.server, base64.b64decode(made['data']))
        self.assertEqual(sorted(i['type'] for i in opened['items']), ['atp', 'classlist', 'timetable'])
        with self.assertRaises(ValueError):
            school_pack.make(self.server, self.store, self.store.snapshot(),
                             {'files': [{'name': 'x.txt', 'data': base64.b64encode(b'hi').decode()}]}, '2027-01-13')


if __name__ == '__main__':
    unittest.main()
