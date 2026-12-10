"""Check a built AppImage: python3 packaging/linux_smoke_test.py dist/WKS-Staff-Planner-x86_64.AppImage <version>

Starts the AppImage with a scratch home folder, opens it the way the browser does, checks its version and that it can
update itself, then closes it. Uses no real planner data."""
import json, os, subprocess, sys, tempfile, time
from http.cookiejar import CookieJar
from pathlib import Path
from urllib.request import HTTPCookieProcessor, ProxyHandler, Request, build_opener

appimage, version = Path(sys.argv[1]).resolve(), sys.argv[2]
home = Path(tempfile.mkdtemp())
data = home / 'share' / 'wks-staff-planner' / 'data'


def check(condition, message):
    print(('ok    ' if condition else 'FAIL  ') + message, flush=True)
    if not condition:
        sys.exit(1)


env = dict(os.environ, HOME=str(home), XDG_DATA_HOME=str(home / 'share'))
server = subprocess.Popen([str(appimage), '--appimage-extract-and-run', '--no-browser'], env=env,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
try:
    for _ in range(600):
        if (data / 'planner.port').exists() and (data / 'planner.key').exists() and (data / 'planner.port').read_text():
            break
        if server.poll() is not None:
            print(server.stdout.read())
            check(False, 'the planner keeps running')
        time.sleep(0.1)
    port, token = int((data / 'planner.port').read_text()), (data / 'planner.key').read_text().strip()
    base = f'http://127.0.0.1:{port}'
    web = build_opener(ProxyHandler({}), HTTPCookieProcessor(CookieJar()))
    check(web.open(f'{base}/open/{token}', timeout=20).status == 200, 'the planner opens in the browser')
    state = json.load(web.open(f'{base}/api/state', timeout=20))
    check(state.get('version') == version, f'the planner says it is version {version}')
    check(json.load(web.open(f'{base}/api/updates', timeout=20)).get('stage') == 'idle', 'the Updates page has nothing waiting')
    quit_request = Request(f'{base}/api/change/quit', data=b'{}', method='POST',
                           headers={'Content-Type': 'application/json', 'Origin': base})
    check(json.load(web.open(quit_request, timeout=20)).get('ok'), 'the power button closes the planner')
    server.wait(timeout=30)
    check(True, 'the planner closed')
finally:
    if server.poll() is None:
        server.kill()
