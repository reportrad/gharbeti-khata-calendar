"""
Reads a year's month lengths and tithis from the rows of its Panchanga.

Nothing here is guessed. Each number is read by its shape and must then agree with what the rest of the page says:
the rows must count days up month by month and match the English days beside them, and each tithi must fit both the
printed end times and the calculation. One row that doesn't fit, and the whole reading is refused.
"""
from dataclasses import dataclass
from datetime import date, timedelta
from typing import List, Optional, Sequence, Tuple

import numpy as np

from .moon import TITHIS, possible_tithis
from .shapes import Examples, digits
from .tables import NotReadable, Row

MONTHS = 12
_TITHIS_IN_HALF = 15
_SHORTEST_MONTH, _LONGEST_MONTH = 29, 32
_LEAST_LIKENESS = 0.45
_CLEAR_LEAD = 0.05
_PRINTED_TITHIS = (*range(1, _TITHIS_IN_HALF + 1), TITHIS)

Digits = List[np.ndarray]


@dataclass(frozen=True)
class Reading:
    months: List[int]
    tithis: List[int]


def read_year(rows: Sequence[Row], first_day: date) -> Reading:
    """The year that starts on first_day. Its Panchanga has one more row, for the first day of the next year."""
    months = _month_lengths([digits(row.day) for row in rows])
    if len(months) != MONTHS or sum(months) + 1 != len(rows):
        raise NotReadable(f"{len(rows)} days in {len(months)} months is not a whole year")
    _check_english_days([digits(row.english_day) for row in rows], first_day)
    return Reading(months, _tithis(rows, first_day)[:-1])


def _month_lengths(days: Sequence[Digits]) -> List[int]:
    """Every row must show the day after the row above, or 1 when a new month can start."""
    known = days[:_SHORTEST_MONTH]
    examples = _examples((parts, number) for number, parts in enumerate(known, 1))
    numbers = [1]
    for row, parts in enumerate(days[1:], 2):
        before = numbers[-1]
        possible = ([before + 1] if before < _LONGEST_MONTH else []) + ([1] if before >= _SHORTEST_MONTH else [])
        numbers.append(_read(parts, examples, range(1, _LONGEST_MONTH + 1), possible, f"day row {row}"))
    starts = [i for i, number in enumerate(numbers) if number == 1]
    return [end - start for start, end in zip(starts, starts[1:])]


def _check_english_days(days: Sequence[Digits], first_day: date) -> None:
    """Catches a wrong year, and a lost last day of a month, which the Nepali days alone cannot."""
    expected = [(first_day + timedelta(days=i)).day for i in range(len(days))]
    examples = _examples(zip(days[:_SHORTEST_MONTH], expected))
    for row, (parts, day) in enumerate(zip(days, expected), 1):
        _read(parts, examples, range(1, 32), [day], f"English day in row {row}")


def _tithis(rows: Sequence[Row], first_day: date) -> List[int]:
    calculated = [possible_tithis(first_day + timedelta(days=i)) for i in range(len(rows))]
    shown = [digits(row.tithi) for row in rows]
    sure = [(row.page, parts, _printed(possible[0]))
            for row, parts, possible in zip(rows, shown, calculated) if len(possible) == 1]
    # A page is read by the digits of the other pages, so that no row is compared with itself
    examples = {page: _examples((parts, number) for other, parts, number in sure if other != page)
                for page in {row.page for row in rows}}
    tithis = []
    for i, (row, parts, possible) in enumerate(zip(rows, shown, calculated)):
        by_number = {_printed(tithi): tithi for tithi in possible}
        where = f"tithi of {first_day + timedelta(days=i)}"
        tithis.append(by_number[_read(parts, examples[row.page], _PRINTED_TITHIS, list(by_number), where)])
    _check_end_times(rows, tithis, first_day)
    return tithis


def _check_end_times(rows: Sequence[Row], tithis: Sequence[int], first_day: date) -> None:
    """A tithi that ends today is followed by the next one; one that doesn't end is there again tomorrow."""
    for i, (today, tomorrow) in enumerate(zip(tithis, tithis[1:])):
        ends = tithis_ending(rows[i].until)
        if ends != (tomorrow - today) % TITHIS:
            raise NotReadable(f"{first_day + timedelta(days=i)} has tithi {today} and the next day {tomorrow}, "
                              f"but the page shows {ends} end times")


def tithis_ending(cell: Optional[np.ndarray]) -> int:
    """How many tithis end on a day: one for each clock time in the cell, none when it says अहोरात्र (day and night)."""
    pieces = _pieces(cell) if cell is not None else []
    dots = sum(1 for height, width, ink in pieces if max(height, width) <= 14 and ink > 0.7 * height * width)
    if dots in (2, 4):  # every clock time has a colon
        return dots // 2
    if dots == 0 and len(pieces) == 1:  # a word, held together by the bar on top
        return 0
    raise NotReadable(f"an end time that is neither a time nor a word: {len(pieces)} pieces, {dots} dots")


def _pieces(cell: np.ndarray) -> List[Tuple[int, int, int]]:
    """(height, width, ink) of each connected piece of ink."""
    left = cell.copy()
    pieces = []
    for start in zip(*np.where(cell)):
        if not left[start]:
            continue
        left[start] = False
        waiting, inked = [start], []
        while waiting:
            y, x = waiting.pop()
            inked.append((y, x))
            near = left[max(0, y - 1):y + 2, max(0, x - 1):x + 2]
            for dy, dx in zip(*np.where(near)):
                waiting.append((max(0, y - 1) + dy, max(0, x - 1) + dx))
            near[:] = False
        ys, xs = zip(*inked)
        pieces.append((max(ys) - min(ys) + 1, max(xs) - min(xs) + 1, len(inked)))
    return pieces


def _printed(tithi: int) -> int:
    """The number on the page: both halves count from 1, and the new moon is printed as 30."""
    return tithi if tithi <= _TITHIS_IN_HALF or tithi == TITHIS else tithi - _TITHIS_IN_HALF


def _examples(known) -> Examples:
    known = list(known)
    for parts, number in known:
        if len(parts) != len(str(number)):
            raise NotReadable(f"a cell that should show {number} has {len(parts)} digits")
    examples = Examples(known)
    if examples.missing():
        raise NotReadable(f"no example of the digits {examples.missing()}")
    return examples


def _read(parts: Digits, examples: Examples, numbers: Sequence[int], possible: Sequence[int], where: str) -> int:
    """The number these digits show, read freely among `numbers`. It must be a clear reading and a possible one."""
    scores = {number: examples.score(parts, number) for number in numbers}
    best, second = sorted(scores, key=scores.get, reverse=True)[:2]
    if scores[best] < _LEAST_LIKENESS or scores[best] - scores[second] < _CLEAR_LEAD:
        raise NotReadable(f"{where}: unclear, {best} or {second} ({scores[best]:.2f}, {scores[second]:.2f})")
    if best not in possible:
        raise NotReadable(f"{where}: shows {best}, expected {' or '.join(map(str, possible))}")
    return best
