"""The outline of a hooked letter is clean where the hook meets the bar, and the italic hooks lean as the model hook does.

Three faults the other hook tests do not see, each measured on the built statics (D44):
- In the italics the hook's right-hand side is a vertical straight line, because the hook was lengthened straight up; the model hook leans.
- The hook's top or bottom edge ends a few units off the bar's own edge, so the outline steps at the bar's end (up to 18 units on the italic `t`).
- The union of letter and hook leaves two points in one place at the join.
"""
import pytest
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.ttLib import TTFont

from conftest import STATIC_IDS, STATICS, built_name, static_path

HOOKED = [("T_horncomb", "T"), ("t_horncomb", "t"), ("K_horncomb", "K"), ("k_horncomb", "k"),
          ("S_horncomb_macroncomb", "S"), ("s_horncomb_macroncomb", "s"), ("tmod_horncomb", "tmod"), ("smod_horncomb_macroncomb", "smod"),
          ("S_horncomb", "S"), ("s_horncomb", "s"), ("smod_horncomb", "smod"), ("dmod_horncomb", "dmod"), ("l_horncomb", "l"), ("l_horncomb.ss02", "l.ss02")]
BAR_HOOKS = [("T_horncomb", "T"), ("t_horncomb", "t"), ("tmod_horncomb", "tmod")]
RAISED = 0.624  # the raised t is t at this size, with its bar's top between 1380 and 1415
SIDE_LIMIT = 2.0  # font units: the longest straight vertical side a hook may have in the italics
STEP_LIMIT = 1.0  # font units: the largest step between the hook's edge and the bar's edge
STEP_REACH = 45  # a step is searched this far from the bar's edge, and this far each side of the bar's end


def outline(font, name):
    """The straight segments of the glyph's outline, as ((x0, y0), (x1, y1)), and its points in order."""
    name = built_name(name)
    pen = DecomposingRecordingPen(font.getGlyphSet())
    font.getGlyphSet()[name].draw(pen)
    lines, points, first, last = [], [], None, None
    for op, args in pen.value:
        if op == "moveTo":
            first = last = args[0]
            points.append(first)
        elif op == "lineTo":
            lines.append((last, args[0]))
            last = args[0]
            points.append(last)
        elif op in ("qCurveTo", "curveTo"):
            last = args[-1]
            points += list(args)
        elif op in ("closePath", "endPath") and first is not None and last != first:
            lines.append((last, first))
            first = last = None
    return lines, points


def bar(font, letter):
    """(top, bottom, end) of the letter's bar: the y of its right-hand top corner, the y of its bottom edge, the x of that corner."""
    lines, points = outline(font, letter)
    low, high, size = {"t": (1020, 1050, 1.0), "tmod": (1380, 1415, RAISED)}.get(letter, (1430, 1460, 1.0))
    zone = [p for p in points if low < p[1] < high]
    end, top = max(zone)
    bottom = max(y for x, y in points if end - 120 * size <= x <= end + 5 and top - 400 * size < y < top - 60 * size)  # the bar's lower right corner
    return top, bottom, end


def vertical_sides(font, hooked, letter):
    """The straight vertical sides longer than SIDE_LIMIT to the right of the bar's end and above its top."""
    top, _, end = bar(font, letter)
    return [(a, b) for a, b in outline(font, hooked)[0]
            if abs(a[0] - b[0]) <= 0.02 * abs(a[1] - b[1]) and abs(a[1] - b[1]) > SIDE_LIMIT
            and min(a[0], b[0]) > end and min(a[1], b[1]) >= top - 1]


def steps(font, hooked, letter):
    """The short near-vertical segments at the bar's end, between the bar's top (or bottom) edge and the hook's edge."""
    top, bottom, end = bar(font, letter)
    found = []
    for a, b in outline(font, hooked)[0]:
        dy = abs(a[1] - b[1])
        if not (STEP_LIMIT < dy <= STEP_REACH and abs(a[0] - b[0]) <= dy / 2):
            continue
        near = all(abs(p[0] - end) <= STEP_REACH for p in (a, b))
        at_top = all(top - STEP_REACH <= p[1] <= top + STEP_LIMIT for p in (a, b))
        at_bottom = all(bottom - STEP_REACH <= p[1] <= bottom + STEP_LIMIT for p in (a, b))
        if near and (at_top or at_bottom):
            found.append((a, b))
    return found


def doubled(font, name):
    """The points that are also the next point of the outline (a zero-length segment)."""
    points = [(round(x), round(y)) for x, y in outline(font, name)[1]]
    return {p for p, q in zip(points, points[1:] + points[:1]) if p == q}


@pytest.mark.parametrize("weight, italic", [s for s in STATICS if s[1]], ids=[i for s, i in zip(STATICS, STATIC_IDS) if s[1]])
@pytest.mark.parametrize("hooked, letter", BAR_HOOKS)
def test_an_italic_hook_has_no_vertical_side(weight, italic, hooked, letter):
    font = TTFont(static_path(weight, italic))
    assert not vertical_sides(font, hooked, letter), vertical_sides(font, hooked, letter)


@pytest.mark.parametrize("weight, italic", STATICS, ids=STATIC_IDS)
@pytest.mark.parametrize("hooked, letter", BAR_HOOKS)
def test_the_hook_meets_the_bar_without_a_step(weight, italic, hooked, letter):
    font = TTFont(static_path(weight, italic))
    assert not steps(font, hooked, letter), steps(font, hooked, letter)


@pytest.mark.parametrize("weight, italic", STATICS, ids=STATIC_IDS)
@pytest.mark.parametrize("hooked, letter", HOOKED)
def test_a_hooked_letter_has_no_doubled_point_the_letter_lacks(weight, italic, hooked, letter):
    font = TTFont(static_path(weight, italic))
    assert not doubled(font, hooked) - doubled(font, letter), (hooked, doubled(font, hooked) - doubled(font, letter))
