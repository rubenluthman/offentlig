"""A letter with a mark never sits closer to its neighbor than the same pair with the plain letter does (K24).

The white of a pair is measured at the x-height, where a caron, an acute or an underscore has no ink, so a fit by that white pulls the next
glyph in under the mark (Black `ľ.` came out at 40 units against 185 for `l.`; it read as "L."). The rule compares the body gaps: the nearest
ink with every mark component (GDEF class 3) left out of both glyphs. In letter pairs, and beside quotes and underscores, a pair with a marked
glyph keeps a body gap of at least the smaller of its gap before the fit and the gap of the base pair (each marked glyph replaced by its base
component, with its own kerning), less 1 unit. Dashes after a marked letter and `.case` delimiters beside one are fitted to the floor like other
punctuation, not by body gap.

`data/marked-letter-gaps.json.gz` holds the pairs the fit changed and their body gaps before it at the 18 statics. The source kerning is
interpolated between the masters the way the build does it, and compiled kerning is rounded, so the test allows 1 more unit.
"""
import pytest

from body_gap import TOLERANCE, WEIGHTS, Body, marked_pair_data
from conftest import STATICS, STATIC_IDS, static_path
from open_pairs import Kerning

DATA = marked_pair_data()
USER = {"Thin": 100, "ExtraLight": 220, "Light": 300, "Regular": 375, "Medium": 450, "SemiBold": 525, "Bold": 650, "ExtraBold": 775, "Black": 900}
MASTERS = ("Thin", "Regular", "Black")


def kerning_at(masters, source, first, second, weight):
    values = {m: masters[m].effective(source.get(first, first), source.get(second, second)) for m in MASTERS}
    if weight in MASTERS:
        return values[weight]
    low, high = ("Thin", "Regular") if USER[weight] < USER["Regular"] else ("Regular", "Black")
    t = (USER[weight] - USER[low]) / (USER[high] - USER[low])
    return (1 - t) * values[low] + t * values[high]


@pytest.mark.parametrize("weight,italic", STATICS, ids=STATIC_IDS)
def test_marked_pairs_keep_the_body_gap_of_their_base_pair(weight, italic):
    body = Body(static_path(weight, italic))
    style = "Italic" if italic else ""
    masters = {m: Kerning(m + style) for m in MASTERS}
    source = masters["Thin"].source
    column = WEIGHTS.index(weight)
    found = []
    for (slant, first, second), before in DATA.items():
        if slant != italic:
            continue
        if first not in body.order or second not in body.order:
            continue
        base_first, base_second = body.base(first), body.base(second)
        assert base_first is not None and base_second is not None, f"{first} {second} has no base glyph"
        gap = body.gap(first, second, kerning_at(masters, source, first, second, weight))
        base = body.gap(base_first, base_second, kerning_at(masters, source, base_first, base_second, weight))
        need = min(before[column], base) - TOLERANCE
        if gap < need:
            found.append((need - gap, f"{first} {second} {gap:.0f} (before {before[column]:.0f}, base pair {base:.0f})"))
    found.sort(reverse=True)
    assert not found, f"{len(found)} marked pairs closer than their base pair: " + "; ".join(text for _, text in found[:10])
