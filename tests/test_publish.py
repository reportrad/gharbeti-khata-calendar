import json
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from panchanga import calendar_file, signing
from panchanga.calendar_file import NotACalendar
from panchanga.publish import publish

from .examples import CALENDAR, YEAR_2083, before_2083
from .keys import new_key

NEW_YEAR = date(2026, 4, 14)  # Baisakh 1, 2083
KEY = new_key()
NOTHING_NEW = {"site": "", "years": [], "problems": []}
FOUND_2083 = {**NOTHING_NEW, "years": [{"number": 2083, "months": list(YEAR_2083.months),
                                        "tithis": list(YEAR_2083.tithis), "pdf": "https://a.gov.np/83.pdf",
                                        "sha256": "ab"}]}
SITE_DOWN = {**NOTHING_NEW, "site": "timed out"}


class PublishTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.write("calendar.txt", before_2083().text())
        self.write("sources.json", '{"last_check": null, "years": {}}')

    def read(self, name):
        return (self.folder / name).read_text(encoding="utf-8")

    def write(self, name, text):
        (self.folder / name).write_text(text, encoding="utf-8")

    def files(self):
        return {file.name: file.read_text(encoding="utf-8") for file in self.folder.iterdir()}

    def publish(self, found, today=NEW_YEAR, key=KEY):
        return publish(self.folder, json.dumps(found), key, today)

    def test_a_new_year_is_put_in_and_signed(self):
        self.assertEqual([], self.publish(FOUND_2083))

        calendar = calendar_file.parse(self.read("calendar.txt"))
        self.assertEqual((before_2083().issue + 1, YEAR_2083), (calendar.issue, calendar.year(2083)))
        key, signed = signing.read_key(KEY), self.read("calendar-signed.txt")
        self.assertTrue(signing.is_signed_by(signed, key))
        self.assertEqual(calendar.text(), signing.split(signed)[0])
        self.assertEqual(signing.public_key_text(key) + "\n", self.read("calendar-public-key.txt"))
        self.assertEqual({"last_check": "2026-04-14",
                          "years": {"2083": {"pdf": "https://a.gov.np/83.pdf", "read_on": "2026-04-14",
                                             "sha256": "ab"}}}, json.loads(self.read("sources.json")))

    def test_on_most_days_only_the_day_of_the_check_changes(self):
        self.publish(FOUND_2083)
        before = self.files()
        self.assertEqual([], self.publish(NOTHING_NEW, NEW_YEAR + timedelta(days=7)))

        changed = {name for name, text in self.files().items() if text != before[name]}
        self.assertEqual({"sources.json"}, changed)
        self.assertEqual("2026-04-21", json.loads(self.read("sources.json"))["last_check"])

    def test_the_key_is_in_none_of_the_files(self):
        self.publish(FOUND_2083)
        for name, text in self.files().items():
            for line in KEY.split("\n")[1:-2]:
                self.assertNotIn(line[:40], text, name)

    def test_a_correction_by_hand_is_signed_when_its_issue_number_is_higher(self):
        self.publish(FOUND_2083)
        published = calendar_file.parse(self.read("calendar.txt"))
        corrected = published.text().replace("\n2095 31 31 32 31 ", "\n2095 31 31 31 32 ")
        self.assertNotEqual(published.text(), corrected)

        self.write("calendar.txt", corrected)
        before = self.files()
        with self.assertRaisesRegex(NotACalendar, f"must be above {published.issue}"):
            self.publish(NOTHING_NEW)
        self.assertEqual(before, self.files())

        self.write("calendar.txt", corrected.replace(f"issue {published.issue}\n", f"issue {published.issue + 1}\n"))
        self.assertEqual([], self.publish(NOTHING_NEW))
        self.assertEqual(self.read("calendar.txt"), signing.split(self.read("calendar-signed.txt"))[0])

    def test_a_tithi_that_the_calculation_rules_out_is_not_published(self):
        moved = [tithi % 30 + 1 for tithi in YEAR_2083.tithis]  # a tithi late all year long: every other rule holds
        found = {**FOUND_2083, "years": [{**FOUND_2083["years"][0], "tithis": moved}]}
        before = self.files()

        with self.assertRaisesRegex(NotACalendar, "the calculation rules out"):
            self.publish(found)
        self.assertEqual(before, self.files())

    def test_a_year_far_ahead_or_one_without_tithis_is_not_published(self):
        """Each new year makes the next one possible, so a first half that was taken over could go on to the end."""
        self.publish(FOUND_2083)
        before = self.files()
        ahead = [{"number": number, "months": list(YEAR_2083.months), "tithis": [], "pdf": "", "sha256": ""}
                 for number in range(2084, 2096)]

        with self.assertRaisesRegex(NotACalendar, "2084 came without its tithis"):
            self.publish({**NOTHING_NEW, "years": ahead})
        for number in (2082, 2085):
            with self.assertRaisesRegex(NotACalendar, f"{number} can't be out yet, or was long ago"):
                self.publish({**NOTHING_NEW, "years": [{**FOUND_2083["years"][0], "number": number}]})
        self.assertEqual(before, self.files())

    def test_other_month_lengths_for_an_official_year_are_not_published(self):
        self.publish(FOUND_2083)
        found = {**FOUND_2083, "years": [{**FOUND_2083["years"][0], "months": [32, 30, *YEAR_2083.months[2:]]}]}

        with self.assertRaisesRegex(NotACalendar, "already published"):
            self.publish(found)

    def test_without_the_right_key_the_year_is_kept_and_signed_later(self):
        problems = self.publish(FOUND_2083, key="")
        self.assertEqual(["The calendar is not signed: this repository has no secret with the name CALENDAR_KEY."], problems)
        self.assertFalse((self.folder / "calendar-signed.txt").exists())

        self.assertEqual([], self.publish(NOTHING_NEW))
        self.assertIn("tithi 2083 1 ", self.read("calendar-signed.txt"))

    def test_a_new_key_signs_the_same_calendar_again(self):
        self.publish(FOUND_2083)
        other = new_key()
        self.publish(NOTHING_NEW, key=other)

        self.assertTrue(signing.is_signed_by(self.read("calendar-signed.txt"), signing.read_key(other)))
        self.assertEqual(before_2083().issue + 1, calendar_file.parse(self.read("calendar.txt")).issue)

    def test_a_first_half_that_stopped_is_a_problem_and_no_check(self):
        self.assertEqual(["The first half stopped before it finished."], publish(self.folder, "", KEY, NEW_YEAR))
        self.assertIsNone(json.loads(self.read("sources.json"))["last_check"])

    def test_the_problems_of_the_first_half_are_passed_on(self):
        self.assertEqual(["Unclear."], self.publish({**NOTHING_NEW, "problems": ["Unclear."]}))

    def test_a_year_that_stays_away_for_a_month_is_a_problem(self):
        self.assertEqual([], self.publish(NOTHING_NEW, NEW_YEAR + timedelta(days=29)))
        self.assertRegex(self.publish(NOTHING_NEW, NEW_YEAR + timedelta(days=30))[0], "2083 began more than a month ago")

    def test_a_site_that_is_silent_for_three_weeks_is_a_problem(self):
        self.publish(FOUND_2083)

        self.assertEqual([], self.publish(SITE_DOWN, NEW_YEAR + timedelta(days=21)))
        problems = self.publish(SITE_DOWN, NEW_YEAR + timedelta(days=22))
        self.assertEqual(["The committee's site could not be read since 2026-04-14: timed out."], problems)

    def test_the_published_calendar_passes_every_check(self):
        self.write("calendar.txt", CALENDAR.text())

        self.assertEqual([], self.publish(NOTHING_NEW, date(2026, 12, 24)))
