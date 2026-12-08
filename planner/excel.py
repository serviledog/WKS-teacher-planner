"""Portable XLSX downloads for this local app. No Excel or Python package is required."""

from datetime import date, timedelta
from dataclasses import dataclass, field
from io import BytesIO
from itertools import accumulate
import re
from xml.sax.saxutils import escape, quoteattr
from zipfile import ZIP_DEFLATED, ZipFile

from forms import DAYS, DAY_FIELDS, FIELDS, WEEK_COLUMN_WIDTHS, compact, format_date, time_range, timetable_headers, weekly_form, wrapped
from planner import DAY_COMMITMENTS, WEEKLY_FIELDS

MAIN = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
OFFICE_REL = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
PACKAGE_REL = 'http://schemas.openxmlformats.org/package/2006/relationships'
XLSX_MIME = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
INVALID_XML = re.compile(r'[^\x09\x0a\x0d\x20-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]')

# Style indexes used by both printed sheets.
PLAIN, TITLE, SUBTITLE, HEADER, DAY, LESSON, CLOSED, SUMMARY, FOOTER, GRID, FIXED, DETAIL, DENSE, BREAK, VERTICAL_BREAK = range(15)
LESSON_SUBJECT, LESSON_CLASS, LESSON_BODY, DENSE_BODY = range(15, 19)


def text_xml(value):
    return escape(INVALID_XML.sub('', str(value)))


def column_name(number):
    letters = ''
    while number:
        number, rem = divmod(number - 1, 26)
        letters = chr(65 + rem) + letters
    return letters


def address(row, col):
    return f'{column_name(col)}{row}'


@dataclass
class Sheet:
    name: str
    widths: list[float]
    orientation: str = 'portrait'
    scale: int = 95
    hidden: bool = False
    freeze_rows: int = 0
    rows: dict = field(default_factory=dict)
    heights: dict = field(default_factory=dict)
    merges: list = field(default_factory=list)
    breaks: list = field(default_factory=list)

    column_break: int = 0

    def put(self, row, col, value, style):
        self.rows.setdefault(row, {})[col] = (value, style)

    def bar(self, row, col, end, value, style):
        self.box(row, col, row, end, value, style)

    def box(self, row, col, bottom, right, value, style):
        for y in range(row, bottom + 1):
            for x in range(col, right + 1):
                self.put(y, x, value if (y, x) == (row, col) else '', style)
        if bottom > row or right > col:
            self.merges.append(f'{address(row, col)}:{address(bottom, right)}')

    @property
    def print_area(self):
        end = address(max(self.rows), len(self.widths))
        return '$A$1:$' + re.sub(r'(\d+)$', r'$\1', end)

    def xml(self):
        columns = ''.join(f'<col min="{i}" max="{i}" width="{width}" customWidth="1"/>'
                          for i, width in enumerate(self.widths, 1))
        rows = []
        for number, cells in sorted(self.rows.items()):
            height = f' ht="{self.heights[number]}" customHeight="1"' if number in self.heights else ''
            encoded = []
            for col, (value, style) in sorted(cells.items()):
                coord = address(number, col)
                if isinstance(value, (int, float)):
                    encoded.append(f'<c r="{coord}" s="{style}"><v>{value}</v></c>')
                elif value:
                    # Always emit text as text, including teacher notes that start with "=".
                    encoded.append(f'<c r="{coord}" s="{style}" t="inlineStr"><is><t xml:space="preserve">'
                                   f'{text_xml(value)}</t></is></c>')
                else:
                    encoded.append(f'<c r="{coord}" s="{style}"/>')
            rows.append(f'<row r="{number}"{height}>{"".join(encoded)}</row>')
        merges = ''
        if self.merges:
            cells = ''.join(f'<mergeCell ref="{ref}"/>' for ref in self.merges)
            merges = f'<mergeCells count="{len(self.merges)}">{cells}</mergeCells>'
        breaks = ''
        if self.breaks:
            items = ''.join(f'<brk id="{row}" min="0" max="16383" man="1"/>' for row in self.breaks)
            count = len(self.breaks)
            breaks = f'<rowBreaks count="{count}" manualBreakCount="{count}">{items}</rowBreaks>'
        if self.column_break:
            breaks+=f'<colBreaks count="1" manualBreakCount="1"><brk id="{self.column_break}" min="0" max="1048575" man="1"/></colBreaks>'
        view = '<sheetView showGridLines="0" workbookViewId="0"/>'
        if self.freeze_rows:
            first = self.freeze_rows + 1
            view = ('<sheetView showGridLines="0" workbookViewId="0">'
                    f'<pane ySplit="{self.freeze_rows}" topLeftCell="A{first}" activePane="bottomLeft" state="frozen"/>'
                    f'<selection pane="bottomLeft" activeCell="A{first}" sqref="A{first}"/></sheetView>')
        return (f'<worksheet xmlns="{MAIN}"><sheetPr><pageSetUpPr fitToPage="0"/></sheetPr>'
                f'<sheetViews>{view}</sheetViews>'
                f'<sheetFormatPr defaultRowHeight="15"/><cols>{columns}</cols>'
                f'<sheetData>{"".join(rows)}</sheetData>{merges}'
                '<printOptions horizontalCentered="1"/>'
                '<pageMargins left="0.29" right="0.29" top="0.35" bottom="0.35" header="0.15" footer="0.15"/>'
                f'<pageSetup paperSize="9" orientation="{self.orientation}" scale="{self.scale}"/>'
                f'{breaks}</worksheet>')


def style_xml():
    fonts = [(10, False, '25392F'), (21, True, '183C31'), (11, True, '24483C'),
             (10, True, '25473C'), (9, False, '20332B'), (8, False, '465D53'),
             (8, False, '20332B'), (8, True, '25473C')]
    font_data = ''.join(f'<font>{"<b/>" if bold else ""}<sz val="{size}"/>'
                        f'<color rgb="FF{colour}"/><name val="Calibri"/><family val="2"/></font>'
                        for size, bold, colour in fonts)
    fill_data = '<fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill>'
    fills = ('E9F1ED', 'F7F8F6', 'EDF0ED', 'FBFCFB', 'F0EDE2')
    for colour in fills:
        fill_data += f'<fill><patternFill patternType="solid"><fgColor rgb="FF{colour}"/><bgColor indexed="64"/></patternFill></fill>'
    border_edges = ((), ('left', 'right', 'top', 'bottom'),
                    ('left', 'top'), ('right', 'top'), ('left', 'right', 'bottom'))
    borders = ''.join('<border>' + ''.join(
        f'<{edge} style="thin"><color rgb="FFA3B6AC"/></{edge}>' if edge in drawn else f'<{edge}/>'
        for edge in ('left', 'right', 'top', 'bottom')) + '<diagonal/></border>'
        for drawn in border_edges)
    definitions = [
        (0, 0, 0, 'left', 'center'), (1, 0, 0, 'left', 'center'), (2, 0, 0, 'left', 'center'),
        (3, 2, 1, 'center', 'center'), (3, 2, 1, 'center', 'center'),
        (4, 0, 1, 'left', 'top'), (4, 4, 1, 'center', 'center'),
        (5, 3, 1, 'left', 'center'), (5, 0, 0, 'left', 'center'),
        (0, 0, 1, 'center', 'center'), (4, 4, 1, 'center', 'center'),
        (0, 0, 1, 'left', 'top'),
        (6, 0, 1, 'left', 'top'),
        (3, 6, 1, 'center', 'center'), (3, 6, 1, 'center', 'center'),
        (7, 0, 2, 'left', 'center'), (5, 0, 3, 'right', 'center'),
        (4, 0, 4, 'left', 'top'), (6, 0, 4, 'left', 'top'),
    ]
    rotated = ' textRotation="90"'
    xfs = ''.join(f'<xf numFmtId="0" fontId="{font}" fillId="{fill}" borderId="{border}" xfId="0"'
                  ' applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1">'
                  f'<alignment horizontal="{horizontal}" vertical="{vertical}" wrapText="1"'
                  f'{rotated if style == VERTICAL_BREAK else ""}/></xf>'
                  for style, (font, fill, border, horizontal, vertical) in enumerate(definitions))
    return (f'<styleSheet xmlns="{MAIN}"><fonts count="{len(fonts)}">{font_data}</fonts>'
            f'<fills count="{len(fills) + 2}">{fill_data}</fills><borders count="{len(border_edges)}">{borders}</borders>'
            '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
            f'<cellXfs count="{len(definitions)}">{xfs}</cellXfs>'
            '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>'
            '</styleSheet>')


def workbook_bytes(sheets):
    names, areas, links, types = [], [], [], []
    for index, sheet in enumerate(sheets, 1):
        visibility = ' state="hidden"' if sheet.hidden else ''
        names.append(f'<sheet name={quoteattr(sheet.name)} sheetId="{index}"{visibility} r:id="rId{index}"/>')
        if not sheet.hidden:
            areas.append(f'<definedName name="_xlnm.Print_Area" localSheetId="{index - 1}">'
                         f"'{text_xml(sheet.name)}'!{sheet.print_area}</definedName>")
        links.append(f'<Relationship Id="rId{index}" Type="{OFFICE_REL}/worksheet" Target="worksheets/sheet{index}.xml"/>')
        types.append(f'<Override PartName="/xl/worksheets/sheet{index}.xml" '
                     'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>')
    template = BytesIO()
    with ZipFile(template, 'w', compression=ZIP_DEFLATED) as archive:
        archive.writestr('[Content_Types].xml',
                         '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                         '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                         '<Default Extension="xml" ContentType="application/xml"/>'
                         '<Override PartName="/xl/workbook.xml" '
                         'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
                         '<Override PartName="/xl/styles.xml" '
                         'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
                         f'{"".join(types)}</Types>')
        archive.writestr('_rels/.rels', f'<Relationships xmlns="{PACKAGE_REL}">'
                         f'<Relationship Id="rId1" Type="{OFFICE_REL}/officeDocument" Target="xl/workbook.xml"/>'
                         '</Relationships>')
        archive.writestr('xl/workbook.xml', f'<workbook xmlns="{MAIN}" xmlns:r="{OFFICE_REL}">'
                         '<bookViews><workbookView activeTab="0"/></bookViews>'
                         f'<sheets>{"".join(names)}</sheets><definedNames>{"".join(areas)}</definedNames></workbook>')
        archive.writestr('xl/_rels/workbook.xml.rels', f'<Relationships xmlns="{PACKAGE_REL}">'
                         f'{"".join(links)}<Relationship Id="rId{len(sheets) + 1}" '
                         f'Type="{OFFICE_REL}/styles" Target="styles.xml"/></Relationships>')
        archive.writestr('xl/styles.xml', style_xml())
        for index, sheet in enumerate(sheets, 1):
            archive.writestr(f'xl/worksheets/sheet{index}.xml', sheet.xml())
    return template.getvalue()


def full_lesson_sheet(planner, week):
    titles = ['Date', 'Time', 'Subject', 'Class', 'Status', 'Lesson title', 'ATP topic']
    titles.extend(label for _, _, label in FIELDS)
    titles.extend(f'Weekly {label.lower()}' for _, label, _ in WEEKLY_FIELDS)
    widths = [15, 16, 27, 13, 15, 30, 30] + [34] * (len(FIELDS) + len(WEEKLY_FIELDS))
    sheet = Sheet('Full lesson notes', widths, hidden=True)
    for index, title in enumerate(titles, 1):
        sheet.put(1, index, title, HEADER)
    row = 2
    for day in week['days']:
        for item in day['items']:
            if item['kind'] != 'lesson':
                continue
            plan = item['plan'] or {}
            topic = planner.data['topics'].get(plan.get('topic'), {})
            cells = [day['date'], time_range(item), item['name'], item['group'], plan.get('status', ''),
                     plan.get('title', ''), topic.get('title', '')]
            cells.extend(plan.get(key, '') for key, _, _ in FIELDS)
            cells.extend(plan.get(key, '') for key, _, _ in WEEKLY_FIELDS)
            for index, value in enumerate(cells, 1):
                sheet.put(row, index, value, DETAIL)
            sheet.heights[row] = min(370, max(29, 12 * max(len(str(value)) // 34 + 1 for value in cells)))
            row += 1
    row += 1
    sheet.heights[row] = 34
    day_fields = [*DAY_FIELDS, *((key, label) for key, label, _ in DAY_COMMITMENTS)]
    headings = ['Day notes', *('Administration' if key == 'admin' else label for key, label in day_fields)]
    for index, label in enumerate(headings, 1):
        sheet.put(row, index, label, HEADER)
    for day in week['days']:
        row += 1
        saved = planner.data['daily'].get(day['date'], {})
        cells = [day['date'], *(saved.get(key, '') for key, _ in day_fields)]
        for index, value in enumerate(cells, 1):
            sheet.put(row, index, value, DETAIL)
        sheet.heights[row] = min(370, max(34, 12 * max(len(wrapped(value, int(width - 2)))
                                                     for value, width in zip(cells, widths))))
    return sheet


WEEK_CLASS_WIDTH = 8


def weekly_excel_tracks(pages):
    bounds = tuple(accumulate(WEEK_COLUMN_WIDTHS, initial=0))
    edges = set(bounds)
    for page in pages:
        for day in page['days']:
            track = 1
            for position in day['positions']:
                track += position['span']
                if 'index' in position:
                    edges.add(bounds[track] - WEEK_CLASS_WIDTH)
    edges = sorted(edges)
    widths = [end - start for start, end in zip(edges, edges[1:])]
    return widths, bounds, {edge: index + 1 for index, edge in enumerate(edges)}


def write_weekly_lessons(sheet, row, bottom, col, last, class_col, cell):
    lessons = cell['lessons']
    style = DENSE_BODY if cell['dense'] else LESSON_BODY
    for index, lesson in enumerate(lessons):
        head = row + index * 2
        body_end = head + 1 if index < len(lessons) - 1 else bottom
        sheet.bar(head, col, class_col - 1, lesson['heading'], LESSON_SUBJECT)
        group = compact(lesson['group'], WEEK_CLASS_WIDTH)
        sheet.bar(head, class_col, last, group, LESSON_CLASS)
        sheet.box(head + 1, col, body_end, last, '\n'.join(lesson['lines']), style)


def weekly_sheets(planner, week):
    form = weekly_form(planner, week)
    widths, bounds, columns = weekly_excel_tracks(form['pages'])
    sheet = Sheet('Weekly Plan', widths, scale=94)
    end = len(widths)
    row = 1
    for page in form['pages']:
        sheet.bar(row, 1, end, form['title'], TITLE)
        sheet.heights[row] = 29
        sheet.bar(row + 1, 1, end, f"{form['context']}  ·  Page {page['number']} of 2", SUBTITLE)
        sheet.heights[row + 1] = 22
        sheet.put(row + 2, 1, 'Day', HEADER)
        track = 1
        for position in page['positions']:
            col = columns[bounds[track]]
            track += position['span']
            if 'index' in position:
                index = position['index']
                value = f"Lesson {page['start'] + index}\n{page['times'][index]}"
                if page['friday_times'][index]:
                    value += f"\nFri {page['friday_times'][index]}"
            else:
                value = ''
            sheet.bar(row + 2, col, columns[bounds[track]] - 1, value, HEADER if 'index' in position else BREAK)
        sheet.heights[row + 2] = 38
        row += 3
        for day in page['days']:
            heading = f"{day['name']}\n{day['date']}"
            split = any(len(cell['lessons'])>1 for p in form['pages'] for d in p['days'] if d['name']==day['name'] for cell in d['cells'])
            heights = (13, 44.5, 13, 44.5) if split else (13, 102)
            for offset, height in enumerate(heights):
                sheet.heights[row + offset] = height
            bottom = row + len(heights) - 1
            sheet.box(row, 1, bottom, 1, heading, DAY)
            track = 1
            for position in day['positions']:
                col = columns[bounds[track]]
                track += position['span']
                right_edge = bounds[track]
                last = columns[right_edge] - 1
                if 'index' not in position:
                    name = position['name']
                    label_visible = (name == 'assembly' and not day['closed']) or day['show_break_label']
                    value = position['label'] if label_visible else ''
                    style = CLOSED if day['closed'] else LESSON if name == 'spacer' else VERTICAL_BREAK
                    sheet.box(row, col, bottom, last, value, style)
                    continue
                index = position['index']
                cell = day['cells'][index]
                blocked = day['closed'] or ('School closed' if not cell['available'] else '')
                if index == 2 and 'next_week' in day:
                    sheet.box(row, col, bottom, last, ('Notes for next week\n' + day['next_week']).rstrip(), LESSON_BODY)
                elif cell['lessons']:
                    write_weekly_lessons(sheet, row, bottom, col, last, columns[right_edge - WEEK_CLASS_WIDTH], cell)
                else:
                    value = compact(blocked, 31) if blocked and (index == 0 or not day['closed']) else '\n'.join(cell.get('moves', ()))
                    sheet.box(row, col, bottom, last, value, CLOSED)
            sheet.put(bottom + 1, 1, 'Notes', SUMMARY)
            sheet.bar(bottom + 1, 2, end, day['summary'], SUMMARY)
            sheet.heights[bottom + 1] = 27
            row = bottom + 2
        if page['number'] == 1:
            sheet.breaks.append(row - 1)
    split=sheet.breaks[0]; offset=len(widths)+1
    spread=Sheet(sheet.name,widths+[2]+widths,scale=sheet.scale,column_break=offset)
    for r,cells in sheet.rows.items():
        y=r if r<=split else r-split
        for c,(value,style) in cells.items():spread.put(y,c+(offset if r>split else 0),value,style)
        if r in sheet.heights:spread.heights[y]=max(spread.heights.get(y,0),sheet.heights[r])
    def relocate(m):
        letters,row=m.groups();n=0
        for letter in letters:n=n*26+ord(letter)-64
        return address(int(row)-split,n+offset) if int(row)>split else m[0]
    spread.merges=[re.sub(r'([A-Z]+)([0-9]+)',relocate,ref) for ref in sheet.merges]
    return [spread, full_lesson_sheet(planner, week)]


def weekly_workbook(planner, raw_date):
    week = planner.week(raw_date)
    return workbook_bytes(weekly_sheets(planner, week)), f"Weekly-Plan-{week['monday']}.xlsx"


def term_weekly_workbook(planner, number):
    term = next((t for t in planner.seed['terms'] if str(t['number']) == number), None)
    if not term:
        raise ValueError('Choose a valid term.')
    cover = Sheet('Term cover', [80])
    for row, text in enumerate([planner.seed['school'], 'Weekly Lesson Planning', f'Term {number} · {planner.year}',
                                f"{term['start']} – {term['end']}", planner.seed['teacher']], 1):
        cover.put(row, 1, text, TITLE if row == 2 else SUBTITLE)
        cover.heights[row] = 42
    sheets = [cover]
    start = date.fromisoformat(term['start'])
    monday = start - timedelta(days=start.weekday())
    while monday.isoformat() <= term['end']:
        week = planner.week(max(start, monday).isoformat())
        visible, details = weekly_sheets(planner, week)
        visible.name = f"Week {week['week_number']}"
        details.name = visible.name + ' details'
        sheets.extend([visible, details])
        monday += timedelta(days=7)
    return workbook_bytes(sheets), f"Weekly-Planning-{planner.year}-Term-{number}.xlsx"


def range_weekly_workbook(planner, first, last):
    """Weekly plans for the school weeks from the week of ISO date first to the week of last, without a cover."""
    try:
        start, end = date.fromisoformat(first), date.fromisoformat(last)
    except ValueError:
        raise ValueError('Choose the first and last week.') from None
    if end < start or (end - start).days > 400:
        raise ValueError('Choose the first and last week.')
    weeks, monday = [], start - timedelta(days=start.weekday())
    while monday <= end:
        weeks.append(planner.week(max(start, monday).isoformat()))
        monday += timedelta(days=7)
    several_terms = len({w.get('term') for w in weeks}) > 1
    sheets, names = [], []
    for week in weeks:
        name = f"Week {week['week_number']}" if week.get('week_number') else week['monday']
        if several_terms and week.get('term'):
            name = f"Term {week['term']} {name}"
        visible, details = weekly_sheets(planner, week)
        visible.name, details.name = name, name + ' details'
        sheets.extend([visible, details])
        names.append(name)
    label = names[0] if len(names) == 1 else f"{names[0]} to {names[-1]}"
    return workbook_bytes(sheets), f"Weekly-Planning-{planner.year}-{label.replace(' ', '-')}.xlsx"


def timetable_workbook(planner, rotation, view):
    classes = {item['group'] for item in planner.subjects.values()}
    if rotation not in ('A', 'B', 'both') or not (view in ('class', 'teacher') or view.removeprefix('class:') in classes):
        raise ValueError('Choose Week A, Week B or both and a timetable view.')
    name = 'Teaching Timetable' if view == 'teacher' else f"{view.partition(':')[2]} Class Timetable".strip()
    sheet = Sheet('Timetable', [15] + [9.15] * 14, orientation='landscape', scale=89)
    row = 1
    rotations = ('A', 'B') if rotation == 'both' else (rotation,)
    for week in rotations:
        sheet.bar(row, 1, 15, f'{name} — Week {week}', TITLE)
        sheet.heights[row] = 37
        sheet.bar(row + 1, 1, 15, f"{planner.seed['school']}  ·  {planner.year}", SUBTITLE)
        sheet.heights[row + 1] = 23
        row += 2
        for weekday in range(5):
            headers = timetable_headers(planner, weekday)
            standard = {(item['slot'], item['span']) for item in headers}
            if weekday in (0, 4):
                sheet.put(row, 1, 'Mon–Thu' if weekday == 0 else 'Friday bells', HEADER)
                for bell in headers:
                    label = bell['label'].replace('Assembly (Hall)', 'Assembly')
                    value = label + (f"\n{bell['time']}" if bell['time'] else '')
                    sheet.bar(row, bell['slot'] + 1, bell['slot'] + bell['span'], value, FIXED if bell['fixed'] else HEADER)
                sheet.heights[row] = 35
                row += 1
            sheet.put(row, 1, DAYS[weekday], DAY)
            for item in planner.template(week, weekday, view):
                label = item['name'] if item['kind'] != 'open' else ''
                if item['kind'] == 'lesson' and view == 'teacher' and item['group']:
                    label += '\n' + item['group']
                if item['kind'] == 'lesson' and (item['slot'], item['blocks']) not in standard:
                    label += '\n' + time_range(item)
                # Lesson cells use the current block span, including the Friday short block.
                sheet.bar(row, item['slot'] + 1, item['slot'] + item['blocks'], label,
                          FIXED if item['kind'] == 'fixed' else GRID)
            outside = next((header for header in headers if not header['time']), None)
            if outside:
                sheet.bar(row, outside['slot'] + 1, outside['slot'] + outside['span'], '', CLOSED)
            sheet.heights[row] = 72
            row += 1
        if week != rotations[-1]:
            sheet.breaks.append(row - 1)
    return workbook_bytes([sheet]), f"{name.replace(' ', '-')}-{planner.year}-{rotation}.xlsx"
