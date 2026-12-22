"""Contextual `frac`, `f` ligatures with typed marks, the hyphen and dash code points and typed marks in Greek runs."""
import pytest
import uharfbuzz as hb
from fontTools.pens.boundsPen import BoundsPen
from fontTools.ttLib import TTFont

from conftest import STATIC_IDS, STATICS, built_name, static_path

FRACTIONS = {
    # nothing changes without two figures around a slash
    "1984": "one nine eight four",
    "and/or": "a n d slash o r",
    "1/": "one slash",
    "/2": "slash two",
    "a/2": "a slash two",
    "1/b": "one slash b",
    "1 / 2": "one space slash space two",
    # fractions
    "1/2": "one.numr fraction two.dnom",
    "11/16 in": "one.numr one.numr fraction one.dnom six.dnom space i n",
    "1 1/2": "one space one.numr fraction two.dnom",
    "123/4567": "one.numr two.numr three.numr fraction four.dnom five.dnom six.dnom seven.dnom",
    "1/2/3": "one.numr fraction two.dnom fraction three.dnom",
    "1/2 3/4": "one.numr fraction two.dnom space three.numr fraction four.dnom",
    # the typed fraction slash
    "1⁄2": "one.numr fraction two.dnom",
    "12⁄34 56": "one.numr two.numr fraction three.dnom four.dnom space five six",
}


def shape(path, text, features=None):
    font = hb.Font(hb.Face(hb.Blob.from_file_path(str(path))))
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    hb.shape(font, buf, features or {})
    return [font.glyph_to_string(i.codepoint) for i in buf.glyph_infos], buf.glyph_positions


@pytest.mark.parametrize("weight,italic", STATICS, ids=STATIC_IDS)
def test_frac_changes_only_a_slash_between_figures_and_the_figures_beside_it(weight, italic):
    path = static_path(weight, italic)
    for text, want in FRACTIONS.items():
        assert shape(path, text, {"frac": True})[0] == want.split(), text


@pytest.mark.parametrize("italic", [False, True], ids=["roman", "italic"])
def test_frac_off_changes_nothing(italic):
    assert shape(static_path("Regular", italic), "1/2")[0] == ["one", "slash", "two"]


@pytest.mark.parametrize("weight,italic", STATICS, ids=STATIC_IDS)
def test_a_mark_typed_on_f_stops_the_ligature(weight, italic):
    """Every ligature that starts with `f`: `fi` and `fl`, also in the straight-`l` form."""
    path = static_path(weight, italic)
    for second in "il":
        for features in ({}, {"ss02": True}, {"ss03": True}):
            assert len(shape(path, "f" + second, features)[0]) == 1, (second, features)
            for mark in ("̣", "̇", "́", "̲"):
                names = shape(path, "f" + mark + second, features)[0]
                assert not [n for n in names if n.split(".")[0] in ("fi", "fl")], (mark, second, features, names)


def test_the_f_ligatures_are_the_ones_tested():
    """`f` starts `ff ft fi fl` and `t` starts `tf tt` (and their chains); nothing else joins."""
    font = TTFont(static_path("Regular", False))
    gsub = font["GSUB"].table
    second = {"f": set(), "t": set()}
    for record in gsub.FeatureList.FeatureRecord:
        if record.FeatureTag != "liga":
            continue
        for index in record.Feature.LookupListIndex:
            for sub in gsub.LookupList.Lookup[index].SubTable:
                sub = getattr(sub, "ExtSubTable", sub)
                for first, ligatures in sub.ligatures.items():
                    if first in second:
                        second[first] |= {lig.Component[0] for lig in ligatures}
    assert second == {"f": {"f", "t", "i", "l"}, "t": {"f", "t"}}


@pytest.mark.parametrize("weight,italic", STATICS, ids=STATIC_IDS)
def test_the_joined_crossbars_are_one_glyph_and_a_typed_mark_stops_them(weight, italic):
    path = static_path(weight, italic)
    for text, want in {"ff": "f_f", "ft": "f_t", "tt": "t_t", "tf": "t_f", "fft": "f_f_t", "ttt": "t_t_t", "tft": "t_f_t"}.items():
        assert shape(path, text)[0] == [want], text
    assert shape(path, "ffi")[0] == ["f_f", "i"]
    for text in ("ti", "tl", "fa", "ta"):
        assert not [n for n in shape(path, text)[0] if "_" in n], text
    for mark in ("̣", "̇", "́", "̲"):
        for pair in ("ff", "ft", "tt", "tf"):
            names = shape(path, pair[0] + mark + pair[1])[0]
            assert not [n for n in names if "_" in n], (mark, pair, names)
    assert [n for n in shape(path, "tt", {"liga": False})[0]] == ["t", "t"]


@pytest.mark.parametrize("weight,italic", STATICS, ids=STATIC_IDS)
def test_hyphens_and_dashes_are_encoded(weight, italic):
    font = TTFont(static_path(weight, italic))
    cmap, hmtx, glyphs = font.getBestCmap(), font["hmtx"], font.getGlyphSet()
    assert cmap[0x2010] == cmap[0x2011] == cmap[0x002D]
    assert cmap[0x2015] == cmap[0x2014]
    dash = cmap[0x2012]
    assert hmtx[dash][0] == hmtx[cmap[0x2007]][0] == hmtx["zero.tf"][0]

    def box(name):
        pen = BoundsPen(glyphs)
        glyphs[name].draw(pen)
        return pen.bounds

    # The figure dash is the en dash's stroke at the middle of the figures, with the en dash's side bearings.
    case = box(built_name("endash.case"))
    assert box(dash)[1::2] == case[1::2]
    assert box(dash)[0] == case[0]
    assert abs((hmtx[dash][0] - box(dash)[2]) - (hmtx["endash.case"][0] - case[2])) <= 1


@pytest.mark.parametrize("weight,italic", STATICS, ids=STATIC_IDS)
@pytest.mark.parametrize("latin", ["AV P̄", "AV Ṏ", "AV q̣̂"], ids=["macron", "stack", "below"])
def test_typed_marks_are_placed_in_a_greek_run(weight, italic, latin):
    """A run that holds a Greek letter first shapes as Greek: its typed accents sit where they sit in a Latin run."""
    path = static_path(weight, italic)
    font = hb.Font(hb.Face(hb.Blob.from_file_path(str(path))))
    greek = hb.Buffer()
    greek.add_str("Ω " + latin)
    greek.guess_segment_properties()
    assert greek.script == "Grek"
    alone_names, alone = shape(path, latin)
    names, positions = shape(path, "Ω " + latin)
    assert names[2:] == alone_names
    got = [(p.x_offset, p.y_offset, p.x_advance) for p in positions[2:]]
    assert got == [(p.x_offset, p.y_offset, p.x_advance) for p in alone]


@pytest.mark.parametrize("weight,italic", STATICS, ids=STATIC_IDS)
def test_glyph_to_character_map_takes_the_lowest_code_point(weight, italic):
    """The pair harness types a glyph by its lowest code point: a later added one must not retype hyphen or emdash."""
    from typeface_production.checks.pairs import glyph_codepoints

    codes = glyph_codepoints(TTFont(static_path(weight, italic)).getBestCmap())
    assert codes["hyphen"] == 0x2D
    assert codes["emdash"] == 0x2014
    assert codes["endash"] == 0x2013
