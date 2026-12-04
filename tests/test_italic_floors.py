"""The nearest-ink floor of the italic statics (K3): a quarter of the `oo` distance of the same font. `test_ink_floor.py` pins the upright ones.

The floor is measured from the font, so a change that tightens the italic `oo` would lower every italic floor with no other test failing.
"""
import pytest

from test_ink_floor import static_floor

FLOORS = {
    "Thin": 54.6, "ExtraLight": 50.8, "Light": 48.3, "Regular": 45.9, "Medium": 43.9,
    "SemiBold": 41.4, "Bold": 37.6, "ExtraBold": 33.4, "Black": 29.7,
}


@pytest.mark.parametrize("weight", FLOORS)
def test_the_italic_floor_follows_the_weight(weight):
    assert static_floor(weight, True) == pytest.approx(FLOORS[weight], abs=0.1)
