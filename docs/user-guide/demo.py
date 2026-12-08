"""Fill a scratch planner with made-up classes for the user-guide screenshots.
Usage: demo.py <planner log with the /open/ link> <"WKS Planner import files.zip">
The teacher, classes, learners, events and assessments are made up; lessons come from the lesson libraries in the ZIP."""
import json, re, sys, zipfile, base64, io
from urllib.request import Request, build_opener, ProxyHandler, HTTPCookieProcessor
from http.cookiejar import CookieJar
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'planner'))
import grids
url = re.search(r'http\S+', open(sys.argv[1]).read()).group(0)
base = url.split('/open/')[0]
web = build_opener(ProxyHandler({}), HTTPCookieProcessor(CookieJar()))
web.open(url)
def post(route, body):
    r = Request(base + route, data=json.dumps(body).encode(), method='POST', headers={'Content-Type': 'application/json', 'Origin': base})
    try:
        return json.load(web.open(r))
    except Exception as e:
        print(route, getattr(e, 'read', lambda: b'')().decode()[:300]); raise
def get(route): return json.load(web.open(base + route))
post('/api/change/onboard?year=2027', {'teacher': 'Ms T. Example', 'year': '2027'})
post('/api/change/teaching-choices', {'phases': ['SP', 'IP'], 'revision': 0, 'hidden_custom': [], 'assignments': [
    {'phase': 'SP', 'group': '7A', 'subjects': ['MAT', 'ENG-HL', 'NS', 'CA', 'TEC']}, {'phase': 'IP', 'group': '6A', 'subjects': ['NST']}]})
state = get('/api/state')
# 7A: half-hour rows 0-13; lessons are pairs of rows.
week = {0: ['MAT', 'ENG', 'NS', 'TEC', 'CA', None], 1: ['ENG', 'MAT', 'NST', 'NS', 'ENG', None], 2: ['MAT', 'ENG', 'CA', 'NST', 'TEC', None],
        3: ['NS', 'MAT', 'ENG', 'NST', 'MAT', None], 4: ['ENG', 'MAT', 'TEC', 'NS', None, None]}
g7, g6 = grids.empty(), grids.empty()
for rot in ('A', 'B'):
    for day, subjects in week.items():
        for pair, sub in enumerate(subjects):
            if not sub: continue
            rows = ([(0, 1), (2, 3), (4, 5), (8, 9), (10, 11)] if day == 4 else [(0, 1), (2, 3), (5, 6), (7, 8), (10, 11), (12, 13)])[pair]
            grid, code = (g6, 'IP-NST') if sub == 'NST' else (g7, 'SP-' + ('ENG-HL' if sub == 'ENG' else sub))
            for r in rows: grid[rot][day][r] = code
tt = get('/api/state')['timetable'] if 'timetable' in state else None
post('/api/change/timetables', {'revision': (tt or {}).get('revision', 0), 'classes': {'7A': g7, '6A': g6}, 'class_group': '7A'})
z = zipfile.ZipFile(sys.argv[2])
for n in z.namelist():
    if n.endswith('.json') and 'Lesson libraries' in n and True:
        data = base64.b64encode(z.read(n)).decode()
        r = post('/api/change/library-import-preview', {'data': data})
        post('/api/change/library-import-apply', {'data': data, 'receipt': r['receipt']})
        print('library', r['title'])
for monday in ('2027-01-11', '2027-01-18', '2027-01-25', '2027-02-01', '2027-02-08'):
    req = {'scope': 'week', 'date': monday}
    r = post('/api/change/library-fill-preview', req)
    post('/api/change/library-fill-apply', {'request': req, 'receipt': r['receipt']})
    print('filled', monday, r['changes'])

def importing(kind, path):
    blob = base64.b64encode(open(path, 'rb').read() if isinstance(path, str) else path).decode()
    r = post(f'/api/import/{kind}/preview', {'workbook': blob})
    if r['errors']:
        print(kind, 'errors', r['errors'][:3]); return
    decisions = {str(c['row']): c['default'] for c in r['changes']}
    r2 = post(f'/api/import/{kind}/apply', {'workbook': blob, 'receipt': r['receipt'], 'decisions': decisions})
    print(kind, r2['applied'])
# The exam calendar is left for the import screenshot.
# importing('calendar', z.read('WKS Planner import files/3 School calendar/Exam dates 2027 - calendar import.xlsx'))
importing('atp', z.read('WKS Planner import files/2 Annual Teaching Plans/ATP 2027 - all subjects.xlsx'))

# Made-up learners (not real people) for the register screenshots.
names = [('Learner', 'Ayanda'), ('Learner', 'Ben'), ('Learner', 'Chloe'), ('Learner', 'Dineo'), ('Learner', 'Ethan'), ('Learner', 'Fatima')]
rows = [[f'70{i+1:02d}', s, n, '', '', '', '', '', '', '', ''] for i, (s, n) in enumerate(names)]
post('/api/change/register?year=2027', {'name': '7A', 'rows': rows, 'previous': None, 'original': '7A'})
for e in [dict(title='Sports day (example)', date='2027-02-12', kind='School event', audience='Teacher and learner', notes=''),
          dict(title="Parents' evening (example)", date='2027-02-17', kind='School event', audience='Teacher only', notes='')]:
    post('/api/change/events', e)
for a in [dict(title='Assignment: Midmar Mile', code='SP-MAT', term='1', kind='Assignment', marks='50', start='2027-02-02', end='2027-02-03', status='Scheduled', notes=''),
          dict(title='Topic test (example)', code='SP-NS', term='1', kind='Test', marks='', start='2027-03-03', end='', status='Draft', notes=''),
          dict(title='Practical task (example)', code='IP-NST', term='1', kind='Practical task', marks='', start='2027-02-24', end='', status='Draft', notes='')]:
    post('/api/change/assessments', a)
print('events and assessments added')
