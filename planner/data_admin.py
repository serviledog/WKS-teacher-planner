"""See where planner data is kept, and remove it deliberately.

Planning records are removed through History, so they can be undone. Learner
information and the change history are removed permanently, including the copies
that History keeps.
"""
import hashlib, json, os, subprocess, sys
from contextlib import closing
from datetime import datetime
from pathlib import Path

import library_store, workspace
from planner import Planner

PLANNING = {
    'plans': 'Lesson plans, moved lessons, lesson sequences and checklist entries',
    'topics': 'Annual Teaching Plan topics',
    'assessments': 'Programme of Assessment tasks',
    'events': 'Calendar events you added (public holidays stay)',
    'daily': 'Daily and weekly notes',
}
PERMANENT = {'classes': 'Class registers and learner information', 'history': 'Change history (undo records)'}
FILTERED = ('plans', 'topics', 'assessments')  # These can be limited to a term or subject.


def folder(server):
    return Path(server.store.path).resolve().parent


def backup_kind(name):
    """Automatic, Update, Import or Manual (anything done by hand: saved copies, deleting, restoring, starting again)."""
    return ('auto' if name.startswith('Auto-') else 'update' if name.startswith('Before-update-')
            else 'import' if name.startswith('Before-import-') else 'manual')


def _backups(server):
    return sorted(folder(server).glob('*.wks.json'))


def overview(server, store):
    planner = store.snapshot()
    with closing(store.connect()) as conn:
        classes = conn.execute('SELECT count(*) FROM registers').fetchone()[0]
        history = conn.execute('SELECT count(*) FROM history').fetchone()[0]
    counts = {key: len(_selected(planner, key, 0, '')) for key in PLANNING}
    return dict(
        folder=str(folder(server)), year=planner.year,
        categories=[dict(key=k, label=v, count=counts[k], permanent=False) for k, v in PLANNING.items()]
        + [dict(key=k, label=v, count=n, permanent=True)
           for (k, v), n in zip(PERMANENT.items(), (classes, history))],
        subjects=[dict(code=code, name=f'{a.get("group", "")} · {a.get("name", code)}')
                  for code, a in planner.subjects.items() if a.get('teaches')],
        backups=[dict(name=p.name, size=p.stat().st_size, made=p.stat().st_mtime,
                      kind=backup_kind(p.name), what=workspace.notes(folder(server)).get(p.name, ''))
                 for p in sorted(_backups(server), key=lambda p: p.stat().st_mtime, reverse=True)],
        auto=workspace.auto_settings(server))


def open_folder(server, path=None):
    path = str(path or folder(server))
    try:
        if os.name == 'nt':
            os.startfile(path)
        else:
            command = 'open' if sys.platform == 'darwin' else 'xdg-open'
            process = subprocess.Popen([command, path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                       start_new_session=True)
            try:
                if process.wait(3):
                    raise OSError(command)
            except subprocess.TimeoutExpired:
                pass  # The file manager is open and still running.
    except OSError as error:
        raise ValueError('The folder could not be opened. Copy the path shown and open it in your file manager.') from error
    return dict(folder=path)


def _selected(planner, category, term, code):
    """The (collection, id, record) rows a category covers."""
    data = planner.data
    def term_of(day):
        return next((t['number'] for t in planner.seed['terms'] if t['start'] <= day <= t['end']), None)
    def wanted(record_term, record_code):
        return (not term or record_term == term) and (not code or record_code == code)
    if category == 'plans':
        rows = [(c, key, record) for c in ('plans', 'moves') for key, record in data[c].items()
                if wanted(term_of(key[:10]), key.rsplit(':', 1)[-1])]
        return rows + [(c, key, record) for c in ('lesson_sequences', 'checklist') for key, record in data[c].items()
                       if wanted(record.get('term'), record.get('code'))]
    if category in ('topics', 'assessments'):
        return [(category, key, r) for key, r in data[category].items() if wanted(r.get('term'), r.get('code'))]
    if category == 'events':
        return [(category, key, r) for key, r in data[category].items() if r.get('kind') not in ('Holiday', 'Staff day')]
    return [(category, key, r) for key, r in data[category].items()]


def _request(value):
    categories, term, code = value.get('categories'), value.get('term', 0), value.get('code', '')
    if not isinstance(categories, list) or not categories or any(
            not isinstance(c, str) or c not in PLANNING and c not in PERMANENT for c in categories):
        raise ValueError('Choose what to remove.')
    if type(term) is not int or term not in range(5) or not isinstance(code, str):
        raise ValueError('Choose a valid term and subject.')
    if (term or code) and any(c not in FILTERED for c in categories):
        raise ValueError('Term and subject limits apply only to lesson plans, teaching plan topics and assessments.')
    return list(dict.fromkeys(categories)), term, code


def _plan(store, conn, value):
    categories, term, code = _request(value)
    planner = Planner(store.seed, store.read(conn))
    rows = {c: _selected(planner, c, term, code) for c in categories if c in PLANNING}
    names = [n for n, in conn.execute('SELECT name FROM registers ORDER BY name')] if 'classes' in categories else []
    history = conn.execute('SELECT count(*), max(id) FROM history').fetchone()
    summary = [f'{PLANNING[c]}: {len(r)}' for c, r in rows.items()]
    if 'classes' in categories:
        summary.append(f'Class registers: {len(names)} ({", ".join(names) or "none"})')
    if 'history' in categories:
        summary.append(f'History entries: {history[0]}')
    total = sum(map(len, rows.values())) + len(names) + (history[0] if 'history' in categories else 0)
    state = json.dumps([planner.year, categories, term, code, rows, names, history], sort_keys=True, default=str)
    return categories, rows, dict(summary=summary, total=total,
                                  permanent=any(c in PERMANENT for c in categories),
                                  receipt=hashlib.sha256(state.encode()).hexdigest())


def preview(store, value):
    with closing(store.connect()) as conn:
        return _plan(store, conn, value)[2]


def _forget_registers(conn):
    """History keeps before-and-after copies of registers; those must go too."""
    for key, raw in conn.execute('SELECT id, delta FROM history').fetchall():
        delta = json.loads(raw)
        kept = [row for row in delta if row[0] != 'registers']
        if not kept:
            conn.execute('DELETE FROM history WHERE id=?', (key,))
        elif len(kept) != len(delta):
            conn.execute('UPDATE history SET delta=? WHERE id=?', (json.dumps(kept), key))


def _compact(store):
    with closing(store.connect()) as conn:
        conn.execute('VACUUM')


def remove(store, value):
    with closing(store.connect()) as conn:
        conn.execute('PRAGMA secure_delete = ON')
        with conn:
            conn.execute('BEGIN IMMEDIATE')
            categories, rows, plan = _plan(store, conn, value)
            if value.get('receipt') != plan['receipt']:
                raise ValueError('The saved data changed. Check the selection again.')
            with store.journal(conn, 'Remove data'):
                for collection, key, _ in (row for group in rows.values() for row in group):
                    conn.execute('DELETE FROM records WHERE collection=? AND id=?', (collection, key))
                removed_topics = {key for c, key, _ in rows.get('topics', []) if c == 'topics'}
                for lesson in store.read(conn)['plans'].values():
                    if lesson.get('topic') in removed_topics:
                        store.put(conn, 'plans', {**lesson, 'topic': ''})
            if 'classes' in categories:
                conn.execute('DELETE FROM registers')
                _forget_registers(conn)
            if 'history' in categories:
                conn.execute('DELETE FROM history')
    if plan['permanent']:
        _compact(store)
    return dict(removed=plan['total'])


def delete_backup(server, name):
    path = next((p for p in _backups(server) if p.name == name), None)
    if path is None:
        raise ValueError('That backup file is no longer in the planner folder.')
    path.unlink()
    found = workspace.notes(folder(server))
    if found.pop(name, None) is not None:
        (folder(server) / 'backup-notes.json').write_text(json.dumps(found), encoding='utf-8')
    return dict(deleted=name)


def saved_backup(server, name):
    """The workspace copy kept in the planner folder (for example from before an import)."""
    path = next((p for p in _backups(server) if p.name == name), None)
    if path is None:
        raise ValueError('That backup file is no longer in the planner folder.')
    if path.stat().st_size > 50_000_000:
        raise ValueError('This backup is too large to restore here.')
    return json.loads(path.read_text(encoding='utf-8'))


def reset(server, value):
    """Return the planner to first use, for both school years."""
    if value.get('confirm') != 'DELETE':
        raise ValueError('Type DELETE to confirm.')
    old_backups = _backups(server) if value.get('backups') is True else []
    saved = ''
    with closing(workspace.connection(server)) as conn:
        conn.execute('PRAGMA main.secure_delete = ON')
        conn.execute('PRAGMA prior.secure_delete = ON')
        with conn:
            conn.execute('BEGIN IMMEDIATE')
            if value.get('keep_backup') is True:
                saved = 'Before-reset-' + datetime.now().strftime('%Y%m%d-%H%M%S-%f') + '.wks.json'
                with open(folder(server) / saved, 'x', encoding='utf-8') as handle:
                    json.dump(workspace.pack(conn), handle)
                    handle.flush()
                    os.fsync(handle.fileno())
                workspace.note(folder(server), saved, 'Before starting again')
            for schema in ('main', 'prior'):
                for table in ('records', 'registers', 'history'):
                    conn.execute(f'DELETE FROM {schema}.{table}')
            conn.execute('DELETE FROM main.staff')
    for store in (server.store, server.previous):
        store.seed['teacher'] = ''
        _compact(store)
        store.initialize()
    for path in old_backups:
        path.unlink(missing_ok=True)
    if value.get('libraries') is True:
        library_store.forget_imported()
    return dict(ok=True, backup=saved)


COUNTED = (('plans', 'lesson plans'), ('topics', 'Annual Teaching Plan topics'), ('assessments', 'Programme of Assessment tasks'),
           ('events', 'calendar events'), ('daily', 'daily and weekly notes'), ('marks', 'marks records'))


def compare(server, name):
    """What going back to a saved copy would bring back and what it would take away, compared with now."""
    old = saved_backup(server, name)
    with closing(workspace.connection(server)) as conn:
        now = workspace.pack(conn)
    def ids(doc, year):
        found = {}
        for collection, key, _ in doc['years'][year]['records']:
            found.setdefault(collection, set()).add(key)
        return found
    lines = []
    for year in sorted(old['years']):
        before, after = ids(old, year), ids(now, year)
        for key, label in COUNTED:
            back, lost = len(before.get(key, set()) - after.get(key, set())), len(after.get(key, set()) - before.get(key, set()))
            if back:
                lines.append(f'{year}: {back} {label} would come back')
            if lost:
                lines.append(f'{year}: {lost} {label} saved since this copy would be lost')
        def learners(doc):
            return sum(len(json.loads(r)) for _, r in doc['years'][year]['registers'])
        gone, kept = learners(old), learners(now)
        if gone != kept:
            lines.append(f'{year}: learners {kept} now, {gone} in this copy')
    return dict(lines=lines or ['Nothing in the planning would change.'])
