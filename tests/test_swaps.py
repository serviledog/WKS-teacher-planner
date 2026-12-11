import sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_planner import Server  # noqa: E402


class SubjectForOnePeriod(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.s = s = Server(folder.name)
        self.addCleanup(s.stop)
        s.call('/api/change/onboard', {'teacher': 'Test Teacher', 'group': '7A'})
        s.call('/api/change/teaching-choices', {'phases': ['SP'], 'revision': 0, 'assignments': [
            {'phase': 'SP', 'group': '7A', 'subjects': ['MAT', 'NS']}]})
        state = s.call('/api/state')
        self.mat = next(a['code'] for a in state['subjects'] if a.get('template') == 'MAT')
        self.ns = next(a['code'] for a in state['subjects'] if a.get('template') == 'NS')
        schedule = state['timetable']['schedule']
        for rotation in schedule.values():
            for day in rotation:
                day[0]['class_code'] = self.mat
                day[3]['class_code'] = self.ns
        s.call('/api/change/timetables', {'revision': state['timetable'].get('revision', 0),
                                          'schedule': schedule, 'duties': state['timetable'].get('duties', {})})

    def lessons(self, day):
        week = self.s.call('/api/week?date=' + day)
        return {i['slot']: i for d in week['days'] if d['date'] == day for i in d['items'] if i['kind'] == 'lesson'}

    def test_change_subject_and_back(self):
        s, day = self.s, '2027-02-03'
        maths = f'{day}:1:{self.mat}'
        s.call('/api/change/plans', {'id': maths, 'title': 'Fractions', 'topic': '', 'status': 'Planned'})
        result = s.call('/api/change/swap-period', {'date': day, 'slot': 1, 'code': self.ns})
        self.assertEqual(result['id'], f'{day}:1:{self.ns}')
        lesson = self.lessons(day)[1]
        self.assertEqual((lesson['code'], lesson['swapped_from']), (self.ns, self.mat))
        # The maths plan is kept and waits in the week's list of lessons to place.
        self.assertIn(maths, [p['id'] for p in s.call('/api/week?date=' + day)['unplaced']])
        s.call('/api/change/plans', {'id': result['id'], 'title': 'Cells', 'topic': '', 'status': 'Planned'})
        # Other days are unchanged.
        self.assertEqual(self.lessons('2027-02-04')[1]['code'], self.mat)
        s.call('/api/change/swap-period', {'date': day, 'slot': 1, 'code': self.mat})
        self.assertEqual(self.lessons(day)[1]['plan']['title'], 'Fractions')
        self.assertEqual(s.call('/api/state')['swaps'], [])
        s.call('/api/change/swaps', {'id': f'{day}:1', 'date': day, 'slot': 1, 'from': self.mat, 'code': self.ns}, expect=400)

    def test_move_a_lesson_into_another_subjects_period(self):
        s, day = self.s, '2027-02-03'
        science = f'{day}:4:{self.ns}'
        s.call('/api/change/plans', {'id': science, 'title': 'Cells', 'topic': '', 'status': 'Planned'})
        result = s.call('/api/change/swap-period', {'date': '2027-02-04', 'slot': 1, 'code': self.ns, 'bring': science,
                                                    'reason': 'Not taught', 'reason_note': ''})
        self.assertEqual(result['id'], f'2027-02-04:1:{self.ns}')
        self.assertEqual(self.lessons('2027-02-04')[1]['plan']['title'], 'Cells')
        self.assertEqual(self.lessons(day)[4]['plan']['rescheduled_to'], result['id'])


if __name__ == '__main__':
    unittest.main()
