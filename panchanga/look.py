"""
First half of a run: looks for a Panchanga that hasn't been read yet, and reads it.

This half opens files from the internet, so it has neither the key nor the right to change anything in this repository.
It only says what it found. The second half, publish.py, checks that again.
"""
import hashlib
import tempfile
from datetime import date
from pathlib import Path
from typing import Callable, Dict

from . import site
from .calendar_file import Calendar, NotACalendar
from .reading import Reading, read_year
from .tables import NotReadable, read_rows


def read_panchanga(pdf: bytes, first_day: date) -> Reading:
    with tempfile.TemporaryDirectory() as folder:
        file = Path(folder) / "panchanga.pdf"
        file.write_bytes(pdf)
        return read_year(read_rows(str(file)), first_day)


def look(calendar: Calendar, already_read: Dict[str, Dict], today: date, find: Callable = site.find_pdfs,
         download: Callable = site.download, read: Callable = read_panchanga) -> Dict:
    """The committee has this year online, and at some moment the next. Each PDF is read once."""
    found: Dict = {"site": "", "years": [], "problems": []}
    this_year = calendar.year_of(today).number
    try:
        for number, address in sorted(find([this_year, this_year + 1]).items()):
            if already_read.get(str(number), {}).get("pdf") == address:
                continue
            pdf = download(address)
            try:
                reading = read(pdf, calendar.first_day(number))
                calendar = calendar.with_panchanga(number, reading.months, reading.tithis)
            except (NotReadable, NotACalendar) as problem:
                found["problems"].append(f"The Panchanga of {number} could not be used: {problem}.")
                break  # the next year starts where this one ends
            found["years"].append({"number": number, "months": reading.months, "tithis": reading.tithis,
                                   "pdf": address, "sha256": hashlib.sha256(pdf).hexdigest()})
    except site.SiteProblem as problem:
        found["site"] = str(problem)
    return found
