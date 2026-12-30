"""Render build/social-preview.png from the built static TTFs: the 1280 x 640 image GitHub shows when a link to the
repository is shared, uploaded by hand under Settings > General > Social preview.

HarfBuzz shapes each line, so kerning and joined letters apply, and each glyph's outline is drawn at its shaped
position. The page is drawn at four times the output size and scaled down, which smooths the edges.
"""
from pathlib import Path

import uharfbuzz as hb
from fontTools.pens.basePen import BasePen
from fontTools.pens.boundsPen import BoundsPen
from fontTools.ttLib import TTFont
from PIL import Image, ImageChops, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
TTF = ROOT / "fonts" / "OffentligSans" / "ttf"
OUT = ROOT / "build" / "social-preview.png"

SS = 4
INK = (17, 17, 17)
WEIGHTS = ["Thin", "ExtraLight", "Light", "Regular", "Medium", "SemiBold", "Bold", "ExtraBold", "Black"]

WEIGHT_SAMPLE = "Åäö"

_fonts = {}


def font(style):
    if style not in _fonts:
        path = TTF / f"OffentligSans-{style}.ttf"
        blob = hb.Blob.from_file_path(str(path))
        tt = TTFont(path)
        _fonts[style] = (hb.Font(hb.Face(blob)), tt["head"].unitsPerEm, tt.getGlyphSet(), tt.getGlyphOrder())
    return _fonts[style]


def shape(style, text):
    hbfont, _, _, _ = font(style)
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    hb.shape(hbfont, buf, {"kern": True})
    return buf.glyph_infos, buf.glyph_positions


class Polygons(BasePen):
    """The contours of a glyph as lists of points, with each curve cut into short lines."""

    def __init__(self, glyphs):
        super().__init__(glyphs)
        self.contours = []

    def _moveTo(self, point):
        self.contours.append([point])

    def _lineTo(self, point):
        self.contours[-1].append(point)

    def _qCurveToOne(self, control, end):
        start = self._getCurrentPoint()
        for step in range(1, 17):
            t = step / 16
            self.contours[-1].append(tuple(a * (1 - t) ** 2 + 2 * b * t * (1 - t) + c * t * t
                                           for a, b, c in zip(start, control, end)))


def draw_line(mask, style, text, size, x, baseline):
    """Add one shaped line to the mask; x and baseline are in output pixels."""
    _, upem, glyphs, order = font(style)
    scale, pen = size * SS / upem, x * SS
    for info, pos in zip(*shape(style, text)):
        outline = Polygons(glyphs)
        glyphs[order[info.codepoint]].draw(outline)
        left, bottom = pen + pos.x_offset * scale, baseline * SS - pos.y_offset * scale
        for contour in outline.contours:
            # A static font's contours never cross, so a contour inside another one is its counter.
            shape_mask = Image.new("1", mask.size)
            ImageDraw.Draw(shape_mask).polygon([(left + px * scale, bottom - py * scale) for px, py in contour], fill=1)
            mask = ImageChops.logical_xor(mask, shape_mask)
        pen += pos.x_advance * scale
    return mask


def ink(style, text, size):
    """Left and right ink edges of a shaped line, in pixels from its pen start."""
    _, upem, glyphs, order = font(style)
    infos, positions = shape(style, text)
    scale, pen, edges = size / upem, 0, []
    for info, pos in zip(infos, positions):
        bounds = BoundsPen(glyphs)
        glyphs[order[info.codepoint]].draw(bounds)
        if bounds.bounds:
            x_min, _, x_max, _ = bounds.bounds
            edges += [pen + pos.x_offset + x_min, pen + pos.x_offset + x_max]
        pen += pos.x_advance
    return min(edges) * scale, max(edges) * scale


def render(plan, page_width, page_height, out):
    mask = Image.new("1", (page_width * SS, page_height * SS))
    for line in plan:
        mask = draw_line(mask, *line)
    page = Image.new("RGB", (page_width, page_height), "white")
    page.paste(INK, mask=mask.convert("L").resize(page.size, Image.Resampling.LANCZOS))
    out.parent.mkdir(parents=True, exist_ok=True)
    page.save(out, optimize=True)
    print(f"wrote {out.relative_to(ROOT)} ({page_width} x {page_height})")


def main():
    """GitHub's recommended 1280 x 640, with wide side margins because some sites crop shared links to 1.91:1.

    Every line is placed by its ink, not its advance, so all three share the same left edge, and the quote and the
    weight row share the same right edge. The quote is set in italic, so both styles appear.
    """
    page_width, page_height, side = 1280, 640, 140
    content = page_width - 2 * side
    title, title_size = "Offentlig Sans", 104
    quote = "Alla ska ha tillgång till naturen"
    left, right = ink("Italic", quote, 1)
    quote_size = content / (right - left)

    # Weight row: the samples' ink spans the content width, with equal gaps between them.
    sample_size = quote_size
    while True:
        spans = [ink(weight, WEIGHT_SAMPLE, sample_size) for weight in WEIGHTS]
        gap = (content - sum(r - l for l, r in spans)) / (len(WEIGHTS) - 1)
        if gap >= sample_size * 0.4:
            break
        sample_size -= 1

    # Baselines relative to the top of the block, then the block is centred vertically. Cap height is 0.723 em.
    y = 0.723 * title_size
    rows = [("Bold", title, title_size, side - ink("Bold", title, title_size)[0], y)]
    y += 0.723 * quote_size + 64
    rows.append(("Italic", quote, quote_size, side - left * quote_size, y))
    y += 0.723 * sample_size + 80
    x = side
    for weight, (l, r) in zip(WEIGHTS, spans):
        rows.append((weight, WEIGHT_SAMPLE, sample_size, x - l, y))
        x += (r - l) + gap
    top = (page_height - y) / 2
    plan = [(style, text, size, x, top + baseline) for style, text, size, x, baseline in rows]
    render(plan, page_width, page_height, OUT)


if __name__ == "__main__":
    main()
