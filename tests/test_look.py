import hashlib
import unittest
from datetime import date

from panchanga.look import look
from panchanga.reading import Reading
from panchanga.site import SiteProblem
from panchanga.tables import NotReadable

from .examples import CALENDAR, YEAR_2083, before_2083

TODAY = date(2026, 4, 20)
PDF = "https://giwmscdnone.gov.np/media/2083.pdf"
READING = Reading(list(YEAR_2083.months), list(YEAR_2083.tithis))


class LookTest(unittest.TestCase):
    def setUp(self):
        self.online = {2083: PDF}
        self.asked, self.downloaded = [], []

    def look(self, calendar=None, already_read=None, today=TODAY, reading=READING):
        def find(years):
            self.asked.append(list(years))
            if isinstance(self.online, Exception):
                raise self.online
            return {year: self.online[year] for year in years if year in self.online}

        def download(address):
            self.downloaded.append(address)
            return b"%PDF"

        def read(pdf, first_day):
            self.assertEqual(b"%PDF", pdf)
            self.first_day = first_day
            if isinstance(reading, Exception):
                raise reading
            return reading

        return look(calendar or before_2083(), already_read or {}, today, find, download, read)

    def test_a_new_year_is_read_from_its_first_day(self):
        found = self.look()

        self.assertEqual([[2083, 2084]], self.asked)
        self.assertEqual(date(2026, 4, 14), self.first_day)
        self.assertEqual([{"number": 2083, "months": READING.months, "tithis": READING.tithis, "pdf": PDF,
                           "sha256": hashlib.sha256(b"%PDF").hexdigest()}], found["years"])
        self.assertEqual(("", []), (found["site"], found["problems"]))

    def test_the_same_pdf_is_not_downloaded_again(self):
        self.assertEqual([], self.look(already_read={"2083": {"pdf": PDF}})["years"])
        self.assertEqual([], self.downloaded)

    def test_a_pdf_that_replaces_an_earlier_one_is_read(self):
        self.assertEqual(1, len(self.look(CALENDAR, {"2083": {"pdf": PDF.replace("2083", "first-try")}})["years"]))

    def test_a_pdf_that_cannot_be_read_is_a_problem_and_nothing_is_taken_from_it(self):
        self.online[2084] = PDF.replace("2083", "2084")
        found = self.look(reading=NotReadable("day row 3: unclear"))

        self.assertEqual([], found["years"])
        self.assertEqual(["The Panchanga of 2083 could not be used: day row 3: unclear."], found["problems"])
        self.assertEqual([PDF], self.downloaded)

    def test_a_reading_that_breaks_the_rules_of_the_calendar_is_a_problem(self):
        found = self.look(reading=Reading(READING.months, READING.tithis[:-1]))

        self.assertEqual([], found["years"])
        self.assertIn("2083 has 364 tithis", found["problems"][0])

    def test_a_site_that_does_not_answer_is_said_but_is_no_problem_yet(self):
        self.online = SiteProblem("timed out")
        found = self.look()

        self.assertEqual(("timed out", [], []), (found["site"], found["years"], found["problems"]))
