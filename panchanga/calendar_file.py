"""
The calendar file that phones download. The README describes the format. Phones refuse anything that isn't exactly
right, so the same rules are checked here before a file is signed.
"""
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Dict, List, Sequence, Tuple

HEADER = "gharbeti-khata-calendar 1"
FIRST_DAY = date(1943, 4, 14)  # Baisakh 1, 2000
_SOURCES = ("predicted", "past", "official")
_MONTHS = 12
_TITHIS = 30


class NotACalendar(ValueError):
    """The file breaks one of the rules that the app checks."""


@dataclass(frozen=True)
class Year:
    number: int
    months: Tuple[int, ...]
    source: str
    tithis: Tuple[int, ...] = ()

    def check(self) -> None:
        _must(len(self.months) == _MONTHS, f"{self.number} has {len(self.months)} months")
        _must(all(29 <= days <= 32 for days in self.months), f"{self.number} has a month outside 29 to 32 days")
        _must(sum(self.months) in (365, 366), f"{self.number} has {sum(self.months)} days")
        _must(self.source in _SOURCES, f"{self.number} has an unknown source: {self.source}")
        if self.tithis:
            _must(self.source == "official", f"{self.number} has tithis but is not official")
            _must(len(self.tithis) == sum(self.months), f"{self.number} has {len(self.tithis)} tithis")
            _must(all(1 <= tithi <= _TITHIS for tithi in self.tithis), f"{self.number} has an impossible tithi")
            _must(can_follow_each_other(self.tithis), f"the tithis of {self.number} don't follow each other")

    def lines(self) -> List[str]:
        lines = [" ".join(map(str, (self.number, *self.months, self.source)))]
        start = 0
        for month, days in enumerate(self.months if self.tithis else (), 1):
            lines.append(" ".join(map(str, ("tithi", self.number, month, *self.tithis[start:start + days]))))
            start += days
        return lines


@dataclass(frozen=True)
class Calendar:
    issue: int
    years: Tuple[Year, ...]

    def check(self) -> None:
        _must(self.issue > 0, "the issue number must be above zero")
        _must(bool(self.years), "no years")
        _must(self.years[0].number == 2000, f"the first year is {self.years[0].number}, not 2000")
        for year in self.years:
            year.check()
        for before, after in zip(self.years, self.years[1:]):
            _must(after.number == before.number + 1, f"{after.number} follows {before.number}")
            _must(not before.tithis or not after.tithis
                  or can_follow_each_other(before.tithis[-2:] + after.tithis[:2]),
                  f"the tithis of {after.number} don't follow those of {before.number}")

    def year(self, number: int) -> Year:
        for year in self.years:
            if year.number == number:
                return year
        raise NotACalendar(f"the table has no year {number}")

    def first_day(self, number: int) -> date:
        """The English date of Baisakh 1. Right only when every year before it is known for certain."""
        self.year(number)
        return FIRST_DAY + timedelta(days=sum(sum(y.months) for y in self.years if y.number < number))

    def year_of(self, day: date) -> Year:
        for year in self.years:
            if self.first_day(year.number) <= day < self.first_day(year.number) + timedelta(days=sum(year.months)):
                return year
        raise NotACalendar(f"the table doesn't reach {day}")

    def with_panchanga(self, number: int, months: Sequence[int], tithis: Sequence[int]) -> "Calendar":
        """
        The calendar with this year as its Panchanga says, and the next issue number. The same calendar when that
        changes nothing.
        """
        old, new = self.year(number), Year(number, tuple(months), "official", tuple(tithis))
        _must(self.year(number - 1).source == "official",
              f"{number - 1} is not official yet, so the first day of {number} is not certain")
        _must(old.source != "official" or old.months == new.months,
              f"the month lengths of {number} differ from the official ones already published")
        if new == old:
            return self
        years = tuple(new if year.number == number else year for year in self.years)
        changed = Calendar(self.issue + 1, years)
        changed.check()
        return changed

    def text(self) -> str:
        lines = [HEADER, f"issue {self.issue}"] + [line for year in self.years for line in year.lines()]
        return "\n".join(lines) + "\n"


def parse(text: str) -> Calendar:
    lines = text.split("\n")
    _must(lines[0] == HEADER, "not a calendar file of a version known here")
    _must(len(lines) > 2 and lines[1].startswith("issue "), "no issue number")
    try:
        tithis: Dict[int, List[int]] = {}
        years = []
        for fields in (line.split(" ") for line in lines[2:-1]):
            if fields[0] == "tithi":
                tithis.setdefault(int(fields[1]), []).extend(map(int, fields[3:]))
            else:
                years.append((int(fields[0]), tuple(map(int, fields[1:-1])), fields[-1]))
        calendar = Calendar(int(lines[1].split(" ")[1]),
                            tuple(Year(*year, tuple(tithis.get(year[0], ()))) for year in years))
    except (ValueError, IndexError) as problem:
        raise NotACalendar(f"a line that isn't as expected: {problem}") from problem
    calendar.check()
    # There is one way to write a calendar, so anything out of place shows up as a difference
    _must(calendar.text() == text, "the lines are not in the usual order and spelling")
    return calendar


def can_follow_each_other(tithis: Sequence[int]) -> bool:
    """A tithi lasts 20 to 27 hours: it is never on three days in a row, nor two passed over on two days in a row."""
    steps = [(tomorrow - today) % _TITHIS for today, tomorrow in zip(tithis, tithis[1:])]
    return all(step <= 2 for step in steps) and all(1 <= a + b <= 3 for a, b in zip(steps, steps[1:]))


def _must(condition: bool, problem: str) -> None:
    if not condition:
        raise NotACalendar(problem)
