import io, json, sys, tempfile, unittest, zipfile
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / 'planner'
sys.path.insert(0, str(APP))
import converter  # noqa: E402
from planner import Store  # noqa: E402


def text_pdf(pages):
    """A small PDF with one line of text per page (an empty string gives a page with no text)."""
    objects = ['<< /Type /Catalog /Pages 2 0 R >>', None, '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>']
    kids = []
    for text in pages:
        stream = f'BT /F1 12 Tf 72 720 Td ({text}) Tj ET' if text else ''
        objects.append(f'<< /Length {len(stream)} >>\nstream\n{stream}\nendstream')
        objects.append(f'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 3 0 R >> >> '
                       f'/Contents {len(objects)} 0 R >>')
        kids.append(f'{len(objects)} 0 R')
    objects[1] = f'<< /Type /Pages /Kids [{" ".join(kids)}] /Count {len(kids)} >>'
    out, offsets = b'%PDF-1.4\n', []
    for number, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += f'{number} 0 obj\n{body}\nendobj\n'.encode('latin-1')
    xref = len(out)
    out += f'xref\n0 {len(objects) + 1}\n0000000000 65535 f \n'.encode()
    out += b''.join(f'{o:010d} 00000 n \n'.encode() for o in offsets)
    out += f'trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n'.encode()
    return out


def word(paragraphs):
    """A minimal .docx. A paragraph of None is a page break; a list is a table row."""
    w = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
    body = []
    for p in paragraphs:
        if p is None:
            body.append('<w:p><w:r><w:br w:type="page"/></w:r></w:p>')
        elif isinstance(p, list):
            cells = ''.join(f'<w:tc><w:p><w:r><w:t>{c}</w:t></w:r></w:p></w:tc>' for c in p)
            body.append(f'<w:tbl><w:tr>{cells}</w:tr></w:tbl>')
        else:
            body.append(f'<w:p><w:r><w:t>{p}</w:t></w:r></w:p>')
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w') as z:
        z.writestr('[Content_Types].xml', '<Types/>')
        z.writestr('word/document.xml', f'<w:document xmlns:w="{w}"><w:body>{"".join(body)}</w:body></w:document>')
    return out.getvalue()


class Converter(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        converter.configure(self.folder)
        self.addCleanup(converter.configure, tempfile.gettempdir() + '/no-conversions-here')

    @unittest.skipUnless(converter.available(), 'pypdf is not installed')
    def test_pdf_pages_and_scanned_pages(self):
        data = text_pdf(['Fractions and decimals on this page', '', 'Ratio and rate in everyday problems'])
        result = converter.convert('ATP Maths 2026.pdf', data)
        self.assertEqual((result['type'], result['pages'], result['empty']), ('pdf', 3, [2]))
        self.assertTrue(result['id'].startswith('pdf-'))
        content = (self.folder / 'conversions' / result['id'] / 'content.md').read_text()
        self.assertIn('## PDF page 1', content)
        self.assertIn('Fractions and decimals', content)
        self.assertIn('[NO TEXT ON THIS PAGE', content)
        self.assertTrue((self.folder / 'conversions' / result['id'] / 'original.pdf').is_file())
        self.assertIn('2', (self.folder / 'conversions' / result['id'] / 'issues.md').read_text())
        self.assertEqual([f['id'] for f in converter.listing()], [result['id']])

    def test_word_parts_and_tables(self):
        result = converter.convert('Work schedule.docx', word(['Term 1', ['Week 1', 'Whole numbers'], None, 'Term 2']))
        self.assertEqual((result['type'], result['pages']), ('docx', 2))
        content = (self.folder / 'conversions' / result['id'] / 'content.md').read_text()
        self.assertIn('Week 1 | Whole numbers', content)
        self.assertIn('## Part 2', content)

    def test_refuses_other_files(self):
        for name, data in (('notes.txt', b'hello'), ('old.doc', b'\xd0\xcf\x11\xe0'), ('empty.pdf', b''),
                           ('broken.docx', b'PK not really')):
            with self.assertRaises(ValueError):
                converter.convert(name, data)

    def test_download_has_prompts_templates_and_checker(self):
        store = Store(self.folder / 'p.sqlite3', json.loads((APP / 'seed.json').read_text()))
        store.initialize()
        store.change('add-class', {'name': '7A', 'teaches': ['MAT']})
        planner = store.snapshot()
        self.assertIn('7A-MAT', [s['code'] for s in converter.subjects(planner)])
        doc = converter.convert('Work schedule.docx', word(['Term 1 Whole numbers']))
        blob = converter.download([doc['id']], converter.subject(planner, '7A-MAT'), {'Annual Teaching Plans - template.xlsx': b'x'})
        with zipfile.ZipFile(io.BytesIO(blob)) as z:
            names = z.namelist()
            library = z.read('For an AI chat/Prompt - Lesson library.txt').decode()
            atp = z.read('For an AI chat/Prompt - Annual Teaching Plan.txt').decode()
        for name in ('Read me.txt', 'Work schedule/content.md', 'Work schedule/metadata.json',
                     'Annual Teaching Plans - template.xlsx', 'Lesson library - format example.json',
                     'Library checker/check_library.py', 'Library checker/library_store.py'):
            self.assertIn('For an AI chat/' + name, names)
        self.assertIn('Mathematics for Grade 7', library)
        self.assertIn('MAT7-', library)
        self.assertIn('7A-MAT', atp)
        with self.assertRaises(ValueError):
            converter.download(['pdf-' + '0' * 64], {}, {})
        self.assertEqual(converter.remove(doc['id']), {'ok': True})
        self.assertEqual(converter.listing(), [])
        with self.assertRaises(ValueError):
            converter.remove('../outside')

    def test_checker_runs_on_the_example(self):
        import subprocess
        with tempfile.TemporaryDirectory() as folder:
            doc = converter.convert('x.docx', word(['x']))
            blob = converter.download([doc['id']], {}, {})
            zipfile.ZipFile(io.BytesIO(blob)).extractall(folder)
            top = Path(folder) / 'For an AI chat'
            run = subprocess.run([sys.executable, '-I', str(top / 'Library checker' / 'check_library.py'),
                                  str(top / 'Lesson library - format example.json')], capture_output=True, text=True)
            self.assertIn('errors', run.stdout)


if __name__ == '__main__':
    unittest.main()
