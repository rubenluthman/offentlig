"""`ǫ` is one outline, so that the ogonek runs out of the bowl without a seam; its bowl stays the bowl of `o`.

In every master `ǫ` has the advance of `o`, the counter of `o` point for point, and every point of the upper half of
`o`'s outer contour, from side to side. Below that the outline leaves `o` for the ogonek.
"""
import pytest
import ufoLib2

from conftest import ufo_path

MASTERS = ["Thin", "Regular", "Black", "ThinItalic", "RegularItalic", "BlackItalic"]
TOLERANCE = 0.01  # font units


def points(contour):
    return [(p.x, p.y, p.type) for p in contour.points]


def bowl_misfit(letter, model):
    """What in `letter` (`ǫ`) is not the bowl of `model` (`o`), in words."""
    wrong = []
    if letter.width != model.width:
        wrong.append(("advance", letter.width, model.width))
    outer, counter = sorted(model.contours, key=lambda c: -(max(p.y for p in c.points) - min(p.y for p in c.points)))
    have = [p for c in letter.contours for p in points(c)]
    middle = (min(p.y for p in outer.points) + max(p.y for p in outer.points)) / 2
    for x, y, kind in points(counter) + [p for p in points(outer) if p[1] >= middle]:
        if not any(abs(x - a) <= TOLERANCE and abs(y - b) <= TOLERANCE and kind == k for a, b, k in have):
            wrong.append(("point of o missing", x, y, kind))
    return wrong


@pytest.fixture(scope="module")
def fonts():
    return {m: ufoLib2.Font.open(ufo_path(m)) for m in MASTERS}


@pytest.mark.parametrize("master", MASTERS)
def test_the_bowl_of_o_ogonek_is_the_bowl_of_o(fonts, master):
    font = fonts[master]
    assert not font["oogonek"].components, "ǫ is one outline"
    assert not bowl_misfit(font["oogonek"], font["o"]), master


def test_a_moved_bowl_point_is_found(fonts):
    """Planted fault: one point of the counter moved by a unit fails."""
    font = fonts["Regular"]
    moved = font["oogonek"].copy()
    point = moved.contours[1].points[0]
    point.x += 1
    assert bowl_misfit(moved, font["o"])
