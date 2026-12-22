"""The rule for a pair of plain (unaccented) characters."""
from plain_lists import FLOOR, LEFT_OUT


def plain_violation(a, b, gap):
    """None, or (pair, gap) when a pair of plain characters is closer than 30 units and is not in `LEFT_OUT`."""
    if gap < FLOOR and not any(rule(a, b) for rule in LEFT_OUT.values()):
        return (a + b, round(float(gap)))
    return None
