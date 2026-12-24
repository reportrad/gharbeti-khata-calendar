"""What the tests share: the published calendar, and its first official years."""
from pathlib import Path

from panchanga import calendar_file

ROOT = Path(__file__).resolve().parent.parent
TEXT = (ROOT / "calendar.txt").read_text(encoding="utf-8")
CALENDAR = calendar_file.parse(TEXT)
# As the committee printed them. More years come later, and the tests must not depend on which is the newest
YEAR_2083 = CALENDAR.year(2083)


def before_2083() -> calendar_file.Calendar:
    """The calendar as it was when only 2082 had been published."""
    lines = [line for line in TEXT.split("\n") if not line.startswith("tithi ") or line.startswith("tithi 2082 ")]
    for i, line in enumerate(lines):
        if line.endswith(" official") and not line.startswith("2082 "):
            lines[i] = line.replace(" official", " predicted")
    lines[1] = "issue 5"
    return calendar_file.parse("\n".join(lines))
