#!/usr/bin/env python3
"""Run the personal Teacher Planner on this computer."""

import argparse
from base64 import b64decode
from binascii import Error as Base64Error
import errno
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import lesson_library, library_browser, library_store, converter, data_admin, lesson_fill, timetable_change, checklist, weeks_change
import marks, marks_export
import catalogue, curriculum, school, workspace, secrets, hmac, time, threading, integration, updates, branding, excel_folder, school_pack
import phone
from version import VERSION
from http.cookies import SimpleCookie, CookieError
import os
from contextlib import closing
import sqlite3
import sys
import traceback
from urllib.parse import parse_qs, urlsplit
import webbrowser

from planner import Store
from dataset_io import DATASETS, data_catalog, dataset_workbook, import_dataset
import frameworks, framework_import, library_templates
from excel import XLSX_MIME, timetable_workbook, weekly_workbook, term_weekly_workbook, range_weekly_workbook
from forms import timetable_headers, weekly_form
from plan_io import MAX_UPLOAD_BYTES, lesson_template


ROOT = Path(__file__).resolve().parent
# Changes that bring in outside data: a full copy of the workspace is saved first (workspace.safety_backup).
BACKUP_FIRST = {'pack-apply', 'library-import-apply', 'library-apply', 'library-fill-apply', 'library-add-apply',
                'add-frameworks', 'school-setup', 'fill-educators', 'data-manage'}
STATIC = {
    '/': ('index.html', 'text/html; charset=utf-8'),
    '/Start-here.html': ('Start-here.html','text/html; charset=utf-8'),
    '/guide.css': ('guide.css','text/css; charset=utf-8'),
    '/User-guide.pdf': ('User-guide.pdf','application/pdf'),
    '/guide-pages.json': ('guide-pages.json','application/json'),
    '/subject.js': ('subject.js','text/javascript; charset=utf-8'),
    '/checklist.js': ('checklist.js','text/javascript; charset=utf-8'),
    '/subject.css': ('subject.css','text/css; charset=utf-8'),
    '/staff.js': ('staff.js','text/javascript; charset=utf-8'),
    '/timetable.js': ('timetable.js','text/javascript; charset=utf-8'),
    '/fill.js': ('fill.js','text/javascript; charset=utf-8'),
    '/converter.js': ('converter.js','text/javascript; charset=utf-8'),
    '/timetable-change.js': ('timetable-change.js','text/javascript; charset=utf-8'),
    '/settings.js': ('settings.js','text/javascript; charset=utf-8'),
    '/start.js': ('start.js','text/javascript; charset=utf-8'),
    '/library.js': ('library.js','text/javascript; charset=utf-8'),
    '/look.js': ('look.js','text/javascript; charset=utf-8'),
    '/educators.js': ('educators.js','text/javascript; charset=utf-8'),
    '/schoolpack.js': ('schoolpack.js','text/javascript; charset=utf-8'),
    '/look.css': ('look.css','text/css; charset=utf-8'),
    '/marks.js': ('marks.js','text/javascript; charset=utf-8'),
    '/hubs.js': ('hubs.js','text/javascript; charset=utf-8'),
    '/refresh.css': ('refresh.css','text/css; charset=utf-8'),
    '/fonts/atkinson-next-latin.woff2': ('fonts/atkinson-next-latin.woff2','font/woff2'),
    '/fonts/atkinson-next-latin-ext.woff2': ('fonts/atkinson-next-latin-ext.woff2','font/woff2'),
    '/marks-print.css': ('marks-print.css','text/css; charset=utf-8'),
    '/marks-print.js': ('marks-print.js','text/javascript; charset=utf-8'),
    '/app-icon.svg': ('app-icon.svg','image/svg+xml'),
    '/app-icon.png': ('app-icon.png','image/png'),
    '/app.css': ('app.css', 'text/css; charset=utf-8'),
    '/app.js': ('app.js', 'text/javascript; charset=utf-8'),
}


def apply_school(server, info):
    """Printed headers, the sidebar and Excel files use the saved school name and badge."""
    for store in (server.store, server.previous):
        store.seed['school'] = info['name']
        store.seed['badge'] = branding.version(info['badge'])


class Handler(BaseHTTPRequestHandler):
    def log_request(self,*args):
        pass  # Local launch URLs and class information are private.
    def authenticated(self):
        try:
            cookie=SimpleCookie(self.headers.get('Cookie',''))
            return bool(cookie.get('wks_staff_'+str(self.server.server_port))) and hmac.compare_digest(cookie['wks_staff_'+str(self.server.server_port)].value, self.server.token)
        except (CookieError,TypeError):return False
    def active_store(self):
        year = parse_qs(urlsplit(self.path).query).get('year', ['2027'])[0]
        if year == '2027':
            return self.server.store
        if year != '2026':
            raise ValueError('Unknown school year.')
        return self.server.previous

    def reply(self, status, body, content_type='application/json; charset=utf-8', attachment=None):
        if self.command == 'POST' and status == 200 and getattr(self.server, 'excel', None):
            self.server.excel.touch()  # Keep the readable Excel copies up to date.
        if isinstance(body, dict):
            if status == 200 and getattr(self, 'safety', ''):
                body = {**body, 'safety_backup': self.safety}
            self.safety = ''
            body = json.dumps(body, ensure_ascii=False).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Content-Security-Policy', "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        if attachment:
            self.send_header('Content-Disposition', f'attachment; filename="{attachment}"')
        self.end_headers()
        self.wfile.write(body)

    def valid_host(self):
        host = self.headers.get('Host', '').lower()
        port = self.server.server_port
        if getattr(self.server, 'phone', False):
            return phone.ip_host(host, port)
        return host in (f'127.0.0.1:{port}', f'localhost:{port}')

    def do_GET(self):
        if not self.valid_host():
            self.reply(403, {'error': 'Open WKS Staff Planner from your applications.'})
            return
        url = urlsplit(self.path)
        # /open?key=… keeps the window's address the same on every start, so the desktop can match its taskbar icon.
        key = url.path[6:] if url.path.startswith('/open/') else parse_qs(url.query).get('key', [''])[0] if url.path == '/open' else None
        if key is not None and hmac.compare_digest(key.encode(),self.server.token.encode()):
            self.send_response(303);self.send_header('Location','/');self.send_header('Cache-Control','no-store');self.send_header('Referrer-Policy','no-referrer')
            self.send_header('Set-Cookie','wks_staff_'+str(self.server.server_port)+'='+self.server.token+'; HttpOnly; SameSite=Strict; Path=/')
            self.end_headers();return
        if not self.authenticated():
            if getattr(self.server, 'phone', False) and url.path in ('/', '/index.html'):
                page = ('<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
                        '<title>WKS Staff Planner</title><body>'
                        '<h1>Connected to the planner</h1>'
                        '<p>This phone has not been signed in yet. On the computer, open <strong>Settings, Use on your phone</strong> and scan the QR code with this phone\'s camera, or copy the link shown there and open it here.</p></body>')
                self.reply(200, page.encode('utf-8'), 'text/html; charset=utf-8');return
            self.reply(403,{'error':'Launch WKS Staff Planner from your applications or downloaded file.'});return
        if getattr(self.server, 'phone', False) and url.path not in STATIC and url.path not in phone.PHONE_GET:
            self.reply(403, {'error': 'This is not available on a phone. Open it on your computer.'});return
        self.server.active_at=time.monotonic()
        query = parse_qs(url.query)
        try:
            if url.path in STATIC:
                name, mime = STATIC[url.path]
                self.reply(200, (ROOT / 'web' / name).read_bytes(), mime)
            elif url.path == '/school-badge':
                with closing(self.server.store.connect()) as c:info=branding.read(c)
                if info['badge']:self.reply(200,info['badge'],info['type'])
                else:self.reply(404,{'error':'No school badge has been added.'})
            elif url.path == '/api/workspace':
                with closing(self.server.store.connect()) as c:self.reply(200,{'teacher':workspace.profile(c),'school':self.server.store.seed['school'],'badge':self.server.store.seed.get('badge',''),'edition':'wks-staff-1','phases':catalogue.PHASES,'library':list(catalogue.library.values())})
            elif url.path == '/exports/workspace':
                with closing(workspace.connection(self.server)) as c,c:
                    c.execute('BEGIN')
                    self.reply(200,json.dumps(workspace.pack(c),ensure_ascii=False).encode(),'application/json',attachment='My-WKS-Planner.wks.json')
            elif url.path == '/exports/roster.xlsx':
                from excel import Sheet, workbook_bytes
                cols='Student number|Surname|Names|Gender|DOB (YYYY-MM-DD)|Parent 1 name|Parent 1 email|Parent 1 phone|Parent 2 name|Parent 2 email|Parent 2 phone'.split('|')
                sheet=Sheet('Class register',[23]*len(cols),freeze_rows=1)
                for i,c in enumerate(cols,1): sheet.put(1,i,c,1)
                self.reply(200,workbook_bytes([sheet]),XLSX_MIME,attachment='Class-register.xlsx')
            elif url.path == '/api/register':
                with closing(self.active_store().connect()) as conn,conn:
                    conn.execute('CREATE TABLE IF NOT EXISTS registers (name TEXT PRIMARY KEY, roster TEXT)')
                    self.reply(200,{'classes':{k:json.loads(v) for k,v in conn.execute('SELECT name,roster FROM registers')}})
            elif url.path == '/api/history':
                with closing(self.active_store().connect()) as conn:
                    self.reply(200,self.active_store().history(conn,int(query.get('id',[0])[0]),query.get('lesson',[''])[0]))
            elif url.path == '/api/subject-planner':
                self.reply(200,lesson_library.overview(self.active_store(),query.get('code',[''])[0],int(query.get('term',['1'])[0])))
            elif url.path == '/api/library-browser':
                self.reply(200,library_browser.overview(self.active_store(),query.get('id',[''])[0]))
            elif url.path == '/api/phone':
                self.reply(200, self.server.phones.status(query.get('address',[''])[0]))
            elif url.path == '/api/updates':
                self.reply(200, {'current': VERSION, **updates.status()})
            elif url.path == '/api/updates/check':
                self.reply(200, updates.check())
            elif url.path == '/api/weeks':
                self.reply(200,weeks_change.overview(self.active_store().snapshot()))
            elif url.path == '/api/marks':
                task=query.get('task',[''])[0]
                self.reply(200,marks.view(self.active_store(),task) if task else marks.overview(self.active_store()))
            elif url.path in ('/exports/marks.html','/exports/marks.pdf'):
                data=marks.view(self.active_store(),query.get('task',[''])[0])
                parts=marks_export.parts_from(query.get('part',[]))
                learner=query.get('learner',[''])[0]
                with closing(self.server.store.connect()) as c:info=branding.read(c)
                if url.path.endswith('.html'):
                    badge=f"/school-badge?v={self.server.store.seed.get('badge','')}" if info['badge'] else ''
                    self.reply(200,marks_export.html(data,parts,badge,toolbar=True,learner=learner).encode(),'text/html; charset=utf-8')
                else:
                    document=marks_export.html(data,parts,marks_export.badge_data_uri(info),css=marks_export.CSS.read_text(encoding='utf-8'),learner=learner)
                    try:self.reply(200,marks_export.pdf(document),'application/pdf',attachment=marks_export.file_name(data,'pdf',parts))
                    except RuntimeError as exc:self.reply(503,{'error':str(exc)})
            elif url.path == '/exports/educators-and-moderators.xlsx':
                import subject_staff
                self.reply(200,subject_staff.workbook(self.active_store().snapshot(),self.server.store.seed.get('school','')),
                           XLSX_MIME,attachment='Educators and moderators.xlsx')
            elif url.path == '/api/checklist':
                self.reply(200,checklist.overview(self.active_store(),query.get('code',[''])[0],int(query.get('term',['0'])[0] or 0)))
            elif url.path == '/api/library-lessons':
                self.reply(200,lesson_library.library_lessons(self.active_store(),query.get('code',[''])[0],int(query.get('term',['1'])[0]),query.get('library',[''])[0]))
            elif url.path == '/api/data-tree':
                import data_manage
                self.reply(200,data_manage.tree(self.active_store()))
            elif url.path == '/api/data':
                self.reply(200,{**data_admin.overview(self.server,self.active_store()),'excel':self.server.excel.status()})
            elif url.path == '/api/conversions':
                planner = self.active_store().snapshot()
                self.reply(200, {'available': converter.available(), 'files': converter.listing(),
                                 'subjects': converter.subjects(planner)})
            elif url.path == '/exports/conversions.zip':
                planner = self.active_store().snapshot()
                day = self.active_store().seed['default_date']
                code = query.get('code', [''])[0]
                templates = {f'{DATASETS[kind].label} - template.xlsx': dataset_workbook(planner, kind, False, day)[0]
                             for kind in ('atp', 'assessments')}
                data = converter.download(query.get('id', []), converter.subject(planner, code), templates)
                self.reply(200, data, 'application/zip', attachment='For an AI chat.zip')
            elif url.path == '/exports/library-templates.zip':
                self.reply(200, library_templates.download(query.get('id', [])), 'application/zip',
                           attachment='Lesson library templates.zip')
            elif url.path == '/api/libraries':
                self.reply(200,{'libraries':library_store.listing(),'folder':library_store.resource_folder()})
            elif url.path == '/library/source':
                p=library_store.source_path(query.get('id',[''])[0]);self.reply(200,p.read_bytes(),'application/pdf')
            elif url.path == '/api/state':
                planner = self.active_store().snapshot()
                state = planner.public_state()
                state['form_bells'] = [timetable_headers(planner, weekday) for weekday in (0, 4)]
                state['lesson_import'] = True
                state['library_subjects'] = library_store.codes_with_libraries(planner)
                state['data_catalog'] = data_catalog()
                state['frameworks'] = frameworks.catalogue()
                state['framework_for'] = framework_import.subject_frameworks(planner)
                state['windows'] = os.name == 'nt'
                state['version'] = VERSION
                self.reply(200, state)
            elif url.path == '/api/week':
                day = query.get('date', [self.active_store().seed['default_date']])[0]
                planner = self.active_store().snapshot()
                week = planner.week(day)
                self.reply(200, {**week, 'form': weekly_form(planner, week)})
            elif url.path == '/exports/weekly.xlsx':
                day = query.get('date', [self.active_store().seed['default_date']])[0]
                planner = self.active_store().snapshot()
                data, filename = (term_weekly_workbook(planner, query["term"][0]) if "term" in query
                                  else range_weekly_workbook(planner, query["from"][0], query.get("to", query["from"])[0]) if "from" in query
                                  else weekly_workbook(planner, day))
                self.reply(200, data, XLSX_MIME, attachment=filename)
            elif url.path == '/exports/timetable.xlsx':
                rotation = query.get('rotation', ['both'])[0]
                view = query.get('view', ['class'])[0]
                data, filename = timetable_workbook(self.active_store().snapshot(), rotation, view)
                self.reply(200, data, XLSX_MIME, attachment=filename)
            elif url.path == '/exports/lesson-plan-template.xlsx':
                day = query.get('date', [self.active_store().seed['default_date']])[0]
                data, filename = lesson_template(self.active_store().snapshot(), day)
                self.reply(200, data, XLSX_MIME, attachment=filename)
            elif url.path == '/api/frameworks/offer':
                group = query.get('group', [''])[0]
                fetched = curriculum.ensure(school.grade_of(group)) if school.grade_of(group) else []
                self.reply(200, {**framework_import.offer(self.active_store().snapshot(), group), 'downloaded': fetched})
            elif url.path == '/api/curriculum':
                self.reply(200, curriculum.offer())
            elif url.path == '/exports/atp-frameworks.zip':
                data, filename = frameworks.atp_versions_zip()
                self.reply(200, data, 'application/zip', attachment=filename)
            elif url.path == '/exports/framework.xlsx':
                data, filename = frameworks.workbook(query.get('id', [''])[0], query.get('kind', [''])[0])
                self.reply(200, data, XLSX_MIME, attachment=filename)
            elif url.path.startswith('/exports/data/') and url.path.endswith('.xlsx'):
                kind = url.path.removeprefix('/exports/data/').removesuffix('.xlsx')
                day = query.get('date', [self.active_store().seed['default_date']])[0]
                mode = query.get('mode', ['template'])[0]
                if mode not in ('template', 'saved'):
                    raise ValueError('Choose a template or saved data workbook.')
                data, filename = dataset_workbook(self.active_store().snapshot(), kind, mode == 'saved', day)
                self.reply(200, data, XLSX_MIME, attachment=filename)
            else:
                self.reply(404, {'error': 'Page not found.'})
        except ValueError as exc:
            self.reply(400, {'error': str(exc)})
        except (OSError, sqlite3.Error):
            traceback.print_exc()
            self.reply(500, {'error': 'Unable to read the local application or database.'})

    def do_POST(self):
        origin = self.headers.get('Origin')
        if not self.authenticated() or not self.valid_host() or origin != f"http://{self.headers.get('Host')}":
            self.reply(403, {'error': 'Open the planner in your local browser before saving.'})
            return
        route = urlsplit(self.path).path
        if getattr(self.server, 'phone', False) and route not in phone.PHONE_POST:
            self.reply(403, {'error': 'This is not available on a phone. Open it on your computer.'})
            return
        parts = route.split('/')
        is_import = len(parts) == 5 and parts[1:3] == ['api', 'import'] and parts[3] in DATASETS and parts[4] in ('preview', 'apply')
        import_apply = is_import and parts[4] == 'apply'
        if not is_import and not route.startswith('/api/change/'):
            self.reply(404, {'error': 'Page not found.'})
            return
        if self.headers.get_content_type() != 'application/json':
            self.reply(415, {'error': 'Use the planner to submit a change.'})
            return
        try:
            length = int(self.headers.get('Content-Length', '0'))
            cap = 4 * converter.MAX_BYTES // 3 + 10_000 if route == '/api/change/convert' else 4 * (school_pack.MAX_PACK // 3) + 200_000 if route in ('/api/change/pack-open', '/api/change/pack-make') else 21_000_000 if route.startswith('/api/change/library-import') else 3_000_000 if route in ('/api/change/school', '/api/change/school-timetable') else 50_000_000 if route in ('/api/change/restore-workspace','/api/change/check-workspace') else 4 * ((MAX_UPLOAD_BYTES + 2) // 3) + 110_000 if is_import else (2000000 if route.endswith(("/reschedule","/register")) else 40000)
            if not 0 < length <= cap:
                raise ValueError('The change is empty or too large.')
            record = json.loads(self.rfile.read(length))
            if not isinstance(record,dict):raise ValueError('Invalid request.')
            self.safety=''
            if import_apply or route.removeprefix('/api/change/') in BACKUP_FIRST:
                self.safety=workspace.safety_backup(self.server)
            if route=='/api/change/open-folder':
                if record.get('excel') is True:
                    excel_folder.folder(self.server).mkdir(parents=True,exist_ok=True)
                self.reply(200,data_admin.open_folder(self.server,excel_folder.folder(self.server) if record.get('excel') is True else None));return
            if route=='/api/change/data-preview':
                self.reply(200,data_admin.preview(self.active_store(),record));return
            if route=='/api/change/data-manage':
                import data_manage
                self.reply(200,data_manage.apply(self.active_store(),record));return
            if route=='/api/change/backup-settings':
                self.reply(200,workspace.save_auto_settings(self.server,record));return
            if route=='/api/change/data-remove':
                self.reply(200,data_admin.remove(self.active_store(),record));return
            if route=='/api/change/data-delete-backup':
                self.reply(200,data_admin.delete_backup(self.server,record.get('name')));return
            if route=='/api/change/data-reset':
                self.reply(200,data_admin.reset(self.server,record));return
            if route=='/api/change/pack-open':
                found=school_pack.open_pack(self.server,school_pack.decode(record.get('data'),school_pack.MAX_PACK,'Choose the school pack: a .zip file.'))
                try:found['mine']=school_pack.mine(self.active_store().snapshot())
                except (ValueError,sqlite3.Error):found['mine']=[]
                self.reply(200,found);return
            if route=='/api/change/pack-reopen':
                found=school_pack.reopen(self.server,record.get('id'))
                try:found['mine']=school_pack.mine(self.active_store().snapshot())
                except (ValueError,sqlite3.Error):found['mine']=[]
                self.reply(200,found);return
            if route=='/api/change/pack-preview':
                self.reply(200,school_pack.preview(self.server,self.active_store(),record));return
            if route=='/api/change/pack-apply':
                self.reply(200,school_pack.apply(self.server,self.active_store(),record));return
            if route=='/api/change/pack-make':
                store=self.active_store()
                from datetime import date as _date
                self.reply(200,school_pack.make(self.server,store,store.snapshot(),record,_date.today().isoformat()));return
            if route=='/api/change/curriculum-download':
                self.reply(200,curriculum.download(record.get('ids')));return
            if route=='/api/change/library-import-preview':
                self.reply(200,library_store.review(library_store.read_upload(record),[self.server.previous.snapshot(),self.server.store.snapshot()]));return
            if route=='/api/change/library-import-apply':
                self.reply(200,library_store.install(library_store.read_upload(record),record.get('receipt')));return
            if route=='/api/change/convert':
                self.reply(200,converter.convert(record.get('name',''),converter.read_upload(record)));return
            if route=='/api/change/convert-remove':
                self.reply(200,converter.remove(str(record.get('id',''))));return
            if route=='/api/change/library-remove':
                self.reply(200,library_store.remove(record.get('id')));return
            if route=='/api/change/library-folder':
                self.reply(200,library_store.set_resource_folder(record.get('folder')));return
            if route=='/api/change/library-preview':
                self.reply(200,lesson_library.preview(self.active_store(),record));return
            if route=='/api/change/library-apply':
                self.reply(200,lesson_library.apply(self.active_store(),record));return
            if route=='/api/change/timetable-preview':
                self.reply(200,timetable_change.preview(self.active_store(),record));return
            if route=='/api/change/timetable-apply':
                self.reply(200,timetable_change.apply(self.active_store(),record));return
            if route=='/api/change/library-fill-preview':
                self.reply(200,lesson_fill.preview(self.active_store(),record));return
            if route=='/api/change/library-fill-apply':
                self.reply(200,lesson_fill.apply(self.active_store(),record));return
            if route=='/api/change/weeks-preview':
                self.reply(200,weeks_change.preview(self.active_store(),record));return
            if route=='/api/change/weeks-apply':
                self.reply(200,weeks_change.apply(self.active_store(),record));return
            if route=='/api/change/library-edit':
                self.reply(200,library_browser.save_edit(self.active_store(),record));return
            if route=='/api/change/library-add-preview':
                self.reply(200,library_browser.add_preview(self.active_store(),record));return
            if route=='/api/change/library-add-apply':
                self.reply(200,library_browser.add_apply(self.active_store(),record));return
            if route=='/api/change/marks':
                self.reply(200,marks.save(self.active_store(),record));return
            if route=='/api/change/checklist':
                self.reply(200,checklist.save(self.active_store(),record));return
            if route=='/api/change/subject-topic':
                self.reply(200,lesson_library.set_topic(self.active_store(),record));return
            if route=='/api/change/subject-hold':
                self.reply(200,lesson_library.set_held(self.active_store(),record));return
            if route=='/api/change/teaching-choices':
                store=self.active_store()
                with closing(store.connect()) as c,c:
                    c.execute('BEGIN IMMEDIATE')
                    with store.journal(c,'Choose teaching subjects'):catalogue.apply(store,c,record)
                self.reply(200,{'ok':True});return
            if route=='/api/change/quit':
                self.reply(200,{'ok':True});threading.Thread(target=self.server.shutdown,daemon=True).start();return
            if route=='/api/change/phone':
                self.reply(200,self.server.phones.change(record));return
            if route=='/api/change/update-install':
                self.reply(200,updates.start());return
            if route=='/api/change/update-restart':
                self.reply(200,updates.restart(self.server));return
            if route=='/api/change/school':
                with closing(self.server.store.connect()) as c,c:
                    branding.create(c);info=branding.save(c,record)
                apply_school(self.server,info)
                self.reply(200,{'school':info['name'],'badge':branding.version(info['badge'])});return
            if route=='/api/change/install-launcher':
                self.reply(200,integration.install(ROOT));return
            if route in ('/api/change/check-workspace','/api/change/restore-workspace'):
                doc=data_admin.saved_backup(self.server,record.get('saved')) if isinstance(record.get('saved'),str) else record.get('backup')
                if route.endswith('/check-workspace'):
                    self.reply(200,{'summary':workspace.validate(doc,self.server)})
                else:
                    result=workspace.restore(self.server,doc,record.get('teacher'))
                    with closing(self.server.store.connect()) as c:apply_school(self.server,branding.read(c))
                    for store in (self.server.store,self.server.previous):store.seed['teacher']=record['teacher'].strip()
                    self.reply(200,result)
                return
            if route in ('/api/change/onboard','/api/change/profile'):
                name=workspace.check_name(record.get('teacher'))
                with closing(workspace.connection(self.server)) as c,c:
                    c.execute('BEGIN IMMEDIATE')
                    if route.endswith('/onboard'):
                        if workspace.profile(c):raise ValueError('This workspace is already set up. Reload to continue.')
                        group=record.get('group','')
                        sub=record.get('subject','')
                        code=record.get('code','')
                        import re
                        if group and not re.fullmatch(r'(?:R|[1-9]|1[0-2])[A-Z]{1,3}',group):raise ValueError('Choose a grade and up to three class letters.')
                        schema='prior' if self.active_store().seed['year']==2026 else 'main'
                        if group:c.execute(f'INSERT INTO {schema}.registers VALUES (?,?)',(group,'[]'))
                        if sub or code:
                            obj,_=self.active_store().snapshot().validate_change('activities',dict(code=code,name=sub,group=group,grid='Class',teaches=True))
                            c.execute(f'INSERT INTO {schema}.records VALUES (?,?,?)',('activities',obj['id'],json.dumps(obj)))
                    c.execute('INSERT OR REPLACE INTO main.staff VALUES (1,?)',(name,))
                    if route.endswith('/onboard') and record.get('school') is not None:
                        branding.create(c);school=branding.save(c,{'name':record.get('school')})
                    else:school=None
                for store in (self.server.store,self.server.previous):store.seed['teacher']=name
                if school:apply_school(self.server,school)
                self.reply(200,{'ok':True});return
            if route == '/api/change/register':
                name=record.get('name')
                rows=record.get('rows')
                if not isinstance(name,str) or not name.strip() or len(name)>80 or not isinstance(rows,list) or any(not isinstance(r,list) or len(r)!=11 or not all(isinstance(x,str) for x in r) or not all(r[1:3]) for r in rows):
                    raise ValueError('Enter a class name and learner surnames and names.')
                with closing(self.active_store().connect()) as conn,conn:
                    conn.execute('BEGIN IMMEDIATE')
                    original=record.get('original',name)
                    if not isinstance(original,str):
                        raise ValueError('Invalid original class.')
                    old=conn.execute('SELECT roster FROM registers WHERE name=?',(original,)).fetchone()
                    if (json.loads(old[0]) if old else None)!=record.get('previous'):
                        raise ValueError('Register changed. Reload before editing.')
                    if name!=original and conn.execute('SELECT 1 FROM registers WHERE name=?',(name,)).fetchone():
                        raise ValueError('A class with that name already exists.')
                    if name!=original or record.get('remove') is True:
                        conn.execute('DELETE FROM registers WHERE name=?',(original,))
                    if record.get('remove') is not True:
                        conn.execute('INSERT OR REPLACE INTO registers VALUES (?,?)',(name,json.dumps(rows)))
                    before=old[0] if old else None
                    after=None if record.get('remove') is True else json.dumps(rows)
                    delta=([['registers',original,before,None],['registers',name,None,after]] if name!=original else [['registers',name,before,after]])
                    changes=[row for row in delta if row[2]!=row[3]]
                    if changes:conn.execute('INSERT INTO history(label,delta) VALUES (?,?)',('Update class register',json.dumps(changes)))
                self.reply(200,{'saved':True})
                return
            if is_import:
                if not isinstance(record, dict) or not isinstance(record.get('workbook'), str):
                    raise ValueError('Choose an Excel .xlsx file to import.')
                confirmation = record.get('receipt') if import_apply else None
                if import_apply and (not isinstance(confirmation, str) or len(confirmation) != 64):
                    raise ValueError('Preview the workbook before importing.')
                try:
                    workbook = b64decode(record['workbook'], validate=True)
                except (Base64Error, ValueError) as exc:
                    raise ValueError('Choose a readable Excel .xlsx file.') from exc
                decisions = record.get('decisions') if import_apply else None
                if import_apply and not isinstance(decisions, dict):
                    raise ValueError('Review and choose the actions before importing.')
                self.reply(200, import_dataset(self.active_store(), parts[3], workbook, confirmation, decisions))
            else:
                self.reply(200, self.active_store().change(route.removeprefix('/api/change/'), record))
        except (json.JSONDecodeError, UnicodeDecodeError):
            self.reply(400, {'error': 'Invalid change data.'})
        except ValueError as exc:
            self.reply(400, {'error': str(exc)})
        except sqlite3.Error:
            traceback.print_exc()
            self.reply(500, {'error': 'Unable to save to the local database. Try again.'})
        except OSError:
            traceback.print_exc()
            self.reply(500, {'error': 'Unable to write to the planner folder. Check disk space and try again.'})


class Server(ThreadingHTTPServer):
    # On Windows this option would let a second planner share the same port.
    allow_reuse_address = os.name != 'nt'


def in_use(exc):
    """The port is taken (Windows reports this with its own error number)."""
    return exc.errno == errno.EADDRINUSE or getattr(exc, 'winerror', None) == 10048


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8765)
    parser.add_argument('--db', type=Path, default=ROOT / 'data' / 'planner.sqlite3')
    parser.add_argument('--no-browser', action='store_true')
    options = parser.parse_args()
    if not 0 <= options.port <= 65535:
        parser.error('Choose a port from 0 to 65535.')
    options.db.parent.mkdir(parents=True, exist_ok=True)
    library_store.configure(options.db.parent)
    converter.configure(options.db.parent)
    curriculum.configure(options.db.parent)
    seed = json.loads((ROOT / 'seed.json').read_text(encoding='utf-8'))
    store = Store(options.db, seed)
    store.initialize()
    try:
        server = Server(('127.0.0.1', options.port), Handler)
    except OSError as exc:
        if in_use(exc) and not options.no_browser:server=Server(('127.0.0.1',0),Handler)
        else:
            print(f'Could not open the planner: {exc}',file=sys.stderr);return 1
    with server:
        server.store = store
        dates = [('01-14','03-27'),('04-08','06-26'),('07-21','09-23'),('10-06','12-09')]
        other = dict(seed, year=2026, default_date='2026-01-14', workbook='Reference timetable',
                     settings={'anchor':'2026-01-12','confirmed':False},
                     terms=[dict(number=i,start='2026-'+a,end='2026-'+b) for i,(a,b) in enumerate(dates,1)],
                     plans=[], assessments=[], assessment_programme=[], proposed_exams_2027=None,
                     events=[dict(id='closed-'+d,date='2026-'+d,title=n,kind='Holiday') for d,n in
                     [('01-01',"New Year's Day"),('03-21','Human Rights Day'),('04-03','Good Friday'),('04-06','Family Day'),('04-27','Freedom Day'),('05-01',"Workers’ Day"),('06-15','Special school holiday'),('06-16','Youth Day'),('08-09',"Women’s Day"),('08-10','Public holiday'),('09-24','Heritage Day'),('12-16','Day of Reconciliation'),('12-25','Christmas Day'),('12-26','Day of Goodwill')]])
        server.previous = Store(options.db.with_name(options.db.stem+'-2026.sqlite3'),other)
        server.previous.initialize()
        for db in (server.previous,server.store):
            with closing(db.connect()) as c,c:c.execute('CREATE TABLE IF NOT EXISTS registers (name TEXT PRIMARY KEY,roster TEXT)')
        with closing(server.store.connect()) as c,c:
            c.execute('CREATE TABLE IF NOT EXISTS staff(id INTEGER PRIMARY KEY,name TEXT NOT NULL)')
            branding.create(c)
            for db in (server.store,server.previous):db.seed['teacher']=workspace.profile(c)
            apply_school(server,branding.read(c))
        for db in (server.store,server.previous):db.setup_school()
        keypath=options.db.with_suffix('.key')
        if not keypath.exists():
            with keypath.open('x') as f:f.write(secrets.token_urlsafe(32))
        server.token=keypath.read_text().strip()
        server.excel=excel_folder.Keeper(server)
        server.excel.touch()
        server.phones=phone.Manager(server, Handler, options.db.parent)
        server.phones.resume()
        options.db.with_suffix('.port').write_text(str(server.server_port))
        server.active_at=time.monotonic()
        address = f'http://127.0.0.1:{server.server_port}/open/{server.token}'
        print(f'Teacher Planner is running at {address}\nPress Ctrl+C to stop.\n', flush=True)
        if not options.no_browser:
            webbrowser.open(address)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print('\nTeacher Planner stopped.')
        server.phones.stop(remember=False)
        workspace.auto_backup(server)
    return 0


if __name__ == '__main__':
    sys.exit(main())
