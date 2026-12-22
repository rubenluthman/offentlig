"""The typed sequences that `ccmp_typed` composes into one glyph, and the parts of such a glyph in a built font."""
import re
from functools import cache
from pathlib import Path

import ufoLib2

from conftest import built_name

SOURCE = Path(__file__).resolve().parent.parent / "sources" / "OffentligSans-Regular.ufo"


@cache
def sequences():
    """{source name of the composite: text that types it}."""
    font = ufoLib2.Font.open(SOURCE)
    lookup = re.search(r"lookup ccmp_typed \{(.*?)\} ccmp_typed;", font.features.text, re.S).group(1)
    out = {}
    for parts, name in re.findall(r"sub ([^;\[\]']+?) by (\S+);", lookup):
        # `dblgravecomb.narrow` is the double grave `ccmp` has already narrowed
        out[name] = "".join(chr(font[p.split(".")[0]].unicodes[0]) for p in parts.split())
    assert len(out) == 72, len(out)  # a new composite belongs in D42 and here
    return out


@cache
def _built():
    names = set(sequences()) | {n + s for n in sequences() for s in (".ss02", ".ss03", ".cv05")}
    return {built_name(n) for n in names}


def expand(font, items):
    """Shaped items `(glyph, x advance, x offset, y offset)` with each composed sequence split back into its letter and marks."""
    out = []
    for name, advance, x, y in items:
        if name not in _built():
            out.append((name, advance, x, y))
            continue
        for index, part in enumerate(font["glyf"][name].components):
            out.append((part.glyphName, 0 if index else advance, x + part.x - (advance if index else 0), y + part.y))
    return out
