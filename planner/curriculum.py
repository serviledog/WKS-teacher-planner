"""The curriculum library: CAPS ATP and POA units kept in a public GitHub repository and downloaded per grade and
subject when a teacher sets up their subjects. Downloaded units are kept in <data folder>/curriculum/ and used by
frameworks.py (offline too). Every download is checked against the SHA-256 listed in the library's index."""
import hashlib
import json
import re
import time
from contextlib import suppress
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from version import CURRICULUM, VERSION

BASE = f'https://raw.githubusercontent.com/{CURRICULUM}/main/'
MAX_INDEX = 2_000_000
MAX_UNIT = 5_000_000
SAFE_ID = re.compile(r'(R|1[0-2]|[1-9])-[A-Z0-9]{1,8}')
OFFLINE = 'The curriculum library could not be reached. Check the internet connection and try again.'
FOLDER = None
_LAST = {'tried': 0.0, 'ok': False}  # when the index was last fetched, so adding classes does not wait on it


def configure(data_folder):
    global FOLDER
    FOLDER = Path(data_folder) / 'curriculum'


def _get(path, limit):
    import updates  # the same certificate handling as the update check
    request = Request(BASE + path, headers={'User-Agent': 'WKS-Staff-Planner/' + VERSION, 'Accept': 'application/json'})
    try:
        with urlopen(request, timeout=15, context=updates._context()) as response:
            data = response.read(limit + 1)
    except HTTPError as error:
        raise ValueError('The curriculum library is not available yet.' if error.code == 404 else OFFLINE) from error
    except (URLError, OSError) as error:
        raise ValueError(OFFLINE) from error
    if len(data) > limit:
        raise ValueError('A file in the curriculum library is too large.')
    return data


def check_unit(unit):
    if not (isinstance(unit, dict) and isinstance(unit.get('id'), str) and SAFE_ID.fullmatch(unit['id'])
            and isinstance(unit.get('topics'), list) and isinstance(unit.get('tasks'), list)
            and isinstance(unit.get('codes'), dict) and isinstance(unit.get('subject'), str)):
        raise ValueError('A unit in the curriculum library could not be read.')
    return unit


def _check_index(index):
    if not (isinstance(index, dict) and index.get('kind') == 'wks-curriculum' and isinstance(index.get('units'), list)):
        raise ValueError('The curriculum library index could not be read.')
    for entry in index['units']:
        if not (isinstance(entry, dict) and isinstance(entry.get('id'), str) and SAFE_ID.fullmatch(entry['id'])
                and entry.get('path') == f"units/{entry['id']}.json" and re.fullmatch(r'[0-9a-f]{64}', str(entry.get('sha256')))):
            raise ValueError('The curriculum library index could not be read.')
    return index


def index(refresh=True):
    """The library's list of units: fetched when online (and kept), else the copy from the last time."""
    cached = FOLDER / 'index.json' if FOLDER else None
    if refresh:
        try:
            raw = _get('index.json', MAX_INDEX)
            found = _check_index(json.loads(raw))
            if cached:
                cached.parent.mkdir(parents=True, exist_ok=True)
                cached.write_bytes(raw)
            return found
        except (ValueError, UnicodeError) as exc:
            if not (cached and cached.is_file()):
                raise ValueError(str(exc) if str(exc) else OFFLINE) from exc
    if cached and cached.is_file():
        with suppress(ValueError, UnicodeError):
            return _check_index(json.loads(cached.read_bytes()))
    raise ValueError(OFFLINE)


def installed():
    """{unit id: unit} downloaded to this computer."""
    found = {}
    if FOLDER and (FOLDER / 'units').is_dir():
        for path in sorted((FOLDER / 'units').glob('*.json')):
            with suppress(ValueError, UnicodeError, OSError):
                unit = check_unit(json.loads(path.read_text(encoding='utf-8')))
                if unit['id'] == path.stem:
                    found[unit['id']] = unit
    return found


def offer(refresh=True):
    """Every unit in the library with what this computer has."""
    have = installed()
    units = []
    for entry in index(refresh)['units']:
        mine = have.get(entry['id'])
        status = 'new' if not mine else 'update' if entry.get('revision', 1) > mine.get('revision', 1) else 'installed'
        units.append({**{k: entry.get(k) for k in ('id', 'grade', 'phase', 'subject', 'codes', 'revision', 'topics', 'tasks', 'size')},
                      'status': status})
    return {'units': units}


def download(ids, refresh=True):
    """Download the chosen units (and newer revisions); each is checked against the index before it is kept."""
    if not isinstance(ids, list) or not ids or len(ids) > 200 or not all(isinstance(i, str) for i in ids):
        raise ValueError('Choose the subjects to download.')
    if FOLDER is None:
        raise ValueError('The planner folder is not ready.')
    entries = {e['id']: e for e in index(refresh=refresh)['units']}
    done = []
    for unit_id in dict.fromkeys(ids):
        entry = entries.get(unit_id)
        if not entry:
            raise ValueError('That subject is not in the curriculum library.')
        raw = _get(entry['path'], MAX_UNIT)
        if hashlib.sha256(raw).hexdigest() != entry['sha256']:
            raise ValueError(f"The download for {entry.get('subject', unit_id)} did not match. Try again.")
        unit = check_unit(json.loads(raw))
        if unit['id'] != unit_id:
            raise ValueError('A unit in the curriculum library could not be read.')
        target = FOLDER / 'units' / f'{unit_id}.json'
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_suffix('.tmp')
        temporary.write_bytes(raw)
        temporary.replace(target)
        done.append(unit_id)
    import frameworks
    frameworks.data.cache_clear()
    return {'downloaded': done}


def ensure(grade):
    """Best effort, when a class is added: download that grade's units this computer does not have yet. The index
    is fetched at most once an hour; after a failed try (no internet) nothing is tried for ten minutes."""
    since = time.monotonic() - _LAST['tried']
    if _LAST['tried'] and not _LAST['ok'] and since < 600:
        return []
    try:
        fresh = not (_LAST['ok'] and since < 3600)
        listed = index(refresh=fresh)
        if fresh:
            _LAST.update(tried=time.monotonic(), ok=True)
        have = installed()
        wanted = [e['id'] for e in listed['units'] if str(e.get('grade')) == str(grade) and e['id'] not in have]
        return download(wanted, refresh=False)['downloaded'] if wanted else []
    except ValueError:
        _LAST.update(tried=time.monotonic(), ok=False)
        return []
