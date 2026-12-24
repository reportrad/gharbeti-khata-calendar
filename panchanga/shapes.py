"""Compares drawn digits. The same digit is drawn from the same shape all through a Panchanga, whatever its typeface."""
from typing import Dict, Iterable, List, Optional, Tuple

import numpy as np
from PIL import Image

_SIDE = 24
_SPECK = 3


def trimmed(cell: np.ndarray) -> Optional[np.ndarray]:
    """The part of a cell with ink in it, or None when it is empty."""
    rows, columns = np.where(cell.any(axis=1))[0], np.where(cell.any(axis=0))[0]
    return cell[rows[0]:rows[-1] + 1, columns[0]:columns[-1] + 1] if len(rows) else None


def digits(cell: Optional[np.ndarray]) -> List[np.ndarray]:
    """The separate digits of a number, left to right."""
    parts: List[np.ndarray] = []
    if cell is None:
        return parts
    begin = None
    for x, inked in enumerate([*cell.any(axis=0), False]):
        if inked and begin is None:
            begin = x
        elif not inked and begin is not None:
            if x - begin >= _SPECK:
                parts.append(_square(trimmed(cell[:, begin:x])))
            begin = None
    return parts


def _square(digit: np.ndarray) -> np.ndarray:
    """A digit stretched to one size, because pages are printed in slightly different sizes and widths."""
    picture = Image.fromarray(digit.astype(np.uint8) * 255)
    return np.asarray(picture.resize((_SIDE, _SIDE), Image.BILINEAR)) / 255.0


def likeness(a: np.ndarray, b: np.ndarray) -> float:
    """1 for the same shape, 0 for shapes with no ink in common."""
    return float(np.minimum(a, b).sum() / max(np.maximum(a, b).sum(), 1e-9))


class Examples:
    """Digits whose value is known, to read others by."""

    def __init__(self, known: Iterable[Tuple[List[np.ndarray], int]]):
        self._shapes: Dict[str, List[np.ndarray]] = {str(d): [] for d in range(10)}
        for parts, number in known:
            for part, digit in zip(parts, str(number)):
                self._shapes[digit].append(part)

    def missing(self) -> List[str]:
        return [digit for digit, shapes in self._shapes.items() if not shapes]

    def score(self, parts: List[np.ndarray], number: int) -> float:
        """How well these digits show this number, 0 to 1. The least certain digit counts."""
        if len(parts) != len(str(number)):
            return 0.0
        return min(max((likeness(part, shape) for shape in self._shapes[digit]), default=0.0)
                   for part, digit in zip(parts, str(number)))
