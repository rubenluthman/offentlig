"""The values this font hands the kerning fit (`kerning_values.py`) fit this font: the package's own tests hold what it does with them."""
import plistlib
import re
import tomllib
from dataclasses import astuple

import pytest

import conftest
import kerning_values
from conftest import WEIGHTS, shaper, static_path, ufo_path, variable_file
from fontTools.ttLib import TTFont

SLANTS = pytest.mark.parametrize("italic", [False, True], ids=["upright", "italic"])


@SLANTS
def test_each_slant_gives_a_family_of_three_masters_nine_statics_and_eight_places_between(italic):
    style = "Italic" if italic else ""
    family, _ = kerning_values.SLANTS["italic" if italic else "upright"](conftest.BUILD, conftest.SOURCES)
    assert family.axis.masters == ("Thin", "Regular", "Black")
    assert list(family.axis.weight) == WEIGHTS and len(WEIGHTS) == 9
    assert len(family.axis.between) == 8
    assert family.statics == {w: static_path(w, italic) for w in WEIGHTS}
    assert family.variable == conftest.BUILD / "variable" / variable_file(italic)
    assert family.ufos == {m: ufo_path(m + style) for m in family.axis.masters}
    assert (family.tag, family.slant) == ("wght", style)
    assert all(path.exists() for path in [*family.statics.values(), family.variable, *family.ufos.values()])


def numbers_of(value):
    """Every number in a value of `kerning.toml` or of the `Numbers` of a family."""
    if isinstance(value, dict):
        value = list(value.values())
    return [n for v in value for n in numbers_of(v)] if isinstance(value, (list, tuple)) else [float(value)]


@SLANTS
def test_every_number_of_kerning_toml_reaches_the_family(italic, tmp_path):
    name = f"{conftest.FAMILY}{'-Italic' if italic else ''}.designspace"
    (tmp_path / name).write_bytes((conftest.SOURCES / name).read_bytes())
    count = iter(range(101, 200))  # a number of its own for each, so none can stand in for another
    text = (conftest.SOURCES / "kerning.toml").read_text(encoding="utf-8")
    changed = lambda line: re.sub(r"[0-9]+\.[0-9]+", lambda _: f"{next(count)}.0", line[0])
    text = re.sub(r"^value = .*", changed, text, flags=re.M)
    (tmp_path / "kerning.toml").write_text(text, encoding="utf-8")
    written = numbers_of({key: entry["value"] for key, entry in tomllib.loads(text)["values"].items()})
    family = kerning_values.family(italic, conftest.BUILD, tmp_path)
    assert min(written) > 100 and len(set(written)) == len(written), written
    assert sorted(numbers_of(list(astuple(family.numbers)))) == sorted(written)
    assert (family.axis.jump, family.axis.past) == (family.numbers.jump, family.numbers.past)


@SLANTS
def test_the_rules_of_a_fit_name_glyphs_and_characters_the_built_font_has(italic):
    rules = kerning_values.rules(italic)
    font = TTFont(static_path("Regular", italic))
    glyphs, cmap, sh = font.getGlyphOrder(), font.getBestCmap(), shaper("Regular", italic)

    def one_glyph(text, features):
        shaped = sh.shape(text, features)
        assert len(shaped) == 1 and shaped[0][0] != 0, f"{text!r} with {features} is not one glyph of the font: {shaped}"

    for suffix in rules.swapped:
        assert any(g.endswith(suffix) for g in glyphs), f"no glyph ends in {suffix}"
    assert any(rules.tabular_suffix in g.split(".")[1:] for g in glyphs)
    assert rules.tabular_glyphs & set(glyphs)  # the figure dash
    assert rules.slash in glyphs
    assert any(re.search(rules.helper, g) for g in glyphs)
    for tie in rules.ties:
        for text, features in [(tie.text, tie.features), (tie.like, tie.features), *(tie.beside or ()), *(tie.but or ())]:
            one_glyph(text, features)
        for master in kerning_values.MASTERS:
            groups = plistlib.loads((ufo_path(master + ("Italic" if italic else "")) / "groups.plist").read_bytes())
            assert set(tie.groups or ()) <= set(groups), (master, tie.groups)
    characters = "".join([rules.signs, rules.opening, *rules.slash_typed, *(text for text, _ in rules.typed)])
    assert not {c for c in characters if ord(c) not in cmap}
