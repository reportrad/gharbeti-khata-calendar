"""
Keeps the calendar in step with the government's Panchanga, in two halves that run on separate machines:

    python -m panchanga look       says what is new on the committee's site
    python -m panchanga publish    takes that from FOUND, signs with CALENDAR_KEY, and leaves problems in problems.txt
"""
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import calendar_file
from .calendar_file import NotACalendar

_NEPAL_TIME = timezone(timedelta(hours=5, minutes=45))


def main(command: str, folder: Path = Path(__file__).resolve().parent.parent) -> None:
    today = datetime.now(_NEPAL_TIME).date()
    if command == "look":
        from .look import look  # needs the libraries for pictures, which the other half doesn't have

        calendar = calendar_file.parse((folder / "calendar.txt").read_text(encoding="utf-8"))
        sources = json.loads((folder / "sources.json").read_text(encoding="utf-8"))
        print(json.dumps(look(calendar, sources["years"], today)))
    elif command == "publish":
        from .publish import note_the_run, publish

        try:
            problems = publish(folder, os.environ.get("FOUND", ""), os.environ.get("CALENDAR_KEY", ""), today)
        except NotACalendar as problem:
            problems = [f"The calendar was not published: {problem}."]
        note_the_run(folder, today)
        (folder / "problems.txt").write_text("".join(f"- {problem}\n" for problem in problems), encoding="utf-8")
        calendar = calendar_file.parse((folder / "calendar.txt").read_text(encoding="utf-8"))
        official = max(year.number for year in calendar.years if year.source == "official")
        print(f"Run of {today}: issue {calendar.issue}, official up to {official}")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) == 2 else "")
