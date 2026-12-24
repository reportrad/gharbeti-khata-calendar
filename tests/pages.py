"""Day rows as they come out of a Panchanga, drawn here so that the tests need no PDF."""
from datetime import timedelta
from typing import List

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from panchanga.moon import possible_tithis
from panchanga.tables import Row

from .examples import CALENDAR, YEAR_2083

FIRST_DAY = CALENDAR.first_day(2083)
_ROWS_ON_PAGE = 15


def number(value: int) -> np.ndarray:
    """A cell with this number in it."""
    picture = Image.new("L", (90, 60), 255)
    draw = ImageDraw.Draw(picture)
    for place, digit in enumerate(str(value)):
        draw.text((8 + 38 * place, 6), digit, fill=0, font=ImageFont.load_default(40))
    return np.asarray(picture) < 128


def end_times(count: int) -> np.ndarray:
    """A cell with so many clock times, each with its colon. Without any, a word: one piece, held by the bar on top."""
    cell = np.zeros((40, 200), dtype=bool)
    if count == 0:
        cell[5:9, 10:120] = cell[5:35, 40:44] = cell[5:35, 90:94] = True
    for i in range(count):
        left = 10 + 90 * i
        cell[5:35, left:left + 4] = cell[5:35, left + 40:left + 44] = True
        cell[12:18, left + 20:left + 26] = cell[24:30, left + 20:left + 26] = True
    return cell


def printed(tithi: int) -> int:
    """Both halves of a lunar month count from 1, and the new moon is printed as 30."""
    return tithi if tithi <= 15 or tithi == 30 else tithi - 15


def year_2083() -> List[Row]:
    """Every day of 2083, and the first of 2084 as the real one has it."""
    days = [day for month in YEAR_2083.months for day in range(1, month + 1)] + [1]
    tithis = [*YEAR_2083.tithis, possible_tithis(CALENDAR.first_day(2084))[0]]
    ends = [(after - now) % 30 for now, after in zip(tithis, tithis[1:])] + [1]
    return [Row(2 + i // _ROWS_ON_PAGE, number(day), number(printed(tithi)), end_times(end),
                number((FIRST_DAY + timedelta(days=i)).day))
            for i, (day, tithi, end) in enumerate(zip(days, tithis, ends))]
