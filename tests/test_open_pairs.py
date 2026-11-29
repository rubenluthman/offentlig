"""No pair is opened wider than its floor needs once it reads as a word space (K24).

A real-word pair may open up to half a word space, an artificial pair up to 80 % of one (`tests/open_pairs.py`). Where the
nearest-ink floor of K3 needs more than that, the floor wins and the pair stays: the letter changes at 1.0.0. A pair over its limit
whose kerning is more than 6 units above the smallest that clears the floor plus 10 at the master is over-kerned, and this test fails on it, unless
lowering it to that value would close a static between two masters under its floor plus 1.5 (the kerning of those statics is the
interpolation of the two masters, so a pair that a middle weight needs keeps the value that weight needs). It runs at the
three masters of each slant, on the source kerning with the built outlines, and only for pairs where the accents are what opens the
pair (the same pair without them is within the limit).
"""
import pytest

from conftest import static_path
from open_pairs import ART_LIMIT, REAL_LIMIT, Font, Kerning, base_name, is_letter, is_real_pair, text_of
from test_ink_floor import font_floor

WEIGHT = {"Thin": 100, "ExtraLight": 220, "Light": 300, "Regular": 375, "Medium": 450, "SemiBold": 525, "Bold": 650, "ExtraBold": 775, "Black": 900}
# master -> [(neighbouring master, the statics between the two)]
SIDES = {"Thin": [("Regular", ["ExtraLight", "Light"])],
         "Regular": [("Thin", ["ExtraLight", "Light"]), ("Black", ["Medium", "SemiBold", "Bold", "ExtraBold"])],
         "Black": [("Regular", ["Medium", "SemiBold", "Bold", "ExtraBold"])]}
SLACK = 6  # units: a weight between two masters raises both flanking masters by its shortfall, which can overshoot the lower one
MASTER_FILES = {"Thin": ("Thin", False), "Regular": ("Regular", False), "Black": ("Black", False),
                "ThinItalic": ("Thin", True), "RegularItalic": ("Regular", True), "BlackItalic": ("Black", True)}


def smallest_kerning(contours, ids, advance, target):
    """The smallest kerning at or above 0 that puts the pair at least `target` units apart (None past 1024)."""
    from test_ink_floor import pair_distance

    def clears(k):
        return pair_distance(contours, ids[0], ids[1], advance + k, cap=target + 1) >= target

    if clears(0):
        return 0
    hi = 1
    while not clears(hi):
        hi *= 2
        if hi > 1024:
            return None
    lo = hi // 2
    while hi - lo > 1:
        mid = (lo + hi) // 2
        hi, lo = (mid, lo) if clears(mid) else (hi, mid)
    while not all(clears(hi + j) for j in range(1, 4)):
        hi += 1
    return hi


def held_by_a_middle_weight(middles, x, y, a, b, lowered):
    """True when a static between two masters needs more kerning than the interpolation gives with this master at `lowered`."""
    for neighbour, font, path, mine, theirs in middles:
        if a not in font.order or b not in font.order:
            continue
        needed = smallest_kerning(font.contours, (font.order[a], font.order[b]), font.hm[a][0], font_floor(path) + 1.5)
        if needed is not None and mine * lowered + theirs * neighbour.effective(x, y) < needed + 1:
            return True
    return False


@pytest.mark.parametrize("master", MASTER_FILES)
def test_no_pair_over_its_word_space_limit_is_kerned_past_what_the_floor_needs(master):
    weight, italic = MASTER_FILES[master]
    path = static_path(weight, italic)
    font = Font(path)
    kerning = Kerning(master)
    aim = font_floor(path) + 10
    style = "Italic" if italic else ""
    root = master.replace("Italic", "")
    middles = []   # (neighbouring master's kerning, middle static font, its path, weight of this master, weight of the neighbour)
    for other, weights in SIDES[root]:
        neighbour = Kerning(other + style)
        for w in weights:
            toward_other = (WEIGHT[w] - WEIGHT[root]) / (WEIGHT[other] - WEIGHT[root])
            middles.append((neighbour, Font(static_path(w, italic)), static_path(w, italic), 1 - toward_other, toward_other))
    plain_cache = {}
    over_kerned = []
    for x, y, value in kerning.pairs_from(50):
        a, b = kerning.names.get(x, x), kerning.names.get(y, y)
        if a not in font.order or b not in font.order:
            continue
        t1, t2 = text_of(a, font.rev, kerning.names), text_of(b, font.rev, kerning.names)
        if t1 is None or t2 is None:
            continue
        letters = is_letter(t1) and is_letter(t2)
        white, _ = font.white(a, b, font.hm[a][0] + value, letters)
        if white is None:
            continue
        limit = REAL_LIMIT if is_real_pair(t1, t2) else ART_LIMIT
        if white / font.word <= limit:
            continue
        p1, p2 = base_name(font, a, t1), base_name(font, b, t2)
        if p1 is not None and p2 is not None:
            if (p1, p2) not in plain_cache:
                plain = kerning.effective(kerning.source.get(p1, p1), kerning.source.get(p2, p2))
                w, _ = font.white(p1, p2, font.hm[p1][0] + plain, letters)
                plain_cache[(p1, p2)] = None if w is None else w / font.word
            if plain_cache[(p1, p2)] is not None and plain_cache[(p1, p2)] > limit:
                continue
        need = smallest_kerning(font.contours, (font.order[a], font.order[b]), font.hm[a][0], aim)
        if need is not None and need + SLACK < value and not held_by_a_middle_weight(middles, x, y, a, b, need):
            over_kerned.append(f"{t1}{t2} {value} (floor + 10 needs {need}, {white / font.word:.0%} of a word space)")
    assert not over_kerned, f"{len(over_kerned)} pairs over their limit and kerned past the floor: " + "; ".join(over_kerned[:10])
