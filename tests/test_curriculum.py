import hashlib, json, sys, tempfile, unittest
from pathlib import Path
APP = Path(__file__).resolve().parent.parent / 'planner'
sys.path.insert(0, str(APP))
import curriculum, frameworks  # noqa: E402
frameworks.DATA = Path(__file__).resolve().parent / 'fixtures' / 'caps.json'  # the app downloads these; tests use a copy
frameworks.data.cache_clear()


class CurriculumLibrary(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        old_folder, old_get = curriculum.FOLDER, curriculum._get
        curriculum.configure(folder.name)
        self.addCleanup(setattr, curriculum, 'FOLDER', old_folder)
        self.addCleanup(setattr, curriculum, '_get', old_get)
        self.addCleanup(frameworks.data.cache_clear)
        curriculum._LAST.update(tried=0.0, ok=False)
        unit = dict(frameworks.unit('7-MAT'))
        unit.update(revision=2, subject='Mathematics (newer)')
        self.unit = json.dumps(unit).encode()
        self.files = {'units/7-MAT.json': self.unit}
        self.files['index.json'] = json.dumps({'kind': 'wks-curriculum', 'version': 1, 'units': [
            {'id': '7-MAT', 'grade': 7, 'phase': 'SP', 'subject': 'Mathematics', 'codes': ['G7-MAT'], 'revision': 2,
             'path': 'units/7-MAT.json', 'sha256': hashlib.sha256(self.unit).hexdigest()}]}).encode()

        def fake(path, limit):
            if path not in self.files:
                raise ValueError(curriculum.OFFLINE)
            return self.files[path]
        curriculum._get = fake

    def test_download_is_checked_kept_and_used(self):
        self.assertEqual(curriculum.offer()['units'][0]['status'], 'new')
        self.assertEqual(curriculum.download(['7-MAT']), {'downloaded': ['7-MAT']})
        self.assertEqual(curriculum.offer()['units'][0]['status'], 'installed')
        self.assertEqual(frameworks.unit('7-MAT')['subject'], 'Mathematics (newer)')

    def test_a_changed_file_is_refused(self):
        self.files['units/7-MAT.json'] = self.unit + b' '
        with self.assertRaises(ValueError):
            curriculum.download(['7-MAT'])
        self.assertEqual(curriculum.installed(), {})

    def test_adding_a_class_downloads_its_grade_and_works_offline(self):
        self.assertEqual(curriculum.ensure('7'), ['7-MAT'])
        self.assertEqual(curriculum.ensure('7'), [])
        self.files.clear()
        curriculum._LAST.update(tried=0.0, ok=False)
        self.assertEqual(curriculum.ensure('6'), [])  # offline: the cached index is used, nothing to fetch
        self.assertIn('7-MAT', curriculum.installed())


if __name__ == '__main__':
    unittest.main()


class LibraryTemplates(unittest.TestCase):
    def test_template_follows_the_atp(self):
        import io, zipfile, library_templates
        unit = frameworks.unit('7-MAT')
        doc = library_templates.skeleton(unit)
        self.assertEqual((doc['subject_template'], doc['grade'], doc['lessons']), ('MAT', '7', []))
        self.assertEqual([m['title'] for m in doc['modules']], [t['title'][:140] for t in sorted(unit['topics'], key=lambda t: t['term'])])
        self.assertTrue(all(r['module_id'] in {m['id'] for m in doc['modules']} for r in doc['requirements']))
        names = zipfile.ZipFile(io.BytesIO(library_templates.download(['7-MAT']))).namelist()
        self.assertIn('Lesson library templates/Grade 7 Mathematics/Lesson library template.json', names)
        self.assertIn('Lesson library templates/Library checker/check_library.py', names)
        with self.assertRaises(ValueError):
            library_templates.download([])
