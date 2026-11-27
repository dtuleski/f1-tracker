"""Printable tag sheet in millimetres (CR-03, CR-04, US-2)."""

from __future__ import annotations

import math
from typing import Sequence
from xml.sax.saxutils import escape

from race_engine import Car

from .constants import TAG_GRID
from .tags import tag_bits

PAGE_W_MM = 210.0  # A4
PAGE_H_MM = 297.0
MARGIN_MM = 15.0
GAP_MM = 10.0
LABEL_MM = 7.0
MIN_SIZE_MM = 10.0
MAX_SIZE_MM = 25.0


def card_size_mm(tag_size_mm: float) -> float:
    """Black square plus a white border one cell wide on each side."""
    return tag_size_mm + 2 * tag_size_mm / TAG_GRID


def _fmt(v: float) -> str:
    return f"{v:.3f}".rstrip("0").rstrip(".")


def render_sheet(cars: Sequence[Car], tag_size_mm: float = 15.0) -> str:
    if not (MIN_SIZE_MM <= tag_size_mm <= MAX_SIZE_MM):
        raise ValueError(f"Tag size must be between {MIN_SIZE_MM:g} and {MAX_SIZE_MM:g} mm.")
    cell = tag_size_mm / TAG_GRID
    card = card_size_mm(tag_size_mm)
    columns = max(1, math.floor((PAGE_W_MM - 2 * MARGIN_MM + GAP_MM) / (card + GAP_MM)))
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{_fmt(PAGE_W_MM)}mm" height="{_fmt(PAGE_H_MM)}mm" '
        f'viewBox="0 0 {_fmt(PAGE_W_MM)} {_fmt(PAGE_H_MM)}" data-testid="tags-sheet-svg">',
        f'<text x="{_fmt(MARGIN_MM)}" y="10" font-size="4" font-family="Helvetica, Arial">'
        f"F1 Tracker tags (AprilTag 25h9). Print at 100%. Black square = {_fmt(tag_size_mm)} mm. Cut on the grey line.</text>",
    ]
    for i, car in enumerate(cars):
        col, row = i % columns, i // columns
        x = MARGIN_MM + col * (card + GAP_MM)
        y = MARGIN_MM + row * (card + GAP_MM + LABEL_MM)
        parts.append(
            f'<g data-tag-id="{car.tag_id}">'
            f'<rect x="{_fmt(x)}" y="{_fmt(y)}" width="{_fmt(card)}" height="{_fmt(card)}" fill="#fff" '
            f'stroke="#999" stroke-width="0.2"/>'
        )
        bits = tag_bits(car.tag_id)
        for r in range(TAG_GRID):
            for c in range(TAG_GRID):
                if not bits[r, c]:
                    parts.append(
                        f'<rect x="{_fmt(x + cell + c * cell)}" y="{_fmt(y + cell + r * cell)}" '
                        f'width="{_fmt(cell)}" height="{_fmt(cell)}" fill="#000"/>'
                    )
        label = escape(f"#{car.number} {car.driver_code}  (tag {car.tag_id})")
        parts.append(
            f'<text x="{_fmt(x)}" y="{_fmt(y + card + 4.5)}" font-size="3.5" font-family="Helvetica, Arial">{label}</text></g>'
        )
    parts.append("</svg>")
    return "".join(parts)
