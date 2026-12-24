import unittest
from datetime import date, timedelta

from panchanga.moon import possible_tithis

from .examples import CALENDAR


class MoonTest(unittest.TestCase):
    def test_the_calculation_allows_every_tithi_the_committee_printed(self):
        for year in (y for y in CALENDAR.years if y.tithis):
            for i, tithi in enumerate(year.tithis):
                day = CALENDAR.first_day(year.number) + timedelta(days=i)
                self.assertIn(tithi, possible_tithis(day), day)

    def test_it_is_sure_on_most_days(self):
        days = [date(2026, 4, 14) + timedelta(days=i) for i in range(365)]
        self.assertGreater(sum(len(possible_tithis(day)) == 1 for day in days), 320)

    def test_days_known_from_elsewhere(self):
        self.assertEqual((15,), possible_tithis(date(2026, 12, 24)))  # Hamro Patro: full moon
        self.assertEqual((10,), possible_tithis(date(2025, 10, 2)))  # Vijaya Dashami, a public holiday
