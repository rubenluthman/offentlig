"""The rule for a pair of plain (unaccented) characters."""
from typeface_production.checks import pair_rules as R

from accents import rules


def plain_violation(a, b, gap):
    return R.plain_violation(a, b, gap, rules())
