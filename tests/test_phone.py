import json, sys, tempfile, unittest, urllib.error, urllib.request
from http.cookiejar import CookieJar
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'planner'))
from test_planner import Server  # noqa: E402
import phone, qr  # noqa: E402


class PhoneLink(unittest.TestCase):
    def test_qr_has_its_three_finder_patterns(self):
        m = qr.matrix('http://192.168.1.23:8766/open?key=' + 'k' * 43)
        size = len(m)
        self.assertEqual(size, 37)  # version 5
        for x, y in ((0, 0), (size - 7, 0), (0, size - 7)):
            self.assertTrue(all(m[y][x + i] and m[y + 6][x + i] and m[y + i][x] and m[y + i][x + 6] for i in range(7)))
            self.assertTrue(all(m[y + 2 + i][x + 2 + j] for i in range(3) for j in range(3)))

    def test_only_an_ip_address_and_this_port_are_accepted(self):
        self.assertTrue(phone.ip_host('192.168.1.23:8766', 8766))
        self.assertFalse(phone.ip_host('192.168.1.23:8765', 8766))
        self.assertFalse(phone.ip_host('evil.example:8766', 8766))

    def test_a_phone_reads_plans_but_nothing_else(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        s = Server(folder.name)
        self.addCleanup(s.stop)
        s.call('/api/change/onboard', {'teacher': 'Test Teacher', 'group': '7A'})
        status = s.call('/api/change/phone', {'enabled': True})
        if not status['enabled'] or not status['link']:
            self.skipTest('No network address to share on here: ' + status['error'])
        # Reach the phone server through this computer's own address.
        base = status['address']
        jar = CookieJar()
        browser = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))

        def get(path):
            try:
                with browser.open(base + path, timeout=10) as r:
                    return r.status
            except urllib.error.HTTPError as error:
                return error.code
        self.assertEqual(get('/api/state'), 403)              # not signed in
        self.assertEqual(get('/'), 200)                       # friendly page, no data
        self.assertEqual(get('/open?key=wrong'), 403)
        self.assertEqual(get(status['link'][len(base):]), 200)  # signs in and lands on the page
        self.assertEqual(get('/api/state'), 200)
        self.assertEqual(get('/api/week?date=2027-02-02'), 200)
        for path in ('/api/register', '/api/phone', '/exports/workspace', '/api/history'):
            self.assertEqual(get(path), 403, path)
        request = urllib.request.Request(base + '/api/change/phone', json.dumps({'enabled': False}).encode(),
                                         {'Content-Type': 'application/json', 'Origin': base})
        with self.assertRaises(urllib.error.HTTPError) as refused:
            browser.open(request, timeout=10)
        self.assertEqual(refused.exception.code, 403)
        # Signing every phone out: the old link no longer works.
        renewed = s.call('/api/change/phone', {'new_key': True})
        self.assertNotEqual(renewed['link'], status['link'])
        jar.clear()
        self.assertEqual(get(status['link'][len(base):]), 403)
        s.call('/api/change/phone', {'enabled': False})
        self.assertFalse(s.call('/api/phone')['enabled'])


if __name__ == '__main__':
    unittest.main()


class AddressTests(unittest.TestCase):
    def test_addresses_are_private_ipv4_without_duplicates(self):
        found = phone.local_addresses()
        self.assertEqual(len(found), len(set(found)))
        for address in found:
            self.assertTrue(phone.ipaddress.ip_address(address).is_private)
            self.assertFalse(address.startswith('127.'))
