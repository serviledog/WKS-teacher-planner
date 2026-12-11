"""Make a school timetable file for the planner from the aSc Timetables PDF exports.

    python3 -I build.py Class.pdf Educator.pdf "2027 Term 1" out.json

Needs pdfplumber (pip install pdfplumber). The PDFs are the school's "Class" and
"Educator" prints, one page per class or educator and rotation week. The file this
writes holds staff names, so it is shared with colleagues directly and is not kept
in this repository. Read the printed summary and check it against the PDFs."""
import json
import re
import sys

import pdfplumber

DAYS = ('Mo', 'Tu', 'We', 'Th', 'Fr')
TIME = re.compile(r'^\d{1,2}:\d{2}$')
TITLES = ('Mr', 'Mrs', 'Ms', 'Miss', 'Dr', 'Prof')
CLASS = re.compile(r'^(R|[1-9]|1[0-2])[A-Z]?$')


def code_of(name):
    """aSc's three-letter code: first initial and the first two letters of the surname (A vd Berg → AvB)."""
    parts = name.split()
    if len(parts) >= 4 and parts[-2].islower():
        return parts[1][0] + parts[-2][0] + parts[-1][0]
    return parts[1][0] + parts[-1][:2].upper()


def pages(path):
    """Each page as (heading, note at top right, rows of cells); a cell is a list of entries."""
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            words = page.extract_words(extra_attrs=['size'])
            head = ' '.join(w['text'] for w in words if w['size'] > 20 and w['top'] < 40)
            found = re.match(r'(.+), Week ([AB])$', head)
            if not found:
                continue
            note = ' '.join(w['text'] for w in words if w['top'] < 46 and w['x0'] > 600 and w['size'] < 12)
            vl = [l for l in page.lines if abs(l['x0'] - l['x1']) < 1 and l['bottom'] - l['top'] > 3]
            hl = [l for l in page.lines if abs(l['top'] - l['bottom']) < 1 and l['x1'] - l['x0'] > 3]
            left = min(l['x0'] for l in vl)
            days = sorted([w for w in words if w['text'] in DAYS and w['x0'] < 60 and w['size'] > 20], key=lambda w: w['top'])
            rowlines = sorted({round(l['top'], 1) for l in hl if l['x0'] <= left + 2})
            nums = [w for w in words if re.fullmatch(r'[1-8]', w['text']) and w['size'] > 12 and w['top'] < 120]
            probe = min(w['top'] for w in nums) + 15
            colx = sorted({round(l['x0'], 1) for l in vl if l['top'] <= probe <= l['bottom']})
            periods = list(zip(colx, colx[1:]))[1:]
            times = []
            for a, b in periods:
                found_times = [w['text'] for w in words if a <= w['x0'] < b and w['top'] < probe + 15 and TIME.match(w['text'])]
                times.append(found_times[:2])
            rows = []
            for d in days:
                top = max(y for y in rowlines if y <= d['top'] + 5)
                bot = min(y for y in rowlines if y > d['top'] + 5)
                xs = sorted({round(l['x0'], 1) for l in vl if l['top'] < bot - 3 and l['bottom'] > top + 3 and l['x0'] > colx[1] - 2})
                xs = [x for i, x in enumerate(xs) if i == 0 or x - xs[i - 1] > 2]
                row = [None] * len(periods)
                for x0, x1 in zip(xs, xs[1:]):
                    covers = [i for i, (a, b) in enumerate(periods) if a >= x0 - 2 and b <= x1 + 2]
                    mid = x0 + (x1 - x0) / 2
                    ys = sorted({round(l['top'], 1) for l in hl if top + 3 < l['top'] < bot - 3 and l['x0'] < mid < l['x1']})
                    bands = [top, *ys, bot]
                    entries, when = [], []
                    for y0, y1 in zip(bands, bands[1:]):
                        ws = [w for w in words if x0 - 1 <= w['x0'] < x1 - 1 and y0 - 1 <= w['top'] < y1 - 2]
                        stamp = [w for w in ws if TIME.match(w['text']) or (w['text'] == '-' and w['size'] < 9 and w['top'] - y0 < 10)]
                        when += [w['text'] for w in stamp if TIME.match(w['text'])]
                        rest = [w for w in ws if w not in stamp]
                        big = sorted((w for w in rest if w['size'] > 12), key=lambda w: (round(w['top']), w['x0']))
                        if not big:
                            continue
                        small = [w for w in rest if w['size'] <= 12]
                        label = [w for w in small if w['top'] < big[0]['top'] and w['x0'] - x0 > (x1 - x0) * .45]
                        info = sorted((w for w in small if w not in label), key=lambda w: (round(w['top']), w['x0']))
                        entries.append(dict(subject=' '.join(w['text'] for w in big), group=' '.join(w['text'] for w in label),
                                            info=[(w['x0'] - x0, w['text']) for w in info]))
                    for i in covers:
                        row[i] = dict(entries=entries, time=when[:2])
                rows.append(row)
            yield found[1], found[2], note, rows, times


def teachers(info, codes):
    out = []
    for offset, text in info:
        if offset < 30 and ('-' in text or text not in codes):
            continue  # the room, bottom left
        for token in re.split(r'[/,\s]+', text):
            if token in codes and token not in out:
                out.append(token)
    return out


def classes_in(info):
    out = []
    for offset, text in info:
        if offset < 30:
            continue
        for token in text.split('/'):
            if CLASS.match(token) and token not in out:
                out.append(token)
    return out


def main(class_pdf, educator_pdf, title, target):
    educator_pages = list(pages(educator_pdf))
    names = []
    for name, *_ in educator_pages:
        if name.split()[0] in TITLES and name not in names:
            names.append(name)
    codes = {code_of(name): name for name in names}
    if len(codes) != len(names):
        raise SystemExit('Two educators share a code; check code_of().')
    doc = {'kind': 'wks-school-timetable', 'version': 1, 'title': title, 'periods': {}, 'classes': {}, 'educators': []}
    register = {}
    for name, week, note, rows, times in pages(class_pdf):
        doc['periods'].setdefault('regular', [t for t in times])
        friday = [cell['time'] if cell and len(cell['time']) == 2 else times[i] for i, cell in enumerate(rows[4])]
        doc['periods'].setdefault('friday', friday)
        teacher = note.split(':', 1)[1].strip() if ':' in note else ''
        if teacher in names:
            register.setdefault(code_of(teacher), name)
        doc['classes'].setdefault(name, {})[week] = [[
            [dict(subject=e['subject'], group=e['group'], teachers=teachers(e['info'], codes)) for e in cell['entries']] if cell else []
            for cell in row] for row in rows]
    for name, week, note, rows, times in educator_pages:
        if name not in names:
            continue
        code = code_of(name)
        entry = next((e for e in doc['educators'] if e['code'] == code), None)
        if not entry:
            entry = {'code': code, 'name': name, 'register_class': register.get(code, '')}
            doc['educators'].append(entry)
        entry[week] = [[[dict(subject=e['subject'].split()[0], classes=classes_in(e['info'] + [(99, t) for t in e['subject'].split()[1:]])) for e in cell['entries']] if cell else []
                        for cell in row] for row in rows]
    with open(target, 'w', encoding='utf-8') as handle:
        json.dump(doc, handle, ensure_ascii=False, indent=1)
    print(f"{len(doc['educators'])} educators, {len(doc['classes'])} classes")
    print('Periods Mon-Thu:', doc['periods']['regular'])
    print('Periods Friday: ', doc['periods']['friday'])
    for item in doc['educators']:
        print(f"  {item['code']}  {item['name']}  register class {item['register_class'] or '-'}")


if __name__ == '__main__':
    if len(sys.argv) != 5:
        raise SystemExit(__doc__)
    main(*sys.argv[1:])
