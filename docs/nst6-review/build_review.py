#!/usr/bin/env python3
"""Grade 6 NST requirement review: CAPS and the 2026 ATP against the built-in lesson library.

Edit REQUIREMENTS below, then run this file to rebuild Review.html, requirements.csv
and library.json (revision 2, for import through Settings → Lesson libraries).
The original library is no longer part of the planner; it is read from git history
(planner/lesson-library.json in commit d8c5e45).

Page numbers are physical PDF pages. CAPS printed page = PDF page - 5.
"""
import copy, csv, html, json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
APP = HERE.parents[1]
sys.path.insert(0, str(APP / 'planner'))
sys.dont_write_bytecode = True
import subprocess  # noqa: E402

OK, PART, GAP, DECIDE = 'Covered', 'Partly covered', 'Not covered', 'Needs your decision'

# (module, title, what the source requires, kind, CAPS page, ATP page, lessons, status, what is missing)
# kind: "content" = Content & Concepts column; "activity" = suggested activity or ATP informal assessment;
# "check" = also named in the CAPS term assessment guidelines.
REQUIREMENTS = [
 # Term 1
 ('T1-PHOTO', 'Plants make their own food', ['Plants make glucose sugar by photosynthesis, mainly in the leaves', 'They use sunlight energy, carbon dioxide from the air and water'], 'check', 52, 1, 'L01 L02 L08', OK, ''),
 ('T1-PHOTO', 'Glucose is stored as starch', ['Some glucose is changed into starch', 'Starch is stored in leaves, stems, roots, flowers, fruits and seeds'], 'content', 52, 1, 'L03', OK, ''),
 ('T1-PHOTO', 'Plants and air', ['Plants take in carbon dioxide and give off oxygen', 'Animals and people use oxygen and give out carbon dioxide, which plants use'], 'content', 52, 1, 'L07', OK, ''),
 ('T1-PHOTO', 'Test foods for starch with iodine', ['Show the iodine colour change', 'Test foods such as rice, flour, potato, bread, oil, egg and cheese'], 'activity', 52, 1, 'L04 L05 L06', OK, ''),
 ('T1-PHOTO', 'Compare glucose sugar and starch', ['Compare glucose sugar and starch by taste and colour'], 'activity', 52, 1, '', GAP, 'No lesson does this. The library avoids tasting; decide whether a hygienic tasting is acceptable or compare by appearance only.'),
 ('T1-NUTRIENTS', 'Four food groups and their functions', ['Carbohydrates for energy; proteins for growth and repair', 'Fats and oils for energy storage, insulation and protection', 'Vitamins and minerals for bones, teeth and a healthy immune system', 'Most natural foods contain more than one group'], 'check', 53, 1, 'L01 L02 L05', PART, 'Lesson 2 says vitamins and minerals "support body functions". Bones, teeth and the immune system are not named.'),
 ('T1-NUTRIENTS', 'Additives in processed food', ['Most processed foods have added salt, sugar, preservatives, flavourings and colourings'], 'content', 53, 1, 'L04', OK, ''),
 ('T1-NUTRIENTS', 'Read food labels', ['Look for nutrients and additives on packaging', 'Say whether additives make a product more or less healthy'], 'activity', 53, 1, 'L03 L04', OK, ''),
 ('T1-NUTRITION', 'Balanced diets', ['A diet is the food we eat every day', 'A balanced diet has enough of all four groups, plus water and fibre'], 'check', 54, 1, 'L01 L02', OK, ''),
 ('T1-NUTRITION', 'Diet-related disease', ['Some diseases are related to diet, such as tooth decay, obesity, diabetes and deficiency diseases'], 'content', 54, 1, 'L03', OK, ''),
 ('EXT-FOOD', 'Why food is processed', ['To make it edible, make it last longer or improve its nutrient value', 'Many foods lose some nutrients during processing'], 'content', 54, None, 'L01 L02', DECIDE, 'In CAPS but absent from the 2026 ATP. The lessons are held outside the core sequence.'),
 ('EXT-FOOD', 'Methods of processing food', ['Combining, cooking, freezing, pickling, fermenting, drying and salting', 'Include indigenous methods in different communities'], 'activity', 54, None, 'L03 L04', DECIDE, 'In CAPS only. "Combining" is not mentioned in the lessons.'),
 ('EXT-FOOD', 'Process a food', ['Choose a food and process it in some way'], 'check', 54, None, 'L05 L06', DECIDE, 'In CAPS only. The lessons plan and evaluate a demonstration, but learners never actually process a food, which the CAPS assessment guideline expects.'),
 ('T1-ECO', 'What an ecosystem is', ['Living and non-living things depend on each other', 'Different ecosystems (rivers, mountains, sea, rocky shore, ponds, wetlands, grasslands, forests, deserts) support different living things', 'Relationships among plants, animals, people and microorganisms with air, water, sunlight and soil; healthy ecosystems need biodiversity'], 'check', 55, 1, 'L01 L02 L04 L08', OK, ''),
 ('T1-ECO', 'Study a local ecosystem', ['Mark out about 5 m × 5 m', 'Record three plants and three animals, conditions and feeding relationships', 'Identify threats and ways to overcome them'], 'activity', 55, 1, 'L03 L04 L08', PART, 'The area size and the three plants and three animals are not specified.'),
 ('T1-ECO', 'Food webs', ['Producers; herbivore, carnivore and omnivore consumers; decomposers returning nutrients to the soil', 'Draw and label simple food webs'], 'check', 55, 1, 'L05 L06 L07', OK, ''),
 # Term 2
 ('T2-STATES', 'Particle arrangement', ['All matter is made of particles', 'Solid: closely packed, regular, vibrating; liquid: close, no fixed pattern, moving around each other; gas: far apart, moving in all directions', 'Drawings use the same number and size of particles'], 'check', 57, 2, 'L01 L02 L03', PART, 'Equal particle size is taught; keeping the same number of particles in each drawing is not (CAPS note).'),
 ('T2-MIX', 'Mixtures and physical separation', ['A mixture has at least two substances; some stay visible', 'Separate by sieving, filtering, hand sorting, settling and decanting', 'Make solid-solid, solid-liquid and liquid-liquid mixtures'], 'check', 57, 2, 'L01 L02 L03 L04', OK, ''),
 ('T2-SOL', 'Solutions, solutes and solvents', ['Solutions are uniform mixtures; the dissolved solid cannot be seen', 'Solute particles spread into the spaces between solvent particles'], 'check', 58, 2, 'L01 L02', OK, ''),
 ('T2-SOL', 'Soluble and insoluble solids', ['Investigate salt and sugar against sand, mealie meal, flour, samp, curry and custard powder'], 'check', 58, 2, 'L03', OK, ''),
 ('T2-SOL', 'Recovering a solute', ['Sieving, filtering, settling and decanting cannot recover it', 'Evaporation can (crystallisation)'], 'check', 58, 2, 'L04 L05', OK, ''),
 ('T2-SOL', 'Make sugar crystals', ['Investigate and make sugar crystals'], 'activity', 58, 2, '', GAP, 'ATP informal assessment. Lesson 5 only observes salt left by evaporation.'),
 ('T2-SOL', 'Saturated solutions', ['No more solute can dissolve in a given amount of solvent'], 'content', 58, 2, 'L06', OK, ''),
 ('T2-DISSOLVE', 'Factors affecting dissolving rate', ['Temperature, stirring or shaking, and grain size', 'Investigate, measure and graph each, as fair tests'], 'check', 59, 2, 'L01 L02 L03 L04', PART, 'Lesson 3 tests stirring or grain size, not both, so one of the three factors is never investigated.'),
 ('T2-SOL', 'Melting is not dissolving', ['Investigate the difference between melting and dissolving'], 'activity', 58, 2, 'L02', PART, 'Explained and drawn in lesson 2, but not investigated practically.'),
 ('T2-WATER', 'Water pollution', ['Insoluble and soluble pollutants and living germs from toilet waste', 'Germs cause water-borne illnesses such as diarrhoea'], 'content', 60, 3, 'L01 L02 L03', PART, 'Diarrhoea and water-borne illness are not named in the lessons.'),
 ('T2-WET', 'Importance of wetlands', ['Remove substances from water, act like sponges and regulate flow', 'Support habitats and biodiversity'], 'check', 60, 3, 'L01 L02', OK, ''),
 ('T2-PURIFY', 'Why and how water is cleaned', ['Clean water matters to people, plants and animals', 'Sieving, filtering, settling, decanting, boiling and chemicals', 'Municipal water is cleaned before and after use'], 'content', 60, 3, 'L01 L05', PART, 'Why clean water matters to people, plants and animals is not taught directly.'),
 ('T2-PURIFY', 'Design, make and evaluate a purifier', ['Design to specifications and constraints; learners do not drink the water'], 'check', 60, 3, 'L02 L03 L04', OK, ''),
 # Term 3
 ('T3-CIRCUIT', 'Simple circuits', ['A system for transferring energy: source, conductor and output device (bulb, buzzer, motor)', 'A complete, unbroken pathway'], 'check', 62, 3, 'L01 L02 L04 L07', OK, ''),
 ('T3-CIRCUIT', 'Design and make a switch', ['A switch breaks or completes the pathway', 'Design and make a switch'], 'check', 62, 3, 'L03', PART, 'Lesson 3 says "make or use" a switch, so designing and making one is optional.'),
 ('T3-CIRCUIT', 'Circuit diagrams', ['Symbols for cell or battery, bulb, wire and switch; draw closed circuits'], 'check', 62, 3, 'L05 L06', OK, ''),
 ('T3-COND', 'Conductors and insulators', ['Most metals, especially copper, conduct; most non-metals do not', 'Test a range of materials and record in a table'], 'check', 63, 3, 'L01 L02', OK, ''),
 ('T3-COND', 'Where insulators are used', ['Insulated wires, electricians\' rubber gloves, glass and ceramic insulators on power lines'], 'activity', 63, 3, 'L03 L04', PART, 'Insulated leads are covered; rubber gloves and power-line insulators are not.'),
 ('T3-SYSTEM', 'Circuits solve problems', ['Street lighting, alarms, electric gates, traffic lights, fans, heaters, models and toys'], 'content', 63, 4, 'L01', PART, 'The everyday examples are not surveyed; learners start straight from their own light or warning model.'),
 ('T3-SYSTEM', 'Design, make, evaluate and present a system', ['A circuit in a structure producing movement, light, sound or heat'], 'activity', 63, 4, 'L01 L02 L03 L04 L05 L06', OK, ''),
 ('T3-MAINS', 'Fossil fuels', ['Formed in the Earth\'s crust from dead plants and animals millions of years ago', 'Coal, oil and gas; non-renewable; coal\'s energy came from the Sun'], 'check', 64, 4, 'L01', OK, ''),
 ('T3-MAINS', 'Coal-fired power', ['South Africa mostly burns coal in power stations', 'Boil water, steam, turbine, generator'], 'content', 64, 4, 'L02', PART, 'That South Africa relies mainly on coal is not stated.'),
 ('T3-MAINS', 'Trace electricity back to the Sun', ['Sequence from an appliance to the power station and back to the Sun'], 'check', 64, 4, 'L01 L02', PART, 'The two halves are taught separately; no activity traces the whole chain from an appliance to the Sun.'),
 ('T3-MAINS', 'Cost and saving of electricity', ['Infrastructure: mines, transport, stations, pylons, substations, wiring', 'Heating appliances use the most; more use costs more and burns more coal', 'Save with energy-saving bulbs and solar water heaters'], 'check', 64, 4, 'L03 L04', PART, 'Heating appliances using the most, energy-saving bulbs and solar water heaters are not mentioned.'),
 ('T3-MAINS', 'Illegal connections', ['Illegal connections are often unsafe and dangerous'], 'content', 64, 4, 'L05', OK, ''),
 ('T3-MAINS', 'Renewable generation', ['Wind, solar panels and hydro-electric (CAPS)', 'The ATP adds biomass and geothermal'], 'activity', 64, 4, 'L06', PART, 'Biomass and geothermal (ATP only) are missing.'),
 # Term 4
 ('T4-SOLAR', 'Sun, planets and asteroids', ['The Sun is a star at the centre; eight planets and the asteroid belt', 'Planets differ in size, features, position, composition, moons and orbit time', 'Research temperature and atmosphere (ATP); exact figures need not be memorised'], 'check', 66, 4, 'L01 L02 L03', PART, 'Planet temperature and atmosphere are not included.'),
 ('T4-SOLAR', 'Model the Solar System', ['A model showing position, size and features, not to scale'], 'activity', 66, 4, 'L06', OK, ''),
 ('T4-SOLAR', 'Moons', ['Moons give out no heat or light of their own; our Moon reflects sunlight', 'Craters, lighter mountains and darker flat plains'], 'content', 66, 5, 'L04 L05', PART, 'Lighter areas as mountains and darker areas as plains are not named.'),
 ('T4-EARTH', 'Rotation and revolution', ['Every planet rotates and revolves', 'Earth rotates in about 24 hours (day and night) and revolves in 365¼ days (a year)'], 'check', 67, 5, 'L01 L02 L03 L04', OK, ''),
 ('T4-MOON', 'Movement of the Moon', ['Rotates and revolves around Earth in about 28 days', 'Earth and Moon orbit the Sun together'], 'check', 68, 5, 'L01 L02', OK, ''),
 ('T4-MOON', 'Compare Sun, Earth and Moon', ['Shape, composition, size, movement and ability to produce light'], 'check', 68, 5, 'L03', OK, ''),
 ('T4-SCOPE', 'Telescopes', ['Used to look into space and gather information', 'South Africa has some of the largest, such as SALT and SKA'], 'check', 68, 5, 'L01 L02 L03', OK, ''),
 ('T4-ROVER', 'Moon and Mars rovers', ['People have visited the Moon and used a Moon Rover; only robots have visited Mars', 'Wheels and axles, cameras, mechanical arms, solar energy and communications'], 'content', 69, 5, 'L01', OK, ''),
 ('T4-ROVER', 'Design, make and test a model rover', ['Moves on wheels and axles; measure travel down a ramp and draw bar graphs'], 'check', 69, 5, 'L02 L03 L04 L05 L06', OK, ''),
]

# CAPS weeks (PDF p.20) and 2026 ATP weeks (ATP pp.1-5). Lessons are 60 minutes; a week is 3.5 hours.
TIME = [  # term, topic, CAPS weeks, ATP weeks, modules
 (1, 'Photosynthesis', 2.5, 2.5, 'PHOTO'), (1, 'Nutrients in food', 1.5, 2, 'NUTRIENTS'), (1, 'Nutrition', 1.5, 1.5, 'NUTRITION'),
 (1, 'Food processing', 2.5, 0, 'FOOD'), (1, 'Ecosystems and food webs', 2, 3, 'ECO'),
 (2, 'Solids, liquids and gases', .5, 1, 'STATES'), (2, 'Mixtures', 1, 1, 'MIX'), (2, 'Solutions', 2.5, 2, 'SOL'), (2, 'Dissolving', 1, 1, 'DISSOLVE'),
 (2, 'Water resources and wetlands', 2.5, 2, 'WATER WET'), (2, 'Purifying water', 2.5, 2, 'PURIFY'),
 (3, 'Electric circuits', 2.5, 3, 'CIRCUIT'), (3, 'Conductors and insulators', 2, 2, 'COND'), (3, 'Systems to solve problems', 2.5, 1, 'SYSTEM'), (3, 'Mains electricity', 3, 2, 'MAINS'),
 (4, 'The Solar System', 2.5, 2.5, 'SOLAR'), (4, 'Movements of Earth and planets', 1, 1.5, 'EARTH'), (4, 'Movement of the Moon', 1, 1.5, 'MOON'),
 (4, 'Telescopes', 1, 1, 'SCOPE'), (4, 'Moon and Mars exploration', 2.5, 1.5, 'ROVER'),
]

# The 2026 ATP page(s) on which each module actually appears.
ATP_PAGES = {'PHOTO': [1], 'NUTRIENTS': [1], 'NUTRITION': [1], 'ECO': [1], 'STATES': [2], 'MIX': [2], 'SOL': [2],
             'DISSOLVE': [2, 3], 'WATER': [3], 'WET': [3], 'PURIFY': [3], 'CIRCUIT': [3], 'COND': [3], 'SYSTEM': [4],
             'MAINS': [4], 'SOLAR': [4, 5], 'EARTH': [5], 'MOON': [5], 'SCOPE': [5], 'ROVER': [5]}
ASSESS_ATP_PAGE = {1: [2], 2: [3], 3: [4], 4: [5]}
KINDS = {'content': 'Content', 'activity': 'Activity', 'check': 'Content / CAPS assessment check'}


def build():
    source = json.loads(subprocess.run(['git', 'show', 'd8c5e45:planner/lesson-library.json'], cwd=APP,
                                       check=True, capture_output=True, text=True).stdout)
    lessons = {l['id']: l for l in source['lessons']}
    ids = {s['role'].split()[0]: s['id'] for s in source['sources']}
    caps_id, atp_id = ids['curriculum'], ids['active']
    records, links, numbers = [], {}, {}
    for module, title, points, kind, caps, atp, keys, status, note in REQUIREMENTS:
        numbers[module] = numbers.get(module, 0) + 1
        key = f'NST6-REQ-{module}-{numbers[module]:02d}'
        linked = [f'NST6-{module}-{k}' for k in keys.split()]
        for lesson in linked:
            links.setdefault(lesson, []).append(key)
        refs = [dict(document_id=caps_id, source='caps', pdf_pages=[caps], printed_pages=[str(caps - 5)],
                     purpose='Curriculum content and suggested activities')]
        if atp:
            refs.append(dict(document_id=atp_id, source='atp', pdf_pages=[atp], printed_pages=[],
                             purpose='2026 teaching plan content'))
        first = lessons[linked[0]] if linked else next(l for l in source['lessons'] if l['module_id'] == 'NST6-' + module)
        records.append(dict(id=key, module_id='NST6-' + module, section_id=first['section_id'], title=title,
                            content_points=points, sources=refs, kind=kind, lesson_ids=linked, coverage=status,
                            note=note, review_status='draft_source_linked',
                            scope=first['scope']))

    changed = 0
    for lesson in source['lessons']:
        module = lesson['module_id'].split('-', 2)[2]
        pages = ASSESS_ATP_PAGE[lesson['term']] if module == 'ASSESS' else ATP_PAGES.get(module)
        for ref in lesson['sources']:
            if ref['source'] == 'atp' and pages and ref['pdf_pages'] != pages:
                ref['pdf_pages'] = pages
                lesson['revision'] = 2
                changed += 1
        lesson['requirement_ids'] = links.get(lesson['id'], [])
    source.update(revision=2, requirements=records)
    source['decisions'] = [d for d in source['decisions'] if d['id'] == 'source-edition'] + [
        dict(id='food-processing', severity='review', text='CAPS includes food processing (2½ weeks); the 2026 ATP does not. Six lessons are held outside the core sequence until the school decides.'),
        dict(id='assessment', severity='review', text='CAPS p.72 and the 2026 ATP list different formal assessment tasks. Confirm the school Programme of Assessment, including Circular S33 of 2022.'),
        dict(id='coverage', severity='review', text='Requirements were reviewed on 7 December 2026. See the requirement review for lessons that only partly cover them.'),
    ]
    return source, records, changed


def hours(source, modules):
    names = modules.split()
    return sum(l['estimated_minutes'] for l in source['lessons'] if l['module_id'].split('-', 2)[2] in names) / 60


def number(value):
    return f'{value:g}'


def write(source, records, changed):
    errors, warnings = library_store.check(source)
    assert not errors, errors[:5]
    (HERE / 'library.json').write_text(json.dumps(source, ensure_ascii=False, indent=1), encoding='utf-8')
    titles = {l['id']: l['title'] for l in source['lessons']}
    short = lambda key: key.split('-', 2)[2]
    with open(HERE / 'requirements.csv', 'w', newline='', encoding='utf-8-sig') as handle:
        out = csv.writer(handle)
        out.writerow(['ID', 'Term', 'Topic', 'Requirement', 'Source detail', 'Type', 'CAPS PDF page', 'ATP PDF page',
                      'Lessons', 'Coverage', 'What is missing', 'Your decision'])
        for r in records:
            pages = {s['source']: s['pdf_pages'][0] for s in r['sources']}
            term = '1' if r['module_id'].endswith('FOOD') else r['module_id'].split('-')[1][1]
            out.writerow([r['id'], term, short(r['module_id']), r['title'], '; '.join(r['content_points']),
                          KINDS[r['kind']], pages['caps'], pages.get('atp', ''),
                          ', '.join(short(k) for k in r['lesson_ids']), r['coverage'], r['note'], ''])

    e = html.escape
    count = {s: sum(r['coverage'] == s for r in records) for s in (OK, PART, GAP, DECIDE)}
    page = ['<!doctype html><meta charset="utf-8"><title>Grade 6 NST requirement review</title><style>'
            'body{font:15px/1.45 system-ui,sans-serif;max-width:1000px;margin:30px auto;padding:0 18px;color:#17252f}'
            'table{border-collapse:collapse;width:100%;margin:10px 0 24px}th,td{border:1px solid #c5d0d9;padding:7px 9px;text-align:left;vertical-align:top}'
            'th{background:#eef2f6}tr.gap td{background:#fdecea}tr.part td{background:#fff6dd}tr.decide td{background:#ece8fa}'
            'h2{margin-top:34px}small{color:#5b6b78}</style>',
            '<h1>Grade 6 Natural Sciences and Technology: requirement review</h1>',
            '<p><small>7 December 2026. Draft for teacher review.</small></p>',
            f'<p><strong>{len(records)} requirements:</strong> {count[OK]} covered, {count[PART]} partly covered, '
            f'{count[GAP]} not covered, {count[DECIDE]} awaiting your decision.</p>',
            '<h2>Decisions for you or the school</h2><ol>'
            '<li><strong>Food processing.</strong> CAPS gives it 2½ weeks in Term 1 (pp.&nbsp;20, 54) and checks that learners can process a food (p.&nbsp;56). The 2026 ATP has no food processing. If you include the six held lessons, Term 1 has no free period for them: 29 core lessons fill the 29 hours available before the catch-up week.</li>'
            '<li><strong>Formal assessment.</strong> The sources differ (table below). Circular S19 of 2025 says Circular S33 of 2022, which revised school-based assessment, stays applicable, and also treats this subject&#8217;s teaching plan separately. S33 is not in your resource folder. Get it, or the school&#8217;s approved Programme of Assessment, before setting marks.</li>'
            '<li><strong>2027.</strong> The ATP is the 2026 edition. Nothing here establishes that it applies in 2027.</li></ol>',
            '<table><tr><th></th><th>Term 1</th><th>Term 2</th><th>Term 3</th><th>Term 4</th></tr>'
            '<tr><th>CAPS (PDF p.77)</th><td>Test 20, practical 15</td><td>Exam or test (Terms 1–2) 50, practical 15</td><td>Test 20, practical 15</td><td>Practical 15, exam (Terms 3–4) 50, 60 min</td></tr>'
            '<tr><th>2026 ATP</th><td>Practical or investigation, test</td><td>Practical or investigation, test</td><td>Practical or investigation, test</td><td>Test only</td></tr></table>',
            '<h2>Teaching time</h2><p>CAPS allows 3½ hours a week (p.&nbsp;15). Topic times are guidelines. Highlighted rows differ from the ATP by more than two hours.</p>',
            '<table><tr><th>Term</th><th>Topic</th><th>CAPS weeks</th><th>ATP weeks</th><th>ATP hours</th><th>Library hours</th></tr>']
    for term, topic, caps, atp, modules in TIME:
        have = hours(source, modules)
        held = ' <small>(held, not core)</small>' if modules == 'FOOD' else ''
        flag = ' class="part"' if abs(have - atp * 3.5) > 2 else ''
        page.append(f'<tr{flag}><td>{term}</td><td>{e(topic)}</td><td>{number(caps)}</td><td>{number(atp) if atp else "—"}</td>'
                    f'<td>{number(atp * 3.5)}</td><td>{number(have)}{held}</td></tr>')
    page.append('</table><p>The ATP also gives one revision week each term. Its topic weeks plus revision total 10, 10, 9 and 9.</p>')
    page.append('<h2>Gaps to fix in the lessons</h2><table><tr><th>Requirement</th><th>What is missing</th></tr>')
    for r in records:
        if r['coverage'] in (GAP, PART):
            page.append(f'<tr class="{"gap" if r["coverage"] == GAP else "part"}"><td>{e(r["title"])}<br><small>{e(short(r["module_id"]))}</small></td><td>{e(r["note"])}</td></tr>')
    page.append('</table><h2>Full register</h2>')
    current = None
    for r in records:
        if r['module_id'] != current:
            if current:
                page.append('</table>')
            current = r['module_id']
            module = next(m for m in source['modules'] if m['id'] == current)
            page.append(f'<h3>Term {module["term"]}: {e(module["title"])}</h3><table><tr><th style="width:44%">Required</th><th style="width:12%">Pages</th><th style="width:24%">Lessons</th><th>Coverage</th></tr>')
        cls = {GAP: 'gap', PART: 'part', DECIDE: 'decide'}.get(r['coverage'], '')
        pages = '<br>'.join(f'{s["source"].upper()} {s["pdf_pages"][0]}' for s in r['sources'])
        page.append(f'<tr class="{cls}"><td><strong>{e(r["title"])}</strong><ul>' + ''.join(f'<li>{e(p)}</li>' for p in r['content_points'])
                    + f'</ul><small>{KINDS[r["kind"]]}</small></td><td>{pages}</td><td>'
                    + ('<br>'.join(e(titles[k]) for k in r['lesson_ids']) or '—')
                    + f'</td><td>{r["coverage"]}<br><small>{e(r["note"])}</small></td></tr>')
    page.append('</table><h2>Other findings</h2><ul>'
                f'<li><strong>Wrong ATP page links.</strong> The built-in library used the term number as the ATP page. {changed} lesson citations are corrected in <code>library.json</code> (revision 2).</li>'
                '<li><strong>Learner support</strong> text is identical in every lesson and still needs writing for each one.</li>'
                '<li><strong>Beyond the syllabus:</strong> Photosynthesis lesson 2 teaches chlorophyll, which Grade 6 CAPS and the ATP do not require.</li></ul>'
                '<h2>How this was checked</h2><p>CAPS PDF pages 15, 20, 52–71 and 77 were read; the five ATP content pages and the CAPS assessment table were checked visually. '
                'Coverage was judged from each lesson&#8217;s content points, activity and check question. The textbook pages the lessons cite were <strong>not</strong> re-checked, '
                'and the process and design skills list (ATP p.&nbsp;6) was not mapped lesson by lesson.</p>')
    (HERE / 'Review.html').write_text(''.join(page), encoding='utf-8')
    return count, warnings


if __name__ == '__main__':
    library, requirements, citations = build()
    print(write(library, requirements, citations), 'citations fixed:', citations, 'requirements:', len(requirements))
    for term in (1, 2, 3, 4):
        core = [l for l in library['lessons'] if l['term'] == term and l['scope'] == 'core']
        unlinked = [l['id'] for l in core if not l['requirement_ids'] and 'ASSESS' not in l['id']]
        print('term', term, len(core), 'core lessons; unlinked teaching lessons:', unlinked)
