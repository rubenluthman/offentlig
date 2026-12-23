"""The hook on `K T k t S s l` with horn keeps clear of the text after it (D44).

The distance is measured between the two outlines in any direction, as the pair floor measures it.
A horn sequence keeps at least half the `oo` distance of its font (twice the floor) to every text
after it, or the distance the same letters keep without the horn where that is already less.
"""
import numpy as np
import pytest

from conftest import STATIC_IDS, STATICS, static_path
from typeface_production.checks.floor_pairs import Units
from typeface_production.checks.ink import fast_distance
from floor import FLOOR_SHARE, font_of, pair_texts
from horn_lists import ALTERNATES, HORN, SEQUENCES, TOLERANCE

SETS = [(None, SEQUENCES)] + [({feature: True}, sequences) for feature, sequences in ALTERNATES.items()]


@pytest.mark.parametrize("weight, italic", STATICS, ids=STATIC_IDS)
def test_horn_keeps_clear_of_the_next_text(weight, italic):
    path = static_path(weight, italic)
    font = font_of(path)
    clear = 2 * font.floor(FLOOR_SHARE)

    def bare(sequence, after):
        """The distance from the sequence without its horn to the same text."""
        first = sequence.replace(HORN, "")
        cut = len(font.shape(first, features))
        pen, outlines = 0, []
        for gid, advance, x, y in font.shape(first + after, features):
            outlines.append([c + (pen + x, y) for c in font.contours(gid)])
            pen += advance
        return fast_distance([c for g in outlines[:cut] for c in g], [c for g in outlines[cut:] for c in g], cap=clear + 1)

    bad = []
    after = list(pair_texts(path))
    for features, sequences in SETS:
        units = Units(font, after + [s for s in sequences if s not in after], features)
        texts = units.texts
        left = np.repeat([units.index[s] for s in sequences], len(after))
        right = np.tile(np.arange(len(after)), len(sequences))
        for a, b, distance, _, _ in units.below(left, right, floor=clear):
            had = bare(texts[a], texts[b])
            if distance < min(clear, had) - TOLERANCE:
                bad.append((texts[a], texts[b], round(float(distance)), float(f"{had:.0f}")))
    bad.sort(key=lambda row: row[2])
    assert not bad, f"{len(bad)} horn pairs closer than {clear:.0f} (sequence, next text, distance, without horn): {bad[:20]}"
