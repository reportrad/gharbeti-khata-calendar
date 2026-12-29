import os
import subprocess
import tempfile
import unittest
from pathlib import Path

TELL = Path(__file__).resolve().parent.parent / ".github" / "tell.sh"
# Stands in for GitHub: it writes down what it was told, and answers with what is in the folder
GH = """#!/usr/bin/env bash
case "$1 $2" in
  "issue list") cat open.txt ;;
  "issue view") cat said.txt ;;
  *) printf '%s\\n' "$@" >> told.txt ;;
esac
"""


class TellTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        (self.folder / "gh").write_text(GH, encoding="utf-8")
        (self.folder / "gh").chmod(0o755)

    def tell(self, problems="", open_issue="", said="", so_far="success"):
        """What GitHub was told, and how the run ends."""
        for name, text in {"problems.txt": problems, "open.txt": open_issue, "said.txt": said, "told.txt": ""}.items():
            (self.folder / name).write_text(text, encoding="utf-8")
        around = {"GITHUB_REPOSITORY_OWNER": "owner", "GITHUB_SERVER_URL": "https://a", "GITHUB_REPOSITORY": "o/r",
                  "GITHUB_RUN_ID": "7", "SO_FAR": so_far, "PATH": f"{self.folder}:{os.environ['PATH']}"}
        done = subprocess.run(["bash", TELL], cwd=self.folder, env=around, capture_output=True, check=False)
        return (self.folder / "told.txt").read_text(encoding="utf-8"), done.returncode

    def test_a_good_run_says_nothing_and_closes_what_is_open(self):
        self.assertEqual(("", 0), self.tell())
        told, ended = self.tell(open_issue="5")
        self.assertIn("close\n5\n", told)
        self.assertEqual(0, ended)

    def test_the_first_problem_opens_an_issue(self):
        told, ended = self.tell(problems="- 2084 is late.\n")
        self.assertIn("create", told)
        self.assertIn("- 2084 is late.", told)
        self.assertEqual(1, ended)

    def test_another_problem_is_added_once_to_the_one_that_is_open(self):
        first, second = "- The site is silent.", "- 2084 is late."
        self.assertEqual(("", 1), self.tell(f"{first}\n", "5", f"Look:\r\n\r\n{first}\r\n\r\nBye"))

        told, ended = self.tell(f"{first}\n{second}\n", "5", f"Look:\r\n\r\n{first}\r\n\r\nBye")
        self.assertIn("comment\n5\n", told)
        self.assertIn(second, told)
        self.assertNotIn(first, told)
        self.assertEqual(1, ended)

        self.assertEqual(("", 1), self.tell(f"{first}\n{second}\n", "5", f"{first}\r\nBye\nNew:\r\n{second}"))

    def test_a_site_that_stays_silent_is_told_once_whatever_the_reason(self):
        silent = "- The committee's site could not be read since 2026-04-14: "
        told, _ = self.tell(f"{silent}HTTP Error 502.\n", "5", f"Look:\n{silent}timed out.\nBye")
        self.assertEqual("", told)

        told, _ = self.tell(f"{silent.replace('04-14', '05-20')}timed out.\n", "5", f"Look:\n{silent}timed out.\nBye")
        self.assertIn("2026-05-20: timed out.", told)

    def test_a_run_that_stopped_is_a_problem_too(self):
        stopped, known = "- The run stopped before it finished.", "- 2084 is late."
        told, ended = self.tell(so_far="failure")
        self.assertIn(stopped, told)
        self.assertEqual(1, ended)

        told, _ = self.tell(f"{known}\n", "5", f"Look:\n{known}\nBye", so_far="failure")
        self.assertIn(stopped, told)
        self.assertNotIn(known, told)
