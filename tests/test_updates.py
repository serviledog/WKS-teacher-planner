import hashlib, io, json, os, sys, tempfile, time, unittest, zipfile
from pathlib import Path
from unittest import mock
APP = Path(__file__).resolve().parent.parent / 'planner'
sys.path.insert(0, str(APP))
import updates


class Response(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


def release(tag, files, digest=True):
    assets = [dict(name=name, size=len(data), browser_download_url='https://example.invalid/' + name,
                   **({'digest': 'sha256:' + hashlib.sha256(data).hexdigest()} if digest else {})) for name, data in files.items()]
    return dict(tag_name=tag, body='Fixes', published_at='2026-12-20T08:00:00Z', assets=assets)


def server(rel, files):
    def fake_open(url, accept='', timeout=0):
        if url == updates.LATEST:
            return Response(json.dumps(rel).encode())
        return Response(files[url.rsplit('/', 1)[1]])
    return fake_open


class Versions(unittest.TestCase):
    def test_compare(self):
        self.assertTrue(updates.is_newer('v2026.12.11', '2026.12.10'))
        self.assertTrue(updates.is_newer('v2026.12.10.2', '2026.12.10'))
        self.assertTrue(updates.is_newer('2027.1.5', '2026.12.10'))
        self.assertFalse(updates.is_newer('v2026.12.10', '2026.12.10'))
        self.assertFalse(updates.is_newer('v2026.12.9', '2026.12.10'))
        self.assertFalse(updates.is_newer('latest', '2026.12.10'))


@unittest.skipIf(os.name == 'nt', 'Linux AppImage update')
class LinuxUpdate(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.appimage = self.folder / 'WKS-Staff-Planner-x86_64.AppImage'
        self.appimage.write_bytes(b'\x7fELF old')
        self.new = b'\x7fELF new version'
        patches = [mock.patch.dict(os.environ, {'APPIMAGE': str(self.appimage)}),
                   mock.patch.object(updates, 'menu_copy', return_value=self.folder / 'menu.AppImage'),
                   mock.patch.object(updates, 'VERSION', '2026.12.10')]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        updates._job.clear()
        updates._job['stage'] = 'idle'

    def wait(self):
        for _ in range(200):
            if updates.status()['stage'] not in ('downloading', 'installing'):
                return updates.status()
            time.sleep(.02)
        self.fail('update did not finish')

    def test_check_and_install(self):
        files = {updates.LINUX_ASSET: self.new}
        rel = release('v2026.12.20', files)
        (self.folder / 'menu.AppImage').write_bytes(b'\x7fELF menu')
        with mock.patch.object(updates, '_open', server(rel, files)):
            info = updates.check()
            self.assertTrue(info['newer'] and info['can_install'])
            self.assertEqual(info['latest'], '2026.12.20')
            updates.start()
            job = self.wait()
        self.assertEqual(job['stage'], 'ready', job)
        self.assertEqual(self.appimage.read_bytes(), self.new)
        self.assertTrue(os.access(self.appimage, os.X_OK))
        self.assertEqual((self.folder / (self.appimage.name + '.before-update')).read_bytes(), b'\x7fELF old')
        self.assertEqual((self.folder / 'menu.AppImage').read_bytes(), self.new)
        self.assertEqual((self.folder / 'menu.AppImage.before-update').read_bytes(), b'\x7fELF menu')
        self.assertEqual(sorted(p.name for p in self.folder.iterdir() if p.name.startswith('.wks-update')), [])

    def test_damaged_download_changes_nothing(self):
        files = {updates.LINUX_ASSET: self.new}
        rel = release('v2026.12.20', files)
        with mock.patch.object(updates, '_open', server(rel, {updates.LINUX_ASSET: b'\x7fELF tampered'})):
            updates.start()
            job = self.wait()
        self.assertEqual(job['stage'], 'error')
        self.assertIn('damaged', job['error'])
        self.assertEqual(self.appimage.read_bytes(), b'\x7fELF old')

    def test_checksum_file_when_no_digest(self):
        files = {updates.LINUX_ASSET: self.new}
        sums = f'{hashlib.sha256(self.new).hexdigest()}  {updates.LINUX_ASSET}\n'.encode()
        rel = release('v2026.12.20', {**files, updates.SUMS: sums}, digest=False)
        with mock.patch.object(updates, '_open', server(rel, {**files, updates.SUMS: sums})):
            updates.start()
            self.assertEqual(self.wait()['stage'], 'ready')

    def test_not_newer(self):
        files = {updates.LINUX_ASSET: self.new}
        with mock.patch.object(updates, '_open', server(release('v2026.12.10', files), files)):
            self.assertFalse(updates.check()['newer'])
            updates.start()
            self.assertIn('latest version', self.wait()['error'])

    def test_not_an_appimage(self):
        with mock.patch.dict(os.environ, {'APPIMAGE': ''}):
            place, reason = updates.target()
            self.assertIsNone(place)
            self.assertIn('Download the new version', reason)
            with self.assertRaises(ValueError):
                updates.start()


class WindowsUnpack(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name) / 'WKS Staff Planner'
        self.folder.mkdir()

    def zipped(self, entries):
        path = self.folder.parent / 'download.zip'
        with zipfile.ZipFile(path, 'w') as z:
            for name, data in entries.items():
                z.writestr(name, data)
        return path

    def test_unpacks_beside_the_running_folder(self):
        path = self.zipped({'WKS Staff Planner/WKS Staff Planner.exe': 'MZ', 'WKS Staff Planner/planner/desktop.py': '#',
                            'WKS Staff Planner/python/python.exe': 'MZ'})
        updates.install_windows(path, self.folder)
        new = self.folder.parent / 'WKS Staff Planner (update)'
        self.assertTrue((new / 'planner' / 'desktop.py').is_file())
        self.assertEqual(sorted(p.name for p in self.folder.parent.iterdir()),
                         ['WKS Staff Planner', 'WKS Staff Planner (update)', 'download.zip'])

    def test_refuses_other_zips(self):
        with self.assertRaises(ValueError):
            updates.install_windows(self.zipped({'something/readme.txt': 'x'}), self.folder)
        self.assertFalse((self.folder.parent / 'WKS Staff Planner (update)').exists())

    def test_helper_swaps_and_reopens(self):
        script = updates.windows_helper(Path('C:/Users/T 100%/Programs/WKS Staff Planner'))
        self.assertIn('(before update)', script)
        self.assertIn('100%%', script)
        self.assertIn('start ""', script)
        self.assertLess(script.index(':swap'), script.index(':open'))


if __name__ == '__main__':
    unittest.main()
