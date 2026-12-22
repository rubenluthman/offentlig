"""A letter with a mark kerns no tighter than its base letter after an opening quote, a low quote or the underscore (K24).

The marks `‘ “` and `_` have no ink at the x-height where the white of a pair is measured, so a fit by that white reads a
huge gap and pulls the letter under or past the mark (`_Ạ` -708 at Thin, `‘ẃ` -487 against +60 for `‘w`). The mark of the letter
sits above or below the base letter, so the base letter's value is the tightest the pair may be.
"""
import pytest

from conftest import STATICS, STATIC_IDS, static_path
from opening_marks import FEATURES, LEFT, marked_letters
from typeface_production.checks.spans import Shaper


def tighter_than_base(path, features):
    shaper = Shaper(path)
    found = []
    for left in LEFT:
        for letter, base in marked_letters(path):
            if len(shaper.shape(letter, features)) != 1:
                continue
            marked, plain = shaper.kern(left + letter, features), shaper.kern(left + base, features)
            if marked < plain:
                found.append(f"{left}{letter} {marked} (base {plain})")
    return found


@pytest.mark.parametrize("features_name", FEATURES)
@pytest.mark.parametrize("weight,italic", STATICS, ids=STATIC_IDS)
def test_letters_with_marks_kern_no_tighter_than_their_base_after_an_opening_quote_or_underscore(weight, italic, features_name):
    found = tighter_than_base(static_path(weight, italic), FEATURES[features_name])
    assert not found, f"{len(found)} pairs tighter than the base letter: " + "; ".join(found[:10])
