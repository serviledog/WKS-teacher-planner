import json, sys, tempfile, unittest
from pathlib import Path
APP = Path(__file__).resolve().parent.parent / 'planner'
sys.path.insert(0, str(APP))
import grids, lesson_fill, library_store
from planner import Store


class FillFromLibrary(unittest.TestCase):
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
        for day in range(4):  # Monday to Thursday, first lesson
            grid['A'][day][0] = grid['A'][day][1] = grid['B'][day][0] = grid['B'][day][1] = '6A-NST'
        planner = self.store.snapshot()
        self.store.change('timetables', {'revision': planner.timetable['revision'], 'classes': {'6A': grid}, 'class_group': '6A'})
        self.week = {'scope': 'week', 'date': '2027-01-25'}

    def test_week_proposes_lessons_in_order_and_fills_daily_and_weekly(self):
        result = lesson_fill.preview(self.store, self.week)
        rows = result['rows']
        self.assertEqual(len(rows), 4)
        self.assertEqual([r['action'] for r in rows], ['Add'] * 4)
        order = [k for k, _ in result['options'][f"{rows[0]['code']}:1"]]
        self.assertEqual([r['lesson'] for r in rows], order[:4])
        lesson_fill.apply(self.store, {'request': self.week, 'receipt': result['receipt']})
        plan = self.store.snapshot().data['plans'][rows[0]['id']]
        self.assertTrue(plan['activities'] and plan['weekly_topic'] and plan['library_ids'] == [rows[0]['lesson']])
        self.assertLessEqual(len(plan['weekly_outline']), 72)
        # The next week continues where this one stopped.
        following = lesson_fill.preview(self.store, {'scope': 'week', 'date': '2027-02-01'})['rows']
        self.assertEqual(following[0]['lesson'], order[4])

    def test_skip_moves_the_lesson_on_and_saved_plans_are_kept(self):
        first = lesson_fill.preview(self.store, self.week)['rows']
        self.store.change('plans', {'id': first[1]['id'], 'title': 'My own lesson', 'status': 'Planned', 'objectives': 'Mine'})
        request = dict(self.week, decisions={first[0]['id']: 'Skip'})
        rows = lesson_fill.preview(self.store, request)['rows']
        self.assertEqual((rows[0]['action'], rows[1]['action'], rows[1]['choices']), ('Skip', 'Skip', ['Merge', 'Overwrite', 'Skip']))
        self.assertEqual(rows[2]['lesson'], first[0]['lesson'])  # the skipped lesson moves to the next free period
        request['decisions'][rows[1]['id']] = 'Merge'
        result = lesson_fill.preview(self.store, request)
        lesson_fill.apply(self.store, {'request': request, 'receipt': result['receipt']})
        merged = self.store.snapshot().data['plans'][rows[1]['id']]
        self.assertEqual((merged['title'], merged['objectives']), ('My own lesson', 'Mine'))
        self.assertTrue(merged['activities'])

    def test_changed_plans_need_a_new_review(self):
        result = lesson_fill.preview(self.store, self.week)
        self.store.change('plans', {'id': result['rows'][0]['id'], 'title': 'Changed', 'status': 'Planned'})
        with self.assertRaisesRegex(ValueError, 'changed'):
            lesson_fill.apply(self.store, {'request': self.week, 'receipt': result['receipt']})

    def test_first_day_is_held_only_before_the_first_break(self):
        import lesson_library
        first = [s for s in lesson_library.term_slots(self.store.snapshot(), '6A-NST', 1) if s['date'] == '2027-01-13']
        self.assertTrue(first and all(s['held'] == (s['start'] < '09:45') for s in first))


if __name__ == '__main__':
    unittest.main()
