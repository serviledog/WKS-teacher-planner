import json, sys, tempfile, unittest
from pathlib import Path
APP = Path(__file__).resolve().parent.parent / 'planner'
sys.path.insert(0, str(APP))
import frameworks
frameworks.DATA = Path(__file__).resolve().parent / 'fixtures' / 'caps.json'
frameworks.data.cache_clear()
import data_manage, workspace
from planner import Store


class DataManagement(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.store = Store(self.folder / 'p.sqlite3', json.loads((APP / 'seed.json').read_text()))
        self.store.initialize()
        with workspace.closing(self.store.connect()) as c, c:
            c.execute('CREATE TABLE IF NOT EXISTS registers (name TEXT PRIMARY KEY,roster TEXT)')
        self.store.change('add-class', {'name': '7A', 'teaches': ['MAT']})

    def node(self, code, kind):
        for grade in data_manage.tree(self.store)['grades']:
            for subject in grade['subjects']:
                if subject['code'] == code:
                    return next(n for n in subject['nodes'] if n['kind'] == kind)

    def code(self):
        return next(c for c, a in self.store.snapshot().subjects.items() if a.get('teaches'))

    def test_add_hide_show_and_delete(self):
        code = self.code()
        self.assertEqual(self.node(code, 'atp')['count'], 0)
        self.assertGreater(self.node(code, 'atp')['available'], 0)
        data_manage.apply(self.store, {'add': [f'{code}:atp', f'{code}:poa']})
        saved = self.node(code, 'atp')['count']
        self.assertGreater(saved, 0)
        self.assertEqual(len([t for t in self.store.snapshot().public_state()['topics'] if t['code'] == code]), saved)
        data_manage.apply(self.store, {'hide': [f'{code}:atp']})
        self.assertTrue(self.node(code, 'atp')['hidden'])
        self.assertEqual([t for t in self.store.snapshot().public_state()['topics'] if t['code'] == code], [])
        self.assertEqual(self.node(code, 'atp')['count'], saved)
        data_manage.apply(self.store, {'show': [f'{code}:atp']})
        self.assertEqual(len([t for t in self.store.snapshot().public_state()['topics'] if t['code'] == code]), saved)
        data_manage.apply(self.store, {'delete': [f'{code}:atp']})
        self.assertEqual(self.node(code, 'atp')['count'], 0)
        self.assertGreater(self.node(code, 'poa')['count'], 0)
        data_manage.apply(self.store, {'add': [f'{code}:atp']})
        self.assertEqual(self.node(code, 'atp')['count'], saved)

    def test_automatic_backups_follow_the_retention_setting(self):
        class Server:
            pass
        server = Server()
        server.store = self.store
        self.assertEqual(workspace.auto_settings(server), {'keep': 5, 'days': 0})
        for n in range(4):
            (self.folder / f'Auto-2026010{n}-000000.wks.json').write_text('{}')
        workspace.save_auto_settings(server, {'keep': 2, 'days': 0})
        self.assertEqual(len(list(self.folder.glob('Auto-*'))), 2)
        with self.assertRaises(ValueError):
            workspace.save_auto_settings(server, {'keep': 99, 'days': 0})

    def test_backup_kinds_and_notes(self):
        import data_admin
        self.assertEqual([data_admin.backup_kind(n) for n in ('Auto-1.wks.json', 'Before-update-1.wks.json',
                          'Before-import-1.wks.json', 'Before-manage-1.wks.json', 'Manual-1.wks.json', 'Before-reset-1.wks.json')],
                         ['auto', 'update', 'import', 'manual', 'manual', 'manual'])
        workspace.note(self.folder, 'Before-import-1.wks.json', 'Importing a workbook')
        self.assertEqual(workspace.notes(self.folder)['Before-import-1.wks.json'], 'Importing a workbook')
        self.assertEqual(data_manage.describe({'delete': ['a:atp'], 'hide': []}), 'Data management: delete 1')


if __name__ == '__main__':
    unittest.main()
