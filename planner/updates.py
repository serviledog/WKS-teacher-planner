"""Settings → Updates: check the repository's Releases page for a newer planner and install it.

A release (made by .github/workflows/release.yml) is named v<VERSION> and carries the Linux AppImage, the Windows ZIP
and SHA256SUMS.txt. Every download is checked against its SHA-256 before anything is replaced.

Linux: the running AppImage ($APPIMAGE) is replaced, and so is the applications-menu copy when that is another file.
The copy it replaces is kept next to it as "<name>.before-update".
Windows: the new folder is unpacked next to the running one. After the planner closes, a short helper renames the
running folder to "<folder> (before update)", puts the new one in its place and starts it again.
Planner data is in the user's own data folder (desktop.data_folder) and is never touched here."""
import hashlib
import json
import os
import re
import shutil
import ssl
import subprocess
import sys
import tempfile
import threading
import zipfile
from contextlib import suppress
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from version import REPOSITORY, VERSION

LATEST = f'https://api.github.com/repos/{REPOSITORY}/releases/latest'
LINUX_ASSET = 'WKS-Staff-Planner-x86_64.AppImage'
WINDOWS_ASSET = 'WKS-Staff-Planner-Windows.zip'
SUMS = 'SHA256SUMS.txt'
EXE = 'WKS Staff Planner.exe'
ROOT = Path(__file__).resolve().parent
CA_FILES = ('/etc/ssl/certs/ca-certificates.crt', '/etc/pki/tls/certs/ca-bundle.crt',
            '/etc/ssl/ca-bundle.pem', '/etc/ssl/cert.pem')
OFFLINE = 'The planner could not reach GitHub. Check that this computer is connected to the internet, then try again.'

_lock = threading.Lock()
_job = {'stage': 'idle'}


def parse(version):
    """'v2026.12.10' → (2026, 12, 10); None when it is not a version number."""
    match = re.fullmatch(r'v?(\d+(?:\.\d+)*)', str(version or '').strip())
    return tuple(int(part) for part in match.group(1).split('.')) if match else None


def is_newer(latest, current=VERSION):
    a, b = parse(latest), parse(current)
    return bool(a and b and a > b)


def asset_name():
    return WINDOWS_ASSET if os.name == 'nt' else LINUX_ASSET


def _context():
    context = ssl.create_default_context()
    if os.name != 'nt':
        # A bundled Python may not know where this Linux keeps its certificates.
        for path in CA_FILES:
            if os.path.isfile(path):
                with suppress(ssl.SSLError, OSError):
                    context.load_verify_locations(path)
                break
    return context


def _open(url, accept='application/octet-stream', timeout=30):
    request = Request(url, headers={'User-Agent': 'WKS-Staff-Planner/' + VERSION, 'Accept': accept})
    try:
        return urlopen(request, timeout=timeout, context=_context())
    except HTTPError as error:
        if error.code == 404:
            raise ValueError('No new version has been published yet.') from error
        if error.code in (403, 429):
            raise ValueError('GitHub is busy right now. Try again in an hour.') from error
        raise ValueError(OFFLINE) from error
    except (URLError, OSError) as error:
        raise ValueError(OFFLINE) from error


def latest_release():
    with _open(LATEST, 'application/vnd.github+json') as response:
        release = json.load(response)
    if not isinstance(release, dict) or not parse(release.get('tag_name')):
        raise ValueError('No new version has been published yet.')
    return release


def target():
    """(what an update replaces, why it cannot) for this copy of the planner."""
    if os.name == 'nt':
        folder = ROOT.parent
        if not (folder / EXE).is_file() or not (folder / 'python').is_dir():
            return None, 'This copy of the planner cannot update itself. Download the new version from the website below.'
        if not os.access(folder.parent, os.W_OK):
            return None, 'Windows does not allow changes to the folder this planner is in. Download the new version from the website below.'
        return folder, ''
    appimage = Path(os.environ.get('APPIMAGE', ''))
    if not os.environ.get('APPIMAGE') or not appimage.is_file():
        return None, 'This copy of the planner cannot update itself. Download the new version from the website below.'
    if not os.access(appimage.parent, os.W_OK):
        return None, 'You may not change the folder this planner is in. Download the new version from the website below.'
    return appimage, ''


def check():
    release = latest_release()
    asset = next((a for a in release.get('assets', []) if a.get('name') == asset_name()), None)
    place, reason = target()
    latest = release['tag_name'].lstrip('v')
    return {'current': VERSION, 'latest': latest, 'newer': is_newer(latest), 'notes': str(release.get('body') or '')[:4000],
            'date': str(release.get('published_at') or '')[:10], 'size': asset.get('size') if asset else None,
            'available': bool(asset), 'can_install': bool(asset and place), 'reason': reason if asset else
            'This version has no download for this computer yet.', 'page': f'https://github.com/{REPOSITORY}/releases/latest'}


def _expected_sha(release, asset):
    digest = str(asset.get('digest') or '')
    if digest.startswith('sha256:') and re.fullmatch(r'[0-9a-f]{64}', digest[7:]):
        return digest[7:]
    sums = next((a for a in release.get('assets', []) if a.get('name') == SUMS), None)
    if sums:
        with _open(sums['browser_download_url']) as response:
            for line in response.read(200_000).decode('utf-8', 'replace').splitlines():
                parts = line.split()
                if len(parts) == 2 and parts[1].lstrip('*') == asset['name'] and re.fullmatch(r'[0-9a-fA-F]{64}', parts[0]):
                    return parts[0].lower()
    raise ValueError('This version could not be checked, so it was not installed. Try again later.')


def _update(**values):
    with _lock:
        _job.update(values)


def status():
    with _lock:
        return dict(_job)


def start():
    """Download and install the latest release in the background; follow it with status()."""
    place, reason = target()
    if not place:
        raise ValueError(reason)
    with _lock:
        if _job.get('stage') in ('downloading', 'installing'):
            raise ValueError('The update is already being installed.')
        _job.clear()
        _job.update(stage='downloading', done=0, total=0)
    threading.Thread(target=_run, args=(place,), daemon=True).start()
    return status()


def _download(url, destination, expected, size):
    digest = hashlib.sha256()
    _update(total=size or 0)
    with _open(url, timeout=60) as response, open(destination, 'wb') as out:
        done = 0
        while chunk := response.read(256 * 1024):
            out.write(chunk)
            digest.update(chunk)
            done += len(chunk)
            _update(done=done)
    if digest.hexdigest() != expected:
        raise ValueError('The download was damaged, so nothing was changed. Try again.')


def _run(place):
    temporary = None
    try:
        release = latest_release()
        latest = release['tag_name'].lstrip('v')
        if not is_newer(latest):
            raise ValueError('You already have the latest version.')
        asset = next((a for a in release.get('assets', []) if a.get('name') == asset_name()), None)
        if not asset:
            raise ValueError('This version has no download for this computer yet.')
        expected = _expected_sha(release, asset)
        handle, name = tempfile.mkstemp(prefix='.wks-update-', dir=place.parent)
        os.close(handle)
        temporary = Path(name)
        _download(asset['browser_download_url'], temporary, expected, asset.get('size'))
        _update(stage='installing')
        if os.name == 'nt':
            install_windows(temporary, place)
        else:
            install_appimage(temporary, place)
        _update(stage='ready', version=latest)
    except ValueError as error:
        _update(stage='error', error=str(error))
    except Exception:  # noqa: BLE001 - the teacher sees a plain message; nothing was replaced yet in most cases
        import traceback
        traceback.print_exc()
        _update(stage='error', error='The update could not be installed. Your planner was not changed. Try again later.')
    finally:
        if temporary:
            with suppress(OSError):
                temporary.unlink()


def _replace_file(new, destination):
    """Put a copy of new at destination, keeping the old file as '<name>.before-update'."""
    shutil.copy2(destination, destination.with_name(destination.name + '.before-update'))
    handle, name = tempfile.mkstemp(prefix='.wks-update-', dir=destination.parent)
    os.close(handle)
    part = Path(name)
    try:
        shutil.copyfile(new, part)
        part.chmod(0o755)
        os.replace(part, destination)
    finally:
        with suppress(FileNotFoundError):
            part.unlink()


def menu_copy():
    return Path.home() / 'Applications' / 'WKS-Staff-Planner.AppImage'


def install_appimage(download, appimage):
    with open(download, 'rb') as f:
        head = f.read(16)
    if head[:4] != b'\x7fELF':
        raise ValueError('The download is not a planner for Linux, so nothing was changed.')
    _replace_file(download, appimage)
    menu = menu_copy()
    if menu.is_file() and menu.resolve() != appimage.resolve():
        _replace_file(download, menu)


def staged(folder):
    return folder.with_name(folder.name + ' (update)')


def backup(folder):
    return folder.with_name(folder.name + ' (before update)')


def install_windows(download, folder):
    """Unpack the new folder next to the running one; restart() swaps them once the planner has closed."""
    new = staged(folder)
    if new.exists():
        shutil.rmtree(new)
    unpack = Path(tempfile.mkdtemp(prefix='.wks-update-', dir=folder.parent))
    try:
        with zipfile.ZipFile(download) as archive:
            for member in archive.namelist():
                path = (unpack / member).resolve()
                if unpack.resolve() not in path.parents and path != unpack.resolve():
                    raise ValueError('The download is not a planner for Windows, so nothing was changed.')
            archive.extractall(unpack)
        inner = [p for p in unpack.iterdir() if p.is_dir()]
        if len(inner) != 1 or not (inner[0] / EXE).is_file() or not (inner[0] / 'planner' / 'desktop.py').is_file():
            raise ValueError('The download is not a planner for Windows, so nothing was changed.')
        inner[0].rename(new)
    finally:
        shutil.rmtree(unpack, ignore_errors=True)


def windows_helper(folder):
    """A small batch file that swaps the folders once the planner has closed, then opens the new one."""
    def q(path):
        return '"' + str(path).replace('%', '%%') + '"'
    current, new, old = folder, staged(folder), backup(folder)
    return '\r\n'.join([
        '@echo off', 'chcp 65001 >nul', 'set tries=0',
        ':wait', 'ping -n 2 127.0.0.1 >nul',
        f'move {q(current)} {q(old)} >nul 2>&1', 'if not errorlevel 1 goto swap',
        'set /a tries+=1', 'if %tries% lss 60 goto wait', 'goto open',
        ':swap', f'move {q(new)} {q(current)} >nul 2>&1', f'if errorlevel 1 move {q(old)} {q(current)} >nul 2>&1',
        ':open', f'start "" {q(current / EXE)}', '(goto) 2>nul & del "%~f0"', ''])


def restart(server):
    """Close this planner and open the new version (called once status() says 'ready')."""
    if status().get('stage') != 'ready':
        raise ValueError('Install the update first.')
    place, reason = target()
    if not place:
        raise ValueError(reason)
    if os.name == 'nt':
        old = backup(place)
        if old.exists():
            shutil.rmtree(old, ignore_errors=True)
        handle, name = tempfile.mkstemp(prefix='wks-update-', suffix='.cmd')
        with os.fdopen(handle, 'w', encoding='utf-8', newline='') as f:
            f.write(windows_helper(place))
        subprocess.Popen([os.environ.get('ComSpec', 'cmd.exe'), '/c', name], cwd=tempfile.gettempdir(),
                         creationflags=subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True)
    else:
        env = {k: v for k, v in os.environ.items() if k not in ('APPIMAGE', 'APPDIR', 'ARGV0', 'OWD')}
        subprocess.Popen(['/bin/sh', '-c', 'sleep 2; exec "$0" --appimage-extract-and-run', str(place)], env=env,
                         start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    threading.Thread(target=server.shutdown, daemon=True).start()
    return {'ok': True}


if __name__ == '__main__':
    print(json.dumps(check(), indent=2))
    sys.exit(0)
