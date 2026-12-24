"""A typed sequence composed into one glyph looks as its letter and marks do when the anchors place them."""
import pytest
import uharfbuzz as hb
from fontTools.pens.boundsPen import BoundsPen
from fontTools.ttLib import TTFont

from conftest import STATIC_IDS, STATICS, built_name, static_path
from body_gap import ink_distance
from typeface_production.checks.floor_pairs import Font
from typeface_production.checks.ink import fast_distance
from typed import sequences

TOLERANCE = 2.0  # font units: component offsets are whole units
FEATURES = [{}, {"ss02": True}, {"ss03": True}, {"cv05": True}]
INK_TOLERANCE = 3.0  # the union of letter and horn: the overlap removal rounds the joint (measured up to 2.4 at Thin `s`)
MACRON_OVER_HORN = 40  # the mark margin (D44)
INTERPOLATION = 12  # how far above that margin a macron may sit between the masters


def is_horned(name):
    """The eight letters with a drawn horn (D44) are built as one outline: the horn is unioned into the letter (`sources/config-<family>.yaml`)."""
    return "horncomb" in name.split("_")


def ink_gap(own, expected):
    """The largest distance from a point of the contours `own` to the ink of `expected`, and the other way round (0 inside the ink)."""
    return max(max((ink_distance(pt, expected) for c in own for pt in c), default=0.0),
               max((ink_distance(pt, own) for c in expected for pt in c), default=0.0))


@pytest.mark.parametrize("weight, italic", STATICS, ids=STATIC_IDS)
def test_composite_matches_the_anchored_letter_and_marks(weight, italic):
    path = static_path(weight, italic)
    font = TTFont(path)
    outlines = Font(str(path))
    order = font.getGlyphOrder()
    shaper = hb.Font(hb.Face(hb.Blob.from_file_path(str(path))))
    def placed(text, features):
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        hb.shape(shaper, buf, features)
        return [(order[i.codepoint], p.x_advance, p.x_offset, p.y_offset) for i, p in zip(buf.glyph_infos, buf.glyph_positions)]

    def edge(glyph, side):
        return getattr(font["glyf"][glyph], side)

    caron, capital_caron = built_name("caroncomb"), built_name("caroncomb.case")
    narrow, wide = built_name("dblgravecomb.narrow"), built_name("dblgravecomb")

    def leaves(items):
        """Every outline glyph of a line with its position: composites are opened all the way down."""
        out, pen = [], 0

        def open_glyph(name, x, y):
            glyph = font["glyf"][name]
            if not glyph.isComposite():
                out.append((name, x, y))
                return
            for part in glyph.components:
                open_glyph(part.glyphName, x + part.x, y + part.y)

        for name, advance, x, y in items:
            open_glyph(name, pen + x, y)
            pen += advance
        return out

    # With `ccmp` off an r keeps the wide double grave, so the narrow one is measured against its place on `ȑ`.
    on_r = next(leaf for leaf in leaves(placed("\u0211", {})) if leaf[0] == narrow)

    horn = built_name("horncomb")
    bad, gaps = [], {}  # feature sets mostly give the same outlines, and the gap depends on nothing else
    for name, text in sequences().items():
        assert [i[0] for i in placed(text, {})] == [built_name(name)], name
        for features in FEATURES:
            composed = placed(text, features)
            assert len(composed) == 1, (name, features, composed)
            if is_horned(name):
                # no components to compare: the glyph's ink is the anchored letter, the drawn horn at the origin and the macron
                gid = order.index(composed[0][0])
                own = [c for c in outlines.contours(gid)]
                anchored = placed(text, dict(features, ccmp=False))
                letter = outlines.contours(order.index(anchored[0][0]))
                drawn = built_name("horncomb." + name.split("_")[0])
                if drawn in order:
                    piece = outlines.contours(order.index(drawn))
                else:  # no horn of its own: the letter carries the plain horn where its anchor puts it (`l̛`)
                    _, x, y = next(leaf for leaf in leaves(anchored) if leaf[0] == horn)
                    piece = [c + (x, y) for c in outlines.contours(order.index(horn))]
                if "macroncomb" in name:
                    macron = next(a for a in leaves(anchored) if a[0] == built_name("macroncomb"))
                    top = max(range(len(own)), key=lambda i: own[i][:, 1].min())
                    mark, own = own[top], [c for i, c in enumerate(own) if i != top]
                    ref = outlines.contours(order.index(macron[0]))[0]
                    dx, dy = mark[:, 0].min() - ref[:, 0].min(), mark[:, 1].min() - ref[:, 1].min()
                    if abs(mark[:, 0].max() - mark[:, 0].min() - (ref[:, 0].max() - ref[:, 0].min())) > TOLERANCE or abs(dx - macron[1]) > TOLERANCE:
                        bad.append((name, list(features), "macron", round(float(dx))))
                    shift = dy - macron[2]  # the macron may rise over the drawn horn (D44)
                    rise = edge(built_name("horncomb." + name.split("_")[0]), "yMax") + MACRON_OVER_HORN - macron[2] - edge(macron[0], "yMin")
                    if not (abs(shift) <= TOLERANCE or 0 < shift <= max(rise, 0) + INTERPOLATION):
                        bad.append((name, list(features), "macron height", round(float(shift))))
                drawing = tuple(tuple(c.tobytes() for c in ink) for ink in (own, letter, piece))
                if drawing not in gaps:
                    gaps[drawing] = ink_gap(own, letter + piece)
                worst = gaps[drawing]
                if worst > INK_TOLERANCE:
                    bad.append((name, list(features), "ink", round(float(worst), 1)))
                continue
            parts, anchored = leaves(composed), leaves(placed(text, dict(features, ccmp=False)))
            if len(parts) != len(anchored):
                bad.append((name, list(features), "parts", [p[0] for p in parts], [a[0] for a in anchored]))
                continue
            for part, other in zip(parts, anchored):
                if part[0] == narrow and other[0] == wide:
                    other = on_r
                if name[0].isupper() and other[0] == caron:  # a capital takes the lower caron, as `Č` does (D41)
                    other = (capital_caron, *other[1:])
                dx, dy = part[1] - other[1], part[2] - other[2]
                if other[0] == horn and part[0].startswith(horn + "."):  # a horn letter draws its own horn (D44)
                    continue
                if part[0] != other[0]:
                    bad.append((name, list(features), part, other))
                    continue
                drawn = next((p for p in parts if p[0].startswith(horn + ".")), None)
                if drawn and other[0] == built_name("macroncomb") and dy > 0:  # the macron may rise over a drawn horn (D44)
                    rise = drawn[2] + edge(drawn[0], "yMax") + MACRON_OVER_HORN - other[2] - edge(other[0], "yMin")
                    dy = 0 if dy <= max(rise, 0) + INTERPOLATION else dy
                if abs(dx) > TOLERANCE or abs(dy) > TOLERANCE:
                    bad.append((name, list(features), part[0], round(dx), round(dy)))
    assert not bad, bad[:10]


def test_a_moved_horn_or_a_swapped_letter_is_found():
    """Planted faults for the outline comparison of the horned letters: the horn moved 10 units, and the letter swapped for another."""
    path = static_path("Regular", False)
    order = TTFont(path).getGlyphOrder()
    outlines = Font(str(path))
    glyph = lambda name: outlines.contours(order.index(built_name(name)))
    for name, other in (("T_horncomb", "H"), ("s_horncomb_macroncomb", "S")):
        base = name.split("_")[0]
        own, letter, piece = glyph(name), glyph(base), glyph("horncomb." + base)
        if "macroncomb" in name:
            top = max(range(len(own)), key=lambda i: own[i][:, 1].min())
            own = [c for i, c in enumerate(own) if i != top]
        assert ink_gap(own, letter + piece) <= INK_TOLERANCE, name
        assert ink_gap(own, letter + [c + (10, 0) for c in piece]) > INK_TOLERANCE, (name, "horn moved")
        assert ink_gap(own, glyph(other) + piece) > INK_TOLERANCE, (name, "letter swapped")


@pytest.mark.parametrize("weight, italic", STATICS, ids=STATIC_IDS)
def test_the_macron_clears_the_drawn_horn(weight, italic):
    font = Font(str(static_path(weight, italic)))
    for text, features in (("S̛̄", {}), ("s̛̄", {}), ("1s̛̄", {"sups": True})):
        contours = font.contours(font.shape(text, features)[-1][0])
        macron = max(range(len(contours)), key=lambda i: contours[i][:, 1].min())
        rest = [c for i, c in enumerate(contours) if i != macron]
        distance = fast_distance([contours[macron]], rest, cap=4 * MACRON_OVER_HORN)
        assert distance >= MACRON_OVER_HORN - TOLERANCE, (text, float(distance))


@pytest.mark.parametrize("weight, italic", STATICS, ids=STATIC_IDS)
def test_a_marked_f_or_t_keeps_its_mark_after_f_or_t(weight, italic):
    """A mark left after a crossbar ligature falls on the next letter, so `ft̀` is `f` and the composed `t̀`, not the ligature."""
    path = static_path(weight, italic)
    order = TTFont(path).getGlyphOrder()
    shaper = hb.Font(hb.Face(hb.Blob.from_file_path(str(path))))
    marked = {name: text for name, text in sequences().items() if text[0] in "ft" and len(text) == 2}
    assert len(marked) == 6, marked
    bad = []
    for first in "ft":
        for name, text in marked.items():
            buf = hb.Buffer()
            buf.add_str(first + text)
            buf.guess_segment_properties()
            hb.shape(shaper, buf, {})
            got = [order[i.codepoint] for i in buf.glyph_infos]
            if got != [built_name(first), built_name(name)]:
                bad.append((first + text, got))
    assert not bad, bad[:10]


NEIGHBORS = ["ff", "ft", "tf", "tt", "fff", "fft", "ftf", "ftt", "tff", "tft", "ttf", "ttt"] + [
    chr(c) for c in range(0x21, 0x7F)
]


@pytest.mark.parametrize("weight, italic", STATICS, ids=STATIC_IDS)
def test_composite_is_never_set_tighter_than_its_letter(weight, italic):
    """A composite takes the kerning of the letter it starts with, in each alternate form; a fit of its own only adds space."""
    shaper = hb.Font(hb.Face(hb.Blob.from_file_path(str(static_path(weight, italic)))))

    def width(text, features):
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        hb.shape(shaper, buf, features)
        return sum(p.x_advance for p in buf.glyph_positions)

    apart = "‌"  # keeps the neighbor and the letter from joining; kerning still applies across it
    bad = []
    for name, text in sequences().items():
        for features in FEATURES:
            for other in NEIGHBORS:
                for composed, plain in ((other + apart + text, other + apart + text[0]), (text + apart + other, text[0] + apart + other)):
                    gap = width(composed, features) - width(plain, features)
                    # a horn letter's own advance and kerning round apart between the masters
                    if gap < (-1 if "̛" in text else 0):
                        bad.append((name, list(features), composed, gap))
    assert not bad, (len(bad), bad[:10])


@pytest.mark.parametrize("weight, italic", STATICS, ids=STATIC_IDS)
def test_a_further_mark_above_stays_above_the_composite(weight, italic):
    """A composite keeps a `top` anchor over its letter or its mark above, whatever it has below."""
    path = static_path(weight, italic)
    font = TTFont(path)
    order, cmap = font.getGlyphOrder(), font.getBestCmap()
    glyphs = font.getGlyphSet()
    shaper = hb.Font(hb.Face(hb.Blob.from_file_path(str(path))))
    checked, bad = 0, []
    for text in sequences().values():
        for mark in "̀́̂̃̄̆̇̈̌":
            buf = hb.Buffer()
            buf.add_str(text + mark)
            buf.guess_segment_properties()
            hb.shape(shaper, buf, {})
            name = order[buf.glyph_infos[-1].codepoint]
            if name != cmap[ord(mark)]:
                continue  # the mark joined a letter or a sequence instead of being added to one
            pen = BoundsPen(glyphs)
            glyphs[name].draw(pen)
            bottom = pen.bounds[1] + buf.glyph_positions[-1].y_offset
            checked += 1
            if bottom < 900:  # the x-height is 1034
                bad.append((text + mark, round(bottom)))
    assert checked > 300, checked
    assert not bad, (len(bad), bad[:10])


RAISED_HORN = [("\u1d57\u031b", "tmod_horncomb"), ("\u02e2\u031b\u0304", "smod_horncomb_macroncomb"), ("\u02e2\u0304\u031b", "smod_horncomb_macroncomb"),  # the last has its marks in the other order
               ("\u02e2\u031b", "smod_horncomb"), ("\u1d48\u031b", "dmod_horncomb")]


def shaped_names(path, text):
    font = TTFont(path)
    shaper = hb.Font(hb.Face(hb.Blob.from_file_path(str(path))))
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    hb.shape(shaper, buf, {})
    return [font.getGlyphOrder()[info.codepoint] for info in buf.glyph_infos]


@pytest.mark.parametrize("weight, italic", STATICS, ids=STATIC_IDS)
def test_a_typed_raised_t_or_s_with_its_horn_is_one_glyph(weight, italic):
    """The code points U+1D57 and U+02E2 with the horn (and the macron) reach the horned composite without `sups`, in either mark order."""
    path = static_path(weight, italic)
    for text, composite in RAISED_HORN:
        assert shaped_names(path, text) == [built_name(composite)], text
