import base64, json, os, sys, tempfile, unittest, urllib.request
from pathlib import Path
from unittest import mock
APP = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(APP / 'planner'))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_planner import Server  # noqa: E402
import integration  # noqa: E402

PNG = (APP / 'planner/web/app-icon.png').read_bytes()


class SchoolNameAndBadge(unittest.TestCase):
    def start(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        server = Server(folder.name)
        self.addCleanup(server.stop)
        return server

    def badge(self, s):
        request = urllib.request.Request(s.base + '/school-badge', headers=s.headers)
        try:
            with urllib.request.urlopen(request, timeout=10) as r:
                return r.status, r.headers['Content-Type'], r.read()
        except urllib.error.HTTPError as error:
            with error:
                return error.code, '', b''

    def test_name_badge_and_backup(self):
        s = self.start()
        self.assertEqual(s.call('/api/workspace')['school'], 'Wartburg Kirchdorf School')
        s.call('/api/change/onboard', {'teacher': 'Test Teacher', 'school': '  Hill   Primary '})
        self.assertEqual(s.call('/api/state')['school'], 'Hill Primary')
        self.assertEqual(self.badge(s)[0], 404)
        result = s.call('/api/change/school', {'name': 'Hill Primary', 'badge': 'data:image/png;base64,' + base64.b64encode(PNG).decode()})
        self.assertTrue(result['badge'])
        self.assertEqual(s.call('/api/state')['badge'], result['badge'])
        self.assertEqual(self.badge(s), (200, 'image/png', PNG))
        # Drawings (which can carry scripts) and other files are refused.
        svg = base64.b64encode(b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>').decode()
        s.call('/api/change/school', {'name': 'Hill Primary', 'badge': svg}, expect=400)
        s.call('/api/change/school', {'name': ''}, expect=400)
        # A backup carries the school details to a new computer.
        backup = s.call('/exports/workspace')
        other = self.start()
        other.call('/api/change/restore-workspace', {'backup': backup, 'teacher': 'Test Teacher'})
        self.assertEqual(other.call('/api/state')['school'], 'Hill Primary')
        self.assertEqual(self.badge(other)[2], PNG)
        s.call('/api/change/school', {'name': 'Hill Primary', 'badge': None})
        self.assertEqual(self.badge(s)[0], 404)
        self.assertEqual(s.call('/api/state')['badge'], '')


class TaskbarMatch(unittest.TestCase):
    def test_window_names(self):
        address = integration.app_address('http://127.0.0.1:8876/open/abc-DEF_123')
        self.assertEqual(address, 'http://127.0.0.1:8876/open?key=abc-DEF_123')
        with tempfile.TemporaryDirectory() as home:
            config = Path(home) / 'google-chrome'
            config.mkdir()
            with mock.patch.dict(os.environ, {'XDG_CONFIG_HOME': home, 'XDG_SESSION_TYPE': 'x11', 'WAYLAND_DISPLAY': ''}):
                self.assertEqual(integration.window_class(address, '/usr/bin/google-chrome'), '127.0.0.1__open')
            with mock.patch.dict(os.environ, {'XDG_CONFIG_HOME': home, 'XDG_SESSION_TYPE': 'wayland'}):
                self.assertEqual(integration.window_class(address, '/usr/bin/google-chrome'), 'chrome-127.0.0.1__open-Default')
                (config / 'Local State').write_text(json.dumps({'profile': {'last_used': 'Profile 1'}}))
                self.assertEqual(integration.window_class(address, '/usr/bin/google-chrome'), 'chrome-127.0.0.1__open-Profile_1')

    def test_menu_entry_is_kept_in_step(self):
        with tempfile.TemporaryDirectory() as home:
            entry = Path(home) / 'applications' / integration.ENTRY_NAME
            entry.parent.mkdir()
            entry.write_text('[Desktop Entry]\nName=WKS Staff Planner\nStartupWMClass=old\n')
            with mock.patch.dict(os.environ, {'XDG_DATA_HOME': home, 'XDG_CONFIG_HOME': home, 'XDG_SESSION_TYPE': 'wayland'}):
                self.assertTrue(integration.refresh('http://127.0.0.1:8876/open?key=x', '/usr/bin/google-chrome'))
                self.assertFalse(integration.refresh('http://127.0.0.1:8876/open?key=x', '/usr/bin/google-chrome'))
            text = entry.read_text()
            self.assertIn('StartupWMClass=chrome-127.0.0.1__open-Default', text)
            self.assertNotIn('StartupWMClass=old', text)

    def test_stable_open_address_signs_in(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        s = Server(folder.name)
        self.addCleanup(s.stop)
        token = s.headers['Cookie'].split('=', 1)[1]
        opener = urllib.request.build_opener(type('NoRedirect', (urllib.request.HTTPRedirectHandler,), {'redirect_request': lambda *a: None}))
        for path, status in ((f'/open?key={token}', 303), ('/open?key=wrong', 403)):
            try:
                response = opener.open(urllib.request.Request(s.base + path), timeout=10)
                code = response.status
            except urllib.error.HTTPError as error:
                code = error.code
                error.close()
            self.assertEqual(code, status, path)


if __name__ == '__main__':
    unittest.main()
