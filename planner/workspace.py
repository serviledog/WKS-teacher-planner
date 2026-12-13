"""Versioned local workspace backups. Restore both years in one SQLite transaction."""
import json, sqlite3, os
from pathlib import Path
from datetime import datetime
from contextlib import closing
from planner import COLLECTIONS,Planner
import library_store, branding

FORMAT='wks.staff-planner.v1'
YEARS=('2026','2027')
def capture(conn,schema):
    def rows(table,cols):
        if not conn.execute(f"SELECT 1 FROM {schema}.sqlite_master WHERE name=?",(table,)).fetchone():return []
        return [list(r) for r in conn.execute(f'SELECT {cols} FROM {schema}.{table}')]
    return dict(records=rows('records','collection,id,value'),registers=rows('registers','name,roster'),history=rows('history','id,stamp,label,delta'))
def connection(server):
    c=server.store.connect()
    c.execute('ATTACH DATABASE ? AS prior',(str(server.previous.path),))
    return c
def profile(c):
    row=c.execute('SELECT name FROM main.staff WHERE id=1').fetchone()
    return row[0] if row else ''
def pack(c):
    return dict(format=FORMAT,teacher=profile(c),school=branding.pack(c),years={'2026':capture(c,'prior'),'2027':capture(c,'main')},libraries=library_store.export())
def check_name(v):
    if not isinstance(v,str) or not v.strip() or len(v)>100:raise ValueError('Enter a display name of up to 100 characters.')
    return v.strip()
def validate(doc,server):
    if not isinstance(doc,dict) or doc.get('format')!=FORMAT or not isinstance(doc.get('years'),dict) or set(doc['years'])!=set(YEARS):raise ValueError('Select a WKS staff planner backup covering both school years.')
    summary=[]
    try:
        for y in YEARS:
            d=doc['years'][y];store=server.previous if y=='2026' else server.store
            state={k:{} for k in COLLECTIONS}
            for table in ('records','registers','history'):
                if not isinstance(d.get(table),list):raise ValueError('A backup table is missing.')
                keys=[tuple(r[:2]) if table=='records' else r[0] for r in d[table]]
                if len(keys)!=len(set(keys)):raise ValueError('The backup contains duplicate records.')
            for coll,k,v in d['records']:
                if coll not in (*COLLECTIONS,'settings') or not isinstance(k,str):raise ValueError('Unknown record type in backup.')
                obj=json.loads(v)
                if obj['id']!=k:raise ValueError('Invalid record identifier.')
                if coll=='settings' and k=='local':state['settings']=obj
                else:state[coll][k]=obj
            pl=Planner(store.seed,state);pl.public_state();pl.week(store.seed['default_date'])
            learners=0
            for n,v in d['registers']:
                check_name(n);rs=json.loads(v)
                if not isinstance(rs,list) or any(not isinstance(r,list) or len(r)!=11 or any(not isinstance(x,str) for x in r) for r in rs):raise ValueError('Invalid learner register.')
                learners+=len(rs)
            for i,stamp,label,v in d['history']:
                delta=json.loads(v)
                if not isinstance(i,int) or not isinstance(stamp,str) or not isinstance(label,str) or not isinstance(delta,list):raise ValueError('Invalid history.')
                for coll,key,before,after in delta:
                    if coll not in (*COLLECTIONS,'settings','registers') or not isinstance(key,str):raise ValueError('Invalid history entry.')
                    for item in (before,after):
                        if item is not None:json.loads(item)
            summary.append(f"{y} · {len(state['plans'])} lesson plans · {len(d['registers'])} classes · {learners} learners")
    except (KeyError,IndexError,TypeError,AttributeError,AssertionError) as e:raise ValueError('The backup is incomplete or contains incompatible data.') from e
    branding.check_packed(doc.get('school'))
    libraries=doc.get('libraries',[])
    library_store.check_backup(libraries)
    if libraries:summary.append(f'{len(libraries)} imported lesson libraries')
    return summary
def restore(server,doc,name):
    name=check_name(name)
    validate(doc,server)
    with closing(connection(server)) as c,c:
        c.execute('BEGIN IMMEDIATE')
        # A restore never silently replaces an established workspace.
        if profile(c):
            target=Path(server.store.path).parent/('Before-restore-'+datetime.now().strftime('%Y%m%d-%H%M%S-%f')+'.wks.json')
            with open(target,'x',encoding='utf-8') as f:json.dump(pack(c),f);f.flush();os.fsync(f.fileno())
            note(target.parent,target.name,'Before going back to another copy')
        for y,schema in [('2026','prior'),('2027','main')]:
            d=doc['years'][y]
            for table,n in [('records',3),('registers',2),('history',4)]:
                c.execute(f'DELETE FROM {schema}.{table}')
                c.executemany(f"INSERT INTO {schema}.{table} VALUES ({','.join('?'*n)})",d[table])
        c.execute('INSERT OR REPLACE INTO main.staff VALUES (1,?)',(name,))
        branding.create(c);branding.restore(c,doc.get('school'))
    library_store.restore(doc.get('libraries',[]))
    return {'ok':True}
KEEP_SAFETY=10
def notes(folder):
    try:doc=json.loads((Path(folder)/'backup-notes.json').read_text(encoding='utf-8'))
    except (OSError,ValueError):return {}
    return doc if isinstance(doc,dict) else {}
def note(folder,name,what):
    """Remember what a copy was made for, shown beside it on Settings → Data management."""
    if not what:return
    found=notes(folder);found[name]=what[:200]
    found={k:v for k,v in found.items() if (Path(folder)/k).exists() or k==name}
    try:(Path(folder)/'backup-notes.json').write_text(json.dumps(found),encoding='utf-8')
    except OSError:pass
def safety_backup(server,label='import',what=''):
    """A full copy of both years (and the imported libraries) taken just before an import is applied, so the teacher
    can go back to it from Settings → Backups even after History has moved on. The newest ten are kept."""
    with closing(connection(server)) as c:
        try:
            if not profile(c):return ''
        except sqlite3.OperationalError:return ''  # no workspace yet
        doc=pack(c)
    folder=Path(server.store.path).parent
    name=f'Before-{label}-'+datetime.now().strftime('%Y%m%d-%H%M%S-%f')+'.wks.json'
    with open(folder/name,'x',encoding='utf-8') as f:json.dump(doc,f);f.flush();os.fsync(f.fileno())
    note(folder,name,what)
    for old in sorted(folder.glob(f'Before-{label}-*.wks.json'))[:-KEEP_SAFETY]:
        try:old.unlink()
        except OSError:pass
    return name
AUTO_DEFAULT={'keep':5,'days':0}
def auto_settings(server):
    """How many automatic backups to keep and for how many days (0 = no time limit)."""
    path=Path(server.store.path).parent/'backup-settings.json'
    try:doc=json.loads(path.read_text(encoding='utf-8'))
    except (OSError,ValueError):doc={}
    keep,days=doc.get('keep'),doc.get('days')
    return {'keep':keep if type(keep) is int and 0<=keep<=60 else AUTO_DEFAULT['keep'],
            'days':days if type(days) is int and 0<=days<=3650 else AUTO_DEFAULT['days']}
def save_auto_settings(server,value):
    keep,days=value.get('keep'),value.get('days')
    if type(keep) is not int or not 0<=keep<=60:raise ValueError('Choose how many backups to keep, from 0 to 60.')
    if type(days) is not int or not 0<=days<=3650:raise ValueError('Choose how many days to keep them, or 0 for no limit.')
    (Path(server.store.path).parent/'backup-settings.json').write_text(json.dumps({'keep':keep,'days':days}),encoding='utf-8')
    prune_auto(server)
    return {'keep':keep,'days':days}
def prune_auto(server):
    s=auto_settings(server);folder=Path(server.store.path).parent
    files=sorted(folder.glob('Auto-*.wks.json'))
    old=files[:-s['keep']] if s['keep'] else files
    if s['days']:
        limit=datetime.now().timestamp()-s['days']*86400
        old=list(dict.fromkeys(old+[f for f in files if f.stat().st_mtime<limit]))
    for f in old:
        try:f.unlink()
        except OSError:pass
def auto_backup(server):
    """A full copy made when the planner closes, kept as the settings allow. Nothing is made for an empty workspace."""
    if auto_settings(server)['keep']==0:return ''
    try:
        with closing(connection(server)) as c:
            if not profile(c):return ''
            doc=pack(c)
        folder=Path(server.store.path).parent
        name='Auto-'+datetime.now().strftime('%Y%m%d-%H%M%S')+'.wks.json'
        with open(folder/name,'x',encoding='utf-8') as f:json.dump(doc,f);f.flush();os.fsync(f.fileno())
        note(folder,name,'Made when the planner closed')
    except (OSError,sqlite3.Error):return ''
    prune_auto(server)
    return name

def manual_backup(server,what=''):
    """A copy the teacher asked for, kept until they delete it."""
    with closing(connection(server)) as c:
        if not profile(c):raise ValueError('Set up the planner before saving a copy.')
        doc=pack(c)
    folder=Path(server.store.path).parent
    name='Manual-'+datetime.now().strftime('%Y%m%d-%H%M%S-%f')+'.wks.json'
    with open(folder/name,'x',encoding='utf-8') as f:json.dump(doc,f);f.flush();os.fsync(f.fileno())
    note(folder,name,(what or '').strip() or 'Saved by you')
    return name
