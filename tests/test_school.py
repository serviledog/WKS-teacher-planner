import json, sys, tempfile, unittest
from pathlib import Path
APP = Path(__file__).resolve().parent.parent / 'planner'
sys.path.insert(0, str(APP))
import grids
from planner import Store


class SchoolTimetable(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.store = Store(Path(folder.name) / 'p.sqlite3', json.loads((APP / 'seed.json').read_text()))
        self.store.initialize()
        self.store.change('add-class', {'name': '7A', 'teaches': ['ENG', 'MAT']})
        self.store.change('add-class', {'name': '6A', 'teaches': ['NST']})

    def save(self, classes, overlays=None):
        planner = self.store.snapshot()
        self.store.change('timetables', {'revision': planner.timetable['revision'], 'classes': classes,
                                         'overlays': overlays or {}, 'class_group': '7A'})
        return self.store.snapshot()

    def grid(self, *cells):
        grid = grids.empty()
        for slot, code in cells:
            grid['A'][0][slot - 1] = code
        return grid

    def test_class_lessons_reach_my_timetable_and_library_shares_english(self):
        planner = self.save({'7A': self.grid((1, '7A-ENG'), (2, '7A-ENG'), (3, '7A-SS')),
                             '6A': self.grid((6, '6A-NST'))},
                            {'7A': self.grid((1, 'LIB'))})
        mine = [(e.get('label') or e['code'], e['group']) for e in planner.template('A', 0, 'teacher') if e['kind'] == 'lesson']
        self.assertEqual(mine, [('LIB/ENG', '7A'), ('6A-NST', '6A')])
        counted = grids.counts(planner.grids, planner.subjects)
        self.assertEqual((len(counted['7A-ENG']['A']), len(counted['LIB']['A'])), (2, 1))
        sixth = [e['code'] for e in planner.template('A', 0, 'class:6A') if e['kind'] == 'lesson']
        self.assertEqual(sixth, ['6A-NST'])

    def test_i_cannot_be_in_two_classes_at_once(self):
        with self.assertRaisesRegex(ValueError, 'at once'):
            self.save({'7A': self.grid((1, '7A-ENG')), '6A': self.grid((1, '6A-NST'))})

    def test_delete_clears_the_timetable_and_saved_work_blocks_it(self):
        self.save({'7A': self.grid((1, '7A-ENG'), (3, '7A-SS'))})
        self.store.change('delete-activity', {'code': '7A-SS'})
        planner = self.store.snapshot()
        self.assertNotIn('7A-SS', planner.subjects)
        self.assertIsNone(planner.grids['classes']['7A']['A'][0][2])
        self.store.change('topics', {'code': '7A-ENG', 'term': '1', 'title': 'Poetry'})
        with self.assertRaisesRegex(ValueError, 'Hide'):
            self.store.change('delete-activity', {'code': '7A-ENG'})
        self.assertIsNotNone(self.store.snapshot().grids['classes']['7A']['A'][0][0])


if __name__ == '__main__':
    unittest.main()
