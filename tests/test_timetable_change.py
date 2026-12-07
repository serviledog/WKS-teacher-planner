import json, sys, tempfile, unittest
from pathlib import Path
APP = Path(__file__).resolve().parent.parent / 'planner'
sys.path.insert(0, str(APP))
import grids, timetable_change
from planner import Store


def pattern(days, slot):
    grid = grids.empty()
    for rotation in 'AB':
        for day in days:
            grid[rotation][day][slot] = '6A-NST'
    return grid


class TimetableChange(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.store = Store(Path(folder.name) / 'p.sqlite3', json.loads((APP / 'seed.json').read_text()))
        self.store.initialize()
        self.store.change('add-class', {'name': '6A', 'teaches': ['NST']})
        self.save(pattern(range(4), 0))  # Monday to Thursday, first period

    def save(self, grid):
        planner = self.store.snapshot()
        self.store.change('timetables', {'revision': planner.timetable['revision'], 'classes': {'6A': grid}, 'class_group': '6A'})

    def lessons(self, day):
        return [i for i in self.store.snapshot().lesson_on(day) if i['kind'] == 'lesson']

    def plan_days(self, days):
        titles = []
        for day in days:
            for item in self.lessons(day):
                title = f'Lesson {len(titles) + 1}'
                self.store.change('plans', {'id': item['id'], 'title': title, 'status': 'Planned'})
                titles.append(title)
        return titles

    def request(self, grid, start, mode='move'):
        planner = self.store.snapshot()
        return {'timetable': {'revision': planner.timetable['revision'], 'classes': {'6A': grid}, 'class_group': '6A'},
                'from': start, 'mode': mode}

    def change(self, request):
        result = timetable_change.preview(self.store, request)
        timetable_change.apply(self.store, {'request': request, 'receipt': result['receipt']})
        return result

    def test_future_plans_follow_the_new_periods_and_the_past_stays(self):
        week1 = ['2027-01-25', '2027-01-26', '2027-01-27', '2027-01-28']
        week2 = ['2027-02-01', '2027-02-02', '2027-02-03', '2027-02-04']
        titles = self.plan_days(week1 + week2)
        result = self.change(self.request(pattern(range(3), 1), '2027-02-01'))  # Monday to Wednesday, second period
        self.assertEqual(result['rows'][0]['moving'], 4)
        # Before the change: the old timetable and the plans are untouched.
        self.assertEqual([i['plan']['title'] for d in week1 for i in self.lessons(d)], titles[:4])
        self.assertEqual(self.lessons('2027-01-28')[0]['slot'], 1)
        # From the change: three lessons a week, in the second period, plans in the same order.
        self.assertEqual([i['slot'] for i in self.lessons('2027-02-01')], [2])
        self.assertEqual(self.lessons('2027-02-04'), [])
        following = [i['plan']['title'] for d in week2 + ['2027-02-08'] for i in self.lessons(d) if i['plan']]
        self.assertEqual(following, titles[4:])

    def test_keep_leaves_plans_on_their_dates(self):
        self.plan_days(['2027-02-01', '2027-02-04'])
        result = self.change(self.request(pattern(range(3), 0), '2027-02-01', mode='keep'))
        self.assertEqual(result['rows'][0]['unplaced'], 1)
        week = self.store.snapshot().week('2027-02-01')
        self.assertEqual([p['title'] for p in week['unplaced']], ['Lesson 2'])
        self.assertEqual(self.lessons('2027-02-01')[0]['plan']['title'], 'Lesson 1')

    def test_plans_that_no_longer_fit_wait_in_their_week(self):
        planner = self.store.snapshot()
        end = planner.seed['terms'][0]['end']
        days = [d for d in ('2027-03-15', '2027-03-16', '2027-03-17', '2027-03-18') if d <= end]
        titles = self.plan_days(days)
        result = self.change(self.request(pattern([0], 0), '2027-03-15'))  # one lesson a week
        row = result['rows'][0]
        self.assertGreater(row['unplaced'], 0)
        self.assertEqual(row['unplaced'] + row['moving'] + row['staying'], len(titles))
        waiting = [p for p in self.store.snapshot().data['plans'].values() if int(p['id'].split(':')[1]) >= 100]
        self.assertEqual(len(waiting), row['unplaced'])

    def test_whole_year_and_safety(self):
        with self.assertRaises(ValueError):  # the direct route cannot skip the review
            planner = self.store.snapshot()
            self.store.change('timetables', {'revision': planner.timetable['revision'], 'classes': {'6A': pattern([0], 0)},
                                             'class_group': '6A', 'from': '2027-02-01'})
        request = self.request(pattern([0], 0), '2027-02-01')
        stale = timetable_change.preview(self.store, request)['receipt']
        self.plan_days(['2027-02-01'])
        with self.assertRaises(ValueError):
            timetable_change.apply(self.store, {'request': request, 'receipt': stale})
        self.change(self.request(pattern([0], 0), ''))  # the whole year: no earlier timetable is kept
        self.assertEqual(self.store.snapshot().timetable['previous'], [])
        self.assertEqual(self.lessons('2027-01-26'), [])


if __name__ == '__main__':
    unittest.main()
