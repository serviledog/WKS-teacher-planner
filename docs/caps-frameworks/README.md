# CAPS starter frameworks: how the data was made

`planner/frameworks/caps.json` holds 56 grade-subject frameworks (Grades 1-9) read from the DBE
Annual Teaching Plans linked on education.gov.za (2023ATPsFP/IP/SP.aspx) on 9 December 2026.
`planner/frameworks.py` turns each into an ATP workbook ("ATP Topics") and a POA workbook
("Assessments") in the planner's own import format.

These scripts were run in a scratch folder (they use `/tmp/dl` and `/tmp/work` paths):

1. `list.py` reads the three DBE pages and writes `atp_links.json` (grade, title, URL, file name);
   the PDFs were downloaded to `/tmp/dl/atp/<file>.bin` and `pdftotext -layout` gave `<file>.txt`.
2. `cells.py` (pdfplumber) stores every table cell with its position in `/tmp/dl/cells/<file>.json`.
3. `wk2.py` reads week-column tables; `build_a.py` (week-column subjects), `build_b.py` (Intermediate
   and Senior Phase languages), `build_c.py` (Natural Sciences 2026), `build_d.py` (Foundation Phase)
   turn the cells into topics; `lang_poa.py` and `layout_task.py` read language assessment tasks.
4. `assemble.py` builds every unit. The Programmes of Assessment for Social Sciences, Life Orientation,
   Life Skills, Technology, EMS and Creative Arts are typed from the ATPs' assessment tables
   (functions `poa_*`), because their tables could not be read reliably.
5. `export.py` writes `planner/frameworks/caps.json`.

Known gaps (also listed in each workbook's "About this framework" tab):
- The DBE page has no Grade 3 English First Additional Language ATP, so there is no Grade 3 FAL framework.
- The DBE page's Grade 2 English Home Language Term 3 link opens the FAL document.
- Foundation Phase plans are rougher: Life Skills Creative Arts, Physical Education and Personal and Social
  Well-being are one row per term pointing to the ATP pages; FAL has no formal tasks.
- The Grade 7 English FAL ATP prints 120 marks for two short transactional texts; marks are left blank.
- Senior Phase Mathematics ATPs call the Term 4 task a test; Circular S33 of 2022 sets an end-of-year
  examination for Grades 7-9.
