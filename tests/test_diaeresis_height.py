"""The diaeresis dots (round by default, square with `ss03`) sit at one height with and without `ss03`, and the anchors that stack marks follow them."""
import math
from pathlib import Path

import pytest
import ufoLib2

SOURCES = Path(__file__).resolve().parent.parent / "sources"
MASTERS = ["Thin", "Regular", "Black", "ThinItalic", "RegularItalic", "BlackItalic"]
TAN8 = math.tan(math.radians(8))

# Gap between the top of the dots and the `top` anchor of the mark: negative because the anchor sits inside the dots' height.
ANCHOR_BELOW_DOTS = -31.0

STACKED = """
    Adieresismacron Idieresisacute Odieresismacron Udieresisacute Udieresiscaron Udieresisgrave
    Udieresismacron adieresismacron idotlessdieresisacute odieresismacron udieresisacute udieresiscaron
    udieresisgrave udieresismacron
""".split()


@pytest.fixture(scope="module")
def fonts():
    return {m: ufoLib2.Font.open(SOURCES / f"OffentligSans-{m}.ufo") for m in MASTERS}


def anchors(glyph):
    return {a.name: (a.x, a.y) for a in glyph.anchors}


def dot_extent(glyph):
    """(bottom, top) of the two dots."""
    boxes = [c.getBounds() for c in glyph.contours]
    assert len(boxes) == 2
    return min(b[1] for b in boxes), max(b[3] for b in boxes)


@pytest.mark.parametrize("master", MASTERS)
def test_round_dots_sit_on_the_square_dots(fonts, master):
    """Default (round) and `ss03` (square) dots share the bottom edge, and their centres differ by under 15 % of the dot height."""
    font = fonts[master]
    bottom, top = dot_extent(font["dieresiscomb.ss03"])
    round_bottom, round_top = dot_extent(font["dieresiscomb"])
    assert round_bottom == pytest.approx(bottom, abs=0.5)
    centre, round_centre = (bottom + top) / 2, (round_bottom + round_top) / 2
    assert abs(round_centre - centre) < 0.15 * (top - bottom)


@pytest.mark.parametrize("master", MASTERS)
def test_top_anchor_keeps_its_distance_above_the_dots(fonts, master):
    """`top` is 31 units under the dot top, so a mark stacked above the dots keeps the same gap at every weight."""
    font = fonts[master]
    slant = TAN8 if master.endswith("Italic") else 0.0
    for name in ("dieresiscomb", "dieresiscomb.ss03"):
        glyph = font[name]
        _, top = dot_extent(glyph)
        ax, ay = anchors(glyph)["top"]
        if name == "dieresiscomb.ss03":
            assert ay - top == pytest.approx(ANCHOR_BELOW_DOTS, abs=0.01), name
        else:
            # the anchor follows the round dots (the default) when they rise above the square ones, and never sits lower than the `.ss03` one
            assert ay - top >= ANCHOR_BELOW_DOTS - 0.01, name
            assert ay >= anchors(font["dieresiscomb.ss03"])["top"][1] - 0.01
        if slant:
            # the anchor stays on the slanted line through `_top`
            px, py = anchors(glyph)["top"]
            _x, _y = anchors(glyph)["_top"]
            assert px - _x == pytest.approx((py - _y) * slant, abs=0.05)


@pytest.mark.parametrize("master", MASTERS)
def test_precomposed_stacks_follow_the_top_anchor(fonts, master):
    """The mark above the dots in ǖ ǘ ǚ ǜ ȫ Ǟ and the capitals sits where the `top` anchor puts it."""
    font = fonts[master]
    slant = TAN8 if master.endswith("Italic") else 0.0
    top_x, top_y = anchors(font["dieresiscomb"])["top"]
    for name in STACKED:
        comps = font[name].components
        index = next(i for i, c in enumerate(comps) if c.baseGlyph == "dieresiscomb")
        dots, upper = comps[index], comps[index + 1]
        mark_x, mark_y = anchors(font[upper.baseGlyph])["_top"]
        want_y = dots.transformation[5] + top_y - mark_y
        want_x = dots.transformation[4] + top_x - mark_x
        # 0.1: the italic stacks keep the offsets of the former `ss03` forms, which differ from the anchor by up to 0.08
        assert upper.transformation[5] == pytest.approx(want_y, abs=0.1), name
        if slant:
            assert upper.transformation[4] == pytest.approx(want_x, abs=0.05), name


@pytest.mark.parametrize("master", ["ThinItalic", "RegularItalic", "BlackItalic"])
def test_italic_dots_sit_on_the_slanted_line(fonts, master):
    """The middle of the two dots lies on the line through `_top` that leans 8 degrees (within 8 units)."""
    font = fonts[master]
    for name in ("dieresiscomb", "dieresiscomb.ss03"):
        glyph = font[name]
        boxes = [c.getBounds() for c in glyph.contours]
        mid_x = sum(b[0] + b[2] for b in boxes) / 4
        mid_y = sum(b[1] + b[3] for b in boxes) / 4
        _x, _y = anchors(glyph)["_top"]
        assert mid_x - (_x + (mid_y - _y) * TAN8) == pytest.approx(0, abs=8), name


@pytest.mark.parametrize("master", MASTERS)
def test_diaeresis_dot_is_never_larger_than_the_i_dot(fonts, master):
    """Public Sans keeps the dots of the diaeresis at or under the dot of `i`; the round dots are 0.895 (Black) to 1.0 (Thin Italic) of the
    width and height of the `i` dot (ARCHITECTURE.md). A dot outside that range means the dots were resized."""
    font = fonts[master]
    i_dot = max((c.getBounds() for c in font["i"].contours), key=lambda b: b[3])
    for contour in font["dieresiscomb"].contours:
        box = contour.getBounds()
        width, height = (box[2] - box[0]) / (i_dot[2] - i_dot[0]), (box[3] - box[1]) / (i_dot[3] - i_dot[1])
        assert 0.895 <= width <= 1.0 + 1e-9, f"{master}: dot width is {width:.4f} of the i dot"
        assert 0.895 <= height <= 1.0 + 1e-9, f"{master}: dot height is {height:.4f} of the i dot"
