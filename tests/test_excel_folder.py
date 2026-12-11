import base64, sys, tempfile, time, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_planner import Server  # noqa: E402

FOLDER = 'Planner files (Excel)'


class ExcelCopies(unittest.TestCase):
    def test_folder_follows_changes_and_imports_back(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        s = Server(folder.name)
        self.addCleanup(s.stop)
        s.call('/api/change/onboard', {'teacher': 'Test Teacher', 'group': '7A'})
        s.call('/api/change/teaching-choices', {'phases': ['SP'], 'revision': 0, 'assignments': [
            {'phase': 'SP', 'group': '7A', 'subjects': ['MAT']}]})
        state = s.call('/api/state')
        code = next(a['code'] for a in state['subjects'] if a.get('template') == 'MAT')
        schedule = state['timetable']['schedule']
        for rotation in schedule.values():
            for day in rotation:
                day[0]['class_code'] = code
        s.call('/api/change/timetables', {'revision': state['timetable'].get('revision', 0),
                                          'schedule': schedule, 'duties': state['timetable'].get('duties', {})})
        s.call('/api/change/events', {'title': 'Sports day', 'date': '2027-02-10', 'kind': 'Sports match or event'})
        s.call('/api/change/plans', {'id': f'2027-02-03:1:{code}', 'title': 'Fractions', 'topic': '', 'status': 'Planned'})
        root = Path(folder.name) / FOLDER
        week = root / '2027' / 'Lesson plans' / 'Term 1 - Week 04 - 2027-02-01.xlsx'
        for _ in range(40):
            if week.exists():
                break
            time.sleep(0.25)
        self.assertTrue(week.exists(), sorted(p.name for p in root.rglob('*')))
        for name in ('ATP - Annual Teaching Plans.xlsx', 'POA - Programme of Assessment.xlsx', 'School calendar.xlsx',
                     'Timetable.xlsx', 'Subjects and classes.xlsx'):
            self.assertTrue((root / '2027' / name).exists(), name)
        self.assertTrue((root / 'Read me.txt').exists())
        self.assertFalse((root / '2026').exists())
        # The copies are import files: the calendar and the week of lesson plans come back in with a review.
        for kind, path in (('calendar', root / '2027' / 'School calendar.xlsx'), ('lesson-plans', week)):
            review = s.call(f'/api/import/{kind}/preview', {'workbook': base64.b64encode(path.read_bytes()).decode()})
            self.assertFalse(review.get('errors'), review)
        self.assertTrue(s.call('/api/data')['excel']['updated'])


if __name__ == '__main__':
    unittest.main()
