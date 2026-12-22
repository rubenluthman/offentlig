"""The dotless ı has the stem and advance of i, and the typed ɨ ị + accent glyphs the advance of the letter they copy."""
import pytest

from conftest import WEIGHTS, static_path
from typeface_production.checks.spans import Shaper

ALL = [(w, i) for i in (False, True) for w in WEIGHTS]
IDS = [f"{w}{'-italic' if i else ''}" for w, i in ALL]
MARKS = {"́": "í", "̀": "ì", "̄": "ī", "̃": "ĩ", "̂": "î", "̆": "ĭ", "̈": "ï", "̌": "ǐ"}


STEM_ROW = 464  # 45 % of the 1034 x-height, on the 4-unit grid; above the bar of ɨ, below the dot of i


def stem(s, text, features=None):
    """Horizontal run of the stem at `STEM_ROW`, of the single glyph `text` shapes to."""
    glyphs = s.shape(text, features, kern=False)
    assert len(glyphs) == 1, text
    lo, hi = s.spans(glyphs[0][0])[STEM_ROW]
    return hi - lo


def advance(s, text, features=None):
    glyphs = s.shape(text, features, kern=False)
    assert len(glyphs) == 1, text
    return glyphs[0][1]


@pytest.mark.parametrize("weight,italic", ALL, ids=IDS)
def test_dotless_i_matches_i(weight, italic):
    s = Shaper(static_path(weight, italic))
    assert advance(s, "ı") == advance(s, "i")


# `i` and `i.ss03` draw their own stem (italics: a component of `ı`); the others are built from them or from `ı`.
STEM_GLYPHS = [("i", None), ("i", {"ss03": True}), ("ị", None), ("ị", {"ss03": True}), ("į", None), ("í", None)]


@pytest.mark.parametrize("weight,italic", ALL, ids=IDS)
def test_every_i_stem_is_the_dotless_stem(weight, italic):
    """Within 1 unit of `ı` at 45 % of the x-height (the Regular Italic `i` was 175.6 against 180.9 before the italic stems became `ı`)."""
    s = Shaper(static_path(weight, italic))
    expected = stem(s, "ı")
    off = {}
    for text, features in STEM_GLYPHS:
        run = stem(s, text, features)
        if abs(run - expected) > 1:
            off[(text, bool(features))] = (run, expected)
    assert off == {}


@pytest.mark.parametrize("weight,italic", ALL, ids=IDS)
@pytest.mark.parametrize("features", [None, {"ss03": True}], ids=["default", "ss03"])
def test_typed_accent_ligatures_have_the_precomposed_advance(weight, italic, features):
    s = Shaper(static_path(weight, italic))
    for mark, precomposed in MARKS.items():
        expected = advance(s, precomposed, features)
        for base in "ɨị":
            assert abs(advance(s, base + mark, features) - expected) <= 1, (base, mark)


@pytest.mark.parametrize("weight,italic", ALL, ids=IDS)
def test_letters_built_on_the_dotless_i_have_its_advance(weight, italic):
    """`ỉ ȉ į` (not `į` in the light italics) keep the advance of `ı`, so the kerning groups they share with it give the same gaps. `ȋ` is left out: its
    inverted breve is wider than the stem and sets its advance in most weights."""
    s = Shaper(static_path(weight, italic))
    expected = advance(s, "ı")
    letters = "ỉȉ" if italic and weight in ("Thin", "ExtraLight", "Light") else "ỉȉį"  # the ogonek of the light italic `į` sets its advance
    assert {ch: advance(s, ch) for ch in letters if abs(advance(s, ch) - expected) > 1} == {}
