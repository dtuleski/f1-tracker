"""Example-based tests for the printable tag sheet (CR-03, CR-04, US-2)."""

import re

import pytest

from camera.tag_sheet import card_size_mm, render_sheet
from camera.tags import tag_bits
from race_engine import Car

CARS = [
    Car("a", 4, "Lando Norris", "NOR", "McLaren", "#FF8000", 0),
    Car("b", 81, "Oscar <Piastri>", "PIA", "McLaren", "#FF8000", 1),
]


def test_page_is_a4_in_millimetres():
    svg = render_sheet(CARS, 15)
    assert 'width="210mm"' in svg and 'height="297mm"' in svg and 'viewBox="0 0 210 297"' in svg


def test_cells_are_true_size():
    svg = render_sheet(CARS[:1], 15)
    cells = re.findall(r'<rect x="[^"]+" y="[^"]+" width="([^"]+)" height="[^"]+" fill="#000"/>', svg)
    assert set(cells) == {"2.143"}  # 15 mm / 7
    assert len(cells) == int((~tag_bits(0)).sum())
    assert card_size_mm(15) == pytest.approx(15 + 2 * 15 / 7)


def test_labels_are_escaped_and_shown():
    svg = render_sheet(CARS, 15)
    assert "#4 NOR  (tag 0)" in svg
    assert "<Piastri>" not in svg
    assert svg.count("data-tag-id=") == 2


def test_size_limits():
    with pytest.raises(ValueError):
        render_sheet(CARS, 30)
