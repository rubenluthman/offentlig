"""Whole-font diagonal outline-distance check (K8).

Row-gap tests (4-unit horizontal bands) miss diagonal near-touches where one glyph's overhang sits just above or below
the neighbour's stroke. This test checks every encoded pair across all 18 statics against a 15-unit diagonal floor. The
screens of `typeface_production.checks.floor_pairs` rule out only pairs that are at least 15 units apart in any direction, rows apart included.
"""
import pytest

from conftest import static_path
from typeface_production.checks.floor_pairs import Units, all_pairs, encoded_characters
from conftest import ALL_FONTS, ALL_IDS
from floor import baseline, font_of, static_id

DIAGONAL_FLOOR = 15.0
LEFT_OUT = set("⁄")
# Narrowed E2 floor: only ExtraBold-italic and Black-italic ï/ḯ/ị̈/ɨ̈ next to tall letters H l i b k h d.
E2_NARROW_LEFT = set("ïḯ")
E2_NARROW_RIGHT = set("Hlibkhd")


def _is_e2_exempt(weight, italic, a, b):
    if not (italic and weight in ("ExtraBold", "Black")):
        return False
    return (a in E2_NARROW_LEFT and b in E2_NARROW_RIGHT) or (b in E2_NARROW_LEFT and a in E2_NARROW_RIGHT)


@pytest.mark.parametrize("weight,italic", ALL_FONTS, ids=ALL_IDS)
def test_all_encoded_pairs_clear_diagonal_floor(weight, italic):
    """The pairs under 15 units that the nearest-ink floor lists for this static with no feature are left out; at 1.0.0 that
    list is empty."""
    path = static_path(weight, italic)
    texts = [c for c in encoded_characters(path) if c not in LEFT_OUT]
    units = Units(font_of(path), texts)
    listed = baseline(static_id(weight, italic)).get(("pairs", "default"), {})
    tight = []
    for a, b, d, _, _ in units.below(*all_pairs(len(texts)), floor=DIAGONAL_FLOOR):
        first, second = texts[a], texts[b]
        if first + second not in listed and not _is_e2_exempt(weight, italic, first, second):
            tight.append((first + second, round(d, 2)))
    assert not tight, f"{weight} {'It' if italic else 'Up'}: {len(tight)} pairs < {DIAGONAL_FLOOR}: {tight[:15]}"
