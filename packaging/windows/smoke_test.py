"""Check a built Windows folder: python smoke_test.py "<unzipped>/WKS Staff Planner"

Starts the planner with the bundled Python on a scratch database, opens it the way the browser does,
reads its state and an Excel download, converts a small PDF, checks that a second planner cannot take the same port, then
closes it. On Windows it also installs and uninstalls the folder quietly and checks the shortcuts.
Uses no real planner data."""
import base64, json, os, subprocess, sys, tempfile, time, socket
from pathlib import Path
from urllib.request import Request, build_opener, ProxyHandler, HTTPCookieProcessor
from http.cookiejar import CookieJar

folder = Path(sys.argv[1]).resolve()
windows = os.name == 'nt'
python = folder / 'python' / 'python.exe' if windows else Path(sys.executable)
scratch = Path(tempfile.mkdtemp())
db = scratch / 'planner.sqlite3'


def check(condition, message):
    print(('ok    ' if condition else 'FAIL  ') + message, flush=True)
    if not condition:
        sys.exit(1)


server = subprocess.Popen([str(python), '-E', '-s', '-B', str(folder / 'planner' / 'run.py'),
                           '--db', str(db), '--port', '0', '--no-browser'], cwd=folder,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
try:
    for _ in range(300):
        if db.with_suffix('.port').exists() and db.with_suffix('.key').exists() and db.with_suffix('.port').read_text():
            break
        if server.poll() is not None:
            print(server.stdout.read())
            check(False, 'the planner keeps running')
        time.sleep(0.1)
    port = int(db.with_suffix('.port').read_text())
    token = db.with_suffix('.key').read_text().strip()
    base = f'http://127.0.0.1:{port}'
    web = build_opener(ProxyHandler({}), HTTPCookieProcessor(CookieJar()))
    check(web.open(f'{base}/open/{token}', timeout=20).status == 200, 'the planner opens in the browser')
    state = json.load(web.open(f'{base}/api/state', timeout=20))
    check(state.get('windows') is windows, 'the planner knows it is on ' + ('Windows' if windows else 'Linux'))
    check(state.get('data_catalog'), 'the Excel workbooks are listed')
    sheet = web.open(f'{base}/exports/timetable.xlsx', timeout=20).read()
    check(sheet[:2] == b'PK', 'an Excel download is produced')
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tests'))
    from test_converter import text_pdf
    upload = json.dumps({'name': 'Test.pdf', 'data': base64.b64encode(text_pdf(['Fractions and decimals on page one'])).decode()})
    converted = json.load(web.open(Request(f'{base}/api/change/convert', data=upload.encode(), method='POST',
                                           headers={'Content-Type': 'application/json', 'Origin': base}), timeout=60))
    check(converted.get('pages') == 1 and converted.get('empty') == [], 'a PDF is converted to text (pypdf is included)')
    bundle = web.open(f'{base}/exports/conversions.zip?id={converted["id"]}', timeout=60).read()
    check(bundle[:2] == b'PK', 'the AI chat ZIP is produced')
    probe = subprocess.run([str(python), '-E', '-s', '-B', '-c',
                            'import sys,run\n'
                            'try:\n run.Server(("127.0.0.1",int(sys.argv[1])),run.Handler)\nexcept OSError as e:\n'
                            ' print("in use" if run.in_use(e) else "other error")\nelse:\n print("shared")',
                            str(port)], cwd=folder / 'planner', capture_output=True, text=True)
    check(probe.stdout.strip() == 'in use', 'a second planner cannot take the same port (' + probe.stdout.strip() + probe.stderr.strip()[-200:] + ')')
    if windows:
        where = subprocess.run([str(python), '-E', '-s', '-B', '-c', 'import desktop;print(desktop.data_folder());print(desktop.edge())'],
                               cwd=folder / 'planner', capture_output=True, text=True).stdout.split('\n')
        check('WKS Staff Planner' in where[0] and 'AppData' in where[0], 'plans are saved in the user folder: ' + where[0])
        print('      Edge: ' + where[1])
    request = Request(f'{base}/api/change/quit', data=b'{}', method='POST',
                      headers={'Content-Type': 'application/json', 'Origin': base})
    check(json.load(web.open(request, timeout=20)).get('ok'), 'the power button closes the planner')
    server.wait(timeout=30)
    check(server.returncode == 0, 'the planner closed cleanly')
finally:
    if server.poll() is None:
        server.kill()

if windows:
    exe = folder / 'WKS Staff Planner.exe'
    installed = Path(os.environ['LOCALAPPDATA']) / 'Programs' / 'WKS Staff Planner'
    start_menu = Path(os.environ['APPDATA']) / 'Microsoft/Windows/Start Menu/Programs/WKS Staff Planner.lnk'
    result = subprocess.run([str(exe), '--install', '--quiet'], timeout=300).returncode
    check(result == 0, f'Install finished (code {result})')
    check((installed / 'WKS Staff Planner.exe').is_file() and (installed / 'python/pythonw.exe').is_file()
          and (installed / 'planner/desktop.py').is_file(), 'the planner was copied to ' + str(installed))
    check(start_menu.is_file(), 'the Start menu shortcut exists')
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Microsoft\Windows\CurrentVersion\Uninstall\WKSStaffPlanner') as key:
        check('--uninstall' in winreg.QueryValueEx(key, 'UninstallString')[0], 'it is listed in Settings > Apps')
    result = subprocess.run([str(installed / 'WKS Staff Planner.exe'), '--uninstall', '--quiet'], timeout=120).returncode
    for _ in range(60):
        if not installed.exists():
            break
        time.sleep(0.5)
    check(not installed.exists() and not start_menu.exists(), 'Uninstall removed the program and the shortcut')

    # Settings > Updates: the new folder is unpacked beside the running one, then the helper swaps them and opens it.
    sys.path.insert(0, str(folder / 'planner'))
    import shutil, zipfile, updates
    place = scratch / 'swap' / 'WKS Staff Planner'
    place.mkdir(parents=True)
    (place / 'old.txt').write_text('old')
    shutil.copyfile(Path(os.environ['SystemRoot']) / 'System32' / 'whoami.exe', place / 'WKS Staff Planner.exe')
    download = scratch / 'swap' / 'download.zip'
    with zipfile.ZipFile(download, 'w') as z:
        z.write(place / 'WKS Staff Planner.exe', 'WKS Staff Planner/WKS Staff Planner.exe')
        z.writestr('WKS Staff Planner/planner/desktop.py', '# new')
    updates.install_windows(download, place)
    check((scratch / 'swap' / 'WKS Staff Planner (update)' / 'planner' / 'desktop.py').is_file(), 'an update is unpacked beside the planner')
    helper = scratch / 'swap-helper.cmd'
    helper.write_text(updates.windows_helper(place), encoding='utf-8', newline='')
    subprocess.run([os.environ.get('ComSpec', 'cmd.exe'), '/c', str(helper)], timeout=120)
    check((place / 'planner' / 'desktop.py').read_text() == '# new' and not (place / 'old.txt').exists(), 'the helper puts the new version in place')
    check((scratch / 'swap' / 'WKS Staff Planner (before update)' / 'old.txt').is_file(), 'the previous version is kept')
    check(not helper.exists(), 'the helper removes itself')
print('All checks passed.')
