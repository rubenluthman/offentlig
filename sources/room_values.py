"""A fontmake filter for the static fonts: it gives the accent room of `kern` the values of the font's own weight.

`features.fea` holds each value at the three masters, as `(wght=100:10 wght=400:20 wght=900:50)`. A variable font keeps all three. A static font is
made from an interpolated UFO, whose features are a copy of the Regular master's, and feaLib would leave it no value of its own."""
import re

from fontTools.misc.roundTools import otRound
from ufo2ft.filters import BaseFilter

MASTERS = {100: 100, 400: 375, 900: 900}  # the `wght` of each master, and its weight in the designspace


def value_at(values, weight):
    """The value at a designspace weight, on the straight line between the masters beside it. `values`: {`wght`: value}."""
    points = sorted((MASTERS[wght], value) for wght, value in values.items())
    (low, first), (high, second) = points[:2] if weight <= points[1][0] else points[1:]
    return otRound(first + (second - first) * (weight - low) / (high - low))


class RoomValuesFilter(BaseFilter):
    def __call__(self, font, glyphSet=None):
        weight = dict(font.lib["designspace.location"])["Weight"]
        font.features.text = re.sub(
            r"\((?:wght=\d+:-?\d+ ?){3}\)",
            lambda found: str(value_at({int(wght): int(value) for wght, value in re.findall(r"wght=(\d+):(-?\d+)", found[0])}, weight)),
            font.features.text)
        return set()  # no glyph changed
