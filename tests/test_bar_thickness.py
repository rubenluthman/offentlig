"""Bars added to letters stay lighter than the stems in Bold and Black.

Each bar is measured as the vertical run through its centre, over the stem of H (the horizontal run at a quarter
of the cap height), in the built static fonts. Ɨ ɨ follow the bars of Ħ ħ. ŧ, Ǥ and ǥ keep the lighter bar that
Inter and Source Sans 3 use in heavy weights.
"""
import pytest
from fontTools.ttLib import TTFont

from conftest import static_path
from typeface_production.checks.outlines import h_stem, left_end, polygons, runs, thickness


def measured(weight, italic):
    font = TTFont(static_path(weight, italic))
    stem = h_stem(font)
    cmap = font.getBestCmap()
    gbar = polygons(font, "g.ss01")
    stem_right = runs(gbar, 517, True)[-1]
    out = {
        "Ħ": thickness(font, "Ħ", 1170, left_end(1170, 40)),
        "Ɨ": thickness(font, "Ɨ", 723, left_end(723, 40)),
        "ɨ": thickness(font, "ɨ", 560, left_end(560, 40)),
        "ŧ": thickness(font, "ŧ", 555, left_end(555, 40)),
        "ǥ": thickness(font, "ǥ", 517, lambda p: stem_right[1] + 0.08 * (stem_right[1] - stem_right[0])),
        "Ǥ": thickness(font, "Ǥ", 395, lambda p: max(x for poly in p for x, _ in poly) - 15),
    }
    assert cmap[ord("ǥ")]
    return stem, out


# upper bounds as a share of the H stem
BOUNDS = {
    "Bold": {"Ɨ": 0.60, "ɨ": 0.60, "ŧ": 0.50, "ǥ": 0.42, "Ǥ": 0.42},
    "Black": {"Ɨ": 0.56, "ɨ": 0.56, "ŧ": 0.42, "ǥ": 0.32, "Ǥ": 0.32},
}


@pytest.mark.parametrize("italic", [False, True], ids=["roman", "italic"])
@pytest.mark.parametrize("weight", ["Bold", "Black"])
def test_added_bars_stay_lighter_than_the_stem(weight, italic):
    stem, bars = measured(weight, italic)
    over = {ch: round(bars[ch] / stem, 2) for ch, cap in BOUNDS[weight].items() if bars[ch] / stem > cap}
    assert over == {}, f"bar over stem too heavy at {weight}: {over}"


@pytest.mark.parametrize("italic", [False, True], ids=["roman", "italic"])
@pytest.mark.parametrize("weight", ["Bold", "Black"])
def test_barred_i_follows_the_bars_of_h_bar(weight, italic):
    _, bars = measured(weight, italic)
    assert abs(bars["Ɨ"] - bars["Ħ"]) <= 12 and abs(bars["ɨ"] - bars["Ħ"]) <= 12
