"""Printable pages (HTML for printing, or PDF) for one task's marks and moderation.

Parts, in the order of the school's moderation workbook: details, pre (pre-moderation), sheet (mark sheet), rank (rank order), diagnostic,
post (post-moderation) and letters. A PDF is made by the computer's own Chrome or Edge without a window
(`--headless --print-to-pdf`); when there is none, the teacher prints the page and chooses Save as PDF."""
import base64
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from html import escape

import marks

PARTS = (('details', 'Assessment details'), ('pre', 'Pre-moderation'), ('sheet', 'Mark sheet'),
         ('rank', 'Rank order'), ('diagnostic', 'Diagnostic analysis'), ('post', 'Post-moderation'),
         ('letters', 'Letters to parents'))
PART_NAMES = dict(PARTS)
CSS = Path(__file__).with_name('web') / 'marks-print.css'
ANSWER_LABELS = {'yes': 'Yes', 'no': 'No', 'na': 'N/A', '': ''}


def parts_from(values):
    chosen = [p for p in values if p in PART_NAMES]
    return [p for p, _ in PARTS if p in chosen] or [p for p, _ in PARTS]


def _pct(value, decimals=1):
    return '' if value is None else marks._percent(value, decimals)


def _value(v):
    return '' if v is None else str(v)


def _esc(value):
    return escape(str(value or ''))


def _paras(text):
    return ''.join(f'<p>{_esc(p)}</p>' for p in (text or '').split('\n\n') if p.strip())


def file_name(data, ext, parts):
    task = data['task']
    base = f"{data['result']['group']} {data['result']['subject']} - {task.get('title') or 'Assessment'}"
    if len(parts) == 1:
        base += ' - ' + PART_NAMES[parts[0]]
    safe = ''.join(c if c.isalnum() or c in ' -_()' else ' ' for c in base)
    return ' '.join(safe.split())[:120] + '.' + ext


# ----------------------------------------------------------------- HTML

def _header(data, heading, badge):
    task, result = data['task'], data['result']
    logo = f'<img class="mp-badge" src="{badge}" alt="">' if badge else ''
    kind = task.get('kind') or 'Assessment'
    return (f'<header class="mp-head">{logo}<div class="mp-title"><p class="mp-school">{_esc(data["school"]).upper()}</p>'
            f'<h1>{_esc(heading)}</h1><p>Subject: {_esc(result["subject"])}</p>'
            f'<p>Assessment: {_esc(kind)}{" — " + _esc(task.get("title")) if task.get("title") else ""}</p></div>'
            f'<div class="mp-meta"><p>Date: {_esc(data["assessment_date"]) or "—"}</p><p>Term: {_esc(task.get("term") or "")}</p>'
            f'<p>Grade: {_esc(result["group"])}</p></div></header>')


def _signatures(data):
    record = data['record']
    people = [('Educator', record.get('educator')), ('Moderator', record.get('moderator')),
              ('DH moderator', record.get('dh_moderator'))]
    return '<div class="mp-signs">' + ''.join(
        f'<div><span class="mp-line"></span><strong>{_esc(label)}{": " + _esc(name) if name else ""}</strong>'
        f'<span>Date: ______________</span></div>' for label, name in people) + '</div>'


def _details_html(data):
    task, record, result = data['task'], data['record'], data['result']
    rows = [('Subject', result['subject']), ('Class', result['group']), ('Term', task.get('term')),
            ('Assessment', task.get('kind')), ('Task title', task.get('title')),
            ('Assessment date', data['assessment_date']), ('Total marks', result['stats']['total'] or ''),
            ('Subject minimum', f"{record['minimum']}%"), ('Learners', result['stats']['learners']),
            ('Educator', record.get('educator')), ('Moderator', record.get('moderator')),
            ('DH moderator', record.get('dh_moderator')), ('Principal', data['settings']['principal']),
            ('Pre-moderation date', marks.long_date(task.get('pre', ''))),
            ('Post-moderation date', marks.long_date(task.get('post', '')))]
    table = ''.join(f'<tr><th>{_esc(k)}</th><td>{_esc(v)}</td></tr>' for k, v in rows)
    sections = ''.join(f'<tr><td>S{i}</td><td>{_esc(s["name"])}</td><td class="num">{_esc(s["max"])}</td></tr>'
                       for i, s in enumerate(record['sections'], 1))
    return (f'<table class="mp-details">{table}</table><h2>Sections</h2>'
            f'<table class="mp-grid"><thead><tr><th>No.</th><th>Section</th><th>Maximum</th></tr></thead>'
            f'<tbody>{sections or "<tr><td colspan=3>No sections yet.</td></tr>"}</tbody></table>')


def _pre_html(data):
    pre = data['record']['pre']
    rows, n = '', 0
    for group, questions in data['pre_groups']:
        rows += f'<tr class="mp-group"><th colspan="5">{_esc(group.upper())}</th></tr>'
        for q in questions:
            answer = pre['answers'][n]
            boxes = ''.join(f'<td class="mp-box">{"✓" if answer == k else ""}</td>' for k in ('yes', 'no', 'na'))
            rows += f'<tr><td>{_esc(q)}</td>{boxes}<td>{_esc(pre["comments"][n])}</td></tr>'
            n += 1
    overall = _paras(pre.get('overall')) or '<div class="mp-lines"></div>'
    return (f'<table class="mp-grid mp-check"><thead><tr><th>Criterion</th><th>Yes</th><th>No</th><th>N/A</th>'
            f'<th>Comment</th></tr></thead><tbody>{rows}</tbody></table>'
            f'<h2>Overall comments / required amendments</h2><div class="mp-box-text">{overall}</div>{_signatures(data)}')


def _sheet_html(data):
    record, result = data['record'], data['result']
    heads = ''.join(f'<th>S{i}</th>' for i in range(1, len(record['sections']) + 1))
    maxima = ''.join(f'<th>{_esc(s["max"])}</th>' for s in record['sections'])
    rows = ''
    for x in result['learners']:
        cells = ''.join(f'<td class="num{" mp-low" if isinstance(v, (int, float)) and result["minimum"] is not None and v < s["max"] * result["minimum"] else ""}">{_esc(_value(v))}</td>'
                        for v, s in zip(x['values'], record['sections']))
        done = x['status'] == 'complete'
        note = {'absent': 'Absent', 'incomplete': 'Complete all sections', 'blank': ''}.get(x['status'], '')
        rows += (f'<tr class="{"mp-below" if x.get("below") else ""}"><td class="num">{x["no"]}</td><td>{_esc(x["surname"].upper())}</td>'
                 f'<td>{_esc(x["name"])}</td><td class="num">{_pct(x["fraction"]) if done else ""}</td>'
                 f'<td class="num"><strong>{_esc(x["total"]) if done else ""}</strong></td>{cells}<td>{note}</td></tr>')
    key = ''.join(f'<li><strong>S{i}</strong> {_esc(s["name"])}</li>' for i, s in enumerate(record['sections'], 1) if s['name'])
    return (f'<table class="mp-grid mp-marks"><thead><tr><th>No.</th><th>Surname</th><th>Preferred name</th><th>%</th>'
            f'<th>Total</th>{heads}<th>Notes</th></tr><tr class="mp-max"><th colspan="4">Maximum</th>'
            f'<th>{_esc(result["stats"]["total"])}</th>{maxima}<th></th></tr></thead><tbody>{rows}</tbody></table>'
            + (f'<h2>Section key</h2><ul class="mp-key">{key}</ul>' if key else '') + _signatures(data))


def _rank_html(data):
    result = data['result']
    rows = ''.join(f'<tr class="{"mp-below" if x["below"] else ""}"><td class="num">{x["rank"]}</td><td>{_esc(x["surname"].upper())}</td>'
                   f'<td>{_esc(x["name"])}</td><td class="num">{_esc(x["total"])}</td><td class="num">{_pct(x["fraction"])}</td>'
                   f'<td>{x["level"]} {_esc(x["descriptor"])}{" (below min.)" if x["below"] else ""}</td></tr>'
                   for x in result['ranked'])
    s = result['stats']
    summary = (f'<table class="mp-grid mp-summary"><tr><th>Mean</th><th>Median</th><th>Assessed pass rate</th></tr>'
               f'<tr><td>{_pct(s["mean"])}</td><td>{_pct(s["median"])}</td><td>{_pct(s["pass_rate"])}</td></tr>'
               f'<tr><th>Completed</th><th>Met minimum</th><th>Below minimum</th></tr>'
               f'<tr><td>{s["completed"]}</td><td>{_value(s["met"])}</td><td>{s["below"]}</td></tr></table>')
    return (f'<table class="mp-grid"><thead><tr><th>No.</th><th>Surname</th><th>Preferred name</th><th>Mark</th><th>%</th>'
            f'<th>CAPS level</th></tr></thead><tbody>{rows or "<tr><td colspan=6>No completed results yet.</td></tr>"}</tbody></table>'
            f'<h2>Class summary</h2>{summary}{_signatures(data)}')


def _chart(bands):
    peak = max(bands) or 1
    width, height, gap = 470, 150, 14
    bar = (width - gap * 8) / 7
    out = []
    for i, count in enumerate(bands):
        h = 0 if not count else max(3, count / peak * (height - 24))
        x = gap + i * (bar + gap)
        out.append(f'<rect x="{x:.1f}" y="{height - h:.1f}" width="{bar:.1f}" height="{h:.1f}" fill="#1f5f7a"/>'
                   f'<text x="{x + bar / 2:.1f}" y="{height - h - 5:.1f}" text-anchor="middle" font-size="12">{count}</text>')
    return f'<svg class="mp-chart" viewBox="0 0 {width} {height}" role="img" aria-label="Learners at each CAPS level">{"".join(out)}</svg>'


def _diagnostic_html(data):
    result, s = data['result'], data['result']['stats']
    top = (f'<table class="mp-grid mp-summary"><tr><th>Completed</th><th>Met minimum</th><th>Below minimum</th><th>Mean</th>'
           f'<th>Median</th><th>Pass rate</th></tr><tr><td>{s["completed"]}</td><td>{_value(s["met"])}</td><td>{s["below"]}</td>'
           f'<td>{_pct(s["mean"])}</td><td>{_pct(s["median"])}</td><td>{_pct(s["pass_rate"], 0)}</td></tr></table>')
    sections = ''.join(f'<tr class="{"mp-weak" if r["weak"] else ""}"><td>{_esc(r["name"])}</td><td class="num">{_esc(r["max"])}</td>'
                       f'<td class="num">{_pct(r["average"])}</td></tr>' for r in result['sections'])
    levels = ''.join(f'<th>{7 - i}: {marks.BANDS[i]}</th>' for i in range(7))
    counts = ''.join(f'<td>{c}</td>' for c in s['bands'])
    return (f'{top}<div class="mp-two"><div><h2>Section performance</h2><table class="mp-grid"><thead><tr><th>Section</th>'
            f'<th>Maximum</th><th>Average</th></tr></thead><tbody>{sections}</tbody></table></div>'
            f'<div><h2>Achievement levels</h2>{_chart(s["bands"])}<table class="mp-grid mp-levels"><tr><th></th>{levels}</tr>'
            f'<tr><th>Learners</th>{counts}</tr></table></div></div>'
            f'<h2>Diagnostic comment</h2><div class="mp-box-text">{_paras(result["diagnostic"])}</div>'
            f'<h2>Remediation and extension</h2><div class="mp-box-text">{_paras(result["remediation"])}</div>{_signatures(data)}')


def _post_html(data):
    result, post = data['result'], data['record']['post']
    total = result['stats']['total']
    rows = ''.join(f'<tr><td>{_esc(x["surname"].upper())}, {_esc(x["name"])}</td><td class="num">{_esc(x["total"])} / {_esc(total)}</td>'
                   f'<td class="num">{_esc(post["moderated"].get(x["key"], ""))}</td><td>{_esc(post["notes"].get(x["key"], ""))}</td></tr>'
                   for x in result['sample'])
    criteria = ''.join(f'<tr><td>{_esc(q)}</td><td class="mp-box">{"✓" if post["answers"][i] == "yes" else ""}</td>'
                       f'<td class="mp-box">{"✓" if post["answers"][i] == "no" else ""}</td><td>{_esc(post["comments"][i])}</td></tr>'
                       for i, q in enumerate(data['post_questions']))
    return (f'<h2>Sample for moderation</h2><table class="mp-grid"><thead><tr><th>Learner</th><th>Original</th><th>Moderated</th>'
            f'<th>Comment</th></tr></thead><tbody>{rows or "<tr><td colspan=4>No completed results yet.</td></tr>"}</tbody></table>'
            f'<h2>Moderation criteria</h2><table class="mp-grid mp-check"><thead><tr><th>Criterion</th><th>Yes</th><th>No</th>'
            f'<th>Comment</th></tr></thead><tbody>{criteria}</tbody></table>'
            f'<h2>Recommendations for learner support</h2><div class="mp-box-text">{_paras(post.get("learner_support")) or "<div class=mp-lines></div>"}</div>'
            f'<h2>Recommendations for the educator / department</h2><div class="mp-box-text">{_paras(post.get("educator")) or "<div class=mp-lines></div>"}</div>'
            f'{_signatures(data)}')


def _letter_html(data, item, badge):
    logo = f'<img class="mp-badge" src="{badge}" alt="">' if badge else ''
    details = ''.join(f'<tr><th>{_esc(k)}</th><td>{_esc(v)}</td></tr>' for k, v in item['details'])
    return (f'<section class="mp-page mp-letter"><header class="mp-head">{logo}<div class="mp-title"><p class="mp-school">'
            f'{_esc(data["school"]).upper()}</p></div></header>'
            f'<p><strong>DATE: {_esc(item["date"]).upper()}</strong></p><p><strong>LEARNER: {_esc(item["learner"])}</strong><br>'
            f'<strong>GRADE: {_esc(item["grade"])}</strong></p><p>Dear Parent / Guardian</p><p>{_esc(item["body"])}</p>'
            f'<table class="mp-details">{details}</table><p>{_esc(item["plan"])}</p><p>{_esc(item["contact"])}</p>'
            f'<p>Yours sincerely</p><div class="mp-signs mp-two-signs"><div><span class="mp-line"></span><strong>{_esc(item["educator"])}</strong>'
            f'<span>Educator</span></div><div><span class="mp-line"></span><strong>{_esc(item["principal"])}</strong><span>Principal</span></div></div>'
            f'<div class="mp-slip"><h2>Acknowledgement of receipt</h2><p>{_esc(item["slip"])}</p>'
            f'<div class="mp-signs mp-two-signs"><div><span class="mp-line"></span><span>Parent / guardian signature</span></div>'
            f'<div><span class="mp-line"></span><span>Date</span></div></div><div class="mp-signs mp-two-signs"><div><span class="mp-line"></span>'
            f'<span>Learner signature</span></div><div><span class="mp-line"></span><span>Date</span></div></div></div></section>')


BUILDERS = {'details': _details_html, 'pre': _pre_html, 'sheet': _sheet_html, 'rank': _rank_html,
            'diagnostic': _diagnostic_html, 'post': _post_html}


def html(data, parts, badge='', css='', toolbar=False, learner=''):
    """A complete printable document. `css` inlines the style sheet (for PDF); otherwise it is linked."""
    pages = []
    for part in parts:
        if part == 'letters':
            items = [l for l, x in zip(data['letters'], data['result']['letters']) if not learner or x['key'] == learner]
            if not items:
                pages.append(f'<section class="mp-page">{_header(data, "Letters to parents", badge)}'
                             '<p>No learner is below the subject minimum, so no letters are needed.</p></section>')
            pages += [_letter_html(data, item, badge) for item in items]
        else:
            heading = {'details': 'Assessment details', 'pre': 'Pre-moderation tool', 'sheet': 'Formal assessment mark sheet',
                       'rank': 'Formal assessment rank order', 'diagnostic': 'Diagnostic analysis',
                       'post': 'Post-moderation tool'}[part]
            pages.append(f'<section class="mp-page mp-{part}">{_header(data, heading, badge)}{BUILDERS[part](data)}</section>')
    style = f'<style>{css}</style>' if css else '<link rel="stylesheet" href="/marks-print.css">'
    bar = ('<div class="mp-toolbar"><button type="button" id="mp-print">Print or save as PDF</button>'
           '<span>In the print window, choose <strong>Save as PDF</strong> as the printer to keep a PDF copy.</span></div>'
           '<script src="/marks-print.js"></script>') if toolbar else ''
    title = file_name(data, 'pdf', parts)[:-4]
    return (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{_esc(title)}</title>{style}</head>'
            f'<body>{bar}{"".join(pages)}</body></html>')


# ----------------------------------------------------------------- PDF

def browser():
    """Chrome or Edge on this computer, for making PDFs without opening a window."""
    override = os.environ.get('WKS_PDF_BROWSER')
    if override:
        return override if Path(override).exists() or shutil.which(override) else None
    if os.name == 'nt':
        import desktop
        return desktop.edge()
    import integration
    return integration.linux_browser()


def pdf(document):
    program = browser()
    if not program:
        raise RuntimeError('No Chrome or Edge was found to make the PDF. Use Print and choose Save as PDF instead.')
    with tempfile.TemporaryDirectory(prefix='wks-pdf-') as folder:
        page, out = Path(folder) / 'page.html', Path(folder) / 'page.pdf'
        page.write_text(document, encoding='utf-8')
        command = [program, '--headless=new', '--disable-gpu', '--no-first-run', '--no-default-browser-check',
                   '--disable-extensions', f'--user-data-dir={Path(folder) / "profile"}', '--no-pdf-header-footer',
                   f'--print-to-pdf={out}', page.as_uri()]
        if os.name != 'nt' and hasattr(os, 'geteuid') and os.geteuid() == 0:
            command.insert(1, '--no-sandbox')
        try:
            subprocess.run(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=90,
                           creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        except (OSError, subprocess.TimeoutExpired):
            pass
        if not out.is_file() or out.stat().st_size < 500:
            raise RuntimeError('The PDF could not be made on this computer. Use Print and choose Save as PDF instead.')
        return out.read_bytes()


def badge_data_uri(info):
    if not info.get('badge'):
        return ''
    return f"data:{info.get('type') or 'image/png'};base64,{base64.b64encode(info['badge']).decode()}"
