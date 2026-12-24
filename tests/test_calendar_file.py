import unittest
from datetime import date

from panchanga import calendar_file
from panchanga.calendar_file import NotACalendar

from .examples import CALENDAR, TEXT, YEAR_2083, before_2083


class CalendarFileTest(unittest.TestCase):
    def test_a_calendar_is_written_as_it_was_read(self):
        self.assertEqual(TEXT, calendar_file.parse(TEXT).text())

    def test_the_days_the_government_published(self):
        self.assertEqual(date(2026, 4, 14), CALENDAR.first_day(2083))
        self.assertEqual(date(2027, 4, 14), CALENDAR.first_day(2084))
        self.assertEqual(2083, CALENDAR.year_of(date(2027, 4, 13)).number)
        self.assertEqual(2084, CALENDAR.year_of(date(2027, 4, 14)).number)
        self.assertEqual((27, 28), YEAR_2083.tithis[:2])

    def test_anything_out_of_place_is_refused(self):
        first_tithis = next(line for line in TEXT.split("\n") if line.startswith("tithi 2083 1 "))
        year = next(line for line in TEXT.split("\n") if line.startswith("2083 "))
        wrong = {
            "another format": TEXT.replace("calendar 1", "calendar 2", 1),
            "no issue": TEXT.replace("issue ", "number ", 1),
            "issue 0": "\n".join([TEXT.split("\n")[0], "issue 0", *TEXT.split("\n")[2:]]),
            "no newline at the end": TEXT[:-1],
            "an empty line": TEXT + "\n",
            "two spaces": TEXT.replace(year, year.replace(" ", "  ", 1)),
            "a missing year": TEXT.replace("\n2010 ", "\n2011 "),
            "a month of 33 days": TEXT.replace(year, year.replace("31 31 32", "31 30 33")),
            "a year of 367 days": TEXT.replace(year, year.replace("29", "31", 1)),
            "an unknown source": TEXT.replace(year, year.replace("official", "certain")),
            "tithis of a predicted year": TEXT.replace(year, year.replace("official", "predicted")),
            "a tithi too many": TEXT.replace(first_tithis, first_tithis + " 27"),
            "a tithi of 31": TEXT.replace(first_tithis, first_tithis.replace(" 30 ", " 31 ")),
            "a tithi that jumps": TEXT.replace(first_tithis, first_tithis.replace(" 10 11 12 ", " 10 14 12 ")),
            "a month of tithis left out": TEXT.replace(first_tithis + "\n", ""),
            "words": TEXT.replace(first_tithis, "tithi 2083 one two"),
        }
        for what, text in wrong.items():
            with self.subTest(what):
                self.assertNotEqual(TEXT, text)
                self.assertRaises(NotACalendar, calendar_file.parse, text)

    def test_a_new_year_replaces_the_predicted_one(self):
        before = before_2083()
        after = before.with_panchanga(2083, YEAR_2083.months, YEAR_2083.tithis)

        self.assertEqual(YEAR_2083, after.year(2083))
        self.assertEqual(before.issue + 1, after.issue)
        self.assertEqual([y for y in before.years if y.number != 2083], [y for y in after.years if y.number != 2083])

    def test_a_year_that_is_already_there_changes_nothing(self):
        self.assertIs(CALENDAR, CALENDAR.with_panchanga(2083, YEAR_2083.months, YEAR_2083.tithis))

    def test_corrected_tithis_are_taken_but_other_month_lengths_are_not(self):
        doubled = YEAR_2083.tithis.index(19)  # Baisakh 22 and 23 both have tithi 19
        corrected = (*YEAR_2083.tithis[:doubled + 1], 20, *YEAR_2083.tithis[doubled + 2:])
        self.assertEqual(CALENDAR.issue + 1, CALENDAR.with_panchanga(2083, YEAR_2083.months, corrected).issue)

        months = (32, 30, *YEAR_2083.months[2:])
        with self.assertRaisesRegex(NotACalendar, "already published"):
            CALENDAR.with_panchanga(2083, months, YEAR_2083.tithis)

    def test_a_year_is_not_taken_while_the_one_before_is_only_predicted(self):
        with self.assertRaisesRegex(NotACalendar, "2083 is not official yet"):
            before_2083().with_panchanga(2084, YEAR_2083.months, YEAR_2083.tithis)

    def test_tithis_must_go_on_from_the_year_before(self):
        moved = tuple(t % 30 + 1 for t in YEAR_2083.tithis)
        later = tuple((t + 2) % 30 + 1 for t in YEAR_2083.tithis)
        before_2083().with_panchanga(2083, YEAR_2083.months, moved)  # one tithi can be passed over
        with self.assertRaisesRegex(NotACalendar, "don't follow those of 2082"):
            before_2083().with_panchanga(2083, YEAR_2083.months, later)
