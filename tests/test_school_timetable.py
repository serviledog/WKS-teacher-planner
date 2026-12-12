import json, sys, tempfile, unittest
from pathlib import Path
APP = Path(__file__).resolve().parent.parent / 'planner'
sys.path.insert(0, str(APP))
import grids
from planner import Store

PERIODS = {'regular': [['7:45', '8:45'], ['8:45', '9:45'], ['9:45', '10:10'], ['10:10', '11:10'], ['11:10', '12:10'],
                       ['12:10', '12:30'], ['12:30', '13:30'], ['13:30', '14:30']],
           'friday': [['7:45', '8:45'], ['8:45', '9:45'], ['9:45', '10:45'], ['10:45', '11:05'], ['11:05', '11:30'],
                      ['11:30', '12:25'], ['12:25', '13:20'], ['13:30', '14:30']]}


def lesson(subject, *teachers, group=''):
    return {'subject': subject, 'group': group, 'teachers': list(teachers)}


def week(monday):
    """A class week: Monday as given, other days empty apart from tea and lunch."""
    blank = [[], [], [lesson('T')], [], [], [lesson('L')], [], []]
    return [monday] + [list(blank) for _ in range(4)]


def duty(subject, *classes):
    return {'subject': subject, 'classes': list(classes)}


def made_up_school():
    """Two made-up educators: AAA teaches 7A English and maths and one of 6A's three isiZulu lessons."""
    seven = [[lesson('Eng', 'AAA')], [lesson('Mat', 'AAA')], [lesson('T')],
             [lesson('Afr', 'BBB', group='Afr'), lesson('Zul', 'BBB', group='Zul')], [lesson('SS', 'BBB')], [lesson('L')],
             [lesson('PE', 'BBB')], []]
    six = [[lesson('Zul', 'BBB', group='Zul')], [lesson('Mat', 'BBB')], [lesson('T')], [lesson('Zul', 'AAA')],
           [lesson('Zul', 'BBB')], [lesson('L')], [], []]
    me = [[duty('Eng', '7A')], [duty('Mat', '7A')], [duty('T')], [duty('Zul', '6A')], [], [duty('L')], [], [duty('Club')]]
    rest = [[], [], [duty('T')], [], [], [duty('L')], [], []]
    return {'kind': 'wks-school-timetable', 'version': 1, 'title': 'Test term', 'periods': PERIODS,
            'classes': {'7A': {'A': week(seven), 'B': week(seven)}, '6A': {'A': week(six), 'B': week(six)},
                        '10A': {'A': week([[lesson('Eng', 'AAA')]] + [[]] * 7), 'B': week([[]] * 8)}},
            'educators': [{'code': 'AAA', 'name': 'Ms A Example', 'register_class': '7A',
                           'A': [me] + [list(rest)] * 4, 'B': [me] + [list(rest)] * 4},
                          {'code': 'BBB', 'name': 'Mr B Sample', 'register_class': '', 'A': [rest] * 5, 'B': [rest] * 5}]}


class SchoolTimetableFile(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.store = Store(Path(folder.name) / 'p.sqlite3', json.loads((APP / 'seed.json').read_text()))
        self.store.initialize()

    def test_new_workspace_gets_my_classes_subjects_educators_and_timetables(self):
        self.store.change('school-timetable', {'file': made_up_school()})
        result = self.store.change('school-setup', {'educator': 'AAA'})
        self.assertEqual(result['classes'], ['6A', '7A'])
        planner = self.store.snapshot()
        subjects = planner.subjects
        self.assertTrue(subjects['7A-ENG']['teaches'] and subjects['7A-MAT']['teaches'])
        self.assertFalse(subjects['7A-SS']['teaches'])
        self.assertEqual(subjects['7A-FAL']['educators'], ['Mr B Sample'])
        self.assertEqual(subjects['7A-PE']['name'], 'Physical Education')
        # I teach only one of 6A's isiZulu lessons, so only that period is mine.
        self.assertFalse(subjects['6A-FAL']['teaches'])
        self.assertTrue(subjects['6A-FAL-2']['teaches'])
        seven = [(e['slot'], e['code'], e.get('educators')) for e in planner.template('A', 0, 'class:7A') if e['kind'] == 'lesson']
        self.assertEqual(seven[0], (1, '7A-ENG', ['Ms A Example']))
        self.assertIn((6, '7A-FAL', ['Mr B Sample']), seven)
        mine = [(e['slot'], e['code']) for e in planner.template('A', 0, 'teacher') if e['kind'] == 'lesson']
        self.assertEqual(mine, [(1, '7A-ENG'), (3, '7A-MAT'), (6, '6A-FAL-2'), (13, 'CLUB')])
        self.assertEqual(planner.class_group(), '7A')
        self.assertEqual(self.store.snapshot().public_state()['educators'], ['Ms A Example', 'Mr B Sample'])

    def test_an_existing_timetable_is_never_replaced_but_educators_can_be_filled_in(self):
        self.store.change('add-class', {'name': '7A', 'teaches': ['ENG']})
        planner = self.store.snapshot()
        grid = grids.empty()
        grid['A'][0][0] = grid['A'][0][1] = '7A-ENG'
        self.store.change('timetables', {'revision': planner.timetable['revision'], 'classes': {'7A': grid},
                                         'overlays': {}, 'class_group': '7A'})
        before = self.store.snapshot().grids
        self.store.change('school-timetable', {'file': made_up_school()})
        with self.assertRaisesRegex(ValueError, 'already has classes'):
            self.store.change('school-setup', {'educator': 'AAA'})
        self.assertEqual(self.store.change('fill-educators', {})['changed'], 4)
        after = self.store.snapshot()
        self.assertEqual(after.grids, before)
        self.assertEqual(after.subjects['7A-ENG']['educators'], ['Ms A Example'])
        # A choice of mine is kept unless I ask to replace it.
        self.store.change('activities', {**after.subjects['7A-ENG'], 'hours': '', 'required': '', 'educators': ['Someone Else']})
        self.store.change('fill-educators', {})
        self.assertEqual(self.store.snapshot().subjects['7A-ENG']['educators'], ['Someone Else'])

    def test_the_educator_list_is_editable_and_renames_follow(self):
        self.store.change('add-class', {'name': '7A', 'teaches': ['ENG']})
        self.store.change('educators', {'names': ['Mrs C One', 'Mr D Two']})
        item = self.store.snapshot().subjects['7A-ENG']
        self.store.change('activities', {**item, 'hours': '', 'required': '', 'educators': ['Mrs C One']})
        result = self.store.change('educators', {'names': ['Mrs C Three', 'Mr D Two'], 'renamed': {'Mrs C One': 'Mrs C Three'}})
        self.assertEqual(result['subjects'], 1)
        state = self.store.snapshot()
        self.assertEqual(state.subjects['7A-ENG']['educators'], ['Mrs C Three'])
        self.assertEqual(state.public_state()['educators'], ['Mrs C Three', 'Mr D Two'])
        with self.assertRaisesRegex(ValueError, 'twice'):
            self.store.change('educators', {'names': ['Mr D Two', 'mr d two']})
        with self.assertRaisesRegex(ValueError, 'Settings'):
            self.store.change('school_timetable', {'id': 'x'})

    def test_adding_the_file_keeps_my_list_and_adds_new_names(self):
        self.store.change('educators', {'names': ['Mrs C One']})
        self.store.change('school-timetable', {'file': made_up_school()})
        self.assertEqual(self.store.snapshot().public_state()['educators'], ['Mrs C One', 'Ms A Example', 'Mr B Sample'])
        with self.assertRaisesRegex(ValueError, 'made for the WKS'):
            self.store.change('school-timetable', {'file': {'kind': 'other'}})

    def test_same_subject_in_two_classes_at_once_is_one_lesson(self):
        self.store.change('add-class', {'name': '7A', 'teaches': ['FAL']})
        self.store.change('add-class', {'name': '6A', 'teaches': ['FAL']})
        planner = self.store.snapshot()
        seven, six = grids.empty(), grids.empty()
        seven['A'][0][0] = '7A-FAL'
        six['A'][0][0] = '6A-FAL'
        self.store.change('timetables', {'revision': planner.timetable['revision'], 'classes': {'7A': seven, '6A': six},
                                         'overlays': {}, 'class_group': '7A'})
        mine = [(e['code'], e['group']) for e in self.store.snapshot().template('A', 0, 'teacher') if e['kind'] == 'lesson']
        self.assertEqual(mine, [('7A-FAL', '7A/6A')])


    def test_timetable_import_refuses_codes_this_planner_does_not_have(self):
        import dataset_io
        from excel import DETAIL, HEADER, Sheet, workbook_bytes
        self.store.change('school-timetable', {'file': made_up_school()})
        self.store.change('school-setup', {'educator': 'AAA'})
        before = self.store.snapshot().timetable
        sheet = Sheet('Timetable Slots', [12] * 7)
        for col, label in enumerate(['Week', 'Day', 'Slot', 'Bell time', 'Fixed activity', 'Class activity code',
                                     'Other activity code'], 1):
            sheet.put(4, col, label, HEADER)
        for col, value in enumerate(['A', 'Monday', '1', '', '', 'SP-MAT', ''], 1):
            sheet.put(5, col, value, DETAIL)
        blob = workbook_bytes([sheet])
        seen = dataset_io.import_dataset(self.store, 'timetable', blob)
        self.assertIn('SP-MAT', seen['errors'][0])
        with self.assertRaises(ValueError):
            dataset_io.import_dataset(self.store, 'timetable', blob, seen['receipt'], {'5': 'Overwrite'})
        self.assertEqual(self.store.snapshot().timetable, before)

    def sheet(self, kind, values):
        import dataset_io
        from excel import DETAIL, HEADER, Sheet, workbook_bytes
        spec = dataset_io.get_dataset(kind)
        headings = [label for _, label in spec.columns]
        rows = [[values.get(label, '') for label in headings]]
        sheet = Sheet(spec.sheet, [12] * len(headings))
        for col, label in enumerate(headings, 1):
            sheet.put(4, col, label, HEADER)
        for r, values in enumerate(rows, 5):
            for col, value in enumerate(values, 1):
                sheet.put(r, col, value, DETAIL)
        return workbook_bytes([sheet])

    def test_subjects_with_educators_can_be_updated_from_excel(self):
        import dataset_io
        self.store.change('school-timetable', {'file': made_up_school()})
        self.store.change('school-setup', {'educator': 'AAA'})
        code = next(k for k, v in self.store.snapshot().subjects.items() if v.get('educators'))
        blob = self.sheet('activities', {'Activity code': code, 'Activity name': 'Renamed subject'})
        seen = dataset_io.import_dataset(self.store, 'activities', blob)
        self.assertEqual(seen['errors'], [])
        dataset_io.import_dataset(self.store, 'activities', blob, seen['receipt'], {'5': 'Overwrite'})
        subject = self.store.snapshot().subjects[code]
        self.assertEqual(subject['name'], 'Renamed subject')
        self.assertTrue(subject['educators'])

    def test_a_record_id_from_another_planner_is_kept(self):
        import dataset_io
        self.store.change('school-timetable', {'file': made_up_school()})
        self.store.change('school-setup', {'educator': 'AAA'})
        code = next(k for k, v in self.store.snapshot().subjects.items() if v.get('teaches') and v.get('grid') == 'Class')
        blob = self.sheet('atp', {'Record ID': '0123456789abcdef0123456789abcdef', 'Subject code': code, 'Term': '1',
                                  'Topic title': 'Kept topic', 'Week or pacing': 'Week 1'})
        seen = dataset_io.import_dataset(self.store, 'atp', blob)
        dataset_io.import_dataset(self.store, 'atp', blob, seen['receipt'], {'5': 'Add'})
        self.assertIn('0123456789abcdef0123456789abcdef', self.store.snapshot().data['topics'])

if __name__ == '__main__':
    unittest.main()
