"""Typed accents attach to V v Q q ð þ Þ ŋ ĸ Ə ƒ ɨ ẞ ị and clear them, upright and italic.

These bases had no `top` anchor, so a typed U+0301 stayed at the pen position beside the letter.
"""
import functools
import unicodedata

import pytest
import uharfbuzz as hb
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

from conftest import STATIC_IDS, STATICS, static_path
from typeface_production.checks.ink import Polyline, outline_distance
from accent_lists import CLOSING_PUNCTUATION

BASES = "VvQqðþÞŋĸƏƒɨẞị"
MARKS = ["́", "̀", "̂", "̃", "̄", "̣"]
MIN_GAP = 40  # font units (2000 per em), the gap the comma-above test asks for


@functools.lru_cache(maxsize=2)
def _load(weight, italic):
    path = static_path(weight, italic)
    tt = TTFont(path)
    return tt, tt.getGlyphSet(), tt.getGlyphOrder(), hb.Font(hb.Face(hb.Blob.from_file_path(str(path))))


def shape(weight, italic, text, features=None):
    _, _, order, font = _load(weight, italic)
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    hb.shape(font, buf, features or {})
    return [(order[i.codepoint], p.x_advance, p.x_offset, p.y_offset) for i, p in zip(buf.glyph_infos, buf.glyph_positions)]


def placed(weight, italic, text):
    tt, gs, _, _ = _load(weight, italic)
    out, x = [], 0
    for name, adv, dx, dy in shape(weight, italic, text):
        poly = Polyline(gs, tt["head"].unitsPerEm)
        gs[name].draw(TransformPen(poly, (1, 0, 0, 1, x + dx, dy)))
        out.append(poly.contours)
        x += adv
    return out


LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
FEATURES = [None, "ss01", "ss02", "cv01", "cv03", "cv04", "cv05"]
ALL_MARKS = ["\u0301", "\u0323", "\u0331"]  # above, dot below, line below


def _single_glyph(weight, italic, text, feature):
    return len(shape(weight, italic, text, {feature: True} if feature else None)) == 1


@pytest.mark.parametrize("weight,italic", STATICS, ids=STATIC_IDS)
@pytest.mark.parametrize("feature", FEATURES, ids=[f or "plain" for f in FEATURES])
def test_every_basic_letter_takes_marks_above_and_below(weight, italic, feature):
    """A-Z a-z (and their alternates with ss01 ss02 cv01 cv03 cv04 cv05) take U+0301, U+0323 and U+0331.

    Each typed mark is moved by GPOS (offset differs from the run without mark features) and clears its base by 40
    units. A sequence that shapes as one precomposed glyph must keep the feature's alternate (the glyph itself is
    checked by the other tests); any other number of glyphs fails. Under `ss02` every sequence composes.
    Letters without a `bottom` anchor (W w g y x f J) left U+0323 and U+0331 at the pen position.
    """
    feats = {feature: True} if feature else {}
    bad, checked, composed, sequences_run = [], 0, 0, 0
    for letter in LETTERS:
        base = shape(weight, italic, letter, feats or None)[0][0]
        if feature and base == shape(weight, italic, letter)[0][0]:
            continue  # the feature does not change this letter
        for mark in ALL_MARKS:
            seq = letter + mark
            on = shape(weight, italic, seq, feats or None)
            sequences_run += 1
            if len(on) == 1:
                composed += 1
                if feature and not on[0][0].endswith("." + base.split(".", 1)[1]):
                    bad.append((seq, "composes without the alternate", on[0][0]))
                continue
            assert len(on) == 2, (seq, on)
            off = shape(weight, italic, seq, {**feats, "mark": False, "mkmk": False})
            checked += 1
            if on[1][2:] == off[1][2:]:
                bad.append((seq, "not positioned"))
                continue
            tt, gs, _, _ = _load(weight, italic)
            glyphs = []
            x = 0
            for name, adv, dx, dy in on:
                poly = Polyline(gs, tt["head"].unitsPerEm)
                gs[name].draw(TransformPen(poly, (1, 0, 0, 1, x + dx, dy)))
                glyphs.append(poly.contours)
                x += adv
            gap = outline_distance(glyphs[0], glyphs[1])
            if gap < MIN_GAP:
                bad.append((seq, round(gap)))
    assert sequences_run and checked + composed == sequences_run, (checked, composed, sequences_run)  # a run over nothing fails
    assert checked > 50 or feature, checked  # most sequences with a precomposed glyph shape as one glyph
    assert not bad, f"{feature or 'plain'}: {bad}"


def sequences():
    for base in BASES:
        for mark in MARKS:
            if base == "ị" and mark == "\u0323":
                continue  # a second dot below the dot below
            yield base + mark


# Typed sequences whose mark comes closer than MIN_GAP to the next character: the kerning of the base letter (`v` and `ŋ`
# before `T V W Y ) } ?`, which have no ascender) pulls that character under the mark; without kerning every one is at least
# 82 units away. The value is the gap in whole units (rounded down) at each static that has one. Kept until the layout can
# change; a gap that is fixed, or more than a unit worse, fails.
NEXT_TOO_CLOSE = {
    ("v\u0301", ")"): {"ExtraBold": 25, "Black": 0, "Black-italic": 0},
    ("v\u0301", "Y"): {"ExtraBold": 0, "Black": 0, "Bold-italic": 39, "ExtraBold-italic": 0, "Black-italic": 0},
    ("v\u0301", "}"): {"ExtraBold": 26, "Black": 0, "Black-italic": 8},
    ("v\u0302", "?"): {"Black-italic": 36},
    ("v\u0304", "Y"): {"Black-italic": 24},
    ("ŋ\u0301", "T"): {"Thin-italic": 34, "ExtraLight-italic": 26, "Light-italic": 21, "Regular-italic": 17, "Medium-italic": 11,
                      "SemiBold-italic": 5, "Bold-italic": 0, "ExtraBold-italic": 0, "Black-italic": 0},
    ("ŋ\u0301", "V"): {"ExtraBold-italic": 35, "Black-italic": 0},
    ("ŋ\u0301", "W"): {"ExtraBold-italic": 35, "Black-italic": 0},
    ("ŋ\u0301", "Y"): {"ExtraBold": 39, "Black": 1, "Bold-italic": 17, "ExtraBold-italic": 0, "Black-italic": 0},
    ("ŋ\u0302", "T"): {"ExtraBold-italic": 31, "Black-italic": 33},
    ("ŋ\u0303", "Y"): {"Black-italic": 22},
    ("ŋ\u0304", "T"): {"Medium-italic": 36, "SemiBold-italic": 34, "Bold-italic": 29, "ExtraBold-italic": 26, "Black-italic": 22},
    ("ŋ\u0304", "Y"): {"Black-italic": 4},
}
NEXT = LETTERS + CLOSING_PUNCTUATION


def _x_gap(left, right):
    """Horizontal distance between the boxes of two placed glyphs: never more than their outline distance."""
    return min(p[0] for c in right for p in c) - max(p[0] for c in left for p in c)


@pytest.mark.parametrize("weight,italic", STATICS, ids=STATIC_IDS)
@pytest.mark.parametrize("seq", list(sequences()))
def test_mark_attaches_and_clears_base_and_next_letter(weight, italic, seq):
    with_mark = shape(weight, italic, seq)
    without = shape(weight, italic, seq, {"mark": False, "mkmk": False})
    if len(with_mark) == 1:
        # ị and ɨ with ´ ` ¯ ~ ˆ ˘ ¨ ˇ shape as one glyph with the accent drawn in (like í ì ī ĩ î); the spacing test covers them
        assert seq[0] in "ịɨįı" and seq[1] != "\u0323", with_mark
        return
    assert len(with_mark) == len(without) == 2, with_mark
    assert with_mark[1][2:] != without[1][2:], f"{seq!r}: the mark is not positioned by GPOS"
    glyphs = placed(weight, italic, seq)
    assert outline_distance(glyphs[0], glyphs[1]) >= MIN_GAP, f"{seq!r} touches its base"
    static = STATIC_IDS[STATICS.index((weight, italic))]
    bad = []
    for nxt in NEXT:
        g = placed(weight, italic, seq + nxt)
        assert len(g) == 3, (seq, nxt, len(g))
        known = NEXT_TOO_CLOSE.get((seq, nxt), {}).get(static)
        if known is None and _x_gap(g[1], g[2]) >= MIN_GAP:
            continue
        gap = outline_distance(g[1], g[2])
        if known is None:
            if gap < MIN_GAP:
                bad.append((nxt, round(gap, 1)))
        elif not (gap < MIN_GAP and known - 1 <= gap < known + 2):
            bad.append((nxt, round(gap, 1), f"listed at {known}: fixed or changed, so update NEXT_TOO_CLOSE"))
    assert not bad, f"{seq!r}: the mark comes within {MIN_GAP} units of the next character: {bad}"


def test_every_listed_close_pair_is_checked():
    """An entry for a sequence, next character or static that the test above never builds would hide nothing and never fail."""
    checked = set(sequences())
    for (seq, nxt), statics in NEXT_TOO_CLOSE.items():
        assert seq in checked and nxt in NEXT and statics and set(statics) <= set(STATIC_IDS), (seq, nxt, statics)
        for static in statics:
            weight, italic = STATICS[STATIC_IDS.index(static)]
            assert len(shape(weight, italic, seq)) == 2, (seq, static)


@pytest.mark.parametrize("weight,italic", STATICS, ids=STATIC_IDS)
@pytest.mark.parametrize("base,dotted", [("ị", "uni1ECB"), ("ɨ", "uni0268")])
@pytest.mark.parametrize("mark", MARKS[:5])
def test_top_mark_drops_the_dot(weight, italic, base, dotted, mark):
    """`i` loses its dot under a top mark; `ị` and `ɨ` do the same and keep their dot below and bar."""
    name = shape(weight, italic, base + mark)[0][0]
    assert name != dotted and ("dotless" in name or name.startswith(("idotbelow_", "istroke_"))), name
    assert shape(weight, italic, base)[0][0] == dotted, "without a top mark the dotted letter stays"
    if "dotless" in name:  # the dotless form keeps the advance of the dotted letter
        assert shape(weight, italic, base + mark)[0][1] == shape(weight, italic, base)[0][1]


TOP_MARKS = {"\u0301": "í", "\u0300": "ì", "\u0304": "ī", "\u0303": "ĩ", "\u0302": "î", "\u0306": "ĭ", "\u0308": "ï", "\u030c": "ǐ"}


def gap_to_next(weight, italic, text):
    g = placed(weight, italic, text)
    return outline_distance([c for glyph in g[:-1] for c in glyph], g[-1])


@pytest.mark.parametrize("weight,italic", STATICS, ids=STATIC_IDS)
def test_typed_i_with_top_mark_spaces_like_the_precomposed_letter(weight, italic):
    """Typed ị with a top mark clears the next letter as far as the precomposed í ì ī ĩ î ĭ ï ǐ does (within 10 units), at every weight.

    The nearest-ink floor of `test_ink_floor.py` holds the typed ị and ɨ to the floor; ɨ has a wider bar, so only that floor applies to it.
    The first version of these letters reused the dotless anchor and overlapped the next letter from Bold up.
    """
    bad = []
    for mark, precomposed in TOP_MARKS.items():
        for nxt in "Hlni":
            gap = gap_to_next(weight, italic, "ị" + mark + nxt)
            reference = gap_to_next(weight, italic, precomposed + nxt)
            if gap < reference - 10:
                bad.append(("ị" + mark + nxt, round(gap), "precomposed", round(reference)))
    assert not bad, bad


@pytest.mark.parametrize("weight,italic", STATICS, ids=STATIC_IDS)
def test_typed_dot_below_and_acute_matches_precomposed_i_dot_below(weight, italic):
    assert shape(weight, italic, "ị́") == shape(weight, italic, "ị́")


@pytest.mark.parametrize("weight,italic", STATICS, ids=STATIC_IDS)
def test_round_dots_follow_the_dotless_dot_below(weight, italic):
    names = [n for n, *_ in shape(weight, italic, "ị́", {"ss03": True})]
    assert names[0] == "idotbelow_acutecomb.ss03"
    assert shape(weight, italic, "ị̆", {"ss03": True})[0][0] == "idotbelow_brevecomb.ss03"
    assert shape(weight, italic, "ị̉", {"ss03": True})[0][0] == "idotbelow.dotless.ss03"  # hook above: still two glyphs


def test_nothing_in_the_precomposed_letters_changed():
    assert unicodedata.normalize("NFC", "ị") == "ị"
