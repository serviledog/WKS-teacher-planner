import copy, json, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1] / 'planner'
sys.path.insert(0, str(ROOT))
sys.dont_write_bytecode = True
import colours
from planner import Planner, Store


class Colours(unittest.TestCase):
    def test_new_colours_differ_from_those_in_use(self):
        used = []
        for _ in range(14):
            used.append(colours.pick(used))
        self.assertEqual(len(set(used)), 14)

    def test_a_chosen_set_is_used_before_any_other(self):
        for name, members in colours.SETS.items():
            self.assertEqual(set(colours.assign(len(members), name)), set(members))


class Timetable(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        seed = json.loads((ROOT / 'seed.json').read_text(encoding='utf-8'))
        self.store = Store(Path(folder.name) / 'planner.sqlite3', seed)
        self.store.initialize()
        for code, group in (('MAT', '7A'), ('AFR', '7A'), ('NST', '6A')):
            self.store.change('activities', dict(code=code, name=code, group=group, grid='Class', teaches=code != 'AFR'))

    def test_other_class_shares_a_slot_with_a_lesson_taken_by_someone_else(self):
        schedule = copy.deepcopy(self.store.snapshot().timetable['schedule'])
        schedule['A'][0][0].update(class_code='AFR', other_code='NST')
        duties = {'A': [{'tea_break': {'name': 'Tuck shop'}}, {}, {}, {}, {}], 'B': [{} for _ in range(5)]}
        self.store.change('timetables', dict(revision=0, schedule=schedule, duties={}, term_duties={'2': duties}, class_group='7A'))
        planner = self.store.snapshot()
        self.assertEqual([x['code'] for x in planner.template('A', 0, 'teacher') if x['kind'] == 'lesson'], ['NST'])
        self.assertEqual([x['code'] for x in planner.template('A', 0, 'class') if x['kind'] == 'lesson'], ['AFR'])
        self.assertEqual([d['name'] for d in planner.duties_for('A', 0, 2)], ['Tuck shop'])
        self.assertEqual(planner.duties_for('A', 0, 1), [])


if __name__ == '__main__':
    unittest.main()
