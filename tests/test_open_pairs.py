"""Kerning and spacing open no pair past its word-space limit beyond what is listed, and no accented pair is kerned past its floor (K24).

A real-word pair may open up to half a word space, an artificial pair up to 80 % of one. Two tests hold that; this font's values are in
`tests/open_pairs.py`, the measure in `typeface_production.checks.open_pairs`.

The white of a pair is the narrowest white between the ink of the two glyphs over the heights both inks share, with the pair's kerning. A
word space is the white in `i i` at y = 250 (the x-height band). A pair of two letters that words of some language put side by side is a
real-word pair; any other pair is artificial. A pair of a lowercase letter before a capital counts as real only with 10 such words, other
letter pairs with 3. A pair of two non-letters is real when both are digits, punctuation or currency signs. A quote mark or the underscore
is measured only where the other glyph faces 80 % of its height.

The limit itself: every pair of glyphs of the pair texts, with every feature set of `open_pairs.PAIR_SETS`, is measured on the compiled fonts
as HarfBuzz shapes it, at all 18 statics, however it was opened: by kerning, by no kerning or by side bearings. Quotes and the underscore
are left out (K24). `data/limit-baseline.tsv.xz` lists the pairs over their limit with their white (`scripts/write_pair_baselines.py limit`),
for whatever reason: the floor of K3 needs it, the marked-letter rule needs it, or nothing has fitted the pair yet. A pair over its limit that
is not listed, or wider than listed by more than a unit, fails, and so does a listed pair that is within its limit: the list only shrinks,
and a pair is added only with `--accept-new`, which `data/pair-baseline-counts.tsv` counts per static and records.

The kerning past the floor: where the floor needs more than the limit allows, the floor wins and the pair stays. A pair over its limit
whose kerning is more than 6 units above the smallest that clears the floor plus 10 at the master is over-kerned, and the test fails on it,
unless lowering it to that value would close a static between two masters under its floor plus 1.5 (the kerning of those statics is the
interpolation of the two masters, so a pair that a middle weight needs keeps the value that weight needs). It runs at the three masters of
each slant, on the source kerning with the built outlines, and only for pairs where the accents are what opens the pair (the same pair
without them is within the limit). It covers every positive kern, measures a quote or the underscore only beside a glyph that faces 80 % of its height, and leaves a pair alone when lowering
it to its need would break the marked-letter rule of `test_marked_letter_gaps.py` at the master or at a static between two masters, in which case it may keep the smallest kerning that keeps that rule (found by search with the same check), and is over-kerned when
kerned more than 6 units above that (a marked pair with no gap from before the fit is held by the gap of its base pair alone, as that test holds it). A hook sequence
(`test_horn_room.py`) before a text that test measures is held the same way: its need is also what that test asks at the master and at the statics
between (`horn_need`); before any other text it keeps its floor need only.
The pairs that fail it today are listed in `data/overkerned-baseline.tsv.xz` by master, with their kerning (`scripts/write_pair_baselines.py
overkerned`): a pair not listed, or listed and kerned more than a unit more, fails, and so does a listed pair that no longer fails, so the list only shrinks.
When the topmost CHANGELOG heading is a dated release of 1.0.0 or later, the list must be empty.
"""
import math
from pathlib import Path

import pytest

from conftest import MASTER_FILES, STATICS, STATIC_IDS, static_path
from open_pairs import (LIMIT_BASELINE, Font, Kerning, Measure, base_name, baseline_failure,
                        file_counts, is_real_pair, load_listed, read_counts, text_of, OVERKERNED_BASELINE)
from floor import font_floor, release_needs_empty_baseline
from overkerned import horn_letter, horn_need, over_kerned_pairs, smallest_kerning

ROOT = Path(__file__).resolve().parent.parent



@pytest.mark.parametrize("master", MASTER_FILES)
def test_no_pair_over_its_word_space_limit_is_kerned_past_what_the_floor_needs(master):
    found = {(x, y): math.ceil(value) for x, y, value, *_ in over_kerned_pairs(master)}
    failure = baseline_failure("overkerned", found, load_listed(OVERKERNED_BASELINE, master), 1)
    assert not failure, failure


def test_the_horn_need_covers_a_second_letter_stored_in_the_other_mark_order():
    """`ṛ̏` is stored decomposed in the text list and composed in the kerning: the horn room still counts toward the need (K24)."""
    path = static_path("Thin", False)
    font, kerning = Font(path), Kerning("Thin")
    a, b = "T_horncomb", "rdotbelow_dblgravecomb"
    t1, t2 = text_of(a, font.rev, kerning.names), text_of(b, font.rev, kerning.names)
    letter = horn_letter(font, a, t1, t2, path)
    assert letter is not None, f"{t1}{t2} is not measured against the horn room"
    floor_need = smallest_kerning(font.contours, (font.order[a], font.order[b]), font.hm[a][0], font_floor(path) + 10)
    need = horn_need(font, path, a, b, letter, kerning.effective(kerning.source.get(letter, letter), kerning.source.get(b, b)))
    assert need > floor_need, f"horn need {need} is not above the floor need {floor_need}"


def test_the_overkerned_baseline_is_counted():
    assert file_counts(OVERKERNED_BASELINE) == read_counts()[1]["overkerned"], "run scripts/write_pair_baselines.py overkerned"


def test_a_release_of_1_0_0_or_later_has_an_empty_overkerned_baseline():
    if release_needs_empty_baseline((ROOT / "CHANGELOG.md").read_text(encoding="utf-8")):
        left = sum(file_counts(OVERKERNED_BASELINE).values())
        assert left == 0, f"{left} pairs over their limit are still kerned past what the floor needs"


@pytest.mark.parametrize("weight,italic", STATICS, ids=STATIC_IDS)
def test_no_pair_is_over_its_word_space_limit_unless_listed(weight, italic):
    measure = Measure(weight, italic)
    static = STATIC_IDS[STATICS.index((weight, italic))]
    assert measure.measured.sum() > 1_000_000, f"only {measure.measured.sum()} pairs measured"
    failure = baseline_failure("limit", measure.over, load_listed(LIMIT_BASELINE, static), 1)
    assert not failure, failure


def test_the_limit_baseline_is_counted():
    assert file_counts(LIMIT_BASELINE) == read_counts()[1]["limit"], "run scripts/write_pair_baselines.py limit"


def test_a_ligature_beside_punctuation_is_a_real_pair_like_its_facing_letter():
    """`f_t` before a dash has the limit of `t` before it, and after a quote that of `f`, not the limit of an artificial pair."""
    assert is_real_pair("t", "\u2014") and is_real_pair("ft", "\u2014") and is_real_pair("fft", "\u2014")
    assert is_real_pair("\u201c", "f") and is_real_pair("\u201c", "ft") and is_real_pair("\u201c", "tt")


def test_a_ligature_is_compared_with_the_plain_letter_that_faces_its_neighbor():
    font = Font(static_path("Regular", False))
    assert base_name(font, "f_t", "ft", last=True) == "t" and base_name(font, "f_t", "ft") == "f"
    assert base_name(font, "f_f_t", "fft", last=True) == "t" and base_name(font, "t_f", "tf", last=True) == "f"
    assert base_name(font, "eacute", "\u00e9", last=True) == "e"
