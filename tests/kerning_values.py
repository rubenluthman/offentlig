"""This font's values for the kerning fit (`kerning.refit`), the over-kerning check (`checks.overkerned`) and the writers of the lists of
known faults (`checks.write_lists`).

The scripts in `scripts/` hand them to the package. The package runs `upright_family`, `italic_family` and the `_found` functions in worker
processes, so they stand at the top level of this module. The numbers of the fit are in `kerning.toml` beside the designspaces."""
from dataclasses import replace

from typeface_production.checks import overkerned, write_lists
from typeface_production.kerning import refit
from typeface_production.kerning.pairs import PairRules, Tie

import body_gap
import conftest
import floor as floor_test
import floor_lists
import horn_lists
import open_pairs
import opening_marks
import typed_lists
from accent_lists import OPENING_PUNCTUATION
from saved import saved

MASTERS = ("Thin", "Regular", "Black")  # one slant's, lightest first
# the first glyphs whose rows a typed `ị ɨ į ı i̇` shares with its letter
TYPED_I_GROUPS = ("public.kern1.T", "public.kern1.V", "public.kern1.Y")
FLOOR_HEADER = ("# Pairs listed in floor-baseline.tsv.xz: font, suite, feature set, pairs. Written by scripts/write_floor_baseline.py.\n"
                "# An `accepted` line records a run that added pairs or moved listed ones closer.\n")


def rule_ties():
    """The pairs that the tests hold to one kerning value."""
    opening = [(c, f) for c in OPENING_PUNCTUATION for f in ({}, {"case": True}, {"ss03": True})]
    out = []
    for features in ({}, {"ss03": True}):
        out += [Tie(text=typed, like=letter, side="second", features=features, but=opening) for typed, letter in typed_lists.TYPED_ON_THE_RIGHT]
        out += [Tie(text=typed, like=letter, side="second", features=features, groups=TYPED_I_GROUPS) for typed, letter in typed_lists.TYPED_I.items()]
    few = [(c, {}) for c in "AOTVYaoy."]
    for text, right, left in (("Ĳ", "J", "I"), ("ĳ", "j", "i"), ("ŉ", "n", "’")):
        out.append(Tie(text=text, like=right, side="first", beside=few))
        out.append(Tie(text=text, like=left, side="second", beside=few))
    out.append(Tie(text="ẞ", like="B", side="first", beside=[(c, {}) for c in "TVYA"]))
    out.append(Tie(text="ẞ", like="H", side="second", beside=[(c, {}) for c in "TVYAL"]))
    return tuple(out)


def body_gaps_before(italic):
    """{(first, second): the body gap at each static, lightest first} before the fit."""
    return {(first, second): tuple(gaps) for (slant, first, second), gaps in body_gap.marked_pair_data().items() if slant == italic}


def marked_rule(italic):
    """The marked-letter rule, without the gaps before a fit: the fit and the check take those beside it."""
    return replace(body_gap.marked("Regular", italic), before={})


def rules(italic):
    """What the fit of one slant holds beside the numbers in `kerning.toml`."""
    features = lambda sets: {name: floor_test.features_of(name) for name in sets}
    return PairRules(
        spacing=open_pairs.spacing(italic), marked=marked_rule(italic), before=body_gaps_before(italic), floor_share=floor_test.FLOOR_SHARE,
        slash="fraction", floor_sets=features(floor_lists.PAIR_SETS + floor_lists.FRACTION_SETS), figure_sets=features(floor_lists.SMALL_SETS),
        sign_sets=features(floor_lists.SIGN_SETS), signs=floor_lists.FRACTION_SIGNS, slash_typed=tuple(floor_lists.typed_rows()),
        swapped=(".case", ".tk01"),
        typed=[(capital + sequence, f) for sequence in typed_lists.SCOPE for capital in typed_lists.CAPS for f in typed_lists.FEATURES.values()],
        typed_floor=float(typed_lists.FLOOR), ties=rule_ties(), helper=typed_lists.HELPER.pattern, opening=opening_marks.LEFT,
        opening_sets=opening_marks.FEATURES, tabular_suffix="tf", tabular_glyphs=frozenset({"figuredash", "uni2012"}))


def family(italic, fonts, sources):
    """One slant of the family: its axis, fonts and masters from the designspace in `sources`, its numbers from `kerning.toml` there."""
    built = lambda weight: fonts / conftest.static_path(weight, italic).relative_to(conftest.BUILD)
    designspace = sources / f"{conftest.FAMILY}{'-Italic' if italic else ''}.designspace"
    return refit.read_family(designspace, refit.read_numbers(sources / "kerning.toml"), built, fonts / "variable" / conftest.variable_file(italic))


def slant(italic, fonts, sources):
    """(family, rules) of one slant, as `refit.command` takes them. The rules' own readers follow `fonts` and `sources` too."""
    conftest.BUILD, conftest.SOURCES = fonts, sources
    return family(italic, fonts, sources), rules(italic)


def upright_family(fonts, sources):
    return slant(False, fonts, sources)


def italic_family(fonts, sources):
    return slant(True, fonts, sources)


SLANTS = {"upright": upright_family, "italic": italic_family}


def over_rules(italic):
    """What the over-kerning check of one slant holds: the floor, the word-space limit, the marked-letter rule and the room of a hook."""
    horn = overkerned.Roomy(sequences=tuple(horn_lists.SEQUENCES), floors=2, tolerance=horn_lists.TOLERANCE,
                            after=tuple(floor_test.RULES.typed) + tuple(floor_test.RULES.sequences))
    # slack: a weight between two masters raises both flanking masters by its shortfall, which can overshoot the lower one
    return overkerned.OverRules(spacing=open_pairs.spacing(italic), marked=marked_rule(italic), floor_share=floor_test.FLOOR_SHARE,
                                aim_master=10, aim_between=1.5, slack=6, placed=1, minimum=1, before=body_gaps_before(italic), roomy=(horn,))


def limit_found(unit):
    return open_pairs.over_limit(*unit)[0]


def marked_found(unit):
    return body_gap.marked_violations(*unit)[0]


def overkerned_found(master):
    """{(first, second): kerning} of the pairs of one master over their limit and kerned past the floor, by source names as the list is kept."""
    weight, italic = conftest.MASTER_FILES[master]
    statics = {w: (conftest.WEIGHT[w], conftest.static_path(w, italic)) for w in conftest.WEIGHTS}
    source = {built: name for name, built in open_pairs.names().items()}
    found = saved(overkerned.over_kerned, statics, MASTERS, weight, over_rules(italic))
    return {(source.get(a, a), source.get(b, b)): value for a, b, value, *_ in found}


_STATIC = dict(zip(conftest.STATIC_IDS, conftest.STATICS))
PAIR_LISTS = {
    "limit": write_lists.PairList(file=open_pairs.LIMIT_BASELINE, worse=1, units=_STATIC, found=limit_found),
    "marked": write_lists.PairList(file=open_pairs.MARKED_BASELINE, worse=-1, units=_STATIC, found=marked_found),
    "overkerned": write_lists.PairList(file=open_pairs.OVERKERNED_BASELINE, worse=1, units={m: m for m in conftest.MASTER_FILES}, found=overkerned_found),
}
# the arguments of `write_lists.write_pairs` and `write_lists.write_floor`
PAIR_WRITE = (PAIR_LISTS, open_pairs.BASELINE_COUNTS, open_pairs.COUNTS_HEADER, open_pairs.LIST_RULES)
FLOOR_WRITE = (write_lists.FloorList(file=floor_test.BASELINE, counts=floor_test.COUNTS, header=FLOOR_HEADER, cases=floor_test.cases(),
                                     found=floor_test.suite_found), floor_test.LIST_RULES)
