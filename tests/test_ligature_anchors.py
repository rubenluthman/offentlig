"""A mark typed after a crossbar ligature sits on its last letter, where it sits on that letter alone."""
import itertools
import unicodedata
from pathlib import Path

import pytest
import uharfbuzz as hb
import ufoLib2
from fontTools.ttLib import TTFont

from conftest import STATIC_IDS, STATICS, built_name, static_path

SOURCES = sorted((Path(__file__).resolve().parent.parent / "sources").glob("OffentligSans-*.ufo"))
LIGATURES = ["".join(p) for n in (2, 3) for p in itertools.product("ft", repeat=n)]
# circumflex, acute, diaeresis and ring below: apart from `ẗ`, no precomposed `f` or `t` takes them, so the letters still join
MARKS = ("̂", "́", "̈", "̥")
TOLERANCE = 2


@pytest.mark.parametrize("source", SOURCES, ids=lambda p: p.stem.split("-")[1])
def test_a_ligature_has_the_anchors_of_each_letter(source):
    font = ufoLib2.Font.open(source)
    for letters in LIGATURES:
        ligature = font["_".join(letters)]
        want = {}
        for number, (letter, part) in enumerate(zip(letters, ligature.components), 1):
            for anchor in font[letter].anchors:
                want[f"{anchor.name}_{number}"] = (anchor.x + part.transformation[4], anchor.y)
        assert {a.name: (a.x, a.y) for a in ligature.anchors} == want, ligature.name


@pytest.mark.parametrize("weight, italic", STATICS, ids=STATIC_IDS)
def test_a_mark_after_a_ligature_sits_on_its_last_letter(weight, italic):
    path = static_path(weight, italic)
    font = TTFont(path)
    order = font.getGlyphOrder()
    shaper = hb.Font(hb.Face(hb.Blob.from_file_path(str(path))))

    def mark_from_letter(text):
        """(glyph names, x, y): the mark's place from the right edge of the ink before it, which is the last letter's.

        Measured from the letter's ink and not from the line start: in an instance a three-letter chain can set its last letter
        3 units from where the letters set apart round to."""
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        hb.shape(shaper, buf, {})
        names = [order[i.codepoint] for i in buf.glyph_infos]
        first, mark = buf.glyph_positions
        return names, first.x_advance + mark.x_offset - font["glyf"][names[0]].xMax, mark.y_offset

    bad = []
    for letters in LIGATURES:
        for mark in MARKS:
            if len(unicodedata.normalize("NFC", letters[-1] + mark)) == 1:
                continue  # `ẗ` is precomposed, so the letters do not join
            names, x, y = mark_from_letter(letters + mark)
            alone, want_x, want_y = mark_from_letter(letters[-1] + mark)
            assert names[0] == built_name("_".join(letters)) and alone[0] == built_name(letters[-1]), (letters, names, alone)
            if abs(x - want_x) > TOLERANCE or abs(y - want_y) > TOLERANCE:
                bad.append((letters + mark, x - want_x, y - want_y))
    assert not bad, f"{len(bad)} off, first {bad[:6]}"


@pytest.mark.parametrize("weight, italic", STATICS, ids=STATIC_IDS)
def test_a_mark_after_fl_under_ss02_sits_on_its_l(weight, italic):
    path = static_path(weight, italic)
    font = TTFont(path)
    order = font.getGlyphOrder()
    shaper = hb.Font(hb.Face(hb.Blob.from_file_path(str(path))))

    def mark_from_letter(text):
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        hb.shape(shaper, buf, {"ss02": True})
        names = [order[i.codepoint] for i in buf.glyph_infos]
        first, mark = buf.glyph_positions
        return names, first.x_advance + mark.x_offset - font["glyf"][names[0]].xMax, mark.y_offset

    bad = []
    for mark in ("\u0302", "\u0308", "\u0303"):  # circumflex, diaeresis, tilde: no precomposed `l`
        names, x, y = mark_from_letter("fl" + mark)
        alone, want_x, want_y = mark_from_letter("l" + mark)
        assert names[0] == built_name("fl.ss02") and alone[0] == built_name("l.ss02"), (names, alone)
        if abs(x - want_x) > TOLERANCE or abs(y - want_y) > TOLERANCE:
            bad.append((mark, x - want_x, y - want_y))
    assert not bad, bad
