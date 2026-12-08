from contextlib import closing
import json, sys, tempfile, unittest
from datetime import datetime
from pathlib import Path
APP = Path(__file__).resolve().parent.parent / 'planner'
sys.path.insert(0, str(APP))
import checklist, grids, lesson_fill, library_store
from planner import Store


class Checklist(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        library_store.configure(folder.name)
        self.addCleanup(library_store.configure, tempfile.gettempdir() + '/no-libraries-here')
        fixture = json.loads((Path(__file__).parent / 'fixtures' / 'nst6-library.json').read_text())
        library_store.install(fixture, library_store.review(fixture)['receipt'])
        self.store = Store(Path(folder.name) / 'p.sqlite3', json.loads((APP / 'seed.json').read_text()))
        self.store.initialize()
        self.store.change('add-class', {'name': '6A', 'teaches': ['NST']})
        grid = grids.empty()
        for day in range(4):  # Monday to Thursday: one lesson of two half-hour rows
            grid['A'][day][0] = grid['A'][day][1] = grid['B'][day][0] = grid['B'][day][1] = '6A-NST'
        planner = self.store.snapshot()
        self.store.change('timetables', {'revision': planner.timetable['revision'], 'classes': {'6A': grid}, 'class_group': '6A'})
        self.rows = []
        for monday in ('2027-01-25', '2027-02-01'):  # four lessons a week
            week = {'scope': 'week', 'date': monday}
            result = lesson_fill.preview(self.store, week)
            self.rows += result['rows']
            lesson_fill.apply(self.store, {'request': week, 'receipt': result['receipt']})
        self.code = self.rows[0]['code']
        self.tuesday = datetime(2027, 2, 2, 18, 0)

    def view(self, now=None):
        return checklist.overview(self.store, self.code, 1, now or self.tuesday)

    def test_sections_complete_once_their_lessons_have_taken_place(self):
        before = self.view(datetime(2027, 1, 25, 7, 0))
        self.assertTrue(before['sections'] and not any(r['date'] for r in before['sections']))
        first, second = self.view()['sections'][:2]
        self.assertEqual((first['taught'], len(first['lessons'])), (6, 6))
        self.assertEqual((first['date'], first['state']), ('2027-02-02', 'auto'))
        self.assertEqual(second['date'], '')
        self.assertEqual(second['lessons'][0]['planned'], '2027-02-03')
        self.assertEqual(self.view()['counts']['1'][0], 1)

    def test_a_lesson_not_taught_keeps_the_section_open(self):
        tuesday_last = [r['id'] for r in self.rows if r['id'].startswith('2027-02-02')][-1]
        self.store.change('lesson-outcome', {'id': tuesday_last, 'reason': 'Partly taught', 'reason_note': ''})
        self.assertEqual(self.view()['sections'][0]['date'], '')

    def test_entries_can_be_changed_and_undone(self):
        key = self.view()['sections'][0]['key']
        save = lambda **v: checklist.save(self.store, dict(code=self.code, section=key, **v))
        save(state='done', date='2027-02-01', note='Finished after the outing')
        row = self.view()['sections'][0]
        self.assertEqual((row['date'], row['state'], row['note']), ('2027-02-01', 'done', 'Finished after the outing'))
        with closing(self.store.connect()) as conn:
            latest = conn.execute('SELECT max(id) FROM history').fetchone()[0]
        self.store.change('restore', {'entry': latest, 'latest': latest, 'scope': 'one'})
        self.assertEqual(self.view()['sections'][0]['state'], 'auto')
        save(state='done', date='2027-02-01', note='')
        save(state='open', note='')
        self.assertEqual(self.view()['sections'][0]['date'], '')
        save(state='auto', note='')
        self.assertNotIn(f'{self.code}:{key}', self.store.snapshot().data['checklist'])
        self.assertEqual(self.view()['sections'][0]['date'], '2027-02-02')
        with self.assertRaisesRegex(ValueError, 'date'):
            save(state='done', date='', note='')
        with self.assertRaisesRegex(ValueError, 'section'):
            checklist.save(self.store, dict(code=self.code, section='NOPE', state='auto'))
        with self.assertRaisesRegex(ValueError, 'Checklist'):
            self.store.change('checklist', {'id': 'x'})


if __name__ == '__main__':
    unittest.main()
