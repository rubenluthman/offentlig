"""The body gap helper takes the body of a letter with a drawn horn (D44) as its base letter, and checks that base lies inside the glyph."""
from functools import lru_cache

import numpy as np
import pytest

from body_gap import Body
from conftest import built_name, static_path
from typeface_production.checks.ink import Polyline, fast_distance

HOSTS = ["K_horncomb", "T_horncomb", "k_horncomb", "t_horncomb", "tmod_horncomb", "S_horncomb_macroncomb", "s_horncomb_macroncomb", "smod_horncomb_macroncomb",
         "S_horncomb", "s_horncomb", "smod_horncomb", "dmod_horncomb", "l_horncomb"]
NEXT = ["H", "I", "E", "n", "o", "l", "x"]


@lru_cache(maxsize=1)
def regular():
    return Body(static_path("Regular", False))


def own_ink(body, name):
    pen = Polyline(body.gs, body.tt["head"].unitsPerEm)
    body.gs[name].draw(pen)
    return [np.array(c, dtype=float) for c in pen.contours if len(c) > 1]


@pytest.mark.parametrize("name", HOSTS)
def test_the_body_of_a_horned_letter_is_its_base_letter(name):
    body = regular()
    base = body.by_name(built_name(name))
    assert base is not None, name
    assert body.contours(built_name(name)) is not None and len(body.contours(built_name(name))) == len(body.contours(base))


@pytest.mark.parametrize("name", HOSTS)
def test_a_body_with_the_horn_would_change_the_gap(name):
    """Planted fault: the hooked glyph's own ink as the body moves the gap to some neighbor by more than 10 units, so the helper would
    have measured the hook as body."""
    body = regular()
    horned = built_name(name)
    own, base = own_ink(body, horned), body.contours(horned)
    worst = 0.0
    for text in NEXT:
        other = body.contours(built_name(text))
        at = body.hm[horned][0]
        right = [c + (at, 0) for c in other]
        worst = max(worst, abs(float(fast_distance(own, right, 400.0)) - float(fast_distance(base, right, 400.0))))
    assert worst > 10, (name, worst)


@pytest.mark.parametrize("name", HOSTS)
def test_a_base_letter_that_moved_is_found(name):
    """Planted fault: the base letter 20 units off its place in the hooked glyph fails the inside check."""
    body = Body(static_path("Regular", False))
    horned = built_name(name)
    base = body.by_name(horned)
    body._contours[base] = [c + (20, 0) for c in body.contours(base)]
    with pytest.raises(ValueError, match="outside the glyph's ink"):
        body.contours(horned)
