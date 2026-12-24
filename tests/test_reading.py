import unittest

import numpy as np

from panchanga.reading import _examples, _read, read_year
from panchanga.shapes import digits
from panchanga.tables import NotReadable

from .examples import YEAR_2083
from .pages import FIRST_DAY, end_times, number, year_2083

YEAR = year_2083()


class ReadingTest(unittest.TestCase):
    def setUp(self):
        self.rows = list(YEAR)

    def test_a_whole_year_is_read_as_printed(self):
        reading = read_year(self.rows, FIRST_DAY)

        self.assertEqual(list(YEAR_2083.months), reading.months)
        self.assertEqual(list(YEAR_2083.tithis), reading.tithis)

    def test_a_tithi_that_the_moon_cannot_have_is_refused(self):
        self._change(100, tithi=number(3))
        self._refused("tithi of")

    def test_a_tithi_that_does_not_fit_its_end_time_is_refused(self):
        self._change(100, until=end_times(2))
        self._refused("the page shows 2 end times")

    def test_a_day_that_is_missing_is_refused(self):
        del self.rows[100]
        self._refused("day row")

    def test_a_month_that_loses_its_last_day_is_refused(self):
        # The 31 days of Baisakh become 30, which is a month that can be. Only the English days give it away
        del self.rows[30]
        self._refused("English day")

    def test_the_panchanga_of_another_year_is_refused(self):
        with self.assertRaises(NotReadable):
            read_year(self.rows, FIRST_DAY.replace(year=2025))

    def test_a_blot_is_refused_even_where_it_looks_most_like_the_right_number(self):
        eighth = YEAR_2083.tithis.index(8)
        self._change(eighth, tithi=np.pad(np.ones((30, 20), dtype=bool), 10))
        self._refused("unclear, 8 or")

    def test_a_shape_that_is_only_faintly_like_a_digit_is_refused(self):
        examples = _examples((digits(number(value)), value) for value in range(1, 31))
        faint = [digit * 0.4 for digit in digits(number(7))]
        with self.assertRaisesRegex(NotReadable, "unclear, 7 or"):
            _read(faint, examples, range(1, 31), [7], "here")

    def test_an_empty_cell_is_refused(self):
        self._change(100, day=None)
        self._refused("day row 101")

    def _change(self, row, **cells):
        self.rows[row] = type(self.rows[row])(**{**vars(self.rows[row]), **cells})

    def _refused(self, reason):
        with self.assertRaisesRegex(NotReadable, reason):
            read_year(self.rows, FIRST_DAY)
