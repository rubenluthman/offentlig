"""The CFF statics (`fonts/<family>/otf`) shape as the TrueType statics do.

The other tests read the TrueType statics, so a difference in how the CFF fonts were compiled (a lost lookup, an anchor
or kerning value rounded another way) would pass them all. The compared output is the glyph, cluster, advance and offset
of every shaped glyph.
"""
import unicodedata

import pytest
import uharfbuzz as hb
from fontTools.ttLib import TTFont

from conftest import STATIC_IDS, STATICS, static_path

LANGUAGES = ("en", "ca", "nl", "pl", "ro", "tr", "vi")
CONTEXTS = "1er 2a 3o H2O x2 1/2 12⁄34 −1+2=3 (A) [b] {C} ¿Qué? ¡Sí! l·l ij IJ fi fl ffi 10:30 3×4 A–B C—D"


def loaded(path):
    tt = TTFont(path)
    return tt, hb.Font(hb.Face(hb.Blob.from_file_path(str(path)))), tt.getGlyphOrder()


def buffer(font, text, features, language):
    buf = hb.Buffer()
    buf.add_str(text)
    buf.direction, buf.script, buf.language = "ltr", "Latn", language
    hb.shape(font, buf, features)
    return buf


def glyphs(buf, order):
    return [(order[i.codepoint], i.cluster, p.x_advance, p.y_advance, p.x_offset, p.y_offset)
            for i, p in zip(buf.glyph_infos, buf.glyph_positions)]


def serialized(buf, font):
    """Every glyph number, cluster, advance and offset of a shaped text as HarfBuzz writes them: faster to compare than the glyphs."""
    return buf.serialize(font, flags=hb.BufferSerializeFlags.NO_GLYPH_NAMES)


@pytest.mark.parametrize("weight,italic", STATICS, ids=STATIC_IDS)
def test_cff_static_shapes_as_the_truetype_static(weight, italic):
    """Every pair of encoded characters and every encoded character under one or two combining marks, with the default
    features; every character, every single mark and some number and punctuation contexts with each feature on alone and
    under the languages of `LANGUAGES`."""
    tt, ttf, order = loaded(static_path(weight, italic))
    cff_tt, cff, cff_order = loaded(static_path(weight, italic, "otf"))
    assert "CFF " in cff_tt and "glyf" in tt
    assert cff_tt.getBestCmap() == tt.getBestCmap()
    chars = [chr(c) for c in sorted(tt.getBestCmap())]
    marks = [c for c in chars if unicodedata.combining(c)]
    letters = [c for c in chars if c.isalpha()]
    assert len(chars) > 700 and len(marks) > 20
    pairs = ["".join(a + b for b in chars) for a in chars]
    single = ["".join(c + m + " " for c in chars) for m in marks]
    double = ["".join(c + m + n for c in letters) for m in marks for n in marks]
    tags = sorted({r.FeatureTag for r in tt["GSUB"].table.FeatureList.FeatureRecord})
    assert {"ccmp", "locl", "ss01", "ss03", "tnum"} <= set(tags)
    runs = [(text, {}, "en") for text in pairs + single + double]
    short = ["".join(chars), CONTEXTS] + single
    runs += [(text, {tag: True}, "en") for tag in tags for text in short]
    runs += [(text, {}, language) for language in LANGUAGES for text in short]
    same_order, different = order == cff_order, []
    for text, features, language in runs:
        a, b = buffer(ttf, text, features, language), buffer(cff, text, features, language)
        if same_order and serialized(a, ttf) == serialized(b, cff):
            continue
        a, b = glyphs(a, order), glyphs(b, cff_order)
        if a != b:
            first = next(((x, y) for x, y in zip(a, b) if x != y), (len(a), len(b)))
            different.append((text[:6], sorted(features), language, first))
            if len(different) == 10:
                break
    assert not different, different
