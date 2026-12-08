"""Convert a PDF or Word file into page-cited text and ready-made prompts for an AI chat.

Text PDFs and Word (.docx) files only: scanned pages have no text layer and are listed for checking.
PDF reading uses pypdf, which the build scripts place in planner/vendor (see packaging/fetch-pypdf.sh).

Each conversion is kept in <data folder>/conversions/<document id>/ (content.md, metadata.json, issues.md,
original file), and in the resource folder's documents/ when one is set, so lesson libraries that cite the
document by its fingerprint can open it. download() packs chosen conversions with the prompts and templates."""
import base64, binascii, hashlib, io, json, re, sys, zipfile
from datetime import datetime, timezone
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parent
PROMPTS = ROOT / 'prompts'
CHECKER = ('check_library.py', 'library_store.py', 'catalogue.py', 'school.py', 'colours.py')
if (ROOT / 'vendor').is_dir() and str(ROOT / 'vendor') not in sys.path:
    sys.path.insert(0, str(ROOT / 'vendor'))

MAX_BYTES = 150_000_000
FEW = 20  # characters: a page with less text than this is probably scanned or a picture
TOOL = 'WKS Staff Planner converter (pypdf, no text recognition)'
W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
FOLDER = None


def configure(data_folder):
    global FOLDER
    FOLDER = Path(data_folder) / 'conversions'


def available():
    try:
        import pypdf  # noqa: F401
        return True
    except ImportError:
        return False


def _pdf_pages(data):
    try:
        import pypdf
    except ImportError as error:
        raise ValueError('PDF reading is not included in this copy of the planner. Install the latest version.') from error
    try:
        reader = pypdf.PdfReader(io.BytesIO(data))
        if reader.is_encrypted and not reader.decrypt(''):
            raise ValueError('This PDF is password-protected. Save a copy without a password and try again.')
        pages = []
        for page in reader.pages:
            try:
                pages.append(page.extract_text() or '')
            except Exception:  # one damaged page should not stop the rest
                pages.append('')
        return pages
    except ValueError:
        raise
    except Exception as error:
        raise ValueError('This PDF could not be read. It may be damaged; try saving it again from the original.') from error


def _docx_parts(data):
    """Word has no fixed pages: split at page breaks and number the parts."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            root = ElementTree.fromstring(archive.read('word/document.xml'))
    except (zipfile.BadZipFile, KeyError, ElementTree.ParseError) as error:
        raise ValueError('This Word file could not be read. Save it as a .docx file and try again.') from error
    parts, lines = [], []

    def text(element):
        out = []
        for node in element.iter():
            if node.tag == W + 't':
                out.append(node.text or '')
            elif node.tag == W + 'tab':
                out.append('\t')
            elif node.tag == W + 'br' and node.get(W + 'type') != 'page':
                out.append('\n')
        return ''.join(out)

    body = root.find(W + 'body')
    for block in (body if body is not None else []):
        if block.tag == W + 'p':
            if any(br.get(W + 'type') == 'page' for br in block.iter(W + 'br')) and lines:
                parts.append('\n'.join(lines)); lines = []
            lines.append(text(block))
        elif block.tag == W + 'tbl':
            for row in block.iter(W + 'tr'):
                lines.append(' | '.join(text(cell).strip() for cell in row.iter(W + 'tc')))
            lines.append('')
    parts.append('\n'.join(lines))
    return [p.strip('\n') for p in parts]


def read_upload(body):
    try:
        return base64.b64decode(body.get('data') or '', validate=True)
    except (binascii.Error, TypeError, ValueError) as error:
        raise ValueError('The file could not be read. Choose it again.') from error


def subjects(planner):
    """The class subjects this teacher teaches, for choosing who the prompts are for."""
    return [dict(code=s['code'], name=f"{s['group']} {s['name']}") for s in planner.subjects.values()
            if s.get('grid') == 'Class' and s.get('teaches')]


def subject(planner, code):
    s = planner.subjects.get(code)
    if not s:
        return {}
    grade = re.match(r'(R|\d+)', s.get('group') or '')
    return dict(code=code, name=s['name'], grade=grade.group(1) if grade else '', short=s.get('short_code') or '',
                prefix=f"{s.get('short_code') or ''}{grade.group(1) if grade else ''}")


def _plain(name):
    return re.sub(r'\s+', ' ', re.sub(r'[\\/:*?"<>|\x00-\x1f]', ' ', name)).strip(' .') or 'document'


def convert(filename, data):
    """Convert one file and keep the result. Returns its summary."""
    if FOLDER is None:
        raise ValueError('The planner is not ready to convert files. Restart it and try again.')
    if not data or len(data) > MAX_BYTES:
        raise ValueError('Choose a PDF or Word file of up to 150 MB.')
    name = _plain(Path(str(filename)).name)
    if data[:5] == b'%PDF-':
        kind, unit, pages = 'pdf', 'PDF page', _pdf_pages(data)
    elif data[:2] == b'PK' and name.lower().endswith('.docx'):
        kind, unit, pages = 'docx', 'Part', _docx_parts(data)
    else:
        raise ValueError('Choose a PDF or a Word (.docx) file. Older .doc files need saving as .docx first.')
    sha = hashlib.sha256(data).hexdigest()
    key = f'pdf-{sha}' if kind == 'pdf' else f'docx-{sha}'
    few = FEW if kind == 'pdf' else 1  # Word text is never scanned; only a part with no text at all is listed
    empty = [n for n, text in enumerate(pages, 1) if len(text.strip()) < few]
    title = re.sub(r'\.(pdf|docx)$', '', name, flags=re.I)
    fence = '````'
    md = [f'# {title}', '', f'Converted from {name} on {datetime.now(timezone.utc):%Y-%m-%d}. '
          f'{len(pages)} {unit.lower()}s. Each section below is one {unit.lower()}, marked "## {unit} N".',
          'Text only: tables lose their layout, and formulas, diagrams and pictures must be checked in the original.', '']
    for number, text in enumerate(pages, 1):
        md += [f'## {unit} {number}', '', fence + 'text', text.strip() or '[NO TEXT ON THIS PAGE: check the original]', fence, '']
    metadata = dict(schema_version=1, document_id=key, title=title, original_filename=name, original_sha256=sha,
                    file_type=kind, pdf_page_count=len(pages) if kind == 'pdf' else None,
                    part_count=len(pages) if kind == 'docx' else None, pages_without_text=empty,
                    conversion_tool=TOOL, converted_at=datetime.now(timezone.utc).isoformat(timespec='seconds'),
                    review_status='unreviewed')
    issues = ['# Pages to check', '']
    if empty:
        issues += [f'These {unit.lower()}s have little or no text. They are probably scanned pages or pictures, '
                   'so their content is not in content.md:', '', ', '.join(map(str, empty))]
    else:
        issues.append(f'Every {unit.lower()} has text. Tables, formulas and diagrams still need checking against the original.')
    files = {'content.md': '\n'.join(md), 'metadata.json': json.dumps(metadata, indent=1, ensure_ascii=False),
             'issues.md': '\n'.join(issues) + '\n'}
    original = 'original.pdf' if kind == 'pdf' else 'original.docx'
    for base in [FOLDER] + ([Path(_resource_folder()) / 'documents'] if _resource_folder() else []):
        target = base / key
        target.mkdir(parents=True, exist_ok=True)
        for file, text in files.items():
            (target / file).write_text(text, encoding='utf-8')
        if not (target / original).is_file():
            (target / original).write_bytes(data)
    return _summary(metadata)


def _resource_folder():
    try:
        import library_store
        folder = library_store.resource_folder()
        return folder if folder and Path(folder).is_dir() else None
    except Exception:
        return None


def _summary(m):
    return dict(id=m['document_id'], title=m['title'], file=m['original_filename'], type=m['file_type'],
                pages=m['pdf_page_count'] or m['part_count'], empty=m['pages_without_text'], converted=m['converted_at'])


def listing():
    if FOLDER is None or not FOLDER.is_dir():
        return []
    out = []
    for meta in FOLDER.glob('*/metadata.json'):
        try:
            out.append(_summary(json.loads(meta.read_text(encoding='utf-8'))))
        except (OSError, ValueError, KeyError):
            continue
    return sorted(out, key=lambda d: d['converted'], reverse=True)


def remove(key):
    target = FOLDER / key if FOLDER else None
    if not target or not re.fullmatch(r'(pdf|docx)-[0-9a-f]{64}', key) or not target.is_dir():
        raise ValueError('That converted file was not found.')
    for file in target.iterdir():
        file.unlink()
    target.rmdir()
    return dict(ok=True)


def _prompts(docs, subject):
    names = '\n'.join(f'- {d["title"]}: folder "{d["folder"]}" ({d["pages"]} {"PDF pages" if d["type"] == "pdf" else "parts"})' for d in docs)
    who = (subject['name'] + (f' for Grade {subject["grade"]}' if subject.get('grade') else '')
           if subject.get('name') else 'the subject and grade I name below')
    ids = (f'Use subject_template "{subject["short"]}", grade "{subject["grade"]}" and the id prefix {subject["prefix"]}- '
           f'(library id e.g. {subject["prefix"]}-WKS-<planning year>).\n' if subject.get('grade') and subject.get('short') else '')
    code = subject.get('code') or '<subject code from the Activity Reference tab>'
    intro = f'''I have attached a ZIP made by the WKS Staff Planner. It holds these documents, converted to text:
{names}

In each document folder, content.md has the text one page at a time, marked "## PDF page N" (Word files: "## Part N").
metadata.json has the document id and fingerprint (sha256). issues.md lists pages with no text (usually scanned pages):
do not guess what is on those pages; tell me which ones you needed.

Use your code and file tools: unzip, search the text with code rather than reading everything, and write real
files I can download. First check that you can read the files and create a file; if not, tell me and stop.

Rules: never invent curriculum requirements, page numbers, exercise numbers, marks or dates. When the documents do
not say something, leave it blank and list it at the end. Cite PDF pages for what you use. Text taken from PDFs loses
table layouts, formulas and diagrams: say where I should check the original.
'''
    atp = intro + f'''
TASK: the Annual Teaching Plan for {who}.

Fill in the attached workbook "Annual Teaching Plans - template.xlsx" (sheet "ATP Topics"). Keep rows 1 to 4 exactly
as they are, including the headings on row 4, and start at row 5. One row per topic, per term, in teaching order.
- Record ID: leave blank.
- Subject code: {code} (the codes are listed on the Activity Reference tab).
- Term: 1 to 4. Topic title: the topic as the ATP names it. Week or pacing: as the ATP gives it, e.g. "Weeks 1-3".
- Duration or teaching time: the hours or lessons the ATP gives.
- Core concepts and content, Skills and values, Prerequisite knowledge, Learning objectives: from CAPS and the ATP,
  as numbered points.
- Teaching and learning activities, Resources: suggestions from the documents (name the textbook and its pages).
- Informal assessment, Formal assessment or SBA: only what the documents state (task, marks, term).
- Source document, Source edition or year, Source pages: where each row comes from (e.g. "ATP 2026 p. 3").
- Languages only: Listening and Speaking, Reading and Viewing, Writing and Presenting, Language Structures and Conventions.
Each cell holds at most 3,000 characters (titles 140).

Give me the filled workbook to download, then a short list of anything the documents did not give.
In the planner: Import/Export > Annual Teaching Plans > Import workbook (it shows a preview before saving).
'''
    library = intro + f'''
TASK: a lesson library for {who}, in the planner's lesson library format.
{ids}
Plan the lessons term by term in the order the ATP gives, using its time allocation for the number of lessons
(tell me the lesson length and lessons per week you assumed). Group lessons into modules by ATP topic, with one
or more sections per module.

SOURCES: each document folder's metadata.json gives a document_id and sha256. Use them exactly as a source's id and
sha256 in the library, so the planner can open the pages a lesson cites. Cite PDF pages ("## PDF page N").
Give each source its pdf_pages from pdf_page_count in metadata.json. Word files have no fixed pages: use their part numbers
("## Part N") as pdf_pages and their part_count as the source's pdf_pages.

''' + (PROMPTS / 'lesson-library-format.txt').read_text(encoding='utf-8') + '''
In the planner: Settings > Lesson libraries > Import a library (it shows a preview before saving).
'''
    assessments = intro + f'''
TASK: the Programme of Assessment for {who}.

Fill in the attached workbook "Assessments - template.xlsx" (sheet "Assessments"). Keep rows 1 to 4 exactly as they
are and start at row 5. One row per formal assessment task stated in the documents.
- Record ID: leave blank. Subject code: {code}. Term: 1 to 4. Task type: as the documents name it (test,
  assignment, practical, project, examination...).
- Maximum marks: only if a document states it; otherwise leave blank.
- Window start and end, moderation dates: leave blank (the school sets dates). Status: Draft.
- Assessment content and scope, Mark allocation, Suggested timing, Assessment source: from the documents, with pages.
In the planner: Import/Export > Assessments > Import workbook.
'''
    return {'Prompt - Annual Teaching Plan.txt': atp, 'Prompt - Lesson library.txt': library,
            'Prompt - Assessment programme.txt': assessments}


def download(keys, subject, templates):
    """ZIP with the chosen conversions, the prompts and the templates. templates: {file name: bytes}."""
    docs = []
    for key in keys:
        folder = FOLDER / key if FOLDER else None
        if not folder or not re.fullmatch(r'(pdf|docx)-[0-9a-f]{64}', key) or not (folder / 'metadata.json').is_file():
            raise ValueError('A chosen file has not been converted. Convert it again.')
        meta = json.loads((folder / 'metadata.json').read_text(encoding='utf-8'))
        docs.append(dict(_summary(meta), folder=_plain(meta['title'])[:80], path=folder))
    if not docs:
        raise ValueError('Choose at least one converted file.')
    seen = set()
    for d in docs:
        while d['folder'] in seen:
            d['folder'] += ' (2)'
        seen.add(d['folder'])
    out = io.BytesIO()
    top = 'For an AI chat'
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr(f'{top}/Read me.txt', README)
        for d in docs:
            for file in ('content.md', 'metadata.json', 'issues.md'):
                z.write(d['path'] / file, f'{top}/{d["folder"]}/{file}')
        for file, text in _prompts(docs, subject).items():
            z.writestr(f'{top}/{file}', text)
        for file, blob in templates.items():
            z.writestr(f'{top}/{file}', blob)
        z.write(PROMPTS / 'lesson-library-example.json', f'{top}/Lesson library - format example.json')
        for file in CHECKER:
            z.write(PROMPTS / file if file == 'check_library.py' else ROOT / file, f'{top}/Library checker/{file}')
    return out.getvalue()


README = '''WHAT THIS IS

The text of your documents, converted by the WKS Staff Planner, with prompts for an AI chat (for example Claude).

1. Open a new chat in an AI assistant that can work with files (in Claude: a chat with code execution and file creation).
2. Attach this whole ZIP.
3. Open the prompt you need, copy all of it into the chat and send it:
   - Prompt - Annual Teaching Plan.txt: fills the ATP workbook.
   - Prompt - Lesson library.txt: writes a lesson library.
   - Prompt - Assessment programme.txt: fills the assessments workbook.
4. Download what the chat makes and import it in the planner. The planner always shows a preview first.

Check the result before you rely on it: the AI works from the converted text, which loses table layouts, formulas
and diagrams. issues.md in each folder lists pages that had no text (usually scanned pages).
'''
