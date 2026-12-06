"""A letter with a mark never sits closer to its neighbor than the same pair with the plain letter does (K24).

The white of a pair is measured at the x-height, where a caron, an acute or an underscore has no ink, so a fit by that white pulls the next
glyph in under the mark (Black `ľ.` came out at 40 units against 185 for `l.`; it read as "L."). The rule compares the body gaps: the nearest
ink with every mark component (GDEF class 3) left out of both glyphs. In letter pairs, and beside quotes and underscores, a pair with a marked
glyph keeps a body gap of at least that of the base pair (each marked glyph replaced by its base component, with its own kerning), less 1
unit; where the 0.9.0 marked-letter fit changed the pair, the smaller of that and its gap before the fit (`data/marked-letter-gaps.json.gz`,
written once). Dashes after a marked letter and `.case` delimiters beside one are fitted to the floor like other punctuation, not by body
gap. The kerning is the compiled GPOS as HarfBuzz shapes it, at all 18 statics, over every marked letter in every form the feature sets
shape (`tests/body_gap.py`), and compiled kerning is rounded, so the test allows 1 more unit.

`data/marked-letter-baseline.tsv.xz` lists the pairs under the rule that are left for the 1.0.0 refit, with their body gaps
(`scripts/write_pair_baselines.py marked`). A pair under the rule that is not listed, or more than a unit closer than listed, fails, and so
does a listed pair that holds the rule: the list only shrinks, and a pair is added only with `--accept-new`, which
`data/pair-baseline-counts.tsv` counts per static and records. Once the topmost CHANGELOG heading is a dated release of 1.0.0 or later,
the list must be empty.
"""
import pytest

from body_gap import marked_violations
from conftest import ROOT, STATIC_IDS, STATICS
from open_pairs import MARKED_BASELINE, baseline_failure, file_counts, load_listed, read_counts
from test_ink_floor import release_needs_empty_baseline


@pytest.mark.parametrize("weight,italic", STATICS, ids=STATIC_IDS)
def test_marked_pairs_keep_the_body_gap_of_their_base_pair(weight, italic):
    found, measured = marked_violations(weight, italic)
    static = STATIC_IDS[STATICS.index((weight, italic))]
    assert len(measured) > 500_000, f"only {len(measured)} marked pairs measured"
    failure = baseline_failure("marked", found, load_listed(MARKED_BASELINE, static), -1)
    assert not failure, failure


def test_the_marked_letter_baseline_is_counted():
    assert file_counts(MARKED_BASELINE) == read_counts()[1]["marked"], "run scripts/write_pair_baselines.py marked"


def test_a_release_of_1_0_0_or_later_has_an_empty_marked_letter_baseline():
    if release_needs_empty_baseline((ROOT / "CHANGELOG.md").read_text(encoding="utf-8")):
        left = sum(file_counts(MARKED_BASELINE).values())
        assert left == 0, f"{left} marked pairs still listed under the rule"
