"""This font's values for the nearest-ink floor (`checks.floor`) and its list (`checks.baselines`), with the calls the tests make.

`test_ink_floor.py` states the rule and holds it; `scripts/write_floor_baseline.py` writes the list.
"""
from functools import lru_cache

from typeface_production.checks import baselines as B
from typeface_production.checks import floor as F
from typeface_production.checks.baselines import count_lines, release_needs_empty_baseline
from typeface_production.checks.floor import features_of, font_of, glyph_contours, pair_distance

from conftest import ALL_FONTS, BUILD, ROOT, static_path, variable_file
from floor_lists import (CASES, CHANGED_IN_CONTEXT, EXEMPT, FRACTION_SIGNS, VARIABLE_CASES, VARIABLE_WEIGHTS, sequences,
                         slash_left_out, typed_rows)
from saved import saved

BASELINE = ROOT / "tests" / "data" / "floor-baseline.tsv.xz"
COUNTS = ROOT / "tests" / "data" / "floor-baseline-counts.tsv"
FLOOR_SHARE = 0.25  # K3: the floor is this share of the `oo` distance
RULES = F.FloorRules(share=FLOOR_SHARE, typed=tuple(typed_rows()), sequences=tuple(sequences()), changed_in_context=CHANGED_IN_CONTEXT,
                     signs=FRACTION_SIGNS, left_out=slash_left_out)
LIST_RULES = B.ListRules(slack=1.0, command="scripts/write_floor_baseline.py", exempt=frozenset(EXEMPT))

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


@lru_cache(maxsize=None)
def font_floor(path):
    return F.font_floor(path, FLOOR_SHARE)


def static_floor(weight, italic):
    return font_floor(static_path(weight, italic))


def pair_texts(path):
    return F.pair_texts(path, RULES)


def default_units(path, wght=None):
    return F.default_units(path, RULES, wght)


def units_of(path, wght, name):
    return F.units_of(path, wght, name, RULES)


def changed_units(path, wght, name, units):
    return F.changed_units(path, wght, name, units, RULES)


def suite_found(target, suite, name):
    return saved(F.suite_found, *targets()[target], suite, name, RULES)


def baseline_lines():
    return B.floor_lines(BASELINE)


def baseline(target):
    return B.floor_listed(BASELINE, target)


def baseline_sizes():
    return B.floor_sizes(BASELINE)


def compare(held, found):
    return B.compare(held, found, LIST_RULES)
