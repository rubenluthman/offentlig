"""Pair floor on the nearest ink (K3): at every static and across both variable fonts.

Every pair of the texts of `pair_texts`, both orders, kerning on, keeps the distance between its two outlines (not the gap along
one row) at least a quarter of the `oo` distance of the same font: 55 units at Thin down to 30 at Black. The distance is measured to
the nearest ink in any direction, so corners that meet at an angle count. The texts are every encoded letter, figure, punctuation
mark and symbol (superscripts, fractions and modifier letters included), the typed `ị ɨ į ı i̇` with each top mark and the double
grave, the typed capitals `Ị̏ Į̏ Ɨ̏ İ̏`, the typed DIN 91379 sequences (`mark_lists.py`) and the typed `ṛ̏ ṟ̏ ŗ̏`.

`PAIR_SETS` lists the feature sets. The default set measures every pair; every other set measures the pairs with a text that
the features change, and `test_a_feature_set_leaves_the_other_pairs_as_the_default_shapes_them` holds that the rest shape as
by default. The fraction slash overlaps the figures and letters beside it (E3), so a pair with `⁄` counts only when the other
side is a typed form, or a figure in one of the small-figure sets; `frac` and the signs beside `⁄` have suites of their own,
because they depend on the glyphs around the pair. The variable fonts run the default set, `frac` and the signs at the nine named
instances and midway between them.

`tests/data/floor-baseline.tsv.xz` lists the pairs under the floor, by font, suite, feature set and text, and
`floor-baseline-counts.tsv` beside it counts them in readable form (`scripts/write_floor_baseline.py` writes both). A test fails on
a pair under the floor that is not listed, on a listed pair more than `BASELINE_SLACK` units closer than listed and on a listed pair
that clears the floor. The list only shrinks: the script drops cleared pairs and adds one only with `--accept-new`, which records
its reason in the counts file. Once the topmost CHANGELOG heading is a dated release of 1.0.0 or later, the list must be empty.

`floor.py` measures every case and `floor_lists.py` names them; `typeface_production.checks.floor_pairs` holds the engine and its screens;
`typeface_production.checks.ink.fast_distance` measures.
"""
import unicodedata
from functools import lru_cache
from itertools import groupby

import numpy as np
import pytest
from fontTools.ttLib import TTFont

from conftest import ALL_FONTS, ALL_IDS, ROOT, static_path, shaper
from floor import (COUNTS, FLOOR_SHARE, baseline, baseline_lines, baseline_sizes, cases, changed_units, compare, count_lines, default_units, font_floor,
                   font_of, glyph_contours, pair_distance, release_needs_empty_baseline, static_floor, suite_found, targets, units_of)
from floor_lists import DOUBLE_GRAVE, EXEMPT, FEATURE_SETS, PAIR_SETS, TYPED_BASES, TYPED_CAPITALS, typed_forms



@pytest.mark.parametrize("target,suite,name", cases(), ids=["-".join(c) for c in cases()])
def test_every_pair_clears_the_nearest_ink_floor(target, suite, name):
    path, wght = targets()[target]
    new, closer, cleared = compare(baseline(target).get((suite, name), {}), suite_found(target, suite, name))
    problems = []
    if new:
        problems.append(f"{len(new)} pairs under the floor and not listed: {new[:15]}")
    if closer:
        problems.append(f"{len(closer)} listed pairs moved closer (text, listed, now): {closer[:15]}")
    if cleared:
        problems.append(f"{len(cleared)} listed pairs clear the floor, so run scripts/write_floor_baseline.py: {cleared[:15]}")
    assert not problems, f"floor {font_of(path, wght).floor(FLOOR_SHARE):.1f}\n" + "\n".join(problems)


@lru_cache(maxsize=1)
def default_shapes(path):
    """The default units of a static, and every pair of them as `shaped_pairs` returns it: the numbers of the shapes hold for these units only."""
    units = default_units(path)
    everything = np.arange(len(units.texts))
    return units, units.shaped_pairs(np.repeat(everything, len(everything)), np.tile(everything, len(everything)))


@pytest.mark.parametrize("italic", [False, True], ids=["Regular", "Regular-italic"])
@pytest.mark.parametrize("name", PAIR_SETS[1:])
def test_a_feature_set_leaves_the_other_pairs_as_the_default_shapes_them(name, italic):
    """A set measures only the pairs with a text its features change. Every other pair has to shape as with no feature:
    the same glyphs at the same places. A contextual rule that broke this would leave pairs unmeasured."""
    path = static_path("Regular", italic)
    (default, every), units = default_shapes(path), units_of(path, None, name)
    same = np.setdiff1d(np.arange(len(units.texts)), changed_units(path, None, name, units))
    kept = np.isin(every[0], same) & np.isin(every[1], same)
    results = []
    for table, shaped in ((default, [part[kept] for part in every]), (units, units.shaped_pairs(np.repeat(same, len(same)), np.tile(same, len(same))))):
        a, b, sa, sb, offset = shaped
        # a shape beyond the units' own is compared by its glyphs, not by its number
        swapped = {(int(a[n]), int(b[n])): (table.shapes[sa[n]], table.shapes[sb[n]]) for n in np.nonzero((sa != a) | (sb != b))[0]}
        results.append((a, b, offset, swapped))
    (a1, b1, o1, s1), (a2, b2, o2, s2) = results
    assert np.array_equal(a1, a2) and np.array_equal(b1, b2), "a feature merges pairs of texts it leaves alone"
    differ = [default.texts[a1[n]] + default.texts[b1[n]] for n in np.nonzero(o1 != o2)[0]]
    differ += [default.texts[a] + default.texts[b] for a, b in set(s1) | set(s2) if s1.get((a, b)) != s2.get((a, b))]
    assert differ == [], differ[:20]


def test_the_baseline_names_only_cases_that_run():
    """A listed pair of a case no test runs would never be checked, and the pairs of one font have to stand together."""
    assert sorted(set(baseline_sizes()) - set(cases())) == []
    order = [target for target, _ in groupby(case[0] for case, _, _ in baseline_lines())]
    assert len(order) == len(set(order))


def test_the_counts_file_matches_the_baseline():
    """The list is binary, so a change to it shows in review through the counts file."""
    written = [line for line in COUNTS.read_text(encoding="utf-8").splitlines() if not line.startswith(("#", "accepted"))]
    assert written == count_lines(baseline_sizes()), "run scripts/write_floor_baseline.py"


@pytest.mark.parametrize("changelog,needed", [
    ("# Changelog\n\n## [1.0.0] - 2026-12-24\n\n## [0.9.0] - 2026-12-02\n", True),
    ("## [1.2.3] - 2027-01-01\n", True),
    ("## [2.0.0] - 2027-01-01\n", True),
    ("## [1.0.0] - Unreleased\n\n## [0.9.0] - 2026-12-02\n", False),
    ("## [Unreleased]\n\n## [1.0.0] - 2026-12-24\n", False),
    ("## [0.9.0] - 2026-12-02\n", False),
])
def test_the_release_rule_reads_the_topmost_heading(changelog, needed):
    assert release_needs_empty_baseline(changelog) is needed


def test_a_release_of_1_0_0_or_later_has_an_empty_baseline():
    if release_needs_empty_baseline((ROOT / "CHANGELOG.md").read_text(encoding="utf-8")):
        left = sum(baseline_sizes().values())
        assert left == 0, f"{left} pairs still listed under the floor"


@pytest.mark.parametrize("weight,italic", ALL_FONTS, ids=ALL_IDS)
def test_the_typed_double_grave_forms_shape_as_one_glyph(weight, italic):
    s = shaper(weight, italic)
    for text in [base + DOUBLE_GRAVE for base in TYPED_BASES] + list(TYPED_CAPITALS):
        for features in ({}, {"ss03": True}, {"cv05": True}, {"cv05": True, "ss03": True}):
            assert len(s.shape(text, features)) == 1, (text, features)


# The neighbors of the ogonek hook that the 98-character set above leaves out: `ę` before `ƒ`, `ḻ`, `ṟ`, before the other forms of `g` and
# `j`, and before the parentheses in their `case` and `subs` forms (each shapes to a different glyph), and `( [ { \\` before `į`.
# 0.8.0 shipped `ęƒ` at 28.4 in Black Italic.
OGONEK_NEIGHBORS = [
    ("ę" + c, {}) for c in ")}ƒḻṟjgğĝġģĵ"
] + [("ę)", {"case": True}), ("ę)", {"subs": True}), ("ę}", {"case": True})] + [
    (c + "į", {}) for c in "([{\\"
] + [(c + "į", {"ss03": True}) for c in "([{\\"]


@pytest.mark.parametrize("weight,italic", ALL_FONTS, ids=ALL_IDS)
def test_ogonek_neighbors_clear_the_floor(weight, italic):
    """Every pair of `OGONEK_NEIGHBORS` is at least the floor of its static from the nearest ink, kerning on."""
    path = static_path(weight, italic)
    floor = font_floor(path)
    contours, _ = glyph_contours(path)
    sh, cm = shaper(weight, italic), TTFont(path).getBestCmap()
    tight, checked = [], 0
    for text, features in OGONEK_NEIGHBORS:
        if not all(ord(c) in cm for c in text):
            continue
        shaped = sh.shape(text, features)
        if len(shaped) != 2:
            continue
        (first, advance), (second, _) = shaped
        checked += 1
        d = pair_distance(contours, first, second, advance, cap=floor + 1)
        if d < floor:
            tight.append((text, features, round(float(d), 1)))
    assert checked >= 15
    assert tight == [], f"floor {floor:.1f}"


FLOORS = {
    ("Thin", False): 55, ("ExtraLight", False): 51.2, ("Light", False): 48.8, ("Regular", False): 46.5, ("Medium", False): 44,
    ("SemiBold", False): 41.8, ("Bold", False): 37.8, ("ExtraBold", False): 34, ("Black", False): 30,
}


@pytest.mark.parametrize("weight", [w for w, _ in FLOORS])
def test_the_floor_follows_the_weight(weight):
    assert static_floor(weight, False) == pytest.approx(FLOORS[(weight, False)], abs=0.6)


# T- and Y-group capitals before the lowercase letters with a top mark (`Ýá Ŷĕ Ÿê`, `Tš`, `Yî`, and the typed `ı́ i̇́ į́ ị́`). The capitals
# with a mark of their own are not in the column set of the main test, nor are most of these letters.
TY_CAPITALS = "TŤŦŢȚṪṬṮYÝŶŸẎỴỲỶȲỸ"
TY_MARKED_CAPITALS = "ÝŶŸȲẎỲỶỸŤṪ"
FLOOR_CAPITALS = TY_CAPITALS


def lowercase_with_top_marks(path):
    """Every encoded lowercase letter whose decomposition has a mark above, then the typed bases with a top mark or a double grave."""
    letters = [
        chr(c) for c in sorted(TTFont(path).getBestCmap())
        if unicodedata.category(chr(c)) == "Ll" and any(unicodedata.combining(x) == 230 for x in unicodedata.normalize("NFD", chr(c)))
    ]
    return letters + typed_forms()


@lru_cache(maxsize=2**14)
def glyphs_apart(path, first, second, advance, cap):
    """`pair_distance` of two glyphs of a font: the feature sets of one font mostly set the same glyphs at the same places."""
    return pair_distance(glyph_contours(path)[0], first, second, advance, cap=cap)


def short_pairs(weight, italic, features_name, lefts, rights, limit):
    """[(text, distance)] of the pairs `left + right` (each side one glyph, kerning on) closer than `limit` units, nearest ink."""
    path = static_path(weight, italic)
    sh, features = shaper(weight, italic), FEATURE_SETS[features_name]
    _, bounds = glyph_contours(path)
    one = {t: sh.shape(t, features) for t in dict.fromkeys(list(lefts) + list(rights))}
    out = []
    for a in lefts:
        for b in rights:
            if len(one[a]) != 1 or len(one[b]) != 1:
                continue
            shaped = sh.shape(a + b, features)
            if len(shaped) != 2:
                continue
            (g1, advance), (g2, _) = shaped
            b1, b2 = bounds[g1], bounds[g2]
            if np.isnan(b1[0]) or np.isnan(b2[0]):
                continue
            gap_x = max(0.0, b2[0] + advance - b1[2], b1[0] - (b2[2] + advance))
            gap_y = max(0.0, b2[1] - b1[3], b1[1] - b2[3])
            if gap_x**2 + gap_y**2 >= limit**2:
                continue
            d = glyphs_apart(path, g1, g2, advance, limit + 1)
            if d < limit:
                out.append((a + b, round(float(d), 1)))
    return out


@pytest.mark.parametrize("features_name", list(FEATURE_SETS))
@pytest.mark.parametrize("weight,italic", ALL_FONTS, ids=ALL_IDS)
def test_t_and_y_capitals_clear_the_top_marks_of_lowercase_letters(weight, italic, features_name):
    """`T Y Ý Ŷ Ÿ Ȳ Ẏ Ỳ Ỷ Ỹ Ť Ṫ Ŧ Ţ Ț Ṭ Ṯ Ỵ` before every lowercase letter with a top mark clear the floor."""
    path = static_path(weight, italic)
    tight = short_pairs(weight, italic, features_name, FLOOR_CAPITALS, lowercase_with_top_marks(path), font_floor(path))
    assert [t for t in tight if t[0] not in EXEMPT] == [], f"floor {font_floor(path):.1f}"


AIM_AT_BLACK = 10  # K20: floor + 10 at the masters Black and Black Italic


@pytest.mark.parametrize("features_name", list(FEATURE_SETS))
@pytest.mark.parametrize("italic", [False, True], ids=["Black", "Black-italic"])
def test_t_and_y_capitals_clear_tall_marks_by_the_floor_plus_10_at_black(italic, features_name):
    """K20: every capital of the kern1 groups T and Y before a lowercase letter with a top mark is at least floor + 10 from it in
    Black and Black Italic. The one exemption is `ẗ` with `ss03` (in `alternates`): its round dots sit under the arm, so clearing
    them takes 61 – 161 units (P14) and the pair stays at 31 against a floor of 30, which the floor tests still hold."""
    path = static_path("Black", italic)
    limit = font_floor(path) + AIM_AT_BLACK
    tight = short_pairs("Black", italic, features_name, TY_CAPITALS, lowercase_with_top_marks(path), limit)
    if features_name == "alternates":
        tight = [(t, d) for t, d in tight if t[1:] != "ẗ"]
    assert tight == [], f"floor + {AIM_AT_BLACK} = {limit:.1f}"


