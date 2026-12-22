"""Outline quality: no glyph has a corner, spike, missing extreme point or tiny segment that Public Sans does not have.

Four cases are looked for in every glyph that is not a composite, in all static OTFs:

- a corner of 2.5 to 45 degrees where a curve joins a curve or a line;
- a curve that reaches 5 units or more past its end points in x or y (a missing extreme point);
- a segment shorter than 4 units;
- a spike: a turn of 150 degrees or more next to a segment shorter than 8 units.

A glyph passes when each of its cases has a counterpart in the glyph of the same name in Public Sans at the commit in
`PUBLIC_SANS_COMMIT` (`make build/public-sans-reference/fonts/ttf` fetches it), or when it is listed in `EXEMPT` with the
measured reason. A corner's counterpart is a corner there at least as sharp; for the other kinds only the number
counts. A stylistic or character variant Public Sans does not have (`j.ss03`) is held to the cases of its base glyph, and
a ligature it does not have (`t_t`) to those of its letters added up.

The cases left in `tests/data/outline-known-failures.tsv` are listed with their static, glyph, point and measured size. None of
them is inherited: Public Sans has no case there, or fewer, so they are faults of this font that are drawn by hand in a
later step. The list only shrinks: a case that is worse than listed or not listed fails, and so does a listed case that is
gone. When the topmost CHANGELOG heading is a dated release of 1.0.0 or later, the list must be empty.

The 45 degree limit sits below the angles that drawn corners commonly have. In the 18 statics, 267 curve joins turn 20
to 45 degrees (271 in Public Sans), and 749 turn 50 to 60 (526 in Public Sans: parentheses, `five`, slashed zeros). Drawn tips turn up to 166 degrees (`M`), between pieces hundreds of units long.
"""
import math
import re

import pytest
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.ttLib import TTFont
from typeface_production.checks.outline_faults import Limits, extra_faults, faults, reference_faults, turn, without_base_cases

from conftest import FAMILY, ROOT, STATICS, STATIC_IDS, static_path
from floor import release_needs_empty_baseline

PUBLIC_SANS_COMMIT = "e40fcf567"
REFERENCE = ROOT / "build" / "public-sans-reference" / "fonts" / "otf"

LIMITS = Limits(
    min_kink=2.5, max_kink=45,  # degrees
    same_kink=2,  # degrees: how much sharper than its Public Sans counterpart a corner may be (rounding to whole units)
    min_overshoot=5,  # units past the end points
    min_segment=4,  # units
    spike_turn=150, spike_piece=8,  # degrees, units
    inherit_distance=1.5,  # units
)

# glyph name -> {kind: allowed number of cases above Public Sans}, each with its measured reason.
EXEMPT = {
    # The turned comma mark's head meets its tail at the drawn angle (44 degrees one way at Thin, 13.5 the other at Black),
    # so some weights between pass through 6 to 10 degrees. Smoothing every master would give the mark an S-shaped neck.
    "uni0312": {"corner": 1},
}

# A letter with a hook piece is decomposed in the static fonts, and Public Sans has no glyph of that name. It may have the
# cases its base letter has in the same font at the same points (within `LIMITS.inherit_distance`), and no other.
HOOKED = {"K_horncomb": "K", "T_horncomb": "T", "k_horncomb": "k", "t_horncomb": "t", "tmod_horncomb": "uni1D57",
          "S_horncomb_macroncomb": "S", "s_horncomb_macroncomb": "s", "smod_horncomb_macroncomb": "uni02E2",
          "S_horncomb": "S", "s_horncomb": "s", "smod_horncomb": "uni02E2", "dmod_horncomb": "uni1D48",
          "l_horncomb": "l", "l_horncomb.ss02": "l.ss02"}

def base_name(name):
    """The glyph an alternate is built on: j.ss03 -> j, one.cv06.dnom -> one.dnom."""
    return re.sub(r"\.(ss|cv)\d\d", "", name)


KNOWN = ROOT / "tests" / "data" / "outline-known-failures.tsv"
SAME_POINT = 0.5  # units: a listed case and a found one at this distance are the same case
SAME_SIZE = 0.05  # rounding of the sizes in the list


def load_known():
    """{(static, glyph): [(kind, (x, y), size)]} from the list of known failures."""
    known = {}
    for line in KNOWN.read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#"):
            static, name, kind, x, y, size = line.split("\t")
            known.setdefault((static, name), []).append((kind, (float(x), float(y)), float(size)))
    return known


def style_of(static):
    """('Regular', True) for 'Italic', ('Bold', False) for 'Bold', ('Thin', True) for 'ThinItalic'."""
    italic = static.endswith("Italic")
    return (static.removesuffix("Italic") or "Regular", italic)


def worse(kind, found, listed):
    """True when a found case is worse than the listed one: shorter segments, wider overshoots, sharper corners and spikes."""
    return found < listed - SAME_SIZE if kind == "short segment" else found > listed + SAME_SIZE


def against_known(extra, listed):
    """(cases not covered by the list, listed cases not found) for the cases of one static."""
    unlisted, left = [], {(name, i) for name, entries in listed.items() for i in range(len(entries))}
    for name, found in extra.items():
        for kind, (x, y), size in found:
            entries = listed.get(name, [])
            index = next((i for i, (k, (lx, ly), _) in enumerate(entries)
                          if k == kind and math.dist((x, y), (lx, ly)) <= SAME_POINT and (name, i) in left), None)
            if index is None or worse(kind, size, entries[index][2]):
                unlisted.append((name, kind, (x, y), size))
            if index is not None:
                left.discard((name, index))
    return unlisted, sorted(left)


def composite_names(weight, italic):
    glyf = TTFont(static_path(weight, italic))["glyf"]
    return {name for name in glyf.keys() if glyf[name].isComposite()}


def reference_font(weight, italic):
    style = "Italic" if italic and weight == "Regular" else weight + ("Italic" if italic else "")
    path = REFERENCE / f"PublicSans-{style}.otf"
    assert path.is_file(), (f"{path} is missing: run `make build/public-sans-reference/fonts/ttf` "
                            f"to fetch Public Sans {PUBLIC_SANS_COMMIT}")
    return TTFont(path)


@pytest.mark.parametrize("weight,italic", STATICS, ids=STATIC_IDS)
def test_no_outline_fault_beyond_public_sans(weight, italic):
    font = TTFont(static_path(weight, italic, "otf"))
    extra = extra_faults(font, reference_font(weight, italic), composite_names(weight, italic),
                         limits=LIMITS, base_name=base_name, exempt=EXEMPT, hooked=HOOKED)
    static = static_path(weight, italic, "otf").stem.removeprefix(f"{FAMILY}-")
    listed = {name: cases for (s, name), cases in load_known().items() if s == static}
    unlisted, gone = against_known(extra, listed)
    cases = [f"{name}: {kind} at ({x:g}, {y:g}), {size}" for name, kind, (x, y), size in unlisted]
    assert not cases, f"{len(cases)} cases not in the list or worse than listed:\n" + "\n".join(cases)
    stale = [f"{name}: {listed[name][i][0]} at {listed[name][i][1]}" for name, i in gone]
    assert not stale, "listed cases that are gone (delete them from the list):\n" + "\n".join(stale)


def test_a_case_that_is_new_worse_or_gone_is_reported():
    """The list covers a case once, accepts a smaller one, and reports a new, a worse and a vanished one."""
    listed = {"Euro": [("corner", (10.0, 20.0), 8.0), ("short segment", (5.0, 5.0), 3.0)]}
    same = {"Euro": [("corner", (10.0, 20.0), 8.0), ("short segment", (5.0, 5.0), 3.0)]}
    assert against_known(same, listed) == ([], [])
    better = {"Euro": [("corner", (10.0, 20.0), 6.0), ("short segment", (5.0, 5.0), 3.5)]}
    assert against_known(better, listed) == ([], [])
    new = {"Euro": [*same["Euro"], ("corner", (90.0, 20.0), 4.0)], "oslash": [("corner", (1.0, 1.0), 3.0)]}
    assert [name for name, *_ in against_known(new, listed)[0]] == ["Euro", "oslash"]
    sharper = {"Euro": [("corner", (10.0, 20.0), 9.0), ("short segment", (5.0, 5.0), 3.0)]}
    assert [kind for _, kind, *_ in against_known(sharper, listed)[0]] == ["corner"]
    shorter = {"Euro": [("corner", (10.0, 20.0), 8.0), ("short segment", (5.0, 5.0), 2.0)]}
    assert [kind for _, kind, *_ in against_known(shorter, listed)[0]] == ["short segment"]
    assert against_known({"Euro": [same["Euro"][0]]}, listed) == ([], [("Euro", 1)])
    # one listed case covers one found case: a second case at the same point is a new one
    twice = {"Euro": [same["Euro"][0], same["Euro"][0], same["Euro"][1]]}
    assert len(against_known(twice, listed)[0]) == 1


def test_the_known_failures_are_not_inherited():
    """Public Sans has no case of a listed kind within 15 units of a listed point, so no entry hides one it shares."""
    reference = {}
    for (static, name), cases in load_known().items():
        font = reference.setdefault(static, reference_font(*style_of(static)))
        theirs = reference_faults(font.getGlyphSet(), name, LIMITS, base_name)
        for kind, (x, y), size in cases:
            near = [case for case in theirs if case[0] == kind and math.hypot(case[1][0] - x, case[1][1] - y) <= 15]
            assert not near, f"{static} {name}: {kind} at ({x:g}, {y:g}) is inherited"


def test_a_hooked_letter_inherits_only_the_cases_of_its_base_at_the_same_points():
    base = [("missing extreme", (414.0, -2.0), 6.5), ("corner", (700.0, 640.0), 3.3)]
    assert without_base_cases(list(base), base, LIMITS) == []
    assert without_base_cases([base[0]], base, LIMITS) == []
    moved = [("missing extreme", (414.0 + 40, -2.0), 6.5)]  # the same case in another place: new
    assert without_base_cases(moved, base, LIMITS) == moved
    kink = [("corner", (900.0, 900.0), 3.0)]  # a new kink in the hook
    assert without_base_cases([*base, *kink], base, LIMITS) == kink
    assert without_base_cases([base[0], base[0]], base, LIMITS) == [base[0]]  # one base case answers one case


@pytest.mark.parametrize("degrees", [0, 3, 25])
def test_a_planted_corner_in_a_hooked_letter_is_found_and_its_inherited_cases_are_not(degrees):
    """k_horncomb answers the cases of k at the same points, so a kink turned into its curve is the only case reported."""
    font = TTFont(static_path("Regular", True, "otf"))
    glyphs = font.getGlyphSet()
    pen = DecomposingRecordingPen(glyphs)
    glyphs["k_horncomb"].draw(pen)
    operations = list(pen.value)

    def smooth_join(i):
        (op, args), (this, points) = operations[i - 1], operations[i]
        if this != "curveTo" or op == "moveTo" or points[0] == args[-1]:
            return False
        joined = turn((operations[i - 2][1][-1], *args), (args[-1], *points))
        return joined is not None and joined < 0.6

    index = next(i for i in range(2, len(operations)) if operations[i - 2][1] and smooth_join(i))
    previous = operations[index - 1][1][-1]
    first, second, end = operations[index][1]
    angle = math.radians(degrees)
    dx, dy = first[0] - previous[0], first[1] - previous[1]
    operations[index] = ("curveTo", ((previous[0] + dx * math.cos(angle) - dy * math.sin(angle),
                                      previous[1] + dx * math.sin(angle) + dy * math.cos(angle)), second, end))

    class Planted:
        def draw(self, out):
            for op, args in operations:
                getattr(out, op)(*args)

    class PlantedFont:
        def getGlyphOrder(self):
            return ["k_horncomb"]

        def getGlyphSet(self):
            return {"k_horncomb": Planted(), "k": glyphs["k"]}

    found = extra_faults(PlantedFont(), reference_font("Regular", True), set(),
                         limits=LIMITS, base_name=base_name, exempt=EXEMPT, hooked=HOOKED)
    reported = [point for kind, point, _ in found.get("k_horncomb", []) if kind == "corner"]
    assert (previous in reported) == (degrees > 0), found


def test_a_release_of_1_0_0_or_later_has_no_known_failures():
    if release_needs_empty_baseline((ROOT / "CHANGELOG.md").read_text(encoding="utf-8")):
        left = sum(len(cases) for cases in load_known().values())
        assert left == 0, f"{left} outline cases still listed"


@pytest.mark.parametrize("degrees", [5, 25])
@pytest.mark.parametrize("name,planted_on", [("o", "o"), ("t_t", "o"), ("j.ss03", "j.ss03")],
                         ids=["letter", "ligature", "alternate"])
def test_a_planted_corner_is_found(name, planted_on, degrees):
    """A copy of a glyph with one handle turned off its tangent is reported, also under a name Public Sans lacks."""
    font = TTFont(static_path("Regular", False, "otf"))
    reference = reference_font("Regular", False)
    pen = DecomposingRecordingPen(font.getGlyphSet())
    font.getGlyphSet()[planted_on].draw(pen)
    operations = list(pen.value)

    def smooth_join(i):
        (op, args), (this, points) = operations[i - 1], operations[i]
        if this != "curveTo" or op == "moveTo" or points[0] == args[-1]:
            return False
        angle = turn((operations[i - 2][1][-1], *args), (args[-1], *points))
        return angle is not None and angle < 0.6

    index = next(i for i in range(2, len(operations)) if operations[i - 2][1] and smooth_join(i))
    previous = operations[index - 1][1][-1]
    first, second, end = operations[index][1]
    angle = math.radians(degrees)
    dx, dy = first[0] - previous[0], first[1] - previous[1]
    turned = (previous[0] + dx * math.cos(angle) - dy * math.sin(angle),
              previous[1] + dx * math.sin(angle) + dy * math.cos(angle))
    operations[index] = ("curveTo", (turned, second, end))

    class Planted:
        def draw(self, out):
            for op, args in operations:
                getattr(out, op)(*args)

    class PlantedFont:
        def getGlyphOrder(self):
            return [name]

        def getGlyphSet(self):
            return {name: Planted()}

    found = extra_faults(PlantedFont(), reference, set(), limits=LIMITS, base_name=base_name, exempt=EXEMPT, hooked=HOOKED)
    reported = [point for kind, point, _ in found.get(name, []) if kind == "corner"]
    assert previous in reported, found  # the planted join itself, not a case the glyph already had


@pytest.mark.parametrize("length", [3, 7])
def test_a_planted_spike_is_found(length):
    """A line that runs a few units past its corner and doubles back is reported, also across a repeated point."""
    operations = [("moveTo", ((0, 0),)), ("lineTo", ((500, 0),)), ("lineTo", ((500, 700),)), ("lineTo", ((500, 700),)),
                  ("lineTo", ((500, 700 + length),)), ("lineTo", ((499, 700),)), ("lineTo", ((0, 700),)),
                  ("closePath", ())]

    class Planted:
        def draw(self, out):
            for op, args in operations:
                getattr(out, op)(*args)

    spikes = [point for kind, point, _ in faults({"o": Planted()}, "o", LIMITS) if kind == "spike"]
    assert spikes == [(500, 700 + length)]
