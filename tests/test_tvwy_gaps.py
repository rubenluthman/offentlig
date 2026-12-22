"""Typed `ị̃ ị̄ ɨ̃ ɨ̄ ị̏ ɨ̏` kern like the precomposed `ĩ ī ȉ` (K21, K23).

The nearest-ink floor of `test_ink_floor.py` holds every pair of the capitals of the kern1 groups `T`, `V` and `Y` before `ȑ ȓ`, `ȁ ȅ ȍ ȕ`,
`ȃ ȇ ȏ ȗ`, `ȉ` and `ĩ ī ĭ ǐ` at all 18 statics, with and without `ss03` and `cv04`. The ceilings that this file held on the highest row gap
of each group (the fit of 0.8.0 to a 40-unit aim, then floor + 10) are retired: since 0.9.0 the pairs are fitted to the floor plus 10 and may
open at most half (real-word pairs) or 80 % (artificial pairs) of a word space, and `test_open_pairs.py` holds that (K24). A pair above an
old ceiling is either inside its limit or has no kerning to lower (`Ẇȇ Ẇȏ Ẇȗ Ẇȃ Ỵĩ`: kerning 0 where the floor needs 0).
"""
import pytest

from conftest import static_path
from typeface_production.checks.pairs import PairTable
from conftest import ALL_FONTS, ALL_IDS
from ufo import source

FEATURE_SETS = [{}, {"ss03": True}]


def left_capitals():
    """Every encoded capital in the kern1 groups of T, V (W sits in it) and Y."""
    font = source("Regular")
    out = []
    for group in ("public.kern1.T", "public.kern1.V", "public.kern1.Y"):
        for name in font.groups[group]:
            if name in font and font[name].unicodes:
                out.append(chr(font[name].unicodes[0]))
    return sorted(set(out))


TYPED_I = {"ị̃": "ĩ", "ị̄": "ī", "ɨ̃": "ĩ", "ɨ̄": "ī", "ị̏": "ȉ", "ɨ̏": "ȉ"}


@pytest.mark.parametrize("weight,italic", ALL_FONTS, ids=ALL_IDS)
def test_typed_i_with_tilde_or_macron_kerns_like_the_precomposed_letter(weight, italic):
    """`ị̃ ị̄ ɨ̃ ɨ̄ ị̏ ɨ̏` (typed, shaped to one glyph by `ccmp`) have the advance and side bearing of `ĩ ī ȉ`, so `T V W Y` and the other
    capitals of their kern1 groups kern before them exactly as before `ĩ ī ȉ`, with and without `ss03`."""
    path = static_path(weight, italic)
    lefts = left_capitals()
    wrong = []
    for features in FEATURE_SETS:
        table = PairTable(path, features, lefts + list(TYPED_I) + list(TYPED_I.values()))
        idx = table.index
        names = [c for c in lefts if c in idx]
        left = [idx[c] for c in names]
        for typed, plain in TYPED_I.items():
            assert typed in idx, (typed, "does not shape to one glyph")
            assert table.advance[idx[typed]] == table.advance[idx[plain]], (typed, plain)
            typed_kern = table.kerning(left, [idx[typed]])[:, 0]
            plain_kern = table.kerning(left, [idx[plain]])[:, 0]
            wrong += [(c + typed, k, c + plain, p, features) for c, k, p in zip(names, typed_kern, plain_kern) if k != p]
    assert wrong == []
