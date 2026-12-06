#!/usr/bin/env python3
"""Write `tests/data/word-pairs.tsv.xz`: the pairs of Latin letters that words of some language put side by side (K24).

    git clone --depth 1 https://github.com/unicode-org/unilex build/unilex-repo    # the frequency lists: build/unilex-repo/data/*.txt
    venv/bin/python scripts/write_word_pairs.py DIRECTORY_WITH_THE_LISTS

The input is the Unilex word-frequency lists (one `Form<TAB>Frequency` file per language) plus, for each Latin-script language that
`gflanguages` knows and Unilex lacks, the words of its sample texts. A word is a maximal run of Latin letters, each letter with its
combining marks (NFC). A word counts for a pair once, in four cases: as written, lowercase, uppercase and first letter capitalized, which
are the cases a font meets. A language counts only when most of its Unilex corpus is Latin script. Output rows: first letter, second
letter, the largest number of distinct words one language has with the pair, then the languages with at least `MINIMUM` words (`u:` is a
Unilex file, `g:` a `gflanguages` sample), most words first. Pairs under `MINIMUM` words in every language are left out.
"""
import collections
import lzma
import re
import sys
import unicodedata as ud
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "tests" / "data" / "word-pairs.tsv.xz"
MINIMUM = 3

HEADER = """# Letter pairs that words of some language put side by side. Written by scripts/write_word_pairs.py; see K24 in docs/design-decisions.md.
# Source: Unilex word-frequency lists, https://github.com/unicode-org/unilex, and the sample texts of gflanguages (Google Fonts).
# Unilex is distributed under the Unicode License V3, whose copyright and permission notice follows. This file is derived from its data.
#
# UNICODE LICENSE V3
#
# COPYRIGHT AND PERMISSION NOTICE
#
# Copyright © 2017-2024 Unicode, Inc.
#
# Permission is hereby granted, free of charge, to any person obtaining a copy of data files and any associated documentation (the "Data
# Files") or software and any associated documentation (the "Software") to deal in the Data Files or Software without restriction,
# including without limitation the rights to use, copy, modify, merge, publish, distribute, and/or sell copies of the Data Files or Software,
# and to permit persons to whom the Data Files or Software are furnished to do so, provided that either (a) this copyright and permission
# notice appear with all copies of the Data Files or Software, or (b) this copyright and permission notice appear in associated
# Documentation.
#
# THE DATA FILES AND SOFTWARE ARE PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE
# WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT OF THIRD PARTY RIGHTS.
#
# IN NO EVENT SHALL THE COPYRIGHT HOLDER OR HOLDERS INCLUDED IN THIS NOTICE BE LIABLE FOR ANY CLAIM, OR ANY SPECIAL INDIRECT OR
# CONSEQUENTIAL DAMAGES, OR ANY DAMAGES WHATSOEVER RESULTING FROM LOSS OF USE, DATA OR PROFITS, WHETHER IN AN ACTION OF CONTRACT,
# NEGLIGENCE OR OTHER TORTIOUS ACTION, ARISING OUT OF OR IN CONNECTION WITH THE USE OR PERFORMANCE OF THE DATA FILES OR SOFTWARE.
#
# Except as contained in this notice, the name of a copyright holder shall not be used in advertising or otherwise to promote the sale,
# use or other dealings in these Data Files or Software without prior written authorization of the copyright holder.
#
# first<TAB>second<TAB>most words in one language<TAB>languages with at least 3 words, language:words
"""


def is_latin(ch):
    return ud.category(ch)[0] == "L" and ud.category(ch) != "Lm" and ud.name(ch, "").startswith("LATIN")


def units(text):
    """The letters of `text` (NFC), each with its combining marks."""
    out = []
    for ch in ud.normalize("NFC", text):
        if ud.category(ch) == "Mn" and out:
            out[-1] += ch
        else:
            out.append(ch)
    return out


def words_of(text):
    """The maximal runs of two or more Latin letters in `text`, as lists of letter units."""
    run = []
    for unit in units(text):
        if is_latin(unit[0]) and all(ud.category(c) == "Mn" or c == unit[0] for c in unit):
            run.append(unit)
        else:
            if len(run) > 1:
                yield run
            run = []
    if len(run) > 1:
        yield run


def cases(run):
    word = "".join(run)
    for form in {word, word.lower(), word.upper(), word[:1].upper() + word[1:].lower()}:
        yield units(form)


def count_words(types, lang, text, seen):
    """Add each pair of the words of `text` to `types[pair][lang]`, once per distinct word (lowercase) of the language."""
    for run in words_of(text):
        key = (lang, "".join(run).lower())
        if key in seen:
            continue
        seen.add(key)
        pairs = {(a, b) for form in cases(run) for a, b in zip(form, form[1:])}
        for pair in pairs:
            types[pair][lang] += 1


def main():
    directory = Path(sys.argv[1])
    types = collections.defaultdict(collections.Counter)
    seen = set()
    have = set()
    for path in sorted(directory.glob("*.txt")):
        lang, latin_total, total = path.stem, 0, 0
        rows = []
        with open(path, encoding="utf-8") as f:
            for line in f:
                parts = line.rstrip("\n").split("\t")
                if line.startswith("#") or len(parts) < 2 or not parts[1].isdigit():
                    continue
                total += int(parts[1])
                if any(is_latin(c) for c in parts[0]):
                    latin_total += int(parts[1])
                    rows.append(parts[0])
        have.add(lang.split("-")[0])  # a language Unilex lists, Latin script or not, gets no `gflanguages` sample
        if not total or latin_total / total <= 0.5:
            continue
        for word in rows:
            count_words(types, "u:" + lang, word, seen)
    from gflanguages import LoadLanguages
    for lid, lang in sorted(LoadLanguages().items()):
        if not lid.endswith("_Latn") or lid.split("_")[0] in have:
            continue
        samples = {getattr(lang.sample_text, f.name) for f in lang.sample_text.DESCRIPTOR.fields if f.name != "note"}
        for text in sorted(samples):
            if text and text != "[Missing]":
                for token in re.split(r"\s+", text):
                    count_words(types, "g:" + lid, token, seen)
    lines = []
    for (first, second), langs in sorted(types.items()):
        best = max(langs.values())
        if best < MINIMUM:
            continue
        kept = sorted(((n, lang) for lang, n in langs.items() if n >= MINIMUM), key=lambda x: (-x[0], x[1]))
        lines.append(f"{first}\t{second}\t{best}\t{' '.join(f'{lang}:{n}' for n, lang in kept)}\n")
    OUT.write_bytes(lzma.compress((HEADER + "".join(lines)).encode("utf-8"), preset=9))
    print(f"{len(lines)} pairs, {len(have)} Unilex languages, {OUT.stat().st_size} bytes")


if __name__ == "__main__":
    main()
