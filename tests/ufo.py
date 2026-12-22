"""The source masters, and the source names of the glyphs a built font shapes."""
from functools import lru_cache

import ufoLib2

from conftest import ufo_path


@lru_cache(maxsize=2)
def source(master):
    return ufoLib2.Font.open(ufo_path(master))


def ufo_glyph_name(font, shaped_name):
    """The source name of a shaped glyph: the built font calls encoded glyphs without a production name `uniXXXX`."""
    base, dot, suffix = shaped_name.partition(".")
    if base.startswith("uni") and len(base) in (7, 8):
        code = int(base[3:], 16)
        base = next(g.name for g in font if code in g.unicodes)
    return base + dot + suffix
