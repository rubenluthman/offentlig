"""The dots sit on one line per row in every static, round and `ss03` square alike (within 2 units): the dots over lowercase letters and the diaeresis,
the dots over capitals and ascenders, the dots below, and the dots of the colon, semicolon and period. `j` and the dot accent have the dot of `i`."""
import pytest
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.ttLib import TTFont

from conftest import STATICS, STATIC_IDS, built_name, static_path

TOLERANCE = 2.0

# Each row: (where the dot is, glyphs whose dot must share one centre).
ROWS = {
    "lowercase": ("top", "i j adieresis idieresis odieresis edotaccent ndotaccent zdotaccent gdotaccent iogonek odotaccent ydotaccent idotaccent"),
    "capitals and ascenders": ("top", "Adieresis Idieresis hdieresis Idotaccent Edotaccent Zdotaccent bdotaccent ddotaccent fdotaccent hdotaccent Hdieresis Hdotaccent Ydieresis Ydotaccent"),
    "t": ("top", "tdieresis tdotaccent"),
    "below": ("bottom", "adotbelow edotbelow ldotbelow ndotbelow tdotbelow Adotbelow Tdotbelow Udotbelow"),
    "colon upper": ("top", "colon semicolon"),
    "colon lower": ("bottom", "colon period"),
}
# `ydotbelow` is left out: its dot stands beside the tail (D20).
SAME_AS_I = "j edotaccent idotaccent Idotaccent"


def contours(glyph_set, name):
    """The bounds of each contour of the glyph, components decomposed."""
    pen = DecomposingRecordingPen(glyph_set)
    glyph_set[built_name(name)].draw(pen)
    boxes, points = [], []
    for op, args in pen.value:
        points += args
        if op in ("closePath", "endPath"):
            xs, ys = zip(*points)
            boxes.append((min(xs), min(ys), max(xs), max(ys)))
            points = []
    return boxes


def dot(glyph_set, name, where):
    """The highest (`top`) or lowest (`bottom`) dot-shaped contour."""
    dots = [b for b in contours(glyph_set, name) if b[2] - b[0] < 520 and b[3] - b[1] < 520 and 0.6 < (b[2] - b[0]) / (b[3] - b[1]) < 1.6]
    assert dots, name
    return max(dots, key=lambda b: b[1]) if where == "top" else min(dots, key=lambda b: b[1])


@pytest.mark.parametrize("weight,italic", STATICS, ids=STATIC_IDS)
@pytest.mark.parametrize("suffix", ["", ".ss03"], ids=["round", "square"])
def test_each_row_of_dots_has_one_centre(weight, italic, suffix):
    glyph_set = TTFont(static_path(weight, italic)).getGlyphSet()
    bad = {}
    for row, (where, names) in ROWS.items():
        centres = {}
        for name in names.split():
            box = dot(glyph_set, name + suffix, where)
            centres[name] = (box[1] + box[3]) / 2
        if max(centres.values()) - min(centres.values()) > TOLERANCE:
            bad[row] = {name: round(y, 1) for name, y in centres.items()}
    assert not bad, bad


@pytest.mark.parametrize("weight,italic", STATICS, ids=STATIC_IDS)
@pytest.mark.parametrize("suffix", ["", ".ss03"], ids=["round", "square"])
def test_j_and_the_dot_accent_have_the_i_dot(weight, italic, suffix):
    glyph_set = TTFont(static_path(weight, italic)).getGlyphSet()
    size = lambda box: (box[2] - box[0], box[3] - box[1])
    want = size(dot(glyph_set, "i" + suffix, "top"))
    bad = {}
    for name in SAME_AS_I.split():
        got = size(dot(glyph_set, name + suffix, "top"))
        if abs(got[0] - want[0]) > TOLERANCE or abs(got[1] - want[1]) > TOLERANCE:
            bad[name] = (got, want)
    assert not bad, bad
