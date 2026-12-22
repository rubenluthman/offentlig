"""Fit the kerning of the three masters of each slant to the rules of K3 and K24, in one pass.

    venv/bin/python scripts/fit_kerning.py --out build/kerning-fit [--slant upright] [--jobs 3] [--since FOLDER] [--all]

It reads the kerning of `sources/` and the outlines of the built statics, so build first. Per slant it writes `<Family>-<master>.ufo/
kerning.plist` for the three masters, `<slant>-left.tsv` (every pair that still breaks a rule at a static, with the reason),
`<slant>-moved.tsv` (every pair whose kerning changed, the largest change first) and `<slant>-summary.json` to the output folder, never to
`sources/`. The same input gives the same files, byte for byte; times and memory go to the terminal only.

A fit also keeps what it measured (`measured/`) and what it was given and gave (`<slant>-state.npz`). The next fit in the same folder, or
one that names it with `--since`, measures only the contours that are new and fits only the pairs that a change touches: a redrawn glyph, an
edited value, a rule that now takes a pair in. Every other pair keeps the value of the earlier fit, which is the value this fit would give
it, so the files are the same as those of a fit of every pair (`--all`).

The rules, at all nine statics: the floor (aim: plus 10 at a master, plus 1.5 between masters), the body gap of a marked letter, and the
word-space limit, which gives way to the other two. The floor holds in the variable font halfway between two statics as well: a dash can
stand clear under a bar at both and touch it in between. `kerning_fit.py` holds the arithmetic.
"""
import argparse
import collections
import hashlib
import importlib.util
import inspect
import json
import multiprocessing
import os
import plistlib
import re
import shutil
import sys
import time
from pathlib import Path

import numpy as np
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "scripts")]

import conftest
import kerning_fit as fit

# The numbers of the family that is fitted, read by `family` from `kerning.toml` in its sources. `AIM`: the room past the floor, at a master
# and at a weight between two masters. `REACH`, `REACH_SHARE`, `SLASH_SHARE`: how far a limit may pull one glyph over or under the other, in
# units at the three masters, as a share of the narrower glyph, and that share beside the fraction slash. The white is measured over the
# heights two glyphs share, so without this stop a limit puts the quote of `‰“` over the far ring. `PLACED`: the units a marked letter may
# sit nearer than its base. `SOURCE`: {master: the style in the name of its source}. `AXIS`: the tag of the weight axis; `USER`: {weight between two statics: its place as
# the variable font counts}.
AIM = REACH = REACH_SHARE = SLASH_SHARE = PLACED = SOURCE = AXIS = USER = None
# What the word-space limit moves: every pair over it, only the pairs that kerning opened, or none. Most pairs over it stand there by the
# shapes of their glyphs (`F-`), and each moved pair costs about 4 bytes in a font and 0.7 in a web font.
LIMITS = ("all", "opened", "none")
BLOCK = 60_000  # pairs solved at a time, for the memory
SLANTS = {"upright": False, "italic": True}
PACKAGE = Path(importlib.util.find_spec("typeface_production.checks").origin).parent  # the shared measures


def family(italic=False):
    """Tell the fit and its arithmetic which family they work on: the masters and statics of one slant from the designspace of
    `conftest.FAMILY` in `conftest.SOURCES`, and the fit's numbers from `kerning.toml` beside it. Returns what was read, for the digest.

    A static is named by its style without `Italic`, the one that is only `Italic` as `Regular`: the names `conftest.static_path` takes."""
    import tomllib
    from fontTools.designspaceLib import DesignSpaceDocument

    global AIM, REACH, REACH_SHARE, SLASH_SHARE, PLACED, SOURCE, AXIS, USER
    file = conftest.SOURCES / f"{conftest.FAMILY}{'-Italic' if italic else ''}.designspace"
    doc = DesignSpaceDocument.fromfile(file)
    if len(doc.axes) != 1:
        raise SystemExit(f"{file.name}: the fit takes a family with one axis, and this one has {len(doc.axes)}")
    axis = doc.axes[0]
    at = lambda item: float(item.getFullDesignLocation(doc)[axis.name])
    weight = {i.styleName.replace("Italic", "").replace(" ", "") or "Regular": at(i) for i in sorted(doc.instances, key=at)}
    static = {place: name for name, place in weight.items()}
    masters = sorted((s for s in doc.sources if not s.layerName), key=at)
    if len(masters) != 3 or any(at(m) not in static for m in masters):
        raise SystemExit(f"{file.name}: the fit takes three masters, each at the place of a static, and this family has masters at {[at(m) for m in masters]}")
    between, USER = {}, {}
    for one, other in zip(weight.values(), list(weight.values())[1:]):
        halfway = (axis.map_backward(one) + axis.map_backward(other)) / 2  # as a user of the variable font names it
        between[f"{halfway:g}"], USER[f"{halfway:g}"] = float(axis.map_forward(halfway)), halfway
    numbers = {key: entry["value"] for key, entry in tomllib.loads((conftest.SOURCES / "kerning.toml").read_text())["values"].items()}
    unset = [static[at(m)] for m in masters if static[at(m)] not in numbers["kerning.reach"]]
    if unset:
        raise SystemExit(f"kerning.toml: `kerning.reach` has no value for {', '.join(unset)}; it takes one for each master")
    AIM = {True: float(numbers["kerning.aim"]["master"]), False: float(numbers["kerning.aim"]["between"])}
    REACH, REACH_SHARE, SLASH_SHARE = tuple(float(numbers["kerning.reach"][static[at(m)]]) for m in masters), float(numbers["kerning.reach_share"]), float(numbers["kerning.slash_share"])
    PLACED, AXIS = float(numbers["kerning.placed"]), axis.tag
    SOURCE = {static[at(m)]: Path(m.filename).stem.removeprefix(conftest.FAMILY + "-") for m in masters}
    fit.family([static[at(m)] for m in masters], weight, between, numbers["kerning.jump"], numbers["kerning.past"])
    return repr((fit.MASTERS, fit.WEIGHT, fit.BETWEEN, fit.JUMP, fit.PAST, AIM, REACH, REACH_SHARE, SLASH_SHARE, PLACED, SOURCE, AXIS, USER))


def ink(contours):
    """The bytes of a list of contours, for a digest."""
    return b"".join(len(c).to_bytes(4, "little") + np.ascontiguousarray(c, dtype=float).tobytes() for c in contours)


def signatures(names, contours, advance, body):
    """Per glyph a digest of what a fit reads of it at one static beside the measured distances: its outline and advance, its body and
    which glyph is its base."""
    return np.array([hashlib.sha256(ink(contours[g]) + repr((float(advance[g]), body.base(n), body.by_name(n))).encode() + ink(body.contours(n))).hexdigest()[:32] for g, n in enumerate(names)])


def measuring_code():
    """A digest of every module of the shared measuring package. The modules of `tests/` only hand it this family's values, so their own code
    does not show a change in a measure. All modules count, used here or not: a list of the used ones goes stale, and a fit too many only
    costs time."""
    found = hashlib.sha256()
    for file in sorted(PACKAGE.glob("*.py")):
        found.update(file.name.encode() + b"\0" + file.read_bytes() + b"\0")
    return found.hexdigest()


def gaps_code():
    """A digest of the code whose answers a later measurement may take over."""
    return hashlib.sha256("".join(inspect.getsource(x) for x in (fit.Outlines, fit.reach, fit.contour_gaps, fit.clearance, fit.clear_of_marks, ink)).encode()).hexdigest()[:16]


def earlier_answers(earlier):
    """({distance: (keys of the contours, their gaps)}, {digest: kerning} of the typed marks) of an earlier measurement of the same place,
    empty where there is none or other code made it. A drawn change leaves most contours as they were, and the distance between two
    contours depends on the two alone."""
    if earlier is None or not earlier.exists():
        return {}, {}
    data = np.load(earlier)
    if "gaps_code" not in data or str(data["gaps_code"]) != gaps_code():
        return {}, {}
    return {float(data[k + "_at"]): (data["keys"], data[k + "_gaps"]) for k in ("clear", "aim")}, dict(zip(data["typed_keys"].tolist(), data["typed_values"].tolist()))


def measure(job):
    """The distances of one static, or of the variable font at one of `fit.BETWEEN`, kept in `work` under the content of the font and of this
    code. `earlier`: the file an earlier fit kept for the same place, or None."""
    fonts, sources, weight, italic, work, earlier = job
    conftest.BUILD, conftest.SOURCES = fonts, sources
    family(italic)
    from body_gap import Body
    from open_pairs import Font, has_no_ink_at_x_height, FACING
    from floor import font_floor
    from typeface_production.checks.floor import read_contours
    from typeface_production.checks.spans import Shaper

    between = weight in fit.BETWEEN
    variable = fonts / "variable" / conftest.variable_file(italic)
    path = variable if between else conftest.static_path(weight, italic)
    parts = (measure, earlier_answers, signatures, ink, fit.Outlines, fit.reach, fit.contour_gaps, fit.clearance, fit.whites, fit.mouths, Font, Body, font_floor, typed_bounds, typed_at, placed, fit.clear_of_marks)
    code = "".join(inspect.getsource(x) for x in parts) + repr((AIM, FACING, typed_contexts())) + measuring_code()
    file = work / f"{path.stem}-{weight}-{hashlib.sha256(path.read_bytes() + code.encode()).hexdigest()[:16]}.npz"
    if file.exists():
        return str(file), 0.0
    if earlier is not None and earlier.name == file.name and earlier.exists():  # the same font and code: one file under two folders
        try:
            os.link(earlier, file)
        except OSError:
            shutil.copyfile(earlier, file)
        return str(file), 0.0
    began = time.perf_counter()
    gaps, kept = earlier_answers(earlier)
    part = file.with_suffix(f".{multiprocessing.current_process().pid}.npz")

    def distances(outlines, floor, aim):
        """What is kept of the nearest-ink distances: the two matrices over the glyphs, and the gaps of the contours they are built from."""
        out = {"keys": np.array(outlines.keys), "gaps_code": gaps_code()}
        for key, distance in (("clear", floor), ("aim", floor + aim)):
            apart = fit.contour_gaps(outlines, distance, gaps.get(float(distance)))
            out.update({key: fit.clearance(outlines, distance, apart).astype(np.float32), key + "_at": float(distance), key + "_gaps": apart})
        return out

    if between:
        from fontTools.varLib.instancer import instantiateVariableFont

        path = file.with_suffix(f".{multiprocessing.current_process().pid}.ttf")
        instantiateVariableFont(TTFont(variable), {AXIS: USER[weight]}).save(path)
        tt, (contours, _) = TTFont(path), read_contours(path)
        names = tt.getGlyphOrder()
        outlines = fit.Outlines([contours[g] for g in range(len(names))], [tt["hmtx"][n][0] for n in names])
        floor = font_floor(path)
        typed = typed_at(Shaper(path).font, contours, outlines.advance, AIM[False], kept)
        path.unlink()
        np.savez(part, names=np.array(names), floor=floor, **distances(outlines, floor, AIM[False]), **typed)
        part.replace(file)
        return str(file), time.perf_counter() - began
    font, body = Font(path), Body(path)
    names = font.tt.getGlyphOrder()
    advance = [font.hm[n][0] for n in names]
    outlines = fit.Outlines([font.contours[g] for g in range(len(names))], advance)
    floor = font_floor(path)
    spans = [font.shaper.spans(g) for g in range(len(names))]
    high, low = np.array([s.hi for s in spans]), np.array([s.lo for s in spans])
    white = fit.whites(high, low, advance)
    # a quote or the underscore is measured only beside a glyph that faces most of its height
    inked = np.isfinite(high)
    for g in (g for g, n in enumerate(names) if has_no_ink_at_x_height(n)):
        faced = (inked & inked[g]).sum(axis=1) >= FACING * max(inked[g].sum(), 1)
        white[g, ~faced] = np.inf
        white[~faced, g] = np.inf
    # the facing edges of the body: leftmost and rightmost ink without marks; and those of the part of the base glyph that the body repeats,
    # which is the stem alone for a typed form drawn without components (`ɨ̀` has no dot, and the dot of an italic `ɨ` leans past its stem)
    edges, base_edges = np.full((len(names), 2), np.nan), np.full((len(names), 2), np.nan)
    for g, n in enumerate(names):
        base = body.contours(body.base(n)) if body.base(n) else []
        if body.by_name(n) is not None:
            base = [min(base, key=lambda c: c[:, 1].min())]
        for out, contours in ((edges, body.contours(n)), (base_edges, base)):
            if contours:
                x = np.concatenate(contours)[:, 0]
                out[g] = x.min(), x.max()
    aim = AIM[weight in fit.MASTERS]
    typed = typed_at(font.shaper.font, font.contours, advance, aim, kept)
    np.savez(part, names=np.array(names), advance=np.array(advance, dtype=float), floor=floor, word=font.word, white=white, edges=edges, base_edges=base_edges, **typed,
             sig=signatures(names, font.contours, advance, body), mouth=fit.mouths(high, low, advance).astype(np.float32), **distances(outlines, floor, aim))
    part.replace(file)
    return str(file), time.perf_counter() - began


def typed_contexts():
    """[(text, features)] of the sequences in which a capital stands before a letter and the marks typed after it, in every set of features
    `tests/test_typed_accent_kerning.py` shapes them with."""
    import typed_lists as rule

    return [(capital + sequence, features) for sequence in rule.SCOPE for capital in rule.CAPS for features in rule.FEATURES.values()], float(rule.FLOOR)


def placed(font, text, features):
    """[(glyph, x, y)] of a shaped text, kerning on: where each glyph stands."""
    import uharfbuzz as hb

    buffer = hb.Buffer()
    buffer.add_str(text)
    buffer.guess_segment_properties()
    hb.shape(font, buffer, dict(features, kern=True))
    x, out = 0, []
    for info, position in zip(buffer.glyph_infos, buffer.glyph_positions):
        out.append((info.codepoint, x + position.x_offset, position.y_offset))
        x += position.x_advance
    return out


def typed_bounds(contours, advance, shape, contexts, floor, aim, kept=None, used=None):
    """(pairs as rows of two glyphs, their floor, their aim) for the pairs that stand before typed marks: the smallest kerning that keeps
    the first glyph `floor`, and `aim`, from every mark typed after the second. `shape(text, features)`: as `placed`; `contexts`:
    [(text, features)], each a glyph, its neighbor and the marks typed after it once shaped. A sequence that shapes to two glyphs is a
    pair like any other and gets nothing here.

    The fit measures two glyphs, and the helper capitals exist for a third: `Y.tk02` before `ṣ` is kerned for the grave that follows, so a
    limit that looks at the two alone closes it and the grave lands on the arm.

    `kept`: {digest: kerning} of an earlier measurement, taken where the glyph, the marks and the distance are the same; `used` gets the
    digests and answers of this one."""
    found, seen = {}, {}
    kept, used = kept or {}, {} if used is None else used
    for text, features in contexts:
        glyphs = shape(text, features)
        if len(glyphs) < 3:
            continue
        (first, _, _), (second, x, y) = glyphs[:2]
        marks = tuple((g, mx - x, my - y) for g, mx, my in glyphs[2:])
        if (first, marks) not in seen:
            drawn = [c + (dx, dy) for g, dx, dy in marks for c in contours[g]]
            seen[first, marks] = []
            for d in (floor, aim):
                key = hashlib.sha256(ink(contours[first]) + repr((float(advance[first]), float(d))).encode() + ink(drawn)).hexdigest()[:32]
                if key not in kept:
                    kept[key] = fit.clear_of_marks(contours[first], advance[first], drawn, d) if drawn and contours[first] else -np.inf
                used[key] = kept[key]
                seen[first, marks].append(kept[key])
        found[first, second] = np.maximum(found.get((first, second), -np.inf), seen[first, marks])
    pairs = np.array(sorted(found), dtype=np.int64).reshape(-1, 2)
    bounds = np.array([found[tuple(p)] for p in pairs.tolist()], dtype=float).reshape(-1, 2)
    return pairs, bounds[:, 0], bounds[:, 1]


def typed_at(font, contours, advance, aim, kept=None):
    """The bounds of the typed marks at one font, as the arrays `measure` keeps. `kept`: the answers of an earlier measurement."""
    contexts, floor = typed_contexts()
    used = {}
    pairs, clear, aimed = typed_bounds(contours, advance, lambda text, features: placed(font, text, features), contexts, floor, floor + aim, kept, used)
    return {"typed": pairs, "typed_clear": clear, "typed_aim": aimed, "typed_keys": np.array(list(used), dtype=str), "typed_values": np.array(list(used.values()), dtype=float)}


def scope(names, italic):
    """(pairs the tests measure, as a matrix over the glyphs; glyphs the floor holds beside a fraction slash)."""
    import open_pairs
    import floor as floor_test
    import floor_lists

    path = conftest.static_path(fit.MASTERS[1], italic)
    sh = open_pairs.shaper(fit.MASTERS[1], italic)
    index = {n: i for i, n in enumerate(names)}
    texts = open_pairs.pair_texts(fit.MASTERS[1], italic)
    sets = {**open_pairs.PAIR_SETS, **{n: floor_test.features_of(n) for n in floor_lists.PAIR_SETS + floor_lists.FRACTION_SETS}}
    pairs = np.zeros((len(names), len(names)), dtype=bool)
    features_seen = set()
    for features in sets.values():
        key = tuple(sorted(features.items()))
        if key in features_seen:
            continue
        features_seen.add(key)
        table = open_pairs.table_of(fit.MASTERS[1], italic, features, texts)
        gids = np.array(table.gids)
        pairs[np.ix_(gids, gids)] = True
        # the first glyphs `calt` and `rclt` swap before another glyph: those with a raised or a helper form
        swaps = [i for i, g in enumerate(table.gids) if any(names[g].split(".")[0] + s in index for s in (".case", ".tk01"))]
        table.kerning(swaps, np.arange(len(table.texts)))
        for (_, b), first in table.first_shaped.items():
            pairs[first, table.gids[b]] = True
    default = {sh.shape(t)[0][0] for t in texts}
    small = {sh.shape(d, floor_test.features_of(n))[0][0] for d in "0123456789" for n in floor_lists.SMALL_SETS}
    for digit in small:  # `frac`: a column before a numerator, a denominator before a column
        pairs[digit, list(default)] = pairs[list(default), digit] = True
    for a, b in open_pairs.source_pairs(italic, index):
        pairs[index[a], index[b]] = True
    beside = small | {sh.shape(t)[0][0] for t in floor_lists.typed_rows()}
    beside |= {sh.shape(s, floor_test.features_of(n))[0][0] for s in floor_lists.FRACTION_SIGNS for n in floor_lists.SIGN_SETS}
    return pairs, beside, path


def kinds(names, italic):
    """(share of a word space each pair may open, per pair; the glyphs that are a letter; the quotes) from the text of the glyphs."""
    import body_gap
    import open_pairs

    font = open_pairs.Font(conftest.static_path(fit.MASTERS[1], italic))
    post = plistlib.loads((conftest.ufo_path(SOURCE[fit.MASTERS[1]]) / "lib.plist").read_bytes())["public.postscriptNames"]
    text = [open_pairs.text_of(n, font.rev, post) for n in names]
    found = sorted({t for t in text if t})
    number = {t: i for i, t in enumerate(found)}
    real = np.array([[open_pairs.is_real_pair(a, b) for b in found] for a in found])
    at = np.array([number[t] if t else -1 for t in text])
    share = np.where(real[np.ix_(at, at)], open_pairs.REAL_LIMIT, open_pairs.ART_LIMIT)
    share[at < 0, :] = share[:, at < 0] = np.inf  # a glyph with no text of its own has no limit
    letter = np.array([bool(t) and open_pairs.is_letter(t) for t in text])
    return share, letter, np.array([n.split(".")[0] in body_gap.QUOTE_GLYPHS for n in names])


def ties(names, groups, italic):
    """Per pair the number of the pair whose kerning it shares, itself where it shares none: what the tests hold to one value."""
    from accent_lists import OPENING_PUNCTUATION
    from conftest import shaper
    from typed_lists import HELPER, TYPED_I, TYPED_ON_THE_RIGHT

    index = {n: i for i, n in enumerate(names)}
    count = len(names)
    like = np.arange(count * count).reshape(count, count)
    sh = shaper(fit.MASTERS[1], italic)

    def glyph(text, features):
        shaped = sh.shape(text, features)
        assert len(shaped) == 1, (text, features)
        return shaped[0][0]

    opening = {glyph(c, f) for c in OPENING_PUNCTUATION for f in ({}, {"case": True}, {"ss03": True})}
    rows = np.array([g for g in range(count) if g not in opening])
    capitals = np.array([index[m] for g in "TVY" for m in groups[f"public.kern1.{g}"] if m in index])
    for features in ({}, {"ss03": True}):
        for pairs, first in ((TYPED_ON_THE_RIGHT, rows), (TYPED_I.items(), capitals)):
            for typed, letter in pairs:
                like[first, glyph(typed, features)] = like[first, glyph(letter, features)]
    few = [glyph(c, {}) for c in "AOTVYaoy."]
    for text, right, left in (("Ĳ", "J", "I"), ("ĳ", "j", "i"), ("ŉ", "n", "’")):
        like[glyph(text, {}), few] = like[glyph(right, {}), few]
        like[few, glyph(text, {})] = like[few, glyph(left, {})]
    for c in "TVYA":
        like[glyph("ẞ", {}), glyph(c, {})] = like[glyph("B", {}), glyph(c, {})]
    for c in "TVYAL":
        like[glyph(c, {}), glyph("ẞ", {})] = like[glyph(c, {}), glyph("H", {})]
    for n in names:  # a helper capital draws its capital and stands after the same letters
        if HELPER.search(n):
            like[:, index[n]] = like[:, index[HELPER.sub("", n)]]
    return like


def after_opening(names, italic):
    """(pairs, their base pairs) as numbers of pairs: a letter with a mark after an opening quote, a low quote or the underscore, and its
    base letter there. The mark sits above or below the base letter, so the letter kerns no tighter than its base letter does
    (`tests/test_opening_marks.py`, which reads the compiled values and allows no unit of difference)."""
    import opening_marks as rule
    from conftest import shaper

    sh = shaper(fit.MASTERS[1], italic)
    letters = rule.marked_letters(conftest.static_path(fit.MASTERS[1], italic))
    found = set()
    for features in rule.FEATURES.values():
        for letter, base in letters:
            if len(sh.shape(letter, features)) != 1:
                continue
            for left in rule.LEFT:
                marked, plain = ([g[0] for g in sh.shape(left + c, features)] for c in (letter, base))
                if len(marked) == len(plain) == 2 and marked != plain:
                    found.add((marked[0] * len(names) + marked[1], plain[0] * len(names) + plain[1]))
    found = np.array(sorted(found), dtype=np.int64).reshape(-1, 2)
    return found[:, 0], found[:, 1]


def differs(one, other):
    """Where two arrays differ; two missing numbers are the same."""
    one, other = np.asarray(one), np.asarray(other)
    if one.shape != other.shape:
        return np.ones(np.shape(other), dtype=bool)
    out = one != other
    if one.dtype.kind == "f" and other.dtype.kind == "f":
        out &= ~(np.isnan(one) & np.isnan(other))
    return out


# What a fit keeps for the next one (`Slant.state`): what every pair was given, and what it got.
PER_GLYPH = ("sig", "edges", "base_edges", "advance")
PER_PAIR = ("before", "scope", "share", "ruled", "free", "columns", "column", "slash", "like")
# The files whose every byte is part of a fit beside what `state` compares pair by pair: the arithmetic and the measures of the body gap.
# The lists of the tests are not among them: they decide which pairs are in scope, tied, held or limited, and that is compared per pair.
RULES = ("scripts/kerning_fit.py", "scripts/fit_kerning.py", "tests/body_gap.py", "tests/floor.py", "tests/conftest.py", "tests/data/marked-letter-gaps.json.gz")


def tabular(name):
    """A glyph that keeps its place in a column of figures: the tabular forms and the figure dash."""
    return "tf" in name.split(".")[1:] or name in ("figuredash", "uni2012")


class Slant:
    """The fit of the three masters of one slant."""

    only, kept, why = None, None, "no earlier fit"  # a fit of every pair, until `changed` finds an earlier one to go on from

    def __init__(self, italic, files, limit="all", earlier=None):
        """`files`: what `measure` kept for every place; `earlier`: (what `state` of an earlier fit gave, the folder of its measurements), to
        fit only the pairs that a change since then touches."""
        self.italic, self.style = italic, "Italic" if italic else ""
        self.files = [Path(f).name for f in files]
        self.data = [np.load(f) for f in files]
        self.data, between = self.data[: len(fit.WEIGHTS)], self.data[len(fit.WEIGHTS) :]
        self.names = [str(n) for n in self.data[0]["names"]]
        assert all(list(d["names"]) == self.names for d in self.data + between), "the fonts differ in their glyphs"
        self.pairs, beside, path = scope(self.names, italic)
        self._matrices = [{k: d[k] for k in ("clear", "aim", "white", "mouth") if k in d} for d in self.data + between]
        for d, matrices in zip(self.data + between, self._matrices):  # a pair before typed marks stays clear of them too
            first, second = d["typed"].T
            for key in ("clear", "aim"):
                matrices[key][first, second] = np.maximum(matrices[key][first, second], d["typed_" + key])
        share, letter, quote = kinds(self.names, italic)
        self.limited = limit
        if limit == "none":
            share = np.full_like(share, np.inf)
        from body_gap import Body
        from open_pairs import Kerning

        self.kerning = [Kerning(SOURCE[m]) for m in fit.MASTERS]
        self.source = [self.kerning[0].source.get(n, n) for n in self.names]
        self.groups = self.kerning[0].groups
        assert all(k.groups == self.groups for k in self.kerning), "the masters differ in their groups"
        self.before = np.array([fit.effective(k.kern, k.groups, self.source) for k in self.kerning])
        # tabular figures keep their columns: no kerning between two of them
        tab = np.array([tabular(n) for n in self.names])
        self.columns = tab[:, None] & tab[None, :]
        self.column = tab[:, None] ^ tab[None, :]
        body = Body(path)
        index = {n: i for i, n in enumerate(self.names)}
        self.base = np.array([index[body.base(n)] if body.marked(n) and body.base(n) else i for i, n in enumerate(self.names)])
        self.marked = self.base != np.arange(len(self.names))
        side = letter | quote
        self.ruled = (self.marked[:, None] | self.marked[None, :]) & side[:, None] & side[None, :] & (letter[:, None] | letter[None, :])
        slash = np.array([n.split(".")[0] == "fraction" for n in self.names])
        held = np.isin(np.arange(len(self.names)), list(beside))
        self.slash = slash[:, None] | slash[None, :]
        # the facing edges: of the body, and of the ink where a glyph is a mark alone
        self.edges = np.stack([d["edges"] for d in self.data])
        self.base_edges = np.stack([d["base_edges"] for d in self.data])
        self.advance = np.stack([d["advance"] for d in self.data])
        for w, weight in enumerate(fit.WEIGHTS):
            glyf = TTFont(conftest.static_path(weight, italic))["glyf"]
            for g in np.nonzero(np.isnan(self.edges[w, :, 0]))[0]:
                if glyf[self.names[g]].numberOfContours:
                    self.edges[w, g] = glyf[self.names[g]].xMin, glyf[self.names[g]].xMax
        self.free = (slash[:, None] & ~held[None, :]) | (~held[:, None] & slash[None, :])  # E3: no floor beside the slash
        self.like = ties(self.source, self.groups, italic)
        # A default letter beside a round-dot form is never set, and the sources may give the two values: no test holds such a pair.
        own = np.arange(self.pairs.size).reshape(self.pairs.shape)
        apart = (self.before != self.before.reshape(3, -1)[:, self.like]).any(axis=0)
        self.untied = int((apart & self.pairs).sum())
        self.like = np.where(apart, own, self.like)
        self.like = self.like.ravel()[self.like]
        shared = np.zeros(self.pairs.size, dtype=bool)
        shared[self.like[self.pairs]] = True
        self.pairs = shared[self.like]  # all the pairs of one value, or none
        self.first, self.second = np.nonzero(self.pairs & ~self.columns)
        self.share = share
        self._bodies, self._apart = {}, {}
        self.hold(*after_opening(self.names, italic))
        self.scope = self.pairs.copy()
        self.sig, self.word = np.stack([d["sig"] for d in self.data]), np.array([float(d["word"]) for d in self.data])
        if earlier is not None:
            self.kept = earlier[0]
            self.only, self.why = self.changed(*earlier)

    def digest(self):
        """A digest of what every pair of a fit rests on: the glyphs, the groups, what the limit moves, the files of `RULES` and
        the measuring package."""
        found = hashlib.sha256(repr((self.names, self.source, sorted((g, tuple(m)) for g, m in self.groups.items()), self.limited, self.italic, family(self.italic))).encode())
        for file in [ROOT / file for file in RULES]:
            found.update(file.read_bytes())
        found.update(measuring_code().encode())
        return found.hexdigest()

    def changed(self, kept, measured):
        """(the pairs to fit again after the fit that kept `kept`, as a matrix; None), or (None, why every pair is fitted again).

        A pair is fitted again when anything its value is taken from differs: a measured distance at any place, a glyph of it or the base
        glyph of one, the value it starts from, or its place in the rules (in scope, limited, tied, held). So is every pair that shares its
        value, the marked pairs that lean on it and the pairs held to it, and so on from those. Every other pair is given what it was given
        then, so it gets what it got then."""
        if str(kept["digest"]) != self.digest():
            return None, "the glyphs, the groups or the rules differ from the earlier fit"
        if differs(kept["word"], self.word).any():
            return None, "the word space differs from the earlier fit"
        glyph = (kept["base"] != self.base) | differs(kept["sig"], self.sig).any(axis=0) | differs(kept["advance"], self.advance).any(axis=0)
        glyph |= differs(kept["edges"], self.edges).any(axis=(0, 2)) | differs(kept["base_edges"], self.base_edges).any(axis=(0, 2))
        self.redrawn_glyphs = int(glyph.sum())
        glyph |= glyph[self.base]
        dirty = glyph[:, None] | glyph[None, :]
        for name, mine, now in zip(kept["files"].tolist(), self.files, self._matrices):
            if name == mine:
                continue
            if not (measured / name).exists():
                return None, f"a measurement of the earlier fit is gone ({name})"
            data = np.load(measured / name)
            first, second = data["typed"].T
            for key in now:
                then = data[key]
                if key in ("clear", "aim"):
                    then[first, second] = np.maximum(then[first, second], data["typed_" + key])
                dirty |= differs(then, now[key])
        dirty |= differs(kept["before"], self.before).any(axis=0)
        for key in PER_PAIR[1:]:
            dirty |= differs(kept[key], getattr(self, key))
        dirty |= kept["turn"][kept["like"]] != self.turn[self.like]
        held = {tuple(x) for x in np.stack([self.held, self.held_to], axis=1).tolist()} ^ {tuple(x) for x in np.stack([kept["held"], kept["held_to"]], axis=1).tolist()}
        flat = dirty.reshape(-1)  # the same pairs, by their numbers
        flat[np.array([pair for pair, _ in held], dtype=np.int64)] = True
        self.touched = int(dirty.sum())
        for like in (kept["like"], self.like):  # every pair of one value, as the values were shared then and as they are now
            shared = np.zeros(flat.size, dtype=bool)
            shared[like[dirty]] = True
            flat |= shared[like].ravel()
        while True:
            before = int(flat.sum())
            flat |= (self.ruled & dirty[np.ix_(self.base, self.base)]).ravel()  # a marked pair leans on its base pair
            flat[self.held[flat[self.held_to]]] = True
            shared = np.zeros(flat.size, dtype=bool)
            shared[self.like[dirty]] = True
            flat |= shared[self.like].ravel()
            if int(flat.sum()) == before:
                return dirty, None

    def hold(self, pair, base):
        """Keep each of `pair` (numbers of pairs) from kerning tighter than its `base` pair. A pair that shares the value of its base pair
        holds that already. `self.turn` is the turn of every value in the fit: a value held to another one comes after it."""
        apart = self.like.ravel()[pair] != self.like.ravel()[base]
        order = np.argsort(pair[apart], kind="stable")
        self.held, self.held_to = pair[apart][order], base[apart][order]
        self.turn = np.zeros(self.like.size, dtype=np.int8)
        value, to = self.like.ravel()[self.held], self.like.ravel()[self.held_to]
        ruled = np.flatnonzero(self.ruled)
        leans = self.like.ravel()[ruled], self.like.ravel()[self.base[ruled // len(self.base)] * len(self.base) + self.base[ruled % len(self.base)]]
        for _ in range(8):
            before = self.turn.copy()
            np.maximum.at(self.turn, value, self.turn[to] + 1)
            # a marked pair leans on its base pair: after it too where that one waits its turn
            np.maximum.at(self.turn, leans[0], np.where(self.turn[leans[1]] > 0, self.turn[leans[1]] + 1, 0).astype(np.int8))
            if (self.turn == before).all():
                break
        else:
            raise ValueError("pairs are held to the values of one another in a ring")

    def at(self, what, pairs):
        """(pairs, 9) of one measured matrix, or (pairs, 17) of the two taken between the statics too."""
        a, b = pairs
        return np.stack([d[what][a, b] for d in self._matrices if what in d], axis=1).astype(float)

    @staticmethod
    def all_places(bound, fill):
        """A bound at the nine statics, widened to the weights between them, where it does not hold."""
        return np.pad(bound, ((0, 0), (0, len(fit.BETWEEN))), constant_values=fill)

    def bounds(self, pairs):
        """(floor, aim, limit) of the pairs at all the places, as kerning. The limit counts no white inside a mouth; `limits` gives the one of
        K24, which does."""
        a, b = pairs
        clear, aim = self.at("clear", pairs), self.at("aim", pairs)
        clear[self.free[a, b]] = aim[self.free[a, b]] = -np.inf
        limit, allowed = self.limits(pairs)
        return clear, aim, self.all_places(fit.limits_at_the_lips(limit, allowed, self.at("mouth", pairs)), np.inf)

    def limits(self, pairs):
        """(the limit of K24 at the nine statics, as kerning; the white it allows)."""
        share = self.share[pairs][:, None]
        allowed = share * np.array([float(d["word"]) for d in self.data])
        with np.errstate(invalid="ignore"):
            limit = allowed - self.at("white", pairs)
        limit[~np.isfinite(limit) | np.isinf(share[:, 0])[:, None]] = np.inf
        return limit, allowed

    def stop(self, pairs):
        """The kerning under which no limit pulls the pairs, at the nine weights: a tabular glyph is not pulled out of its column and no glyph
        far over another."""
        a, b = pairs
        edge, width = self.edges, self.edges[:, :, 1] - self.edges[:, :, 0]
        small = np.minimum(width[:, a], width[:, b])
        reach = np.minimum(REACH_SHARE * small, fit.statics_of(np.array([REACH])).T)
        most = edge[:, a, 1] - edge[:, b, 0] - self.advance[:, a] - np.where(self.slash[a, b], SLASH_SHARE * small, reach)
        most = np.where(np.isnan(most), -np.inf, most)  # a space has no edge
        return np.where(self.column[a, b], np.maximum(most, 0.0), most).T

    def bodies(self, w):
        if w not in self._bodies:
            from body_gap import Bodies, Body

            self._bodies[w] = Bodies(Body(conftest.static_path(fit.WEIGHTS[w], self.italic)))
        return self._bodies[w]

    def redrawn(self, w, g):
        """Whether the body of a glyph is drawn otherwise than its base glyph: the typed forms of `ɨ`, which have no dot."""
        shape = self.bodies(w).shape
        return shape(self.names[g])[0] != shape(self.names[self.base[g]])[0]

    def apart(self, w, first, second, gap):
        """The smallest kerning that keeps two bodies `gap` apart. Letters that share their bodies share the answer."""
        bodies = self.bodies(w)
        (a, left_a, one), (b, left_b, two) = bodies.shape(self.names[first]), bodies.shape(self.names[second])
        if (w, a, b, gap) not in self._apart:
            self._apart[w, a, b, gap] = fit.clearance(fit.Outlines([one, two], [0, 0]), gap)[0, 1]
        return self._apart[w, a, b, gap] + left_a - left_b - bodies.body.hm[self.names[first]][0]

    def least(self, pairs, values, seed, limit):
        """The smallest kerning of the marked pairs that the body gap of their base pairs allows, at the nine weights: the one that sets the
        bodies as the base pair has them, and the exact one where that asks for more than the pair has or leaves it over its limit, or where
        a body is not drawn like its base."""
        from body_gap import TOLERANCE, marked_pair_data

        a, b = pairs
        ba, bb = self.base[a], self.base[b]
        base = fit.statics_of(values[:, ba, bb].T)
        edge, drawn, advance = self.edges, self.base_edges, self.advance
        shift = (advance[:, ba] + drawn[:, b, 0] - drawn[:, a, 1]) - (advance[:, a] + edge[:, b, 0] - edge[:, a, 1])
        out = np.where(self.ruled[a, b][:, None], base + shift.T - PLACED, -np.inf)
        own = marked_pair_data()
        now = fit.statics_of(seed)
        redrawn = np.zeros(out.shape, dtype=bool)
        for side, marked in ((a, self.ruled.any(axis=1)), (b, self.ruled.any(axis=0))):
            glyphs, at = np.unique(side, return_inverse=True)
            redrawn |= np.array([[marked[g] and self.redrawn(w, g) for w in range(9)] for g in glyphs], dtype=bool).reshape(-1, 9)[at]
        exact = redrawn | (now > limit + fit.EPS) & (out > limit + fit.EPS)
        for p in np.nonzero(self.ruled[a, b])[0]:
            first, second = self.names[a[p]], self.names[b[p]]
            before = own.get((self.italic, first, second))
            if before is None and not exact[p].any() and (now[p] >= out[p] - fit.EPS).all():
                continue
            # Nearer than its base placement: the rule is on the gap, which is wider than the step where the nearest ink is diagonal, and a
            # pair of the data file keeps the smaller of two gaps.
            for w in range(9):
                if before is None and not exact[p, w] and now[p, w] >= out[p, w] - fit.EPS:
                    continue
                bodies = self.bodies(w)
                need = bodies.gap(self.names[ba[p]], self.names[bb[p]], round(base[p, w]))
                if before is not None:
                    need = min(need, before[w])
                self.exact += 1
                if not exact[p, w] and bodies.gap(first, second, np.floor(now[p, w])) >= need - TOLERANCE:
                    out[p, w] = min(out[p, w], now[p, w])
                elif exact[p, w] or before is not None:
                    found = self.apart(w, a[p], b[p], need - TOLERANCE + PLACED)
                    out[p, w] = found if redrawn[p, w] else min(out[p, w], found)
        return np.maximum(out, self.based(pairs, values))

    def based(self, pairs, values):
        """The kerning of the pairs that their held pairs stand at (`hold`), at the nine weights; -inf for a pair held to none. It is the
        value of each master, so the rounded value of a weight between two masters is no smaller either."""
        number = pairs[0] * len(self.base) + pairs[1]
        out = np.full((len(number), len(fit.WEIGHTS)), -np.inf)
        start, end = np.searchsorted(self.held, number, "left"), np.searchsorted(self.held, number, "right")
        flat = values.reshape(len(values), -1)
        for k in range(int((end - start).max(initial=0))):
            has = start + k < end
            out[has] = np.maximum(out[has], fit.statics_of(flat[:, self.held_to[start[has] + k]].T))
        return out

    def run(self):
        values = self.before.copy()
        self.exact = 0
        count = len(self.first)
        self.moved = np.zeros(count, dtype=bool)
        self.lower = np.full((count, len(fit.WEIGHTS)), -np.inf, dtype=np.float32)
        self.joined = np.full((count, len(fit.PLACES)), -np.inf, dtype=np.float32)
        # the pairs that keep what the earlier fit gave them: none, or those it fitted that no change touches
        same = np.zeros(self.pairs.shape, dtype=bool) if self.only is None else self.kept["fitted"] & ~self.only
        self.again = ~same
        if same.any():
            values[:, same & self.pairs] = self.kept["values"][:, same & self.pairs]
        self.fit(np.nonzero(~same[self.first, self.second])[0], values)
        first, second = self.followers(values)
        self.followed = len(first)
        self.pairs[first, second] = True
        self.first, self.second = np.concatenate([self.first, first]), np.concatenate([self.second, second])
        self.moved = np.concatenate([self.moved, np.zeros(len(first), dtype=bool)])
        self.lower, self.joined = (np.concatenate([x, np.full((len(first), x.shape[1]), -np.inf, dtype=np.float32)]) for x in (self.lower, self.joined))
        a, b = first[same[first, second]], second[same[first, second]]
        if len(a):
            values[:, a, b] = self.kept["values"][:, a, b]
        self.fit(count + np.nonzero(~same[first, second])[0], values)
        late = self.leaning(values, count)
        values[:, self.first[late], self.second[late]] = self.before[:, self.first[late], self.second[late]]
        self.fit(late, values)
        self.again[self.first[late], self.second[late]] = True
        self.values = values
        self.broke = np.zeros(self.pairs.shape, dtype=bool) if self.only is None else self.kept["broke"] & same & self.pairs
        fitted = self.again[self.first, self.second]
        self.broke[self.first[fitted], self.second[fitted]] = self.moved[fitted]
        return values

    def state(self, rows):
        """What the next fit needs to fit only what a change touches: what every pair was given here, what it got, and the rows of `left`."""
        out = {key: getattr(self, key) for key in PER_GLYPH + PER_PAIR + ("base", "word", "turn", "held", "held_to", "values", "broke")}
        out.update(digest=self.digest(), files=np.array(self.files), fitted=self.pairs)
        out["left"] = np.array([(w, rule, reason) for w, rule, reason, *_ in rows], dtype=str).reshape(-1, 3)
        out["left_pair"] = np.array([(a, b) for *_, a, b, _ in rows], dtype=np.int64).reshape(-1, 2)
        out["left_units"] = np.array([units for *_, units in rows], dtype=float)
        return out

    def followers(self, values):
        """The pairs out of scope that share a group pair with a kerned one. No one text the scope is taken from sets them (`ffn`, a square dot
        on one letter only), but once their group pair is kerned they need a value of their own, so they hold the rules too."""
        sides = []
        for prefix in ("public.kern1.", "public.kern2."):
            side = {m: g for g, ms in self.groups.items() if g.startswith(prefix) for m in ms}
            sides.append(np.unique([side.get(n, n) for n in self.source], return_inverse=True)[1])
        kerned = np.zeros(self.pairs.shape, dtype=bool)
        a, b = self.first, self.second
        nonzero = (values[:, a, b] != 0).any(axis=0)
        kerned[sides[0][a[nonzero]], sides[1][b[nonzero]]] = True
        reached = ~self.pairs & ~self.columns & kerned[np.ix_(sides[0], sides[1])]
        shared = np.zeros(self.pairs.size, dtype=bool)
        shared[self.like[reached]] = True
        return np.nonzero(shared[self.like] & ~self.pairs & ~self.columns)  # all the pairs of one value, or none

    def fit(self, pairs, values):
        marked = self.marked[self.first[pairs]] | self.marked[self.second[pairs]]
        turn = self.turn[self.like[self.first[pairs], self.second[pairs]]]
        # the bases first: a marked pair leans on its base pair; then the values held to another one, each after the one it is held to
        parts = [(pairs[~marked & (turn == 0)], False), (pairs[marked & (turn == 0)], True)] + [(pairs[turn == t], True) for t in range(1, int(turn.max(initial=0)) + 1)]
        for part, bound in parts:
            if not len(part):
                continue
            # one solution for the pairs that share a value, inside the bounds of all of them
            share = self.like[self.first[part], self.second[part]]
            part = part[np.argsort(share, kind="stable")]
            share = np.sort(share)
            starts = np.nonzero(np.diff(share, prepend=-1))[0]
            cuts = starts[np.searchsorted(starts, np.arange(0, len(part), BLOCK))[: -(-len(part) // BLOCK)].clip(max=len(starts) - 1)]
            for block in np.split(part, np.unique(cuts)[1:]):
                self.fit_block(block, values, bound)

    def leaning(self, values, count):
        """The first `count` pairs whose base pair came later and moved, with every pair that shares a value with one: they are fitted again."""
        base = self.base[self.first], self.base[self.second]
        rose = np.zeros(self.pairs.shape, dtype=bool)
        rose[self.first[count:], self.second[count:]] = (values != self.before)[:, self.first[count:], self.second[count:]].any(axis=0)
        leans = self.ruled[self.first, self.second] & rose[base]
        shared = np.zeros(self.pairs.size, dtype=bool)
        shared[self.like[self.first[leans], self.second[leans]]] = True
        shared[self.like.ravel()[self.held[rose.ravel()[self.held_to]]]] = True  # and a pair held to one that came later and moved
        return np.nonzero(shared[self.like[self.first, self.second]][:count])[0]

    def fit_block(self, part, values, bound):
        pairs = self.first[part], self.second[part]
        clear, aim, limit = self.bounds(pairs)
        seed = values[:, pairs[0], pairs[1]].T
        stop = self.stop(pairs)
        if self.limited == "opened":
            limit[(seed <= 0).all(axis=1)] = np.inf
            stop = np.maximum(stop, 0.0)
        own = limit[:, : len(fit.WEIGHTS)]
        stop = np.maximum.reduce([stop, fit.at_jumps(own), fit.past_limits(own)])
        stop = self.all_places(np.where([w in fit.MASTERS for w in fit.WEIGHTS], stop, -np.inf), -np.inf)  # the statics between follow the masters
        least = None
        if bound:  # a lower bound of its own: the body gap of a marked letter, the value of a pair it is held to
            least = self.least(pairs, values, seed, limit[:, : len(fit.WEIGHTS)])
            self.lower[part] = least
            least = self.all_places(least, -np.inf)
        share = self.like[pairs]
        start = np.nonzero(np.diff(share, prepend=-1))[0]
        number = np.cumsum(np.diff(share, prepend=-1) != 0) - 1
        join = lambda how, bound: None if bound is None else how.reduceat(bound, start, axis=0)
        least, aim, stop = join(np.maximum, least), join(np.maximum, aim), join(np.maximum, stop)
        found, moved = fit.solve(join(np.maximum, seed), join(np.maximum, clear), aim, join(np.minimum, limit), least, stop)
        values[:, pairs[0], pairs[1]] = found[number].T
        self.moved[part] = moved[number]
        self.joined[part] = (aim if least is None else np.maximum(aim, least))[number]

    def left(self):
        """[(static, rule, reason, first, second, by how much)] of every pair that breaks a rule at a static after the fit, in the order
        of the written table. A floor under its pair is an error of the fit unless the pair is tabular, so it is listed as such."""
        rows = []
        first, second = np.nonzero(self.pairs & self.again)
        if self.only is not None:  # a pair that kept its value kept its rows
            a, b = self.kept["left_pair"].T
            keep = ~self.again[a, b] & self.pairs[a, b]
            rows = [(w, rule, reason, a, b, units) for (w, rule, reason), (a, b), units, k in zip(self.kept["left"].tolist(), self.kept["left_pair"].tolist(), self.kept["left_units"].tolist(), keep) if k]
        for start in range(0, len(first), 200_000):
            a, b = first[start : start + 200_000], second[start : start + 200_000]
            clear, aim, limit = self.bounds((a, b))
            value = np.floor(fit.statics_of(self.values[:, a, b].T, fit.PLACES) + 0.5)  # as compiled
            stop, jumps = self.stop((a, b)), fit.at_jumps(limit[:, : len(fit.WEIGHTS)])
            columns = self.columns[a, b]
            for p, w in zip(*np.nonzero(value < clear - fit.EPS)):
                rows.append((fit.PLACES[w], "floor", "tabular" if columns[p] else "not placed", a[p], b[p], clear[p, w] - value[p, w]))
            full = self.all_places(self.limits((a, b))[0], np.inf)
            over = value > full + fit.EPS
            if over.any():
                where = np.full(self.pairs.shape, -1, dtype=np.int32)
                where[self.first, self.second] = np.arange(len(self.first))
                at = where[a, b]
                least, joined = (np.where((at >= 0)[:, None], bound[at], -np.inf) for bound in (self.lower, self.joined))
                based = self.based((a, b), self.values)
                for p, w in zip(*np.nonzero(over)):
                    if columns[p]:
                        reason = "tabular"
                    elif aim[p, w] > full[p, w] - 1:
                        reason = "held by the floor"
                    elif based[p, w] > full[p, w] - 1:
                        reason = "held by the value of its base letter"
                    elif least[p, w] > full[p, w] - 1:
                        reason = "held by the body gap"
                    elif value[p, w] <= limit[p, w] + fit.EPS:
                        reason = "the white is inside a mouth"
                    elif self.limited == "opened" and value[p, w] <= 0:
                        reason = "not opened by kerning"
                    elif joined[p, w] > limit[p, w] - 1:
                        reason = "held by a pair of the same value"
                    elif stop[p, w] > limit[p, w] - 1:
                        reason = "tabular on one side" if self.column[a[p], b[p]] else "held by the reach over the other glyph"
                    elif jumps[p, w] > limit[p, w] - 1:
                        reason = "held where the limit jumps"
                    else:  # nothing holds it here, and the solution is the best of all, so the bounds of the other weights do
                        reason = "held at another weight"
                    rows.append((fit.WEIGHTS[w], "limit", reason, a[p], b[p], value[p, w] - full[p, w]))
        # one order whatever was fitted again, so that a fit of a part saves the rows a fit of every pair saves, row for row
        place = {w: i for i, w in enumerate(fit.PLACES)}
        return sorted(rows, key=lambda r: (place[r[0]], r[1], r[2], -round(float(r[5]), 1), int(r[3]), int(r[4]), float(r[5])))


def write(slant, out, name):
    """Write the results of one slant; returns its summary."""
    began = time.perf_counter()
    encoded = fit.encode(slant.values, slant.groups, slant.source)
    for m, (master, kerning) in enumerate(zip(fit.MASTERS, encoded)):
        assert (fit.effective(kerning, slant.groups, slant.source) == slant.values[m]).all(), f"{master}: an entry was lost in the plist"
        folder = out / f"{conftest.FAMILY}-{SOURCE[master]}.ufo"
        folder.mkdir(parents=True, exist_ok=True)
        from fontTools.misc import plistlib as plist

        (folder / "kerning.plist").write_bytes(plist.dumps(kerning))
    rows = slant.left()
    counts = collections.Counter((rule, reason) for _, rule, reason, *_ in rows)
    with open(out / f"{name}-left.tsv", "w", encoding="utf-8") as f:
        f.write("static\trule\treason\tfirst\tsecond\tunits\n")
        for w, rule, reason, a, b, units in rows:
            f.write(f"{w}{slant.style}\t{rule}\t{reason}\t{slant.names[a]}\t{slant.names[b]}\t{units:.1f}\n")
    change = slant.values - slant.before
    size = np.abs(change).max(axis=0)
    a, b = np.nonzero(size)
    order = np.lexsort((b, a, -size[a, b]))
    with open(out / f"{name}-moved.tsv", "w", encoding="utf-8") as f:
        f.write("first\tsecond\t" + "\t".join(f"{m} before\t{m} after" for m in fit.MASTERS) + "\n")
        for p in order:
            cells = "\t".join(f"{slant.before[m, a[p], b[p]]:g}\t{slant.values[m, a[p], b[p]]:g}" for m in range(3))
            f.write(f"{slant.names[a[p]]}\t{slant.names[b[p]]}\t{cells}\n")
    entries = {m: sum(map(len, k.values())) for m, k in zip(fit.MASTERS, encoded)}
    summary = {
        "pairs in scope": int(slant.pairs.sum()), "tabular pairs, never kerned": int((slant.pairs & slant.columns).sum()),
        "pairs out of scope in a kerned group pair": slant.followed, "pairs that share a value": int((slant.pairs & (slant.like != np.arange(slant.pairs.size).reshape(slant.pairs.shape))).sum()),
        "pairs of a tie the sources do not hold": slant.untied, "pairs that broke a rule": int(slant.broke.sum()), "pairs moved": int(len(a)), "entries per master": entries[fit.MASTERS[1]],
        "entries before": {m: sum(map(len, k.kern.values())) for m, k in zip(fit.MASTERS, slant.kerning)},
        "glyph pairs in a font": fit.glyph_pairs(encoded[1], slant.groups, slant.source),
        "glyph pairs before": fit.glyph_pairs(slant.kerning[1].kern, slant.groups, slant.source),
        "largest change": {m: float(np.abs(change[i]).max()) for i, m in enumerate(fit.MASTERS)},
        "left": {f"{rule}, {reason}": n for (rule, reason), n in sorted(counts.items())},
        "left per static": {f"{w}{slant.style}": dict(sorted(collections.Counter(f"{r[1]}, {r[2]}" for r in rows if r[0] == w).items())) for w in fit.PLACES},
    }
    (out / f"{name}-summary.json").write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8")
    part = out / f"{name}-state.{os.getpid()}.npz"
    np.savez_compressed(part, **slant.state(rows))
    part.replace(out / f"{name}-state.npz")
    return summary, time.perf_counter() - began


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--fonts", type=Path, default=conftest.BUILD, help="the built fonts (default: fonts/<Family>)")
    parser.add_argument("--sources", type=Path, default=conftest.SOURCES, help="the folder of the masters, for their kerning, groups and glyph names (default: sources/<Family>)")
    parser.add_argument("--slant", choices=SLANTS, action="append")
    parser.add_argument("--limit", choices=LIMITS, default="all", help="what the word-space limit moves: every pair over it (default), only the pairs that kerning opened, or none")
    parser.add_argument("--since", type=Path, help="the folder of an earlier fit (default: --out): what it measured is taken over, and only the pairs that a change since then touches are fitted again")
    parser.add_argument("--all", action="store_true", help="fit every pair again, also where an earlier fit is at hand")
    parser.add_argument("--jobs", type=int, default=3)
    args = parser.parse_args()
    conftest.BUILD, conftest.SOURCES = args.fonts.resolve(), args.sources.resolve()
    work, since = args.out / "measured", args.since or args.out
    work.mkdir(parents=True, exist_ok=True)
    for name in args.slant or SLANTS:
        began = time.perf_counter()
        family(SLANTS[name])
        kept = since / f"{name}-state.npz"
        kept = dict(np.load(kept)) if kept.exists() else None
        earlier = dict(zip(fit.PLACES, kept["files"].tolist())) if kept else {}
        jobs = [(conftest.BUILD, conftest.SOURCES, w, SLANTS[name], work, since / "measured" / earlier[w] if w in earlier else None) for w in fit.PLACES]
        with multiprocessing.get_context("spawn").Pool(min(args.jobs, len(jobs))) as pool:
            measured = pool.map(measure, jobs, chunksize=1)
        print(f"{name}: measured 9 statics and 8 weights between them in {time.perf_counter() - began:.0f} s (each {min(t for _, t in measured):.0f} to {max(t for _, t in measured):.0f} s)", flush=True)
        step = time.perf_counter()
        slant = Slant(SLANTS[name], [f for f, _ in measured], args.limit, None if kept is None or args.all else (kept, since / "measured"))
        again = "every pair is fitted" if slant.only is None else f"{slant.only.sum():,} pairs are fitted again ({slant.redrawn_glyphs} glyphs differ; {slant.touched:,} pairs before those that lean on them)"
        print(f"{name}: scope of {slant.pairs.sum():,} pairs in {time.perf_counter() - step:.0f} s; {again}" + (f": {'--all' if args.all and kept is not None else slant.why}" if slant.only is None else ""), flush=True)
        step = time.perf_counter()
        slant.run()
        print(f"{name}: solved in {time.perf_counter() - step:.0f} s, {slant.exact:,} body gaps taken", flush=True)
        summary, wrote = write(slant, args.out, name)
        # the measurements of other fonts than these are of no use to the next fit: they are this command's own files, by their names
        mine = re.compile("|".join(re.escape(Path(f).name.rsplit("-", 1)[0]) for f, _ in measured))
        for file in work.glob("*.npz"):
            if re.fullmatch(f"(?:{mine.pattern})-[0-9a-f]{{16}}\\.npz", file.name) and file.name not in slant.files:
                file.unlink()
        print(f"{name}: written in {wrote:.0f} s; whole slant {time.perf_counter() - began:.0f} s", flush=True)
        print(json.dumps({k: v for k, v in summary.items() if k != "left per static"}, indent=1), flush=True)


if __name__ == "__main__":
    main()
