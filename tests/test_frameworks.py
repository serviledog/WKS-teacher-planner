import json, sys, tempfile, unittest
from pathlib import Path
APP = Path(__file__).resolve().parent.parent / 'planner'
sys.path.insert(0, str(APP))
import frameworks
import school
from dataset_io import import_dataset
from planner import Store


class CapsFrameworks(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.store = Store(Path(folder.name) / 'p.sqlite3', json.loads((APP / 'seed.json').read_text()))
        self.store.initialize()

    def add(self, name, teaches=()):
        self.store.change('add-class', {'name': name, 'teaches': list(teaches)})

    def test_every_framework_passes_the_import_checks(self):
        for grade in range(1, 10):
            self.add(f'{grade}A')
        units = frameworks.catalogue()
        self.assertEqual(len(units), 56)
        for item in units:
            for kind, dataset in (('atp', 'atp'), ('poa', 'assessments')):
                with self.subTest(framework=item['id'], kind=kind):
                    blob, name = frameworks.workbook(item['id'], kind)
                    self.assertTrue(name.endswith('.xlsx'))
                    review = import_dataset(self.store, dataset, blob)
                    self.assertEqual(review['errors'], [])
                    expected = frameworks.unit(item['id'])['topics' if kind == 'atp' else 'tasks']
                    self.assertEqual(len(review['changes']), len(expected))
                    self.assertTrue(all(row['detail'].startswith(f"{item['grade']}A-") for row in review['changes']))

    def test_codes_follow_the_classes_of_that_grade(self):
        self.add('7A', ['MAT'])
        self.add('7B')
        self.add('6A')
        subjects = self.store.snapshot().subjects
        self.assertEqual(school.framework_targets(subjects, 'G7-MAT'), ['7A-MAT'])
        self.assertEqual(school.framework_targets(subjects, 'G7-SS'), ['7A-SS', '7B-SS'])
        self.assertEqual(school.framework_targets(subjects, 'G6-PSW'), ['6A-PSW'])
        self.assertEqual(school.framework_targets(subjects, 'G9-MAT'), [])
        self.assertIsNone(school.framework_targets(subjects, '7A-MAT'))
        blob, _ = frameworks.workbook('7-SS', 'atp')
        review = import_dataset(self.store, 'atp', blob)
        self.assertEqual(review['errors'], [])
        self.assertIn('5 · 7B', [row['row'] for row in review['changes']])

    def test_a_grade_without_a_class_gets_a_plain_message(self):
        self.add('7A')
        blob, _ = frameworks.workbook('9-MAT', 'poa')
        review = import_dataset(self.store, 'assessments', blob)
        self.assertEqual(len(review['errors']), 1)
        self.assertIn('Add a Grade 9 class', review['errors'][0])

    def test_imported_rows_can_be_applied(self):
        self.add('7A')
        blob, _ = frameworks.workbook('7-MAT', 'poa')
        preview = import_dataset(self.store, 'assessments', blob)
        decisions = {str(row['row']): row['default'] for row in preview['changes']}
        result = import_dataset(self.store, 'assessments', blob, preview['receipt'], decisions)
        self.assertEqual(result['errors'], [])
        saved = [task for task in self.store.snapshot().data['assessments'].values() if task['code'] == '7A-MAT']
        self.assertEqual(len(saved), len(frameworks.unit('7-MAT')['tasks']))
        self.assertTrue(all(task['status'] == 'Draft' for task in saved))


if __name__ == '__main__':
    unittest.main()
