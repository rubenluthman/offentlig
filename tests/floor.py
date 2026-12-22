"""The nearest-ink floor of pairs: measuring every case, and the baseline of the pairs listed under it.

`test_ink_floor.py` states the rule and holds it; `scripts/write_floor_baseline.py` writes the list.
"""
import lzma
import re
from collections import Counter
from functools import lru_cache

import numpy as np
from fontTools.ttLib import TTFont

from conftest import ALL_FONTS, BUILD, ROOT, static_path, variable_file
from floor_lists import (CASES, CHANGED_IN_CONTEXT, EXEMPT, FRACTION_SIGNS, VARIABLE_CASES, VARIABLE_WEIGHTS, sequences,
                         slash_left_out, typed_rows)
from typeface_production.checks.floor_pairs import Font, Units, all_pairs, changed_pairs, encoded_characters
from typeface_production.checks.ink import Polyline, fast_distance

BASELINE = ROOT / "tests" / "data" / "floor-baseline.tsv.xz"
COUNTS = ROOT / "tests" / "data" / "floor-baseline-counts.tsv"
FLOOR_SHARE = 0.25  # K3: the floor is this share of the `oo` distance
BASELINE_SLACK = 1.0  # units a baseline pair may move closer before the test fails


def features_of(name):
    return {} if name == "default" else {tag: True for tag in name.split("+")}


def static_id(weight, italic):
    return weight + ("-italic" if italic else "")


def targets():
    """{id: (path, wght or None)} of every font the floor is held in: the 18 statics, then the variable fonts."""
    out = {static_id(w, i): (static_path(w, i), None) for w, i in ALL_FONTS}
    for italic, name in ((False, variable_file(False)), (True, variable_file(True))):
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
        poly = Polyline(gs, tt["head"].unitsPerEm)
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
    return Font(path).floor(FLOOR_SHARE)


def static_floor(weight, italic):
    return font_floor(static_path(weight, italic))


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


def changed_units(path, wght, name, units):
    """The units the feature set changes, alone or after another unit."""
    default = default_units(path, wght)
    letters = [c for tag in name.split("+") for c in CHANGED_IN_CONTEXT.get(tag, ())]
    first = {default.keys[default.index[c]][0][0] for c in letters}
    return [i for i, key in enumerate(units.keys) if key != default.keys[i] or default.keys[i][0][0] in first]


def pair_found(path, wght, name):
    """{text: distance} of the pairs under the floor in one feature set."""
    units = units_of(path, wght, name)
    n = len(units.texts)
    left, right = all_pairs(n) if name == "default" else changed_pairs(n, changed_units(path, wght, name, units))
    found = {}
    for a, b, d, _, _ in units.below(left, right, floor=units.font.floor(FLOOR_SHARE)):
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
    floor, features = font.floor(FLOOR_SHARE), features_of(name)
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
    floor, features = font.floor(FLOOR_SHARE), features_of(name)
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


def count_lines(sizes):
    """The lines `target, suite, feature set, number of pairs` of a baseline, and the total."""
    return ["\t".join((*case, str(n))) for case, n in sorted(sizes.items())] + [f"total\t{sum(sizes.values())}"]


RELEASE_HEADING = re.compile(r"^## \[(\d+)\.\d+\.\d+\] - \d{4}-\d{2}-\d{2}")


def release_needs_empty_baseline(changelog):
    """True when the topmost CHANGELOG heading is a dated release of 1.0.0 or later."""
    top = next((line for line in changelog.splitlines() if line.startswith("## ")), "")
    found = RELEASE_HEADING.match(top)
    return bool(found) and int(found.group(1)) >= 1
