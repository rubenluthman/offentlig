"""Pair floor on the nearest ink (K3): at every static and across both variable fonts.

Every pair of the texts of `pair_texts`, both orders, kerning on, keeps the distance between its two outlines (not the gap along
one row) at least a quarter of the `oo` distance of the same font: 55 units at Thin down to 30 at Black. The distance is measured to
the nearest ink in any direction, so corners that meet at an angle count. The texts are every encoded letter, figure, punctuation
mark and symbol (superscripts, fractions and modifier letters included), the typed `ị ɨ į ı i̇` with each top mark and the double
grave, the typed capitals `Ị̏ Į̏ Ɨ̏ İ̏`, the typed DIN 91379 sequences (`test_din91379.py`) and the typed `ṛ̏ ṟ̏ ŗ̏`.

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

`floor_pairs.py` holds the engine and its screens; `ink.fast_distance` measures.
"""
import lzma
import re
import unicodedata
from collections import Counter
from functools import lru_cache
from itertools import groupby

import numpy as np
import pytest
from fontTools.ttLib import TTFont

from conftest import BUILD, ROOT, static_path
from floor_pairs import Font, Units, all_pairs, changed_pairs, encoded_characters
from ink import Polyline, fast_distance
from test_accent_pairs import TOP_MARKS
from test_din91379 import ATTACHING, STACKED
from test_spacing import ALL_FONTS, ALL_IDS, shaper

# The feature sets of the K20 tests below.
FEATURE_SETS = {
    "default": {},
    "alternates": {"ss01": True, "ss02": True, "ss03": True, "cv04": True},
    "letters": {"cv01": True, "cv03": True, "cv05": True},
    "figures": {"cv06": True, "zero": True},
}
SMALL_FIGURE_FEATURES = ("numr", "dnom", "subs", "sups")
FIGURE_VARIANTS = ("", "+cv06", "+zero", "+cv06+zero")
SMALL_SETS = tuple(tag + extra for tag in SMALL_FIGURE_FEATURES for extra in FIGURE_VARIANTS)
# A set is named by its features. Single features are here too: with several on together, a feature that another one swaps
# again never shows what it does alone.
PAIR_SETS = (
    "default", "ss01+ss02+ss03+cv04", "cv01+cv03+cv05", "cv06+zero",
    "ss01", "ss02", "ss03", "cv04", "cv01", "cv05", "case", "onum", "tnum", "tnum+onum", "ss02+cv05", "ss01+tnum",
    "ss03+case", "ss03+cv01+cv03+cv05", "ss03+tnum", "ss03+tnum+onum", "case+cv01+cv03+cv05", "case+ss01+ss02+ss03+cv04",
) + SMALL_SETS
FRACTION_SETS = tuple("frac" + extra for extra in FIGURE_VARIANTS)
FRACTION_SIGNS = "⁺⁻⁼⁽⁾₊₋₌₍₎+-−=()"
SIGN_SETS = ("default", "sups", "subs", "numr", "dnom", "frac")
CASES = [("pairs", s) for s in PAIR_SETS] + [("frac", s) for s in FRACTION_SETS] + [("signs", s) for s in SIGN_SETS]
# Variable fonts: the default pairs, `frac` and the signs, at the named instances and the midpoints between them.
VARIABLE_CASES = [c for c in CASES if c[0] != "pairs" or c[1] == "default"]
VARIABLE_WEIGHTS = tuple(range(100, 901, 50))
# Pairs left out, each with the measured reason. None yet.
EXEMPT = {}
BASELINE = ROOT / "tests" / "data" / "floor-baseline.tsv.xz"
COUNTS = ROOT / "tests" / "data" / "floor-baseline-counts.tsv"
BASELINE_SLACK = 1.0  # units a baseline pair may move closer before the test fails


def features_of(name):
    return {} if name == "default" else {tag: True for tag in name.split("+")}


def static_id(weight, italic):
    return weight + ("-italic" if italic else "")


def targets():
    """{id: (path, wght or None)} of every font the floor is held in: the 18 statics, then the variable fonts."""
    out = {static_id(w, i): (static_path(w, i), None) for w, i in ALL_FONTS}
    for italic, name in ((False, "OffentligSans[wght].ttf"), (True, "OffentligSans-Italic[wght].ttf")):
        out.update({f"variable-{wght}" + ("-italic" if italic else ""): (BUILD / "variable" / name, wght) for wght in VARIABLE_WEIGHTS})
    return out


def cases():
    """Every (target, suite, feature set) the floor is held in, the cases of one font together."""
    return [(t, suite, name) for t, (_, wght) in targets().items() for suite, name in (VARIABLE_CASES if wght else CASES)]


@lru_cache(maxsize=1)  # one font's outlines at a time
def glyph_contours(path):
    """Contours of every glyph as arrays (units per em is 2000 in every static), keyed by glyph id."""
    tt = TTFont(path)
    gs, order = tt.getGlyphSet(), tt.getGlyphOrder()
    out, bounds = {}, np.full((len(order), 4), np.nan)
    for gid, name in enumerate(order):
        poly = Polyline(gs)
        gs[name].draw(poly)
        out[gid] = [np.array(c, dtype=float) for c in poly.contours if len(c) > 1]
        if out[gid]:
            allp = np.concatenate(out[gid])
            bounds[gid] = [*allp.min(axis=0), *allp.max(axis=0)]
    return out, bounds


def pair_distance(contours, first, second, offset, cap=300.0):
    left = contours[first]
    right = [c + (offset, 0) for c in contours[second]]
    return fast_distance(left, right, cap)


@lru_cache(maxsize=None)
def font_floor(path):
    """A quarter of the nearest-ink distance of `oo` in this font, kerning on."""
    return Font(path).floor()


def static_floor(weight, italic):
    return font_floor(static_path(weight, italic))


TYPED_BASES = ("ị", "ɨ", "į", "ı", "i\u0307")  # the typed `i̇` (Lithuanian) is `i` + U+0307
DOUBLE_GRAVE = "\u030f"
# the capitals `Ị Į Ɨ İ` with a double grave, which no codepoint holds: one glyph each, kerned like `Ȉ`
TYPED_CAPITALS = tuple(c + DOUBLE_GRAVE for c in "\u1eca\u012e\u0197\u0130")
# `r` with a mark below and the double grave, typed: `ccmp` swaps in the narrow double grave
TYPED_R = tuple("r" + below + DOUBLE_GRAVE for below in "\u0323\u0331\u0327")


def typed_forms():
    """The typed `ị ɨ į ı i̇` with each top mark and the double grave."""
    return [base + mark for base in TYPED_BASES for mark in TOP_MARKS + DOUBLE_GRAVE]


def typed_rows():
    """The typed forms that shape to one glyph and are not one codepoint."""
    return typed_forms() + list(TYPED_CAPITALS)


def sequences():
    """The typed letters with marks that may shape to several glyphs."""
    return ATTACHING + STACKED + list(TYPED_R)


def pair_texts(path):
    return list(dict.fromkeys(encoded_characters(path) + typed_rows() + sequences()))


@lru_cache(maxsize=2)
def font_of(path, wght=None):
    return Font(path, wght)


@lru_cache(maxsize=2)
def default_units(path, wght=None):
    return Units(font_of(path, wght), pair_texts(path))


def units_of(path, wght, name):
    """The units of the feature set, with every encoded character and typed form checked to be one glyph."""
    if name == "default":
        units = default_units(path, wght)
    else:
        units = Units(font_of(path, wght), pair_texts(path), features_of(name))
    singles = encoded_characters(path) + typed_rows()
    split = [t for t in singles if units.length[units.index[t]] != 1]
    assert split == [], f"{name}: not one glyph"
    return units


# Letters a feature changes only after another glyph: `sups` raises `h r s d t n` and the typed sequences on `d r s t` that
# `ccmp` makes one glyph (D42) after a superscript.
CHANGED_IN_CONTEXT = {"sups": (*"hrsdtn", "d\u0302", "t\u0300", "t\u0304", "t\u031b", "t\u0315", "r\u0325", "r\u0325\u0304",
                               "s\u0331", "s\u031b\u0304")}


def changed_units(path, wght, name, units):
    """The units the feature set changes, alone or after another unit."""
    default = default_units(path, wght)
    letters = [c for tag in name.split("+") for c in CHANGED_IN_CONTEXT.get(tag, ())]
    first = {default.keys[default.index[c]][0][0] for c in letters}
    return [i for i, key in enumerate(units.keys) if key != default.keys[i] or default.keys[i][0][0] in first]


def slash_left_out(name, first, second):
    """E3: a pair with the fraction slash counts only beside a typed form, or beside a figure in a small-figure set."""
    for slash, other in ((first, second), (second, first)):
        if slash == "\u2044":
            return not (other in typed_rows() or (name in SMALL_SETS and other in "0123456789"))
    return False


def pair_found(path, wght, name):
    """{text: distance} of the pairs under the floor in one feature set."""
    units = units_of(path, wght, name)
    n = len(units.texts)
    left, right = all_pairs(n) if name == "default" else changed_pairs(n, changed_units(path, wght, name, units))
    found = {}
    for a, b, d, _, _ in units.below(left, right):
        first, second = units.texts[a], units.texts[b]
        if not slash_left_out(name, first, second):
            found[first + second] = min(d, found.get(first + second, d))
    return found


def glyph_box(font, gid):
    contours = font.contours(gid)
    if not contours:
        return None
    points = np.concatenate(contours)
    return (*points.min(axis=0), *points.max(axis=0))


def glyphs_below(font, shaped, at, floor):
    """The nearest-ink distance of glyph `at` and the one after it in a shaped run, or None where it is `floor` or more."""
    (g1, advance, x1, y1), (g2, _, x2, y2) = shaped[at], shaped[at + 1]
    b1, b2 = glyph_box(font, g1), glyph_box(font, g2)
    if b1 is None or b2 is None:
        return None
    dx, dy = advance + x2 - x1, y2 - y1
    gap_x = max(0.0, b2[0] + dx - b1[2], b1[0] - b2[2] - dx)
    gap_y = max(0.0, b2[1] + dy - b1[3], b1[1] - b2[3] - dy)
    if gap_x**2 + gap_y**2 >= floor**2:
        return None
    d = float(fast_distance(font.contours(g1), [c + (dx, dy) for c in font.contours(g2)], cap=floor + 1))
    return d if d < floor else None


def fraction_found(path, wght, name):
    """{text: distance} of `1⁄2€`-style pairs (a denominator before a column, a column before a numerator) under the floor."""
    font = font_of(path, wght)
    floor, features = font.floor(), features_of(name)
    cols = [c for c in encoded_characters(path) + typed_rows() if c != "\u2044"]
    found = {}
    for digit in "0123456789":
        for col in cols:
            # (text, index of the first glyph of the pair): the denominator before the column, the column before the numerator
            for text, at in ((f"1\u2044{digit}{col}", 2), (f"{col}{digit}\u20441", 0)):
                shaped = font.shape(text, features)
                if len(shaped) != 4:
                    continue  # the column merged with a figure beside it
                d = glyphs_below(font, shaped, at, floor)
                if d is not None:
                    found[text] = d
    return found


def sign_found(path, wght, name):
    """{text: distance} of the pairs of a sign (`⁺ ⁻ ⁼ ⁽ ⁾`, `₊ ₋ ₌ ₍ ₎`, `+ - − = ( )`) and the fraction slash, in both orders, under the floor."""
    font = font_of(path, wght)
    floor, features = font.floor(), features_of(name)
    found = {}
    for sign in FRACTION_SIGNS:
        for text in (sign + "\u2044", "\u2044" + sign):
            shaped = font.shape(text, features)
            assert len(shaped) == 2, (text, name)
            d = glyphs_below(font, shaped, 0, floor)
            if d is not None:
                found[text] = d
    return found


SUITES = {"pairs": pair_found, "frac": fraction_found, "signs": sign_found}


def suite_found(target, suite, name):
    """{text: distance, rounded to 0.1} of the pairs of one case that are under the floor of its font."""
    path, wght = targets()[target]
    return {t: round(float(d), 1) for t, d in sorted(SUITES[suite](path, wght, name).items())}


def baseline_lines():
    """(case, text, distance) of every listed pair, the pairs of one font together: `case` is (target, suite, feature set)."""
    with lzma.open(BASELINE, "rt", encoding="utf-8", newline="\n") as f:
        for line in f:
            target, suite, name, text, d = line.rstrip("\n").split("\t")
            yield (target, suite, name), text, float(d)


@lru_cache(maxsize=2)
def baseline(target):
    """{(suite, feature set): {text: nearest-ink distance}} of the pairs of one font listed under the floor."""
    held, seen = {}, False
    for case, text, d in baseline_lines():
        if case[0] == target:
            held.setdefault(case[1:], {})[text] = d
            seen = True
        elif seen:
            break
    return held


def baseline_sizes():
    """{case: number of listed pairs}."""
    return Counter(case for case, _, _ in baseline_lines())


def compare(held, found):
    """(new, closer, cleared): the pairs of `found` not in `held`, those closer than listed by more than the slack, and the listed
    pairs no longer under the floor. `held` and `found` are {text: distance}."""
    new = [(t, d) for t, d in found.items() if t not in held and t not in EXEMPT]
    closer = [(t, held[t], d) for t, d in found.items() if t in held and d < held[t] - BASELINE_SLACK]
    cleared = [t for t in held if t not in found]
    return new, closer, cleared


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
    assert not problems, f"floor {font_of(path, wght).floor():.1f}\n" + "\n".join(problems)


@pytest.mark.parametrize("italic", [False, True], ids=["Regular", "Regular-italic"])
@pytest.mark.parametrize("name", PAIR_SETS[1:])
def test_a_feature_set_leaves_the_other_pairs_as_the_default_shapes_them(name, italic):
    """A set measures only the pairs with a text its features change. Every other pair has to shape as with no feature:
    the same glyphs at the same places. A contextual rule that broke this would leave pairs unmeasured."""
    path = static_path("Regular", italic)
    default, units = default_units(path), units_of(path, None, name)
    same = np.setdiff1d(np.arange(len(units.texts)), changed_units(path, None, name, units))
    left, right = np.repeat(same, len(same)), np.tile(same, len(same))
    results = []
    for table in (default, units):
        a, b, sa, sb, offset = table.shaped_pairs(left, right)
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


def count_lines(sizes):
    """The lines `target, suite, feature set, number of pairs` of a baseline, and the total."""
    return ["\t".join((*case, str(n))) for case, n in sorted(sizes.items())] + [f"total\t{sum(sizes.values())}"]


def test_the_counts_file_matches_the_baseline():
    """The list is binary, so a change to it shows in review through the counts file."""
    written = [line for line in COUNTS.read_text(encoding="utf-8").splitlines() if not line.startswith(("#", "accepted"))]
    assert written == count_lines(baseline_sizes()), "run scripts/write_floor_baseline.py"


RELEASE_HEADING = re.compile(r"^## \[(\d+)\.\d+\.\d+\] - \d{4}-\d{2}-\d{2}")


def release_needs_empty_baseline(changelog):
    """True when the topmost CHANGELOG heading is a dated release of 1.0.0 or later."""
    top = next((line for line in changelog.splitlines() if line.startswith("## ")), "")
    found = RELEASE_HEADING.match(top)
    return bool(found) and int(found.group(1)) >= 1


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
        d = pair_distance(contours, first, second, advance)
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


def short_pairs(weight, italic, features_name, lefts, rights, limit):
    """[(text, distance)] of the pairs `left + right` (each side one glyph, kerning on) closer than `limit` units, nearest ink."""
    path = static_path(weight, italic)
    sh, features = shaper(weight, italic), FEATURE_SETS[features_name]
    contours, bounds = glyph_contours(path)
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
            d = pair_distance(contours, g1, g2, advance, cap=limit + 1)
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


