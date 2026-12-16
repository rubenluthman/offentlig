"""Two caron heights, never a third (D41): a typed caron sits where the precomposed letters put theirs. Over lowercase letters that is
the height of `ř`, over capitals the height of `Č`, which takes `caroncomb.case` (lower than the lowercase caron towards Thin).
"""
import pytest
import uharfbuzz as hb
from fontTools.pens.boundsPen import BoundsPen
from fontTools.ttLib import TTFont

from conftest import static_path
from test_spacing import ALL_FONTS, ALL_IDS

CARON, CARON_CASE = "uni030C", "uni030C.case"


def shaped(font, face, text):
    """[(glyph name, ink top)] of the shaped text."""
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    hb.shape(face, buf, {})
    glyphs, order, out = font.getGlyphSet(), font.getGlyphOrder(), []
    for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
        name = order[info.codepoint]
        pen = BoundsPen(glyphs)
        glyphs[name].draw(pen)
        out.append((name, pen.bounds[3] + pos.y_offset))
    return out


@pytest.mark.parametrize("weight,italic", ALL_FONTS, ids=ALL_IDS)
def test_a_typed_caron_sits_at_the_height_of_the_precomposed_one(weight, italic):
    path = static_path(weight, italic)
    font, face = TTFont(path), hb.Font(hb.Face(path.read_bytes()))

    def top(text):
        return max(t for _, t in shaped(font, face, text))

    lower, capital = top("ř"), top("Č")
    for text in ("x̌", "m̌", "ˇ"):
        assert abs(top(text) - lower) <= 1, f"{text}: {top(text)}, ř: {lower}"
    for text in ("X̌", "M̌", "X̣̌"):
        mark, mark_top = shaped(font, face, text)[-1]
        assert mark == CARON_CASE, f"{text}: {mark}"
        assert abs(mark_top - capital) <= 1, f"{text}: {mark_top}, Č: {capital}"
    assert shaped(font, face, "x̌")[-1][0] == CARON
