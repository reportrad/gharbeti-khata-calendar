import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import datetime
from io import StringIO
from pathlib import Path
from unittest import mock

from panchanga.__main__ import main

from .examples import CALENDAR, before_2083
from .keys import new_key

MONDAY = datetime(2026, 12, 28, 7, 0)
NOTHING_NEW = {"site": "", "years": [], "problems": []}
TOO_SHORT = {"number": 2083, "months": [30] * 12, "tithis": [], "pdf": "https://a.gov.np/83.pdf", "sha256": "ab"}


class PublishingRunTest(unittest.TestCase):
    """The second half of a run, from what the first half handed over to the files that are committed."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.write("calendar.txt", CALENDAR.text())
        self.write("sources.json", '{"last_check": "2026-12-24", "years": {}}')

    def run_with(self, found):
        handed_over = {"FOUND": json.dumps(found), "CALENDAR_KEY": new_key()}
        with mock.patch.dict(os.environ, handed_over), mock.patch("panchanga.__main__.datetime") as clock, \
                redirect_stdout(StringIO()) as said:
            clock.now.return_value = MONDAY
            main("publish", self.folder)
        return said.getvalue()

    def write(self, name, text):
        (self.folder / name).write_text(text, encoding="utf-8")

    def read(self, name):
        return (self.folder / name).read_text(encoding="utf-8")

    def days(self):
        sources = json.loads(self.read("sources.json"))
        return sources["last_check"], sources["last_run"]

    def test_a_run_says_what_the_calendar_holds_and_leaves_its_day(self):
        self.assertRegex(self.run_with(NOTHING_NEW), r"^Run of 2026-12-28: issue \d+, official up to \d{4}\n$")
        self.assertEqual(("2026-12-28", "2026-12-28"), self.days())
        self.assertEqual("", self.read("problems.txt"))

    def test_a_run_leaves_its_day_also_when_the_site_is_down(self):
        self.run_with({**NOTHING_NEW, "site": "timed out"})
        self.assertEqual(("2026-12-24", "2026-12-28"), self.days())

    def test_a_run_leaves_its_day_also_when_a_year_is_refused(self):
        self.write("calendar.txt", before_2083().text())
        self.run_with({**NOTHING_NEW, "years": [TOO_SHORT]})
        self.assertEqual(("2026-12-24", "2026-12-28"), self.days())
        self.assertEqual("- The calendar was not published: 2083 has 360 days.\n", self.read("problems.txt"))
        self.assertEqual(before_2083().text(), self.read("calendar.txt"))
