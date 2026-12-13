from contextlib import closing
import io, json, os, sys, tempfile, unittest, zipfile
from pathlib import Path
APP = Path(__file__).resolve().parent.parent / 'planner'
sys.path.insert(0, str(APP))
import marks, marks_export
from planner import Store

SURNAMES = ['Adams', 'Botha', 'Cele', 'Dlamini', 'Govender', 'Jacobs']


class Marks(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.store = Store(Path(folder.name) / 'p.sqlite3', json.loads((APP / 'seed.json').read_text()))
        self.store.initialize()
        self.store.change('add-class', {'name': '7A', 'teaches': ['MAT', 'ENG']})
        rows = [[str(100 + i), s, f'Child{i}', 'F', '2014-02-01', 'Parent', 'parent@example.org', '', '', '', '']
                for i, s in enumerate(SURNAMES)]
        with closing(self.store.connect()) as conn, conn:
            conn.execute('CREATE TABLE IF NOT EXISTS registers (name TEXT PRIMARY KEY, roster TEXT)')
            conn.execute('INSERT OR REPLACE INTO registers VALUES (?,?)', ('7A', json.dumps(rows)))
        self.store.change('assessments', {'title': 'Whole numbers', 'code': '7A-MAT', 'term': '1', 'kind': 'Test',
                                          'marks': '50', 'start': '2027-03-04', 'end': '2027-03-04', 'status': 'Scheduled'})
        self.task = next(iter(self.store.snapshot().data['assessments'].values()))['id']
        self.save(sections=[{'name': 'Number', 'max': 30}, {'name': 'Problems', 'max': 20}])

    def save(self, **change):
        return marks.save(self.store, {'task': self.task, **change})

    def view(self):
        return marks.view(self.store, self.task)

    def enter(self, totals):
        """Marks for each learner in class-list order: a (section 1, section 2) pair, 'AB' or None."""
        values = {}
        for i, value in enumerate(totals):
            values[f'n:{100 + i}'] = ['AB', None] if value == 'AB' else list(value) if value else [None, None]
        self.save(marks=values)

    def test_a_new_task_starts_from_the_programme_and_class_list(self):
        fresh = marks.view(self.store, self.task)
        self.assertEqual([x['surname'] for x in fresh['result']['learners']], SURNAMES)
        self.assertEqual(fresh['record']['minimum'], 40)
        self.assertEqual(marks.default_minimum('English Home Language'), 50)
        self.assertEqual(marks.default_minimum('Afrikaans First Additional Language'), 40)

    def test_results_levels_ranks_and_statistics(self):
        self.enter([(25, 15), (20, 10), (20, 10), (10, 4), 'AB', (5, 2)])
        v = self.view()
        result, stats = v['result'], v['result']['stats']
        self.assertEqual([(x['surname'], x['rank'], x['level']) for x in result['ranked']],
                         [('Adams', 1, 7), ('Botha', 2, 5), ('Cele', 2, 5), ('Dlamini', 4, 1), ('Jacobs', 5, 1)])
        self.assertEqual((stats['completed'], stats['met'], stats['below'], stats['absent']), (5, 3, 2, 1))
        self.assertAlmostEqual(stats['mean'], (80 + 60 + 60 + 28 + 14) / 500)
        self.assertEqual(stats['bands'], [1, 0, 2, 0, 0, 0, 2])
        self.assertEqual([x['surname'] for x in result['letters']], ['Dlamini', 'Jacobs'])
        self.assertEqual([x['surname'] for x in result['sample']], ['Adams', 'Botha', 'Dlamini', 'Jacobs'])
        self.assertIn('Completed results were available for 5 of the 6 learners', result['diagnostic'])
        self.assertIn('(1 marked absent)', result['diagnostic'])
        self.assertIn('Remedial action is required for 2 learners', result['remediation'])
        letter = v['letters'][0]
        self.assertIn(('Learner result', '28.0%  (14 / 50)'), letter['details'])
        self.assertIn(('Subject minimum', '40%'), letter['details'])

    def test_marks_are_checked(self):
        with self.assertRaisesRegex(ValueError, 'section maximum'):
            self.save(marks={'n:100': [31, 0]})
        with self.assertRaisesRegex(ValueError, 'number, or AB'):
            self.save(marks={'n:100': ['x', 0]})
        with self.assertRaisesRegex(ValueError, 'class list has changed'):
            self.save(marks={'n:999': [1, 1]})
        with self.assertRaisesRegex(ValueError, 'higher than the new maximum'):
            self.save(marks={'n:100': [25, 5]})
            self.save(sections=[{'name': 'Number', 'max': 20}, {'name': 'Problems', 'max': 20}])
        with self.assertRaisesRegex(ValueError, 'Marks on the Marks and moderation page'.split(' on ')[0] + '|Change marks'):
            self.store.change('marks', {'id': 'task:x'})

    def test_excluded_learners_and_subject_minimum(self):
        self.save(excluded=['n:101'], minimum=50)
        v = self.view()
        self.assertNotIn('Botha', [x['surname'] for x in v['result']['learners']])
        self.assertEqual(v['result']['minimum'], 0.5)
        marks.save(self.store, {'settings': True, 'minimums': {'7A-ENG': 50}, 'phone': '033 000 0000', 'email': 'office@example.org'})
        self.store.change('assessments', {'title': 'Essay', 'code': '7A-ENG', 'term': '1', 'kind': 'Writing', 'marks': '40',
                                          'status': 'Draft'})
        essay = next(t for t in self.store.snapshot().data['assessments'].values() if t['title'] == 'Essay')
        self.assertEqual(marks.view(self.store, essay['id'])['record']['minimum'], 50)

    def test_changes_can_be_undone(self):
        self.enter([(25, 15)])
        with closing(self.store.connect()) as conn:
            latest = conn.execute('SELECT id, label FROM history ORDER BY id DESC LIMIT 1').fetchone()
        self.assertTrue(latest[1].startswith('Update marks'))
        self.store.change('restore', {'entry': latest[0], 'latest': latest[0], 'scope': 'one'})
        self.assertEqual(self.view()['result']['stats']['completed'], 0)

    def test_exports(self):
        self.enter([(25, 15), (10, 4)])
        v = self.view()
        parts = marks_export.parts_from([])
        self.assertEqual(parts, ['details', 'pre', 'sheet', 'rank', 'diagnostic', 'post', 'letters'])
        page = marks_export.html(v, parts, toolbar=True)
        for heading in ('PRE-MODERATION TOOL', 'FORMAL ASSESSMENT MARK SHEET', 'DIAGNOSTIC ANALYSIS', 'Acknowledgement of receipt'):
            self.assertIn(heading.lower(), page.lower())
        self.assertNotIn('style="', page)  # the planner's security policy blocks inline styles
        one = marks_export.html(v, ['letters'], learner='n:101')
        self.assertEqual(one.count('mp-letter'), 1)
        book = zipfile.ZipFile(io.BytesIO(marks_export.workbook(v, ['sheet', 'letters'])))
        self.assertIn('xl/worksheets/sheet2.xml', book.namelist())
        sheet = book.read('xl/worksheets/sheet1.xml').decode()
        self.assertIn('BOTHA', sheet)
        self.assertEqual(marks_export.file_name(v, 'pdf', ['pre']), '7A Mathematics - Whole numbers - Pre-moderation.pdf')

    @unittest.skipUnless(os.environ.get('WKS_PDF_BROWSER'), 'Set WKS_PDF_BROWSER to a Chrome to test PDF making.')
    def test_pdf(self):
        self.enter([(25, 15)])
        document = marks_export.html(self.view(), ['pre', 'sheet'], css=marks_export.CSS.read_text())
        self.assertTrue(marks_export.pdf(document).startswith(b'%PDF'))


if __name__ == '__main__':
    unittest.main()
