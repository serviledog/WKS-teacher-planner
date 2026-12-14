import json, sqlite3, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_planner import Server  # noqa: E402


class HubSidebar(unittest.TestCase):
    """Since 14 Dec 2026 the sidebar shows hubs; the pages inside a hub are its tabs."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.s = Server(self.folder.name)
        self.s.call('/api/change/onboard', {'teacher': 'Test Teacher', 'group': '7A'})

    def tearDown(self):
        self.s.stop()

    def shown(self):
        return [t['key'] for t in self.s.call('/api/state')['navigation'] if t['visible']]

    def test_new_sidebar_shows_the_hubs(self):
        self.assertEqual(self.shown(), ['today', 'week', 'subject-planner', 'calendar', 'learners', 'reports', 'data', 'settings'])

    def test_saved_sidebar_is_kept_but_one_from_before_the_hubs_starts_again(self):
        tabs = [{'key': t['key'], 'visible': True} for t in self.s.call('/api/state')['navigation']]
        self.s.call('/api/change/navigation', {'tabs': tabs})
        self.assertIn('daily', self.shown())
        self.s.stop()
        with sqlite3.connect(self.folder.name + '/planner.sqlite3') as conn:
            record = json.loads(conn.execute("SELECT value FROM records WHERE collection='navigation' AND id='local'").fetchone()[0])
            self.assertEqual(record.pop('layout'), 2)
            conn.execute("UPDATE records SET value=? WHERE collection='navigation' AND id='local'", (json.dumps(record),))
        conn.close()
        self.s = Server(self.folder.name)
        self.assertNotIn('daily', self.shown())
        self.assertIn('today', self.shown())


if __name__ == '__main__':
    unittest.main()
