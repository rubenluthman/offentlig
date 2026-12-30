"""Compare what a text engine draws with the outlines in the font files, and name only what differs.

    engine_check.py shoot OUT --open 'COMMAND {url}' --shot 'COMMAND {out}'   a browser on this computer, through any screenshot command
    engine_check.py drive OUT --browser edge|chrome|firefox                   the same through WebDriver (Edge, Chrome and Firefox)
    engine_check.py cells OUT                                                 what the programs in scripts/windows/ draw, one file per style
    build/webkit_shots . OUT $(engine_check.py places)                        the WebKit of macOS, unseen (scripts/WebKitShots.swift)
    engine_check.py compare OUT                                               read the pictures in OUT and list the differences

The texts and the layout are in docs/engines.html, which draws them in a browser. `compare` shapes each text with HarfBuzz, draws the
outlines of the static TTF (or the variable font) at the place the page gives them, and looks for ink that is missing and ink that
should not be there, farther than `--tolerance` picture pixels from where it belongs. It exits 1 when something differs, 2 when a
picture is missing or unfinished or the script fails: a check that saw nothing has not passed.
"""
import argparse, base64, collections, functools, http.server, json, os, re, shlex, shutil, subprocess, sys, threading, time, traceback, urllib.request
from pathlib import Path

import numpy as np
import uharfbuzz as hb
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "docs/engines.html"
FONTS = ROOT / "fonts/OffentligSans"
WEIGHTS = ["Thin", "ExtraLight", "Light", "Regular", "Medium", "SemiBold", "Bold", "ExtraBold", "Black"]
STYLES = [w if not slant else "Italic" if w == "Regular" else w + "Italic" for w in WEIGHTS for slant in (False, True)]
ONLY = []  # the styles that `--only` names
SPOT = 4  # picture pixels in one piece that count as a difference
FINE = 4  # the outlines are drawn this many times larger and averaged down
SYNTHETIC = 0.05  # of the type size: how much farther ink may stray where the engine makes the bold itself


# The page: its texts and their places

@functools.cache
def page():
    return json.loads(re.search(r'<script type="application/json" id="cases">(.*?)</script>', PAGE.read_text("utf-8"), re.S).group(1))


@functools.cache
def cells():
    """Every cell as (section, text, column, row), and the number of rows, placed as `cells` in docs/engines.html places them."""
    layout, out = page()["layout"], []
    column, row, height = 0, 0, 1
    for section in page()["sections"]:
        span, tall = section.get("span", 1), section.get("height", 1)
        for text in section["texts"]:
            if column + span > layout["columns"] or tall != height:
                row += height if column else 0
                column = 0
                if tall > 1 and row % layout["rows"] + tall > layout["rows"]:
                    row += layout["rows"] - row % layout["rows"]
                height = tall
            out.append((section, text, column, row))
            column += span
    return out, row + height


def places(sources=("static",)):
    """The name of every screenful: `Regular/0`, or `Regular/0/variable`."""
    parts = -(-cells()[1] // page()["layout"]["rows"])
    return [f"{style}/{part}" + ("/variable" if source == "variable" else "") for source in sources for style in ONLY or STYLES for part in range(parts)]


def picture(folder, place, native=False):
    return Path(folder) / (place.replace("/", "-") + (".bmp" if native else ".png"))


# The outlines

class Outlines:
    """One style of the built fonts, shaped with HarfBuzz."""

    def __init__(self, style, variable=False):
        slant = style.endswith("Italic")
        file = FONTS / (f"variable/OffentligSans{'-Italic' if slant else ''}[wght].ttf" if variable else f"ttf/OffentligSans-{style}.ttf")
        face = hb.Face(hb.Blob.from_file_path(str(file)))
        self.font, self.upem = hb.Font(face), face.upem
        self.weight = 100 * (WEIGHTS.index(style.replace("Italic", "") or "Regular") + 1)
        if variable:
            self.font.set_variations({"wght": self.weight})
        self.pen = hb.DrawFuncs()
        self.pen.set_move_to_func(lambda x, y, c: c.append([(x, y)]))
        self.pen.set_line_to_func(lambda x, y, c: c[-1].append((x, y)))
        self.pen.set_quadratic_to_func(self._curve)
        self.pen.set_close_path_func(lambda c: None)
        self.contours = functools.cache(self._contours)

    @staticmethod
    def _curve(cx, cy, x, y, contours):
        x0, y0 = contours[-1][-1]
        for step in range(1, 9):
            t = step / 8
            contours[-1].append(((1 - t) ** 2 * x0 + 2 * t * (1 - t) * cx + t * t * x, (1 - t) ** 2 * y0 + 2 * t * (1 - t) * cy + t * t * y))

    def _contours(self, glyph):
        found = []
        self.font.draw_glyph(glyph, self.pen, found)
        return [np.array(c, float) for c in found if len(c) > 2]

    def line(self, text, spacing=0.0, kerning=True, pixel=0.0):
        """The contours of one line in font units, with `spacing` added after each letter and its marks. With `pixel`, the size of a
        picture pixel in font units, the line is set as GDI sets plain text: letter by letter with no feature on, each on a whole pixel."""
        buffer = hb.Buffer()
        buffer.add_str(text)
        buffer.guess_segment_properties()
        off = ("calt", "liga", "clig") if pixel else ("liga", "clig") if spacing else ()
        hb.shape(self.font, buffer, {"kern": kerning and not pixel, **dict.fromkeys(off, False)})
        x, out, infos = 0.0, [], buffer.glyph_infos
        for i, (info, place) in enumerate(zip(infos, buffer.glyph_positions)):
            out += [contour + (x + place.x_offset, place.y_offset) for contour in self.contours(info.codepoint)]
            x += round(place.x_advance / pixel) * pixel if pixel else place.x_advance
            if i + 1 < len(infos) and infos[i + 1].cluster != info.cluster:
                x += spacing
        return out


def drawn(contours, width, height):
    """The contours, in picture pixels with y down, filled by the nonzero rule: the share of each pixel that is ink."""
    winding = np.zeros((height * FINE, width * FINE), np.int8)
    for contour in contours:
        points = contour * FINE
        area = np.sum(points[:, 0] * np.roll(points[:, 1], -1) - np.roll(points[:, 0], -1) * points[:, 1])
        low, high = np.floor(points.min(0)).astype(int) - 1, np.ceil(points.max(0)).astype(int) + 2
        low, high = np.maximum(low, 0), np.minimum(high, (width * FINE, height * FINE))
        if (high <= low).any():
            continue
        shape = Image.new("1", tuple(int(v) for v in high - low))
        # a pixel is named by its corner in the outlines and by its center in the picture
        ImageDraw.Draw(shape).polygon([tuple(p) for p in (points - low - 0.5).tolist()], fill=1)
        winding[low[1]:high[1], low[0]:high[0]] += np.asarray(shape).astype(np.int8) * (1 if area > 0 else -1)
    return (winding != 0).reshape(height, FINE, width, FINE).mean((1, 3))


# The comparison

def grown(mask, radius):
    """The mask with every pixel within `radius` of it."""
    reach, out = int(np.ceil(radius)), mask.copy()
    for dy in range(-reach, reach + 1):
        for dx in range(-reach, reach + 1):
            if 0 < dx * dx + dy * dy <= radius * radius + 0.25:
                out |= moved(mask, dx, dy)
    return out


def moved(mask, dx, dy):
    out = np.zeros_like(mask)
    h, w = mask.shape
    out[max(dy, 0):h + min(dy, 0), max(dx, 0):w + min(dx, 0)] = mask[max(-dy, 0):h + min(-dy, 0), max(-dx, 0):w + min(-dx, 0)]
    return out


def pieces(mask):
    """The connected pieces of a mask, largest first."""
    left, out = mask.copy(), []
    while left.any():
        ys, xs = np.nonzero(left)
        picture = Image.fromarray(left.astype(np.uint8)).copy()  # the first is read-only, and a fill of it does nothing
        ImageDraw.floodfill(picture, (int(xs[0]), int(ys[0])), 2)
        out.append(np.asarray(picture) == 2)
        left &= ~out[-1]
    return sorted(out, key=lambda piece: -piece.sum())


class Sheet:
    """A picture of one screenful: its ink, and where the page lies in it."""

    def __init__(self, path):
        pixels = np.asarray(Image.open(path).convert("RGB")).astype(int)
        red, green, blue = pixels[..., 0], pixels[..., 1], pixels[..., 2]
        # strict enough that color fringes on letters are no squares
        square = (red > 200) & (green < 90) & (blue > 200)
        rows, columns = np.nonzero(square.sum(1) >= 6)[0], np.nonzero(square.sum(0) >= 6)[0]
        if not len(rows) or not len(columns):
            raise ValueError("the four corner squares are missing, so the page was not finished or not wholly in view")
        layout = page()["layout"]
        self.left, self.top = int(columns[0]), int(rows[0])
        width, height = int(columns[-1]) + 1 - self.left, int(rows[-1]) + 1 - self.top
        self.scale = width / (layout["columns"] * layout["column"] + 2 * layout["edge"])
        full = (layout["rows"] * layout["row"] + 2 * layout["edge"]) * self.scale
        if abs(height - full) > 2 or self.scale < 0.9:
            raise ValueError(f"the corner squares stand {width} by {height} pixels apart, so part of the page is out of view")
        self.ink = 1 - pixels.mean(2) / 255
        self.ink[square] = 0

    def crop(self, x, y, width, height):
        """Ink of a box, given in picture pixels from the page's corner; outside the picture it is blank."""
        out = np.zeros((height, width))
        top, left = y + self.top, x + self.left
        y0, x0 = max(top, 0), max(left, 0)
        found = self.ink[y0:max(top + height, 0), x0:max(left + width, 0)]
        out[y0 - top:y0 - top + found.shape[0], x0 - left:x0 - left + found.shape[1]] = found
        return out


def wanted(outlines, section, text, box, scale, kerning=True, plain=False):
    """The ink the outlines give for a cell in a box of `box` picture pixels, and the line of its first baseline."""
    layout = page()["layout"]
    size, row = layout["size"] * scale, layout["row"] * scale
    unit = size / outlines.upem
    # a line box centers the ascender and descender of the font on the line height; browsers round both to whole CSS pixels
    up, down = round(1900 / 2000 * layout["size"]) * scale, round(450 / 2000 * layout["size"]) * scale
    first = up if section["kind"] == "lines" and section["pitch"] != 1 else (
        up + (size - up - down) / 2 if section["kind"] == "lines" else up + (row - up - down) / 2)
    contours = []
    for number, part in enumerate(text.split("|")):
        base = first + number * section.get("pitch", 0) * size
        contours += [np.column_stack((layout["inset"] * scale + c[:, 0] * unit, base - c[:, 1] * unit))
                     for c in outlines.line(part, section.get("spacing", 0) * scale / unit, kerning, 1 / unit if plain else 0.0)]
    return drawn(contours, *box), first


def differences(want, have, radius):
    """(missing, extra): ink of the outlines that the picture lacks, and ink of the picture that the outlines lack."""
    return (want > 0.6) & ~grown(have > 0.2, radius), (have > 0.6) & ~grown(want > 0.2, radius)


def spot(mask):
    """The size of the largest connected piece of a mask: single pixels along an edge are not a difference."""
    return pieces(mask)[0].sum() if mask.sum() >= SPOT else 0


def describe(want, have, missing, extra, baseline, unit):
    """What happened to each piece of the letter, in font units."""
    said, slight = [], []
    whole = have > 0.4
    if whole.sum() < 0.1 * (want > 0.6).sum():
        return ["nothing is drawn"]
    explained = np.zeros_like(whole)
    for piece in pieces(want > 0.4):
        if spot(missing & piece) < SPOT:
            explained |= grown(piece, 2)
            continue
        ys, _ = np.nonzero(piece)
        middle = (baseline - ys.mean()) * unit
        name = "the part above" if middle > 1150 else "the part below" if middle < -60 else "the letter"
        reach = int(np.ceil(300 / unit))
        steps = sorted({*range(-4, 5), *range(-reach, reach + 1, 2)})  # every pixel nearby, every other one farther off
        best = max(((moved(piece, dx, dy) & whole).sum(), -abs(dx) - abs(dy), dx, dy) for dy in steps for dx in steps)
        share, still = best[0] / piece.sum(), (piece & whole).sum() / piece.sum()
        gone, end = np.nonzero((missing & piece).any(1))[0], np.nonzero((piece & whole).any(1))[0].max(initial=-1) + 1
        cut = gone[-1] >= ys.max() - 2 and (missing & piece)[end:].sum() > 0.8 * (missing & piece).sum()
        if cut and still > 0.15 and spot(extra & grown(piece, reach / 4)) < SPOT:  # a letter that moved has ink where none belongs
            said.append(f"{name} is cut off at {(baseline - end) * unit:.0f} from the baseline, its lowest {(ys.max() + 1 - end) * unit:.0f}")
            explained |= grown(piece, 2)
        elif share > 0.85 and share > still + 0.03:
            said.append(f"{name} stands {best[2] * unit:+.0f} across, {-best[3] * unit:+.0f} up")
            explained |= grown(moved(piece, best[2], best[3]), 3)
        elif still < 0.15:
            said.append(f"{name} is missing")
        else:
            gone = 100 * (missing & piece).sum() / piece.sum()
            (said if gone > 3 else slight).append(f"{gone:.1f} % of {name} is missing")
            explained |= grown(piece, 2)
    if spot(extra & ~explained) >= SPOT:
        ys, _ = np.nonzero(extra & ~explained)
        said.append(f"ink that is not in the outlines, {(baseline - ys.max()) * unit:.0f} to {(baseline - ys.min()) * unit:.0f} from the baseline")
    return said or slight


def drop(sheet, outlines, chosen):
    """How far a whole screenful lies below its place, in picture pixels: the median of what fits its first cells best. An engine rounds
    the baseline its own way, and all rows round alike."""
    found = []
    for section, text, column, row in chosen:
        box, x, y = frame(sheet, section, column, row)
        want, _ = wanted(outlines, section, text, box, sheet.scale)
        have = sheet.crop(x, y, box[0], box[1])
        reach = int(np.ceil(1.5 * sheet.scale))
        found.append(max((-np.abs(np.roll(want, dy, 0) - have).sum(), dy) for dy in range(-reach, reach + 1))[1])
    return int(np.median(found)) if found else 0


def frame(sheet, section, column, row):
    """The box of a cell in picture pixels: its size, and its place on the page. No cell's ink reaches into the next one."""
    layout = page()["layout"]
    size = (section.get("span", 1) * layout["column"], section.get("height", 1) * layout["row"])
    corner = (layout["edge"] + column * layout["column"], layout["edge"] + row % layout["rows"] * layout["row"])
    return tuple(round(v * sheet.scale) for v in size), *(round(v * sheet.scale) for v in corner)


def compare_place(folder, place, outlines, tolerance):
    """(differences as (section name, text, what), number of cells looked at, texts drawn without their kerning).

    GDI sets a text without marks letter by letter (docs/engines.md), so there such a text counts as one without its kerning."""
    sheet, part = Sheet(picture(folder, place, is_native(folder))), int(place.split("/")[1])
    layout, found, bare = page()["layout"], [], []
    chosen = [cell for cell in cells()[0] if cell[3] // layout["rows"] == part and (cell[0]["kind"] == "run" or not is_native(folder))]
    down = drop(sheet, outlines, [cell for cell in chosen if cell[0]["kind"] in ("run", "spaced")][:9])
    unit = outlines.upem / (layout["size"] * sheet.scale)
    for section, text, column, row in chosen:
        box, x, y = frame(sheet, section, column, row)
        have = sheet.crop(x, y + down, box[0], box[1])
        radius = tolerance + (SYNTHETIC * layout["size"] * sheet.scale if section["kind"] == "synthetic" else 0)
        # a cell with a line height of its own may round its baseline another way
        shifts = [0] if section["kind"] != "lines" else range(-round(sheet.scale), round(sheet.scale) + 1)
        tries = []
        for kerning, plain in ((True, False), (False, False), *([(False, True)] if is_gdi(folder) else [])):
            want, baseline = wanted(outlines, section, text, box, sheet.scale, kerning, plain)
            for shift in shifts:
                here = moved(want, 0, shift)
                missing, extra = differences(here, have, radius)
                tries.append((spot(missing | extra), not kerning, abs(shift), here, missing, extra, baseline + shift))
            if min(t[0] for t in tries) < SPOT:
                break
        count, unkerned, _, want, missing, extra, baseline = min(tries, key=lambda t: t[:3])
        if count >= SPOT:
            # the shift that fits the whole cell best, not the one that hides most of the fault
            _, _, _, want, missing, extra, baseline = min((t for t in tries if not t[1]), key=lambda t: np.abs(t[3] - have).sum())
            found.append((section["name"], text, "; ".join(describe(want, have, missing, extra, baseline, unit))))
        elif unkerned:
            bare.append(text)
    return found, len(chosen), bare


def is_native(folder):
    """Whether a program in scripts/windows/ drew the pictures: it writes the metrics beside them, and draws only plain text."""
    return (Path(folder) / "metrics.tsv").exists()


def is_gdi(folder):
    return is_native(folder) and "\twin\t" in (Path(folder) / "metrics.tsv").read_text("utf-8")


def line_heights(folder):
    """What a program that measures the font got, against the metrics in the file: `style<TAB>which<TAB>ascent<TAB>descent` in font units."""
    if not is_native(folder):
        return []
    wanted_by = {"win": (2370, 638), "typo": (1900, 450)}
    rows = [line.split("\t") for line in (Path(folder) / "metrics.tsv").read_text("utf-8").splitlines() if line]
    return [f"{style}: ascent {up} and descent {down}, not {wanted_by[which][0]} and {wanted_by[which][1]}" for style, which, up, down in rows
            if max(abs(float(up) - wanted_by[which][0]), abs(float(down) - wanted_by[which][1])) > 20]


def compare(folder, tolerance, variable):
    grouped, broken, looked, bare = {}, [], 0, collections.Counter()
    for source in ("static", "variable") if variable else ("static",):
        for style in ONLY or STYLES:
            outlines = Outlines(style, source == "variable")
            for place in (p for p in places((source,)) if p.split("/")[0] == style):
                try:
                    found, count, plain = compare_place(folder, place, outlines, tolerance)
                except (OSError, ValueError) as problem:
                    broken.append(f"{place}: {problem}")
                    continue
                looked += count
                bare.update(plain)
                for name, text, what in found:
                    grouped.setdefault((name, text), []).append((style + (" variable" if source == "variable" else ""), what))
    for (name, text), where in grouped.items():
        print(f"{name}: {text.replace('|', ' / ')} ({' '.join(f'U+{ord(c):04X}' for c in text if c != '|')}), in {len(where)} styles")
        told = {}
        for style, what in where:
            told.setdefault(re.sub(r"[-+]?\d+", "#", what), []).append((style, what))
        for same in told.values():
            print(f"    {same[0][0]}: {same[0][1]}" + (f" – and much the same in {len(same) - 1} more: {', '.join(s for s, _ in same[1:])}" if len(same) > 1 else ""))
    heights = line_heights(folder)
    for problem in [*heights, *broken]:
        print(problem)
    if bare:
        print("Drawn without their kerning (styles):", ", ".join(f"{text.replace('|', ' / ')} ({count})" for text, count in bare.most_common()))
    print(f"{looked} cells looked at, {sum(map(len, grouped.values()))} differ ({len(grouped)} texts), {len(broken)} pictures unread")
    return 2 if broken or not looked else 1 if grouped or heights else 0


# Taking the pictures

class Server(http.server.ThreadingHTTPServer):
    """The repository's files, and at `/place` the screenful that a page opened as `#follow` shows."""

    def __init__(self):
        handler = type("Handler", (http.server.SimpleHTTPRequestHandler,), {"do_GET": lambda request: self.answer(request), "log_message": lambda *_: None})
        super().__init__(("127.0.0.1", 0), functools.partial(handler, directory=str(ROOT)))
        self.place, self.asked = "", threading.Event()
        threading.Thread(target=self.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.server_address[1]}/docs/engines.html"

    def answer(self, request):
        if request.path != "/place":
            return http.server.SimpleHTTPRequestHandler.do_GET(request)
        self.asked.set()
        body = self.place.encode()
        request.send_response(200)
        request.send_header("Content-Length", str(len(body)))
        request.end_headers()
        request.wfile.write(body)


def shoot(folder, opening, shot, sources, settle):
    server = Server()
    subprocess.run([part.format(url=server.url + "#follow") for part in shlex.split(opening)], check=True)
    if not server.asked.wait(30):
        sys.exit("the page did not ask for a place within 30 seconds")
    try:
        for place in places(sources):
            out, server.place = picture(folder, place), place
            for wait in (settle, 1, 2, 4):
                time.sleep(wait)
                subprocess.run([part.format(out=out) for part in shlex.split(shot)], check=True, stdout=subprocess.DEVNULL)
                if fits(out, place):
                    break
            else:
                sys.exit(f"{place}: the picture never showed that place")
    finally:
        server.place = "end"
        time.sleep(2)


def fits(path, place):
    """Whether the picture shows `place` and not the one before it: most of its ink lies where the outlines have it."""
    try:
        sheet = Sheet(path)
    except ValueError:
        return False
    style, part, *rest = place.split("/")
    outlines, layout = shared(style, bool(rest)), page()["layout"]
    chosen = [cell for cell in cells()[0] if cell[3] // layout["rows"] == int(part)]
    good = 0
    for section, text, column, row in chosen[:: max(1, len(chosen) // 12)]:
        box, x, y = frame(sheet, section, column, row)
        want, have = wanted(outlines, section, text, box, sheet.scale)[0], sheet.crop(x, y, box[0], box[1])
        good += np.minimum(want, have).sum() > 0.6 * max(want.sum(), have.sum())
    return good > 0.6 * len(chosen[:: max(1, len(chosen) // 12)])


@functools.cache
def shared(style, variable):
    return Outlines(style, variable)


HIDDEN = ["--headless=new", "--force-device-scale-factor=2"]  # unseen, at two picture pixels to a CSS pixel
DRIVERS = {  # program, the folder that GitHub's machines name in the environment, and what to ask it for
    "chrome": ("chromedriver", "CHROMEWEBDRIVER", {"browserName": "chrome", "goog:chromeOptions": {"args": HIDDEN}}),
    "edge": ("msedgedriver", "EDGEWEBDRIVER", {"browserName": "MicrosoftEdge", "ms:edgeOptions": {"args": HIDDEN}}),
    "firefox": ("geckodriver", "GECKOWEBDRIVER",
                {"browserName": "firefox", "moz:firefoxOptions": {"args": ["-headless"], "prefs": {"layout.css.devPixelsPerPx": "2.0"}}}),
}


class Browser:
    """A browser under WebDriver, the protocol of all three, spoken here so that the check needs no package for it."""

    def __init__(self, name, port=9515):
        program, folder, wanted = DRIVERS[name]
        path = shutil.which(program, path=os.environ.get(folder)) or shutil.which(program)
        if not path:
            sys.exit(f"{program} is not installed")
        self.base, self.session = f"http://127.0.0.1:{port}", ""
        self.process = subprocess.Popen([path, f"--port={port}"], stdout=subprocess.DEVNULL)
        try:
            for _ in range(100):
                try:
                    if self.ask("GET", "/status")["ready"]:
                        break
                except OSError:
                    time.sleep(0.2)
            self.session = "/session/" + self.ask("POST", "/session", {"capabilities": {"alwaysMatch": wanted}})["sessionId"]
        except BaseException:
            self.process.terminate()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *_):
        try:
            self.ask("DELETE", "")
        finally:
            self.process.terminate()

    def ask(self, way, address, body=None):
        request = urllib.request.Request(self.base + self.session + address, method=way, headers={"Content-Type": "application/json"},
                                         data=None if body is None else json.dumps(body).encode())
        with urllib.request.urlopen(request, timeout=60) as answer:
            return json.load(answer)["value"]

    def run(self, script, *arguments):
        return self.ask("POST", "/execute/sync", {"script": script, "args": list(arguments)})

    def make_room(self, width, height):
        for size in (1, 2, 3):  # some count the window in picture pixels
            self.ask("POST", "/window/rect", {"width": size * (width + 40), "height": size * (height + 200)})
            inside = self.run("return [innerWidth, innerHeight]")
            if inside[0] >= width and inside[1] >= height:
                return
        sys.exit(f"the window stays at {inside[0]} by {inside[1]}, too small for the page")


def drive(folder, name, sources):
    server, layout = Server(), page()["layout"]
    with Browser(name) as browser:
        browser.ask("POST", "/url", {"url": server.url})
        browser.make_room(layout["columns"] * layout["column"] + 2 * layout["edge"], layout["rows"] * layout["row"] + 2 * layout["edge"])
        print(browser.run("return navigator.userAgent"))
        for place in places(sources):
            browser.run("document.getElementById('sheet').replaceChildren(); location.hash = arguments[0]", place)
            for _ in range(200):
                if browser.run("return document.querySelectorAll('#sheet > i').length === 4"):
                    break
                time.sleep(0.05)
            picture(folder, place).write_bytes(base64.b64decode(browser.ask("GET", "/screenshot")))


def write_cells(folder, scale=2):
    """One file per screenful for the programs in scripts/windows/, at `scale` pixels to a CSS pixel: a line with the family, weight,
    slant and size of the font and the width, height and square of the sheet, then x, baseline and text of each cell of plain text."""
    layout = page()["layout"]
    width = (layout["columns"] * layout["column"] + 2 * layout["edge"]) * scale
    height = (layout["rows"] * layout["row"] + 2 * layout["edge"]) * scale
    up, down = round(1900 / 2000 * layout["size"]), round(450 / 2000 * layout["size"])
    for place in places():
        style, part = place.split("/")
        outlines = shared(style, False)
        slant = style.endswith("Italic")
        family = TTFont(FONTS / f"ttf/OffentligSans-{style}.ttf")["name"].getDebugName(1)
        lines = [f"{family}\t{outlines.weight}\t{int(slant)}\t{layout['size'] * scale}\t{width}\t{height}\t{layout['edge'] * scale}"]
        for section, text, column, row in cells()[0]:
            if section["kind"] == "run" and row // layout["rows"] == int(part):
                x = (layout["edge"] + column * layout["column"] + layout["inset"]) * scale
                y = (layout["edge"] + row % layout["rows"] * layout["row"] + up + (layout["row"] - up - down) / 2) * scale
                lines.append(f"{x}\t{y:.0f}\t{text}")
        (Path(folder) / f"{style}-{part}.tsv").write_text("\n".join(lines) + "\n", "utf-8", newline="\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", choices=["shoot", "drive", "places", "cells", "compare"])
    parser.add_argument("folder", type=Path, nargs="?")
    parser.add_argument("--open", dest="opening", help="command that opens {url} in the browser")
    parser.add_argument("--shot", help="command that writes a picture of the browser's window to {out}")
    parser.add_argument("--settle", type=float, default=0.6, help="seconds between showing a screenful and its picture")
    parser.add_argument("--browser", choices=DRIVERS)
    parser.add_argument("--tolerance", type=float, default=1, help="picture pixels that ink may stray")
    parser.add_argument("--variable", action="store_true", help="the variable fonts too")
    parser.add_argument("--only", nargs="+", choices=STYLES, default=[], metavar="STYLE", help="these styles, such as Regular BlackItalic")
    args = parser.parse_args()
    ONLY.extend(args.only)
    if args.what != "places":
        if args.folder is None:
            parser.error(f"{args.what} needs a folder")
        args.folder.mkdir(parents=True, exist_ok=True)
    sources = ("static", "variable") if args.variable else ("static",)
    if args.what == "shoot":
        shoot(args.folder, args.opening, args.shot, sources, args.settle)
    elif args.what == "drive":
        drive(args.folder, args.browser, sources)
    elif args.what == "places":
        print("\n".join(places(sources)))
    elif args.what == "cells":
        write_cells(args.folder)
    else:
        return compare(args.folder, args.tolerance, args.variable)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:  # Python would exit with 1, which here means that something differs
        traceback.print_exc()
        sys.exit(2)
