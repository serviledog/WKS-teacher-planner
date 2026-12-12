"""Lesson library templates from the curriculum library (Lesson Library → Download templates).

For each chosen grade and subject: a library skeleton in the planner's lesson library format, made from the ATP
(modules and sections from its topics, one requirement per topic with its content and ATP pages, no lessons yet),
the ATP and POA workbooks and a prompt. A teacher gives the folder, with their textbook pages converted on
Settings → File converter, to an AI chat that writes the lessons. The skeleton is not a library by itself: the
planner only imports it once lessons have been added."""
import io
import json
import re
import zipfile

import frameworks
from converter import CHECKER, PROMPTS, ROOT

README = '''LESSON LIBRARY TEMPLATES

One folder per subject. Each holds:
- Lesson library template.json: the start of a lesson library in the planner's format, made from the DBE Annual
  Teaching Plan (ATP): a module and section for every ATP topic and the content each term must cover. It has no
  lessons yet, so the planner will not import it as it is.
- The ATP and POA workbooks for the subject.
- Prompt - Lesson library.txt: what to ask an AI chat (for example Claude) to write the lessons.

How to use it:
1. Convert your textbook (and anything else you teach from) on Settings → File converter, then choose
   "Download ZIP for an AI chat" there.
2. Open a new chat in an AI assistant that can work with files. Attach this subject's folder (as a ZIP) and the ZIP
   from the File converter.
3. Copy all of "Prompt - Lesson library.txt" into the chat and send it.
4. Import the library it gives you on Settings → Lesson libraries. The planner checks it and shows a preview first.

The format rules, an example lesson and the checker the planner uses are in this ZIP too.
These templates are starting points from the ATP. Check the lessons the AI writes before you teach from them.
'''


def _pages(text):
    return [int(n) for n in re.findall(r'\d+', str(text or ''))][:6] or [1]


def skeleton(unit):
    short, grade = unit['key'], str(unit['grade'])
    prefix = f'{short}{grade}'
    document = f'atp-{unit["id"]}'
    modules, requirements = [], []
    for term in range(1, 5):
        topics = [t for t in unit['topics'] if t['term'] == term]
        for number, topic in enumerate(topics, 1):
            module = f'{prefix}-T{term}-M{number:02d}'
            modules.append({'id': module, 'term': term, 'title': topic['title'][:140], 'scope': 'core',
                            'atp_pacing': topic.get('pacing', ''), 'atp_duration': topic.get('duration', ''),
                            'sections': [{'id': f'{module}-S01', 'title': topic['title'][:140]}]})
            content = topic.get('concepts') or topic.get('caps') or ''
            points = [re.sub(r'^\s*(?:[•‒–-]|o(?=\s))\s*', '', p).strip() for p in re.split(r'\n|•', content)]
            points = [p for p in points if p][:12]
            requirements.append({'id': f'{module}-R', 'module_id': module, 'section_id': f'{module}-S01',
                                 'title': topic['title'][:140], 'content_points': points, 'scope': 'core',
                                 'sources': [{'document_id': document, 'source': 'atp', 'pdf_pages': _pages(topic.get('source_pages')),
                                              'printed_pages': [], 'purpose': 'ATP topic, content and pacing'}],
                                 'review_status': 'draft_source_linked'})
    source = unit['sources'][0] if unit.get('sources') else {}
    return {
        'schema': 'wks.lesson-library.v1', 'id': f'{prefix}-TEMPLATE', 'revision': 1,
        'title': f'Grade {grade} {unit["subject"]}', 'subject_template': short, 'grade': grade, 'language': 'English',
        'review_status': 'draft_for_teacher_review', 'source_year': None, 'planning_year': None,
        'year_approval': 'Template from the DBE Annual Teaching Plan; check the year the ATP applies to.',
        'sources': [{'id': document, 'title': source.get('title', f'Annual Teaching Plan: {unit["subject"]}, Grade {grade}'),
                     'url': source.get('url', ''), 'role': 'annual teaching plan',
                     'note': 'Replace with the converted ATP document (its document_id and sha256) if you attach it.'}],
        'modules': modules, 'requirements': requirements, 'lessons': [], 'capacity': [],
        'decisions': [{'id': 'template', 'severity': 'note',
                       'text': 'TEMPLATE: modules and requirements come from the ATP. Add the lessons, link each to its '
                               'requirements and cite the documents you used.'}],
    }


def prompt(unit):
    short, grade = unit['key'], str(unit['grade'])
    return f'''I have attached a lesson library template for Grade {grade} {unit["subject"]}, made by the WKS Staff Planner from
the DBE Annual Teaching Plan (ATP), with the ATP and POA workbooks. I may also attach a ZIP from the planner's File
converter with my textbook and other documents converted to text (content.md per document, page by page, marked
"## PDF page N"; metadata.json gives each document's document_id and sha256).

Use your code and file tools: unzip, search the text with code rather than reading everything, and write real files I
can download. First check that you can read the files and create a file; if not, tell me and stop.

TASK: complete the lesson library in "Lesson library template.json".
- Keep its modules, sections and requirements (from the ATP) and their order. You may split a section in two.
- Add the lessons term by term in the ATP's order, using its pacing for the number of lessons (tell me the lesson
  length and lessons per week you assumed; if I have not said, 60 minutes). Link every lesson to its requirements.
- Use subject_template "{short}", grade "{grade}", the id prefix {short}{grade}- and the library id
  {short}{grade}-<school>-<planning year>. Set planning_year and source_year.
- Sources: for every document from the File converter, add a source with its document_id and sha256 exactly as in
  metadata.json and its pdf_page_count as pdf_pages. If I attached the ATP itself, use it in place of the template's
  ATP source. Cite real pages only.

Rules: never invent curriculum requirements, page numbers, exercise numbers, marks or dates. When the documents do
not say something, leave it blank and list it at the end.

''' + (PROMPTS / 'lesson-library-format.txt').read_text(encoding='utf-8') + '''
Check the finished file with the library checker in the template ZIP ("Library checker/check_library.py") and fix
what it reports. In the planner: Settings > Lesson libraries > Import a library (it shows a preview before saving).
'''


def download(ids):
    """ZIP of templates for the chosen frameworks (ids such as 7-MAT)."""
    if not isinstance(ids, list) or not ids or len(ids) > 60:
        raise ValueError('Choose at least one grade and subject.')
    out = io.BytesIO()
    top = 'Lesson library templates'
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr(f'{top}/Read me.txt', README)
        for unit_id in dict.fromkeys(ids):
            unit = frameworks.unit(unit_id)
            folder = f'{top}/Grade {unit["grade"]} {re.sub(r"[^A-Za-z0-9 ()-]+", " ", unit["subject"]).strip()}'
            z.writestr(f'{folder}/Lesson library template.json', json.dumps(skeleton(unit), ensure_ascii=False, indent=1))
            z.writestr(f'{folder}/Prompt - Lesson library.txt', prompt(unit))
            for kind, name in (('atp', 'ATP'), ('poa', 'POA')):
                blob = frameworks.workbook(unit_id, kind)
                z.writestr(f'{folder}/{name} - Grade {unit["grade"]} {unit["subject"]}.xlsx', blob[0] if isinstance(blob, tuple) else blob)
        z.write(PROMPTS / 'lesson-library-example.json', f'{top}/Lesson library - format example.json')
        z.write(PROMPTS / 'lesson-library-format.txt', f'{top}/Lesson library - format rules.txt')
        for file in CHECKER:
            z.write(PROMPTS / file if file == 'check_library.py' else ROOT / file, f'{top}/Library checker/{file}')
    return out.getvalue()
