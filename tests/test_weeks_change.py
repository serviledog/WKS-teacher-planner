import json, sys, tempfile, unittest
from contextlib import closing
from datetime import date
from pathlib import Path
APP = Path(__file__).resolve().parent.parent / 'planner'
sys.path.insert(0, str(APP))
import grids, weeks_change
from planner import Store


class WeeksChange(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.store = Store(Path(folder.name) / 'p.sqlite3', json.loads((APP / 'seed.json').read_text()))
        self.store.initialize()
        self.store.change('add-class', {'name': '6A', 'teaches': ['NST']})
        grid = grids.empty()
        grid['A'][0][0] = '6A-NST'  # Week A: Monday
        grid['B'][1][0] = '6A-NST'  # Week B: Tuesday
        planner = self.store.snapshot()
        self.store.change('timetables', {'revision': planner.timetable['revision'], 'classes': {'6A': grid}, 'class_group': '6A'})

    def letter(self, day):
        return self.store.snapshot().rotation_for(date.fromisoformat(day))

    def change(self, request):
        result = weeks_change.preview(self.store, request)
        weeks_change.apply(self.store, {'request': request, 'receipt': result['receipt']})
        return result

    def test_every_term_starts_on_week_a(self):
        for term in self.store.snapshot().seed['terms']:
            self.assertEqual(self.letter(term['start']), 'A')
        self.assertEqual(self.letter('2027-01-18'), 'B')
        overview = weeks_change.overview(self.store.snapshot())
        self.assertEqual([t['starts'] for t in overview['terms']], ['A'] * 4)
        self.assertEqual(overview['terms'][0]['weeks'][0]['first'], '2027-01-13')

    def test_term_start_letter(self):
        self.change({'term_starts': {'3': 'B'}})
        self.assertEqual(self.letter('2027-07-20'), 'B')
        self.assertEqual(self.letter('2027-07-26'), 'A')
        self.assertEqual(self.letter('2027-04-06'), 'A')

    def test_one_week_or_to_end_of_term(self):
        weeks = ('2027-02-01', '2027-02-08', '2027-02-15', '2027-02-22')
        self.assertEqual([self.letter(d) for d in weeks], ['B', 'A', 'B', 'A'])
        self.change({'week': '2027-02-08', 'rotation': 'B'})
        self.assertEqual([self.letter(d) for d in weeks], ['B', 'B', 'B', 'A'])
        self.change({'week': '2027-02-08', 'rotation': 'B', 'follow': True})
        self.assertEqual([self.letter(d) for d in weeks], ['B', 'B', 'A', 'B'])
        self.assertEqual(self.letter('2027-04-06'), 'A')  # the next term starts as chosen
        self.change({'week': '2027-02-08', 'rotation': ''})
        self.assertEqual([self.letter(d) for d in weeks], ['B', 'A', 'B', 'A'])

    def test_legacy_workspace_keeps_its_weeks(self):
        with closing(self.store.connect()) as conn, conn:
            conn.execute("UPDATE records SET value=? WHERE collection='settings'",
                         (json.dumps({'id': 'local', 'anchor': '2027-01-11', 'confirmed': True}),))
        before = {m.isoformat(): self.letter(m.isoformat()) for m in weeks_change._mondays(self.store.snapshot())}
        result = weeks_change.preview(self.store, {})
        self.assertEqual(result['changed'], [])
        self.change({})
        after = {m: self.letter(m) for m in before}
        terms = self.store.snapshot().seed['terms']
        self.assertEqual({m: l for m, l in after.items() if any(t['start'] <= m <= t['end'] for t in terms)},
                         {m: l for m, l in before.items() if any(t['start'] <= m <= t['end'] for t in terms)})
        self.assertIn('term_starts', self.store.snapshot().data['settings'])

    def test_plans_follow_the_new_weeks(self):
        snapshot = self.store.snapshot()
        for day in ('2027-02-08', '2027-02-16'):  # Week A Monday, Week B Tuesday
            item = [i for i in snapshot.lesson_on(day) if i['kind'] == 'lesson'][0]
            self.store.change('plans', {'id': item['id'], 'title': day, 'status': 'Planned'})
        result = self.change({'week': '2027-02-08', 'rotation': 'B', 'follow': True})
        self.assertEqual(result['moving'], 2)
        lessons = [i for d in ('2027-02-09', '2027-02-15') for i in self.store.snapshot().lesson_on(d) if i['kind'] == 'lesson']
        self.assertEqual([i['plan']['title'] for i in lessons], ['2027-02-08', '2027-02-16'])
        with closing(self.store.connect()) as conn, conn:
            self.assertEqual(conn.execute('SELECT label FROM history ORDER BY id DESC').fetchone()[0], 'Change Week A and B')

    def test_stale_receipt(self):
        result = weeks_change.preview(self.store, {'term_starts': {'2': 'B'}})
        item = [i for i in self.store.snapshot().lesson_on('2027-05-03') if i['kind'] == 'lesson'][0]
        self.store.change('plans', {'id': item['id'], 'title': 'New', 'status': 'Planned'})
        with self.assertRaises(ValueError):
            weeks_change.apply(self.store, {'request': {'term_starts': {'2': 'B'}}, 'receipt': result['receipt']})


class RangeWorkbook(unittest.TestCase):
    def test_range_of_weeks(self):
        import excel
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        store = Store(Path(folder.name) / 'p.sqlite3', json.loads((APP / 'seed.json').read_text()))
        store.initialize()
        data, name = excel.range_weekly_workbook(store.snapshot(), '2027-02-01', '2027-02-19')
        self.assertEqual(name, 'Weekly-Planning-2027-Week-4-to-Week-6.xlsx')
        self.assertTrue(data.startswith(b'PK'))
        with self.assertRaises(ValueError):
            excel.range_weekly_workbook(store.snapshot(), '2027-02-19', '2027-02-01')


if __name__ == '__main__':
    unittest.main()
