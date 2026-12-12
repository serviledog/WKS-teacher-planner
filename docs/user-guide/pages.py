"""Write the page of every chapter and section of the user guide, so each planner page can open its own part.
Usage: python3 pages.py guide.html User-guide.pdf guide-pages.json (build.sh runs it after the PDF)."""
import html
import json
import re
import sys

from pypdf import PdfReader


def squash(text):
    return re.sub(r'[^a-z0-9]+', '', html.unescape(text).lower())


def main(source, pdf, out):
    page_texts = [squash(page.extract_text() or '') for page in PdfReader(pdf).pages]
    headings = [re.sub(r'<[^>]+>', '', h) for h in re.findall(r'<h[12][^>]*>(.*?)</h[12]>', open(source, encoding='utf-8').read(), re.S)]
    found, at = {}, 0
    for title in headings:
        if title.strip() in ('WKS Staff Planner', 'Contents'):
            at = max(at, 2)  # the cover and the contents list name every section too
            continue
        key = squash(title)
        for number in range(at, len(page_texts)):
            if key and key in page_texts[number]:
                found.setdefault(html.unescape(title).strip(), number + 1)
                at = number
                break
        else:
            raise SystemExit(f'Section not found in the PDF: {title}')
    json.dump(found, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'{len(found)} sections')


if __name__ == '__main__':
    main(*sys.argv[1:4])
