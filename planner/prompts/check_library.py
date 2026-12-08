"""Run the WKS Staff Planner's own import checks on a lesson library file.

    python3 check_library.py library.json

The planner refuses a library with any ERROR. WARNINGs are allowed but worth reading."""
import json, sys
from pathlib import Path

here = Path(__file__).resolve().parent
sys.path[:0] = [str(here), str(here.parent)]  # in the ZIP the planner's files sit beside it; in the planner, one up
import library_store  # noqa: E402

if len(sys.argv) != 2:
    sys.exit(__doc__)
try:
    doc = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
except (OSError, ValueError) as error:
    sys.exit(f'ERROR: cannot read {sys.argv[1]}: {error}')
errors, warnings = library_store.check(doc)
for line in errors:
    print('ERROR:', line)
for line in warnings:
    print('WARNING:', line)
lessons = doc.get('lessons') if isinstance(doc, dict) else None
print(f'{len(errors)} errors, {len(warnings)} warnings, {len(lessons) if isinstance(lessons, list) else 0} lessons.')
sys.exit(1 if errors else 0)
