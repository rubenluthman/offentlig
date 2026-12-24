#!/usr/bin/env python3
"""Compare two builds of a family with diffenator3 and fontTools, font by font.

    compare_fonts.py BEFORE AFTER OUT

BEFORE and AFTER are folders that hold `ttf/` and `variable/`. Fonts are paired by folder and style, so the family names may
differ. Each pair gets a folder in OUT with diffenator3's page (`diffenator.html`, which loads its layout from a CDN) and
`changes.txt`, the same changes as plain text. `summary.txt` has one line per font, also printed. An earlier report in OUT is
deleted first; a folder that holds anything else is refused.

diffenator3 draws characters and words and passes over small changes, glyphs that only a feature reaches (`a.alt`) and the flags
of a lookup. fontTools adds those: every glyph whose outline or hinting differs, the lookup flags and feature parameters, and any
other table whose bytes differ. "no change" means that every table is the same, but for the date and checksum in `head`.

Exits 1 when no fonts pair up, a comparison fails or, after the rest are compared, a style is in one of the folders only.
"""
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from fontTools.ttLib import TTFont

DIFFENATOR = Path(sys.executable).parent / "diffenator3"
# Above this many entries, diffenator3 gives only the count of a table's or the kerning's changes. A few hundred changed group
# values can move more glyph pairs than this; the GPOS lines still give each changed value.
MAX_CHANGES = 100_000
TITLE = "compare_fonts.py: "  # opens summary.txt, and so marks a folder this script may delete


def fonts(root):
    """`{folder/style: path}`, for example `ttf/Regular` and `variable/Italic[wght]`."""
    found = {}
    for path in sorted([*root.glob("ttf/*.ttf"), *root.glob("variable/*.ttf")]):
        style = re.sub(r"^[^-\[]+-?", "", path.stem)
        key = f"{path.parent.name}/{style}"
        if key in found:
            sys.exit(f"Two fonts for {key}: {found[key]} and {path}")
        found[key] = path
    return found


def flat(changes, path=()):
    """Lines like `hmtx e width: 1133 > 1173`; diffenator3 gives a changed value as `[before, after]`."""
    if isinstance(changes, dict):
        for key, value in changes.items():
            yield from flat(value, (*path, str(key)))
    elif isinstance(changes, list) and len(changes) == 2:
        yield f"{' '.join(path)}: {json.dumps(changes[0], ensure_ascii=False)} > {json.dumps(changes[1], ensure_ascii=False)}"
    else:
        yield f"{' '.join(path)}: {json.dumps(changes, ensure_ascii=False)}"


def count(changes):
    """The number of entries, or the number diffenator3 names when it leaves the entries out."""
    error = changes.get("error") if isinstance(changes, dict) else None
    return int(re.search(r"\d+", error)[0]) if error else len(changes)


def counted(number, noun):
    return f"{number} {noun}{'' if number == 1 else 's'}"


def named(glyph):
    """The character, its code points and, where Unicode gives it one (not in the private use area), its name."""
    codes = " ".join(f"U+{ord(character):04X}" for character in glyph["string"])
    return f"{glyph['string']} {codes} {glyph.get('name', '')}".rstrip()


def glyphs(old, new):
    """Lines for the glyphs that differ in outline, hinting or variation; a composite counts with the outline it draws."""
    names, new_names = set(old.getGlyphOrder()), set(new.getGlyphOrder())
    yield from (f"missing glyph {name}" for name in sorted(names - new_names))
    yield from (f"new glyph {name}" for name in sorted(new_names - names))
    if "glyf" not in old or "glyf" not in new:
        return
    units = [font["head"].unitsPerEm for font in (old, new)]
    if units[0] != units[1]:
        yield f"outlines not compared: {units[0]} > {units[1]} units per em"
        return
    for name in sorted(names & new_names):
        was, now = old["glyf"][name], new["glyf"][name]
        a, ends_a, flags_a = was.getCoordinates(old["glyf"])
        b, ends_b, flags_b = now.getCoordinates(new["glyf"])
        if list(ends_a) != list(ends_b) or [f & 1 for f in flags_a] != [f & 1 for f in flags_b]:
            yield f"outline {name}: other points"
        elif a != b:
            moved = max(max(abs(x - u), abs(y - v)) for (x, y), (u, v) in zip(a, b))
            yield f"outline {name}: points moved by up to {moved:g} units"
        elif was != now:
            yield f"glyph {name}: same outline, other hinting, flags or components"
        if (list(ends_a) != list(ends_b) or a != b) and getattr(was, "program", None) != getattr(now, "program", None):
            yield f"glyph {name}: other hinting"
        if "gvar" in old and "gvar" in new and old["gvar"].variations.get(name) != new["gvar"].variations.get(name):
            yield f"variation {name}: other deltas"


def layout_details(old, new):
    """Lines for the lookup flags, mark filtering sets and feature parameters of GSUB and GPOS that differ."""
    for tag in ("GSUB", "GPOS"):
        if tag not in old or tag not in new:
            continue
        lookups, params = [], []
        for table in (old[tag].table, new[tag].table):
            found = table.LookupList.Lookup if table.LookupList else []
            lookups.append([(lookup.LookupFlag, getattr(lookup, "MarkFilteringSet", None)) for lookup in found])
            by_tag = {}
            for record in table.FeatureList.FeatureRecord if table.FeatureList else []:
                parameters = record.Feature.FeatureParams
                by_tag.setdefault(record.FeatureTag, []).append(vars(parameters) if parameters else None)
            params.append(by_tag)
        if len(lookups[0]) != len(lookups[1]):
            yield f"{tag} lookups: {len(lookups[0])} > {len(lookups[1])}"
        # An inserted lookup shifts the later ones, so their lines then compare neighbors.
        for n, (was, now) in enumerate(zip(*lookups)):
            if was != now:
                yield f"{tag} lookup {n} flag and mark filtering set: {was} > {now}"
        for feature in sorted(params[0].keys() | params[1].keys()):
            was, now = (side.get(feature, []) for side in params)
            if was != now and any([*was, *now]):
                yield f"{tag} {feature} parameters: {was} > {now}"


def changed_tables(old, new):
    """The tables whose bytes differ; `head` without its date and checksum."""
    tags = {tag for font in (old, new) for tag in font.reader.keys()}
    for tag in sorted(tags):
        a, b = (font.reader[tag] if tag in font.reader else None for font in (old, new))
        if tag == "head" and a and b:
            a, b = (data[:8] + data[12:28] + data[36:] for data in (a, b))  # checkSumAdjustment at 8, modified at 28
        if a != b:
            yield tag


def compare(before, after, out):
    """Write the report of one pair of fonts and return its line for the summary."""
    out.mkdir(parents=True)
    # The families share glyph names; diffenator3's own matching pairs unrelated glyphs when many names are new.
    subprocess.run(
        [DIFFENATOR, "--html", "--no-match", "--jobs", "1", "--max-changes", str(MAX_CHANGES), "--output", out, before, after],
        check=True, stdout=subprocess.DEVNULL, env={**os.environ, "RUST_LOG": "warn"},
    )
    page = (out / "diffenator.html").read_text(encoding="utf-8")
    report, _ = json.JSONDecoder().raw_decode(page, page.index("var report = ") + len("var report = "))

    tables = report.get("tables", {})
    head = tables.get("head", {})
    for always_new in ("checksum_adjustment", "modified"):
        head.pop(always_new, None)
    tables = {tag: changes for tag, changes in tables.items() if changes}
    # Closing the fonts before the next pair keeps the memory of a run that of one pair.
    with TTFont(before) as old, TTFont(after) as new:
        changed = [*changed_tables(old, new)]
        drawings = [*glyphs(old, new)]
        details = [*drawings, *layout_details(old, new)]
    named_tables = {tag.strip() for tag in tables} | {line.split()[0] for line in details}
    if any(not line.startswith("variation ") for line in drawings):
        named_tables |= {"glyf", "loca"}
    if any(line.startswith(("missing ", "new ", "variation ")) for line in drawings):
        named_tables.add("gvar")
    details += [f"{tag.strip()}: other bytes, no detail" for tag in changed if tag.strip() not in named_tables]
    lines = [*flat(tables), *details, *flat(report.get("kerns", {}), ("kerning",))]
    listed = sorted({tag.strip() for tag in [*tables, *changed]})
    parts = [f"tables {' '.join(listed)}"] if listed else []
    for word in ("missing glyph", "new glyph", "outline", "variation"):
        if number := sum(line.startswith(f"{word} ") for line in details):
            parts.append(counted(number, word))
    if report.get("kerns"):
        parts.append(counted(count(report["kerns"]), "kerning pair"))
    for kind, characters in report.get("cmap_diff", {}).items():
        if characters:
            parts.append(counted(len(characters), f"{kind} character"))
            lines += [f"{kind} character: {named(character)}" for character in characters]
    support = {
        name: [f"{found[f'level_{side}']} ({found[f'fixes_{side}']} to fix)" for side in "ab"]
        for name, found in report.get("languages", {}).items()
    }
    if languages := [f"language {name}: {was} > {now}" for name, (was, now) in support.items() if was != now]:
        parts.append(counted(len(languages), "language"))
        lines += languages
    drawn, words = set(), set()
    for location in report.get("locations", []):
        for glyph in location.get("glyphs", []):
            drawn.add(glyph["string"])
            lines.append(f"{location['location']} drawing: {named(glyph)}, {glyph['differing_pixels']} pixels")
        for listed in location.get("words", {}).values():
            for word in listed:
                words.add(word["word"])
                lines.append(f"{location['location']} word: {word['word']}, {word['differing_pixels']} pixels")
    if drawn:
        parts.append(counted(len(drawn), "drawing"))
    if words:
        parts.append(counted(len(words), "word"))
    (out / "changes.txt").write_text("".join(f"{line}\n" for line in lines), encoding="utf-8")
    return "; ".join(parts) or "no change"


def main(before, after, out):
    if not DIFFENATOR.exists():
        sys.exit(f"{DIFFENATOR} is missing: run `make venv`")
    old, new = fonts(before), fonts(after)
    if not old.keys() & new.keys():
        sys.exit(f"No fonts to compare in {before} and {after}")
    # The fonts too: an input's `ttf/` can be a link into OUT.
    target, sources = out.resolve(), [path.resolve() for path in (before, after, *old.values(), *new.values())]
    if out.is_symlink() or any(target == path or target in path.parents or path in target.parents for path in sources):
        sys.exit(f"{out} is a link, or holds or lies in one of the folders to compare: name another folder")
    summary = out / "summary.txt"
    if summary.is_file() and summary.read_text(encoding="utf-8", errors="replace").startswith(TITLE):
        shutil.rmtree(out)
    elif out.exists() and (not out.is_dir() or any(out.iterdir())):
        sys.exit(f"{out} holds something other than a report of this script: delete it or name another folder")
    out.mkdir(parents=True, exist_ok=True)
    # First, so the next run knows the report of a run that stopped midway.
    summary.write_text(f"{TITLE}{before} > {after}\n", encoding="utf-8")
    for style in sorted(old.keys() | new.keys()):
        if style in old and style in new:
            line = compare(old[style], new[style], out / style)
        else:
            line = f"only in {before if style in old else after}"
        print(f"{style}: {line}", flush=True)
        with summary.open("a", encoding="utf-8") as file:
            file.write(f"{style}: {line}\n")
    if alone := sorted(old.keys() ^ new.keys()):
        sys.exit(f"In one of the folders only: {', '.join(alone)}")


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit("usage: compare_fonts.py BEFORE AFTER OUT")
    main(*map(Path, sys.argv[1:]))
