#!/bin/bash
# Rebuild the user guide PDF (planner/web/User-guide.pdf) from guide.html and images/.
#   docs/user-guide/build.sh            render the PDF from the committed screenshots
#   docs/user-guide/build.sh --capture "<WKS Planner import files.zip>"
#                                       first take new screenshots with a made-up planner (needs pypdf, see AGENTS.md)
# Needs Node with Playwright and Chromium.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
app=$(cd "$here/../.." && pwd)
if [ "${1:-}" = --capture ]; then
    work=$(mktemp -d)
    trap 'kill $(cat "$work"/pids) 2>/dev/null; rm -rf "$work"' EXIT
    mkdir -p "$work/demo" "$work/welcome" "$work/images" "$work/samples" "$work/samples-import"
    python3 -B -c "import sys; sys.path.insert(0, '$app/tests'); from test_converter import text_pdf, word
open('$work/samples/Grade 7 Maths ATP 2026.pdf', 'wb').write(text_pdf(['Term 1 Whole numbers: properties, calculations and multiples', 'Term 1 Exponents: squares and cubes, square roots', '']))
open('$work/samples/Grade 7 Maths work schedule.docx', 'wb').write(word(['Term 1 work schedule', ['Week 1', 'Whole numbers'], ['Week 2', 'Exponents']]))"
    python3 -c "import sys, zipfile; z = zipfile.ZipFile(sys.argv[1]); open(sys.argv[2], 'wb').write(z.read('WKS Planner import files/3 School calendar/Exam dates 2027 - calendar import.xlsx'))" "$2" "$work/samples-import/calendar.xlsx"
    python3 -B "$here/run_fixed.py" --db "$work/demo/planner.sqlite3" --port 0 --no-browser > "$work/demo/log" 2>&1 & echo $! >> "$work/pids"
    python3 -B "$app/planner/run.py" --db "$work/welcome/planner.sqlite3" --port 0 --no-browser > "$work/welcome/log" 2>&1 & echo $! >> "$work/pids"
    sleep 3
    python3 -B "$here/demo.py" "$work/demo/log" "$2"
    node "$here/capture.js" "$work/demo/log" "$work/images" "$work/welcome/log"
    python3 -c "import sys
from pathlib import Path
from PIL import Image
for f in Path(sys.argv[1]).glob('*.png'):
    im = Image.open(f).convert('RGB')
    if im.width > 1280: im = im.resize((1280, round(im.height * 1280 / im.width)), Image.LANCZOS)
    im.save(Path(sys.argv[2]) / (f.stem + '.jpg'), quality=74, optimize=True, progressive=True)" "$work/images" "$here/images"
fi
node "$here/render.js" "$here/guide.html" "$app/planner/web/User-guide.pdf"
python3 "$here/pages.py" "$here/guide.html" "$app/planner/web/User-guide.pdf" "$app/planner/web/guide-pages.json"
echo "Built $app/planner/web/User-guide.pdf"
