import os
import unittest

from panchanga import site
from panchanga.look import read_panchanga

from .examples import CALENDAR

PDFS = {
    2082: "https://giwmscdnone.gov.np/media/pages/files/npnbs_2082_ussfian.pdf",
    2083: "https://giwmscdnone.gov.np/media/pages/files/FORMAT-2083-A_7f75xmb.pdf",
}


@unittest.skipUnless(os.environ.get("REAL_PANCHANGAS"), "downloads 48 MB: set REAL_PANCHANGAS=yes")
class RealPanchangasTest(unittest.TestCase):
    """A change to the reader must still read the years that were checked by eye."""

    def test_every_day_is_read_as_a_person_read_it(self):
        for number, address in PDFS.items():
            with self.subTest(number):
                reading = read_panchanga(site.download(address), CALENDAR.first_day(number))

                self.assertEqual(CALENDAR.year(number).months, tuple(reading.months))
                self.assertEqual(CALENDAR.year(number).tithis, tuple(reading.tithis))
