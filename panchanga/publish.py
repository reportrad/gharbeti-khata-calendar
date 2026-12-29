"""
Second half of a run: checks what the first half found, puts it into the calendar and signs that.

Only this half has the key. It never opens a file from the internet, and it takes nothing on trust. The calendar must
follow every rule that phones check, its tithis must agree with the calculation, and a year that is official keeps its
month lengths. From the first half it takes only this year and the next, and only with their tithis.
"""
import json
from datetime import date, timedelta
from pathlib import Path
from typing import Dict, List

from . import calendar_file, signing
from .calendar_file import Calendar, NotACalendar
from .moon import possible_tithis

CALENDAR, SIGNED, PUBLIC_KEY, SOURCES = (
    "calendar.txt", "calendar-signed.txt", "calendar-public-key.txt", "sources.json")
# The committee publishes a year by about Baisakh 14, and its site is sometimes down for some days
_LATE_AFTER_DAYS = 30
_SILENT_AFTER_DAYS = 21


def publish(folder: Path, found_text: str, key_text: str, today: date) -> List[str]:
    """Writes the files of this repository. Returns what a person should look at, which is nothing on most days."""
    found = json.loads(found_text or '{"years": [], "problems": ["The first half stopped before it finished."]}')
    calendar = calendar_file.parse(_read(folder, CALENDAR))
    sources = json.loads(_read(folder, SOURCES))
    problems = list(found["problems"])
    this_year = calendar.year_of(today).number
    for year in found["years"]:
        if year["number"] not in (this_year, this_year + 1):  # the committee has no others online
            raise NotACalendar(f"{year['number']} can't be out yet, or was long ago")
        calendar = calendar.with_panchanga(year["number"], year["months"], year["tithis"])
        if not year["tithis"]:  # only they can be held against the calculation
            raise NotACalendar(f"{year['number']} came without its tithis")
        sources["years"][str(year["number"])] = {"pdf": year["pdf"], "sha256": year["sha256"],
                                                 "read_on": today.isoformat()}
    if found.get("site") == "":
        sources["last_check"] = today.isoformat()
    _check_by_calculation(calendar)
    _check_issue(calendar, _read(folder, SIGNED))
    _write(folder, CALENDAR, calendar.text())
    _write(folder, SOURCES, _as_text(sources))
    problems += _overdue(calendar, sources, today, found.get("site", ""))
    try:
        _sign(folder, calendar, key_text)
    except signing.WrongKey as problem:
        problems.append(f"The calendar is not signed: {problem}.")
    return problems


def note_the_run(folder: Path, today: date) -> None:
    """
    Every run leaves its day, also when the committee's site is down or a year was refused. That shows that the runs go
    on, and it is a change: GitHub stops the timed runs of a public repository in which nothing happens for 60 days.
    """
    sources = json.loads(_read(folder, SOURCES))
    sources["last_run"] = today.isoformat()
    _write(folder, SOURCES, _as_text(sources))


def _check_by_calculation(calendar: Calendar) -> None:
    for year in calendar.years:
        first_day = calendar.first_day(year.number)
        for i, tithi in enumerate(year.tithis):
            day = first_day + timedelta(days=i)
            if tithi not in possible_tithis(day):
                raise NotACalendar(f"{day} has tithi {tithi}, which the calculation rules out")


def _check_issue(calendar: Calendar, signed: str) -> None:
    """Phones take only a file with a higher issue number than the one they have."""
    if not signed:
        return
    published = calendar_file.parse(signing.split(signed)[0])
    if calendar != published and calendar.issue <= published.issue:
        raise NotACalendar(f"{CALENDAR} has changed, so its issue number must be above {published.issue}")


def _overdue(calendar: Calendar, sources: Dict, today: date, site_problem: str) -> List[str]:
    problems = []
    year = calendar.year_of(today)
    if year.source != "official" and today >= calendar.first_day(year.number) + timedelta(days=_LATE_AFTER_DAYS):
        problems.append(f"{year.number} began more than a month ago, and its Panchanga has not been read yet.")
    last = sources["last_check"]
    if site_problem and (not last or today - date.fromisoformat(last) > timedelta(days=_SILENT_AFTER_DAYS)):
        problems.append(f"The committee's site could not be read since {last or 'the start'}: {site_problem}.")
    return problems


def _sign(folder: Path, calendar: Calendar, key_text: str) -> None:
    """A signature is different every time, so a file that is signed already stays as it is."""
    key = signing.read_key(key_text)
    signed = _read(folder, SIGNED)
    if signing.split(signed)[0] != calendar.text() or not signing.is_signed_by(signed, key):
        _write(folder, SIGNED, signing.sign(calendar.text(), key))
    _write(folder, PUBLIC_KEY, signing.public_key_text(key) + "\n")


def _as_text(sources: Dict) -> str:
    return json.dumps(sources, indent=2, sort_keys=True) + "\n"


def _read(folder: Path, name: str) -> str:
    file = folder / name
    return file.read_text(encoding="utf-8") if file.exists() else ""


def _write(folder: Path, name: str, text: str) -> None:
    (folder / name).write_text(text, encoding="utf-8", newline="\n")
