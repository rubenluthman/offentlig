"""`typeface_production.checks.ink.fast_distance` gives the numbers of its `outline_distance`, which the pair-floor test relies on for speed."""
import random
import unicodedata

import numpy as np
import pytest
import uharfbuzz as hb
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

from conftest import static_path
from typeface_production.checks.ink import Polyline, fast_distance, outline_distance

CHARS = [c for c in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZåäöéïîôçñ0123456789.,:;!?'\"‘’“”()[]{}-–/&"]


def shaped_contours(tt, gs, font, text):
    order = tt.getGlyphOrder()
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    hb.shape(font, buf, {})
    parts, x = {}, 0
    for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
        poly = Polyline(gs, tt["head"].unitsPerEm)
        gs[order[info.codepoint]].draw(TransformPen(poly, (1, 0, 0, 1, x + pos.x_offset, pos.y_offset)))
        parts.setdefault(info.cluster, []).extend(poly.contours)
        x += pos.x_advance
    return parts[0], parts[1]


@pytest.mark.parametrize("weight,italic", [("Thin", False), ("Black", True)])
def test_fast_distance_equals_outline_distance(weight, italic):
    path = static_path(weight, italic)
    tt = TTFont(path)
    gs = tt.getGlyphSet()
    font = hb.Font(hb.Face(hb.Blob.from_file_path(str(path))))
    rng = random.Random(7)
    for _ in range(150):
        a, b = shaped_contours(tt, gs, font, rng.choice(CHARS) + rng.choice(CHARS))
        assert fast_distance(a, b) == pytest.approx(outline_distance(a, b), abs=1e-6)
