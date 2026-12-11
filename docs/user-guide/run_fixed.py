"""Run the planner as if it were Tuesday 2 February 2027, 09:05 (for guide screenshots only)."""
import sys, datetime as real
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'planner'))
class FixedDateTime(real.datetime):
    @classmethod
    def now(cls, tz=None):
        return cls(2027, 2, 2, 9, 5)
class FixedDate(real.date):
    @classmethod
    def today(cls):
        return cls(2027, 2, 2)
import checklist, lesson_library, library_browser
checklist.datetime = FixedDateTime
lesson_library.date = FixedDate
library_browser.date = FixedDate
import run
run.main()
