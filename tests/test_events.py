import json, sys, tempfile, unittest
from pathlib import Path
APP = Path(__file__).resolve().parent.parent / 'planner'
sys.path.insert(0, str(APP))
from planner import Store


class EventRanges(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.store = Store(Path(folder.name) / 'p.sqlite3', json.loads((APP / 'seed.json').read_text()))
        self.store.initialize()

    def test_a_closure_over_several_days_closes_each_day(self):
        self.store.change('events', {'title': 'Camp', 'date': '2027-02-10', 'end': '2027-02-12', 'kind': 'Closure'})
        planner = self.store.snapshot()
        self.assertEqual([planner.non_teaching(d) for d in ('2027-02-09', '2027-02-10', '2027-02-12', '2027-02-15')],
                         ['', 'Camp', 'Camp', ''])
        event = next(e for e in planner.data['events'].values() if e['title'] == 'Camp')
        self.assertEqual(event['end'], '2027-02-12')

    def test_one_day_events_have_no_last_day(self):
        self.store.change('events', {'title': 'Sports day', 'date': '2027-02-10', 'end': '2027-02-10', 'kind': 'School event'})
        self.store.change('events', {'title': 'Concert', 'date': '2027-02-11', 'end': '', 'kind': 'School event'})
        events = self.store.snapshot().data['events'].values()
        self.assertFalse(any('end' in e for e in events if e['title'] in ('Sports day', 'Concert')))

    def test_last_day_before_first_is_refused(self):
        with self.assertRaises(ValueError):
            self.store.change('events', {'title': 'Camp', 'date': '2027-02-10', 'end': '2027-02-09', 'kind': 'Closure'})

    def test_event_types_beyond_school_event_keep_school_open(self):
        self.store.change('events', {'title': 'Grade 7 tour', 'date': '2027-07-26', 'end': '2027-07-28', 'kind': 'tour or excursion'})
        self.store.change('events', {'title': 'Netball', 'date': '2027-02-10', 'kind': 'Sports match or event'})
        self.store.change('events', {'title': 'Book week', 'date': '2027-02-11', 'kind': '  Library   week '})
        planner = self.store.snapshot()
        kinds = {e['title']: e['kind'] for e in planner.data['events'].values()}
        self.assertEqual(kinds['Grade 7 tour'], 'Tour or excursion')
        self.assertEqual(kinds['Book week'], 'Library week')
        self.assertEqual([planner.non_teaching(d) for d in ('2027-07-26', '2027-02-10', '2027-02-11')], ['', '', ''])
        self.assertIn('Examinations', planner.public_state()['event_kinds'])

    def test_published_types_and_long_types_are_refused(self):
        for kind in ('Holiday', 'staff day', 'x' * 41):
            with self.assertRaises(ValueError):
                self.store.change('events', {'title': 'Day', 'date': '2027-02-10', 'kind': kind})


if __name__ == '__main__':
    unittest.main()
