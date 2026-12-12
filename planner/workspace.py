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
def safety_backup(server,label='import'):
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
    for old in sorted(folder.glob(f'Before-{label}-*.wks.json'))[:-KEEP_SAFETY]:
        try:old.unlink()
        except OSError:pass
    return name
