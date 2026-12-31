#!/usr/bin/env python3
# This script is part of the Font Software and licensed under the SIL Open Font License 1.1, see LICENSE.
"""Mark the glyphs of the variable fonts whose shapes overlap: python3 scripts/overlap_flag.py fonts

A variable font keeps the shapes of a glyph apart, so that each can move, while a static font has them merged. Where two shapes overlap, some renderers
leave a white hole unless the glyph carries the overlap flag of the `glyf` table: bit 6 of the first point of a simple glyph, and bit 10 of the first
component of a composite one. The builder has no option for the flag, so the Makefile runs this after it.

It reads every .ttf and .woff2 file with a weight or another axis under the folders it is given. A static font is left as it is. A glyph counts as
overlapping when two of its shapes share ink in the default or in any master that moves it. The flag is set and never cleared.
"""

import sys
from pathlib import Path

import pathops
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables._g_l_y_f import OVERLAP_COMPOUND, flagOverlapSimple

SHARED = 1.0  # square units of ink that two shapes share before it counts, past the rounding of the outlines


def places(font, name):
    """The default and every place on the axes where a master moves the glyph, or a part of it."""
    found, left, seen = [{}], [name], set()
    while left:
        glyph = left.pop()
        if glyph in seen:
            continue
        seen.add(glyph)
        for variation in font["gvar"].variations.get(glyph, ()) if "gvar" in font else ():
            place = {axis: peak for axis, (_, peak, _) in variation.axes.items()}
            if place not in found:
                found.append(place)
        if font["glyf"][glyph].isComposite():
            left += font["glyf"][glyph].getComponentNames(font["glyf"])
    return found


def overlaps(glyphs, name):
    """Whether two shapes of the glyph share ink. Ink that shapes share is filled by the one rule for overlaps and left white by the other."""
    areas = []
    for rule in (pathops.FillType.WINDING, pathops.FillType.EVEN_ODD):
        path = pathops.Path(fillType=rule)
        glyphs[name].draw(path.getPen(glyphSet=glyphs))
        path.simplify(fix_winding=True)
        areas.append(abs(path.area))
    return areas[0] - areas[1] > SHARED


def mark(font):
    """Set the flag where it is missing. Returns the names of the glyphs that got it."""
    at, marked = {}, []
    for name in font.getGlyphOrder():
        glyph = font["glyf"][name]
        if glyph.isComposite():
            flagged = glyph.components[0].flags & OVERLAP_COMPOUND
        elif glyph.numberOfContours > 0:
            flagged = glyph.flags[0] & flagOverlapSimple
        else:
            continue
        if flagged:
            continue
        for place in places(font, name):
            key = tuple(sorted(place.items()))
            if key not in at:
                at[key] = font.getGlyphSet(location=place, normalized=True)
            if overlaps(at[key], name):
                if glyph.isComposite():
                    glyph.components[0].flags |= OVERLAP_COMPOUND
                else:
                    glyph.flags[0] |= flagOverlapSimple
                marked.append(name)
                break
    return marked


def main(folders):
    if not folders:
        print("usage: python3 scripts/overlap_flag.py FOLDER ...", file=sys.stderr)
        return 2
    for path in sorted(path for folder in folders for ending in ("*.ttf", "*.woff2") for path in Path(folder).rglob(ending)):
        font = TTFont(path, recalcTimestamp=False)
        if "fvar" in font and "glyf" in font and (marked := mark(font)):
            font.save(path, reorderTables=None if font.flavor else False)
            print(f"{path}: {len(marked)} glyphs overlap and are marked")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
