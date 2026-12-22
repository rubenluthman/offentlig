#!/usr/bin/env python3
"""Add the f/t crossbar ligatures to the six master UFOs (design decision P14, exception for joined crossbars).

Each ligature `f_f`, `f_t`, `t_t`, `t_f` and the eight three-letter chains is the font's own letters as components, set where the
kerned pair sits today (the letters keep their spacing: each advance and kern is rounded as the build rounds it, and `f_f` before `i`
or `l` gets a kerning exception that makes the word as wide as `f` before the `fi` or `fl` ligature), plus one four-point bridge between each two crossbars that fills the gap
from the end of one bar to the start of the next. The bridge points follow the bar ends of each master, so the contour is
compatible across the masters. Run it once per checkout: it refuses to run when the glyphs exist.
"""
import itertools
import sys
from pathlib import Path

import ufoLib2
from fontTools.misc.roundTools import otRound
from ufoLib2.objects import Anchor, Component, Contour, Glyph, Point

SOURCES = Path(__file__).resolve().parent.parent / "sources" / "OffentligSans"
MASTERS = ("Thin", "Regular", "Black", "ThinItalic", "RegularItalic", "BlackItalic")
SEQUENCES = ["".join(p) for n in (2, 3) for p in itertools.product("ft", repeat=n)]
OVERLAP = 4  # units a bridge reaches into each bar, so the union has no seam


def name_of(sequence):
    return "_".join(sequence)


def kerning(font, left, right):
    """The kerning of a pair of glyphs in a UFO: pair, then glyph-group, group-glyph, group-group (UFO 3 order)."""
    groups = {g: m for g, m in font.groups.items()}
    side1 = next((g for g, m in groups.items() if g.startswith("public.kern1.") and left in m), None)
    side2 = next((g for g, m in groups.items() if g.startswith("public.kern2.") and right in m), None)
    for pair in ((left, right), (left, side2), (side1, right), (side1, side2)):
        if None not in pair and pair in font.kerning:
            return font.kerning[pair]
    return 0


def bar(glyph, floor, ceiling):
    """The bar's two ends as ((x at floor, x at ceiling) left, the same right): extreme x of the points on its two edges."""
    rows = {floor: [], ceiling: []}
    for contour in glyph.contours:
        for point in contour.points:
            if point.y in rows:
                rows[point.y].append(point.x)
    left = (min(rows[floor]), min(rows[ceiling]))
    right = (max(rows[floor]), max(rows[ceiling]))
    return left, right


def right_arm_corner(glyph, ceiling):
    """The right end of the top edge of the bar. `t` draws its right arm up to 2 units above the x-height."""
    points = [p for c in glyph.contours for p in c.points if ceiling <= p.y <= ceiling + 4]
    return max(points, key=lambda p: p.x)


def build(font, sequence):
    glyphs = [font[c] for c in sequence]
    ys = sorted({p.y for g in glyphs for c in g.contours for p in c.points if 700 < p.y < 1040})
    floor, ceiling = ys[0], font.info.xHeight  # the lowest edge of the bars, and the x-height
    assert all(floor in {p.y for c in g.contours for p in c.points} for g in glyphs), "the bars start at different heights"
    assert all(ceiling in {p.y for c in g.contours for p in c.points} for g in glyphs), "a bar misses the x-height"
    offsets = [0.0]
    for left, right in zip(sequence, sequence[1:]):
        offsets.append(offsets[-1] + otRound(font[left].width) + otRound(kerning(font, left, right)))
    lig = Glyph(name_of(sequence))
    lig.width = offsets[-1] + otRound(glyphs[-1].width)
    for offset, letter in zip(offsets, sequence):
        lig.components.append(Component(letter, transformation=(1, 0, 0, 1, offset, 0)))
    for k in range(len(sequence) - 1):
        (_, (rb, rt)), ((lb, lt), _) = bar(glyphs[k], floor, ceiling), bar(glyphs[k + 1], floor, ceiling)
        x0, x1 = offsets[k], offsets[k + 1]
        top_left = (x0 + rt - OVERLAP, ceiling)
        if sequence[k] == "t":  # start on the corner of the taller arm, so the top of the joined bar has no step
            corner = right_arm_corner(glyphs[k], ceiling)
            top_left = (x0 + corner.x, corner.y)
        contour = Contour(points=[
            Point(x0 + rb - OVERLAP, floor, "line"), Point(x1 + lb + OVERLAP, floor, "line"),
            Point(x1 + lt + OVERLAP, ceiling, "line"), Point(*top_left, "line")])
        lig.contours.append(contour)
    lig.anchors.extend(component_anchors(glyphs, offsets))
    return lig


def component_anchors(glyphs, offsets):
    """Every mark anchor of every letter, where that letter sits, as `top_1`, `top_2` …, so a mark typed after the ligature
    lands on the last letter as it does on the letter alone. Without them it falls on whatever follows the ligature."""
    return [Anchor(anchor.x + offset, anchor.y, f"{anchor.name}_{number}")
            for number, (glyph, offset) in enumerate(zip(glyphs, offsets), 1)
            for anchor in glyph.anchors if not anchor.name.startswith("_")]


def after_f(font, sequence, following):
    """Kerning that makes `<sequence> <following>` as wide as the same letters with the last `f` joined to `i` or `l` (`fi`, `fl`).

    Main sets the second-to-last letter before the `fi` glyph, which sits in the kerning group of `t` on its left; the ligature
    kerns as its last letter `f` and then sets a plain `i`."""
    joined = {"i": "fi", "l": "fl"}[following]
    before = sequence[-2]
    return (otRound(kerning(font, before, joined)) - otRound(kerning(font, before, "f"))
            + otRound(font[joined].width) - otRound(font["f"].width) - otRound(font[following].width))


def add_pairs(pairs, font, sequence, name):
    """Make the ligature kern as its outer letters do: copy every pair that names its last letter on the left, or its first
    letter on the right, as a glyph (a pair with a glyph beats the group pairs, so the group the ligature joins would not
    reproduce it). `f f` before `i` or `l` is then set by `after_f`."""
    first, last = sequence[0], sequence[-1]
    for (a, b), value in font.kerning.items():
        if a == last:
            pairs[(name, b)] = value
        if b == first:
            pairs[(a, name)] = value
    if last == "f":
        for following in "il":
            pairs[(name, following)] = after_f(font, sequence, following)


def add_lig_pairs(pairs, font, names):
    """Ligature beside ligature: the kerning of the last letter of the left one before the first letter of the right one."""
    by_name = {name_of(s): s for s in SEQUENCES}
    for left in names:
        for right in names:
            want = kerning(font, by_name[left][-1], by_name[right][0])
            have = font.kerning.get((f"public.kern1.{by_name[left][-1]}", f"public.kern2.{by_name[right][0]}"), 0)
            if want != have:
                pairs[(left, right)] = want


def add_kerning(path, name, following, value):
    """One glyph pair in kerning.plist, under the first glyph's dict (created when the glyph has none)."""
    text = (path / "kerning.plist").read_text()
    number = f"<integer>{int(value)}</integer>" if value == int(value) else f"<real>{value}</real>"
    entry = f"      <key>{following}</key>\n      {number}\n"
    key = f"    <key>{name}</key>\n    <dict>\n"
    if key in text:
        i = text.index(key) + len(key)
        (path / "kerning.plist").write_text(text[:i] + entry + text[i:])
    else:
        patch(path / "kerning.plist", "  </dict>\n</plist>", key + entry + "    </dict>\n  </dict>\n</plist>")


def patch(path, old, new, count=1):
    """Replace `old` by `new` once in a text file, and fail when `old` is not there exactly once."""
    text = path.read_text()
    assert text.count(old) == count, f"{path}: {old!r} found {text.count(old)} times"
    path.write_text(text.replace(old, new))


def main():
    from fontTools.ufoLib.glifLib import writeGlyphToString
    for master in MASTERS:
        path = SOURCES / f"OffentligSans-{master}.ufo"
        font = ufoLib2.Font.open(path)
        if name_of("ff") in font:
            sys.exit(f"{path.name} has the ligatures already")
        names, rules, pairs = [], [], {}
        for sequence in SEQUENCES:
            lig = build(font, sequence)
            names.append(lig.name)
            (path / "glyphs" / f"{lig.name}.glif").write_text(
                writeGlyphToString(lig.name, lig, lig.drawPoints, formatVersion=2))
            patch(path / "glyphs" / "contents.plist", "  </dict>\n</plist>",
                  f"    <key>{lig.name}</key>\n    <string>{lig.name}.glif</string>\n  </dict>\n</plist>")
            add_pairs(pairs, font, sequence, lig.name)
            first, last = sequence[0], sequence[-1]
            for kind, letter in (("kern1", last), ("kern2", first)):
                key = f"<key>public.{kind}.{letter}</key>\n    <array>\n"
                text = (path / "groups.plist").read_text()
                start = text.index(key)
                end = text.index("    </array>", start)
                (path / "groups.plist").write_text(text[:end] + f"      <string>{lig.name}</string>\n" + text[end:])
            rules.append((len(sequence), f"sub {' '.join(sequence)} by {lig.name};"))
        add_lig_pairs(pairs, font, names)
        for (first, second), value in pairs.items():
            add_kerning(path, first, second, value)
        lib = path / "lib.plist"
        patch(lib, "      <string>fl.ss02</string>\n",
              "      <string>fl.ss02</string>\n" + "".join(f"      <string>{n}</string>\n" for n in names))
        patch(lib, "      <key>fl.ss02</key>\n      <string>ligature</string>\n",
              "      <key>fl.ss02</key>\n      <string>ligature</string>\n"
              + "".join(f"      <key>{n}</key>\n      <string>ligature</string>\n" for n in names))
        # Longest sequences first, so `f f t` wins over `f f`; ahead of `sub f i by fi`.
        ordered = "\n".join(r for _, r in sorted(rules, key=lambda r: -r[0])) + "\n"
        patch(path / "features.fea", "sub f i by fi;\n", ordered + "sub f i by fi;\n")
        print("added", len(SEQUENCES), "glyphs to", path.name)


if __name__ == "__main__":
    main()
