"""
Finds the day rows in the pages of a Panchanga PDF, and cuts out the cells that matter.

The PDF has no text, only drawn shapes. Each page after the title page covers half a lunar month. Its upper table has
one row for each day: the day of the month (गते), the weekday, the tithi, when it ends in ghati and pala, when it ends
on the clock, and so on, with the day of the English month (ता.) near the end. Rows are found from the table's long
horizontal rules, and columns from the vertical lines of the first row, followed down because they drift a few pixels.
"""
from dataclasses import dataclass
from typing import List, Optional, Tuple

import numpy as np

from .shapes import trimmed

SCALE = 2.4
ZOOM = 2  # cells are cut from a second picture at twice the scale
INK = 128
_COLUMNS_AFTER_DAY = 4  # weekday, tithi, end in ghati and pala, end on the clock


class NotReadable(Exception):
    """The Panchanga is not as expected. Nothing is guessed: the reading stops."""


@dataclass
class Row:
    page: int
    day: Optional[np.ndarray]
    tithi: Optional[np.ndarray]
    until: Optional[np.ndarray]
    english_day: Optional[np.ndarray]


def _groups(values, gap: int = 1) -> List[List[int]]:
    found: List[List[int]] = []
    for value in map(int, values):
        if found and value - found[-1][1] <= gap:
            found[-1][1] = value
        else:
            found.append([value, value])
    return found


def _middles(values, gap: int = 1) -> List[int]:
    return [(first + last) // 2 for first, last in _groups(values, gap)]


def _line_near(ink: np.ndarray, x: int, top: int, bottom: int, reach: int = 6) -> Tuple[float, int]:
    """(share of its height with ink, x) of the best vertical line within `reach` pixels of x."""
    left = max(0, x - reach)
    share = ink[top:bottom, left:x + reach + 1].mean(axis=0)
    best = int(share.argmax())
    return float(share[best]), left + best


def _line_depth(ink: np.ndarray, x: int, top: int, reach: int = 3) -> int:
    """How far a vertical line near x runs down from `top`, across gaps of up to 2 pixels."""
    near = ink[top:, max(0, x - reach):x + reach + 1].any(axis=1)
    depth = missing = 0
    for y, inked in enumerate(near):
        missing = 0 if inked else missing + 1
        if missing > 2:
            break
        if inked:
            depth = y + 1
    return depth


def _cell(ink: np.ndarray, top: int, bottom: int, left: int, right: int, zoom: int = 1) -> Optional[np.ndarray]:
    """The inked part of a cell, without the lines around it."""
    return trimmed(ink[top + 2 * zoom:bottom - zoom, left + 4 * zoom:right - 3 * zoom])


def _is_heading(cell: Optional[np.ndarray]) -> bool:
    """The heading "गते" has an unbroken bar on top; a number, even in bold, has none."""
    return cell is not None and cell.shape[1] >= 25 and bool((cell.mean(axis=1) > 0.95).any())


def _spans(ink: np.ndarray, edges: List[int], left: int, right: int) -> List[Tuple[int, int, int, int]]:
    """(top, bottom, left, right) of the first column's cells, down from the heading to where its lines stop."""
    spans: List[Tuple[int, int, int, int]] = []
    for top, bottom in zip(edges, edges[1:]):
        if bottom - top < 15:
            break
        on_left, x_left = _line_near(ink, left, top + 2, bottom - 1)
        on_right, x_right = _line_near(ink, right, top + 2, bottom - 1)
        if on_left < 0.85 or on_right < 0.85:
            # Below the last day. If the table's last rule had a gap, the last row hides in this span
            if spans:
                depth = min(_line_depth(ink, left, top), _line_depth(ink, right, top))
                height = float(np.median([b - a for a, b, _, _ in spans]))
                rows = round(depth / height)
                if rows >= 1 and abs(depth - rows * height) <= 0.2 * height:
                    spans.append((top, top + depth, left, right))
            break
        left, right = x_left, x_right
        spans.append((top, bottom, left, right))
    while spans and _is_heading(_cell(ink, *spans[0])):
        spans.pop(0)  # a strip above the heading looked like the heading
    return spans


def _first_column(ink: np.ndarray, dark_bar: List[int], edges: List[int]) -> List[Tuple[int, int, int, int]]:
    height, width = ink.shape
    margin = int(width * .15)
    # The page's frame runs unbroken to the foot of the page; the table's lines do not
    frame = ink[dark_bar[1] + 1:int(height * .95), :margin].mean(axis=0) > 0.9
    for i, (top, bottom) in enumerate(zip(edges, edges[1:])):
        if bottom - top < 25:
            continue
        share = ink[top + 3:bottom - 2, :margin].mean(axis=0)
        lines = _middles(np.where((share > 0.9) & ~frame)[0], gap=3)
        if len(lines) < 2 or not _is_heading(_cell(ink, top, bottom, lines[0], lines[1])):
            continue
        spans = _spans(ink, edges[i + 1:], lines[0], lines[1])
        if spans:
            return spans
    return []


def _columns(ink: np.ndarray, first: Tuple[int, int, int, int]) -> List[int]:
    """The lines after the day's cell: four columns, then the two sides of the English day."""
    top, bottom, _, right = first
    lines = _middles(np.where(ink[top + 2:bottom - 1].mean(axis=0) > 0.9)[0], gap=3)
    after = [x for x in lines if x > right + 6][:_COLUMNS_AFTER_DAY]
    # The English day is the column just before the widest one (the festivals)
    widest = int(np.argmax(np.diff(lines))) if len(lines) > 2 else 0
    if len(after) < _COLUMNS_AFTER_DAY or widest < 1:
        raise NotReadable("the columns were not found")
    return after + [lines[widest - 1], lines[widest]]


def _page_rows(page: int, ink: np.ndarray, sharp: np.ndarray) -> Optional[List[Row]]:
    """The day rows of one page, or None when it has no day table."""
    height, width = ink.shape
    across = ink[:, int(width * .2):int(width * .8)].mean(axis=1)
    dark_bars = [g for g in _groups(np.where(across > 0.9)[0]) if g[1] - g[0] >= 7 and g[0] < height * 0.3]
    if not dark_bars:
        return None
    ruled = ink[:, int(width * .1):int(width * .7)].mean(axis=1)
    rules = [(g[0] + g[1]) // 2 for g in _groups(np.where(ruled > 0.75)[0])
             if g[0] > dark_bars[0][1] and g[1] - g[0] <= 5]
    edges: List[int] = []
    for y in sorted(rules + [g[1] + 1 for g in dark_bars]):
        if edges and y - edges[-1] < 8:
            edges[-1] = y
        else:
            edges.append(y)
    spans = _first_column(ink, dark_bars[0], edges)
    if not spans:
        return None
    columns = _columns(ink, spans[0])
    row_height = float(np.median([b - a for a, b, _, _ in spans]))
    rows = []
    for top, bottom, left, right in spans:
        columns = [_line_near(ink, x, top + 2, bottom - 1)[1] for x in columns]
        # Where a rule has a gap, two or three rows come out as one: cut them apart
        count = max(1, round((bottom - top) / row_height))
        if abs((bottom - top) - count * row_height) > 0.2 * row_height:
            raise NotReadable(f"page {page}: a row of unexpected height")
        for k in range(count):
            y0 = round(top + k * (bottom - top) / count) * ZOOM
            y1 = round(top + (k + 1) * (bottom - top) / count) * ZOOM

            def cut(x0: int, x1: int) -> Optional[np.ndarray]:
                return _cell(sharp, y0, y1, x0 * ZOOM, x1 * ZOOM, ZOOM)

            weekday_end, tithi_end, ghati_end, until_end, english_left, english_right = columns
            rows.append(Row(page, cut(left, right), cut(weekday_end, tithi_end), cut(ghati_end, until_end),
                            cut(english_left, english_right)))
    return rows


def read_rows(pdf_path: str) -> List[Row]:
    """Every day row of the Panchanga, from the first page with a day table to the last."""
    import pypdfium2

    pdf = pypdfium2.PdfDocument(pdf_path)
    rows: List[Row] = []
    try:
        for number in range(len(pdf)):
            def picture(scale: float) -> np.ndarray:
                return np.asarray(pdf[number].render(scale=scale, grayscale=True).to_pil()) < INK

            found = _page_rows(number + 1, picture(SCALE), picture(SCALE * ZOOM))
            if found is None and rows:
                break  # notes after the tables. A page missing earlier leaves too few days, refused later
            rows.extend(found or [])
    finally:
        pdf.close()
    if not rows:
        raise NotReadable("no page has a day table")
    return rows
