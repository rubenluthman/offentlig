# Roadmap

## Active

<!-- vale HouseStyle.Headings = NO -->
### Offentlig Sans
<!-- vale HouseStyle.Headings = YES -->

- Close the test gaps the first 1.0.0 test pass left: shape the pair batches in `tests/pairs.py` as Latin instead of guessing the script per batch (a batch that starts with `Ω` or `π` is shaped as Greek, without `mark`); make the handlers that let a check pass on nothing fail instead (`except AssertionError` around `Shaper.kern` in `test_spacing.py`, `if len(glyphs) == 2` in `test_contact.py`, feature runs in `test_typed_accent_bases.py` that can check no sequence); and widen the sampled checks (the next-letter gap in `test_typed_accent_bases.py` against `H` only, the shorter neighbor list under `ss03` in `test_spacing.py`, the pinyin stack height, the DIN 91379 clearance margin of 0, a shaping test on the CFF statics, outline contact beyond the masters, `cv05` spacing for accented letters, and every mark in `test_typed_accent_kerning.py`, not only the last). In the same pass: fail on texts that `PairTable` in `tests/pairs.py` drops because they do not compose; measure the helper sequences in `Font.white` (`tests/open_pairs.py`) on the same 4-unit rows as the other pairs, not 40 rows; bound each test worker's memory (one font's data cached at a time, measured as footprint); store `floor-baseline` as `.tsv.xz` like the other lists; and have the 1.0.0 release check fail on a marked-letter baseline that lists anything.
- Check the possible pairs against word lists, to tell real-word pairs from artificial ones by attested use and not by alphabet alone. Pairs of a lowercase letter before a capital count as artificial today, though names and abbreviations use some of them; the word lists decide. This needs downloads of word-list data, which the owner has to approve first. Settle in the same step what the limit measures: with the white at y = 250, shape and side bearings alone put ordinary pairs over 50 % of a word space (Black `vo` 63 % with its kerning, `n]` 64 % with none), and the quote and underscore exception and the 50 % limit for two non-letters rest on that measure.
- Change the rarer letter of the pairs that the floor holds past their word-space limit (K24), in the final Offentlig Sans review before 1.0.0. The measure is `tests/open_pairs.py`; most of these pairs are at Black and Black Italic. They involve the typed `i̇` forms with a mark (`i̇̂ i̇̃ i̇̄ i̇̆ i̇̈ i̇̌ i̇̏`), the typed `ị į ɨ` forms with a mark, the double-grave letters (`ȁ ȅ Ȉ ȉ ȍ ȑ ȕ`), the horn letters (`Ơ Ư` and their relatives) and others, among them `í ď ĥ ĭ Ĵ ĵ ĺ ľ ő ŕ ř Ť ť ű Ŵ Ŷ ǐ ǰ Ḯ ḯ Ẇ ẇ Ẏ ẏ Ỳ Ỵ Ỷ`. Options to study per letter: a mark that sits lower on the letter, a narrower body for the rare form, or a different mark shape on that letter alone. D39 has no narrow circumflex and P14 keeps one mark shape, so none of the options is a narrower mark until the owner decides otherwise.
- Fix the real-word pairs over 50 % of a word space, which the floor holds there: `ĩĩ` (Mossi; 72 % at Black, 68 % at Black Italic), `ïi` (62 % at Black), `jï` and `jɨ̈` (58 % at Black), `fî` (Kurdish; 70 % at Black, 72 % at Black Italic) and `fɨ̀` and `Kɨ̀` (Aghem; up to 78 % at Black Italic).
- Redraw or respace the wide `Ɨ.cv05`, whose base pairs are wider than the word-space measure can count (`Ɨ` with `cv05` before the `cv05` capitals with marks).
- Draw the tabular figures and currencies inside their advance, so that two of them in a column never touch: with `tnum` at Black, `yen.tf` runs from −32 to 1432 on a 1400 advance and `¥¥` measures 0. Kerning a tabular pair would break the column; letters beside a tabular figure get kerning.
- Compose the typed DIN 91379 sequences and typed `ṛ̏ ṟ̏ ŗ̏` that touch their neighbors to single kerned glyphs, as for the typed `i` forms, or kern their marks: `d̂Î`, `T̛T` and `Ík̀` measure 0 at Black.
- Smooth the corner where the head of the comma and the quotes meets the tail (7 – 8°, also in `;`, the low quotes and `ŉ`), and the other corners, short segments and missing extreme points that the drawn glyphs have and Public Sans does not, such as `₹`, `zero.slash`, `ʳ`, the ogonek joins at Black, `€`, `ø` and `ẞ`.
- Study which letters and letter pairs to change before 1.0.0: joined `f` and `t` crossbars (`ff ft tt`) as drawn ligatures, other drawn letter pairs, and single letters. Both crossbars end at the x-height in every master. Render the options beside the comparison fonts before deciding, and decide before the kerning refit.
- Shape `placed_contours` in `tests/ink.py` as Latin, as `tests/pairs.py` does: it still guesses the script per text, so a text that starts with a Greek letter is shaped without `mark` there.
- Type the diaeresis stacks in `test_typed_stacks_match_precomposed_stacks` (`tests/test_mark_stacks.py`) on a letter that has no precomposed form with them: on `x` they compose to `ẍ` and the test skips them. The pinyin test types on `b` and `B`.
- Make `frac` change a slash only between figures, and figures only next to that slash: today `1984` and `and/or` in a `frac` run turn into raised figures and a fraction slash.
- Keep a mark typed on `f` on the `f`: `f` + U+0323 + `i` becomes `fi` with the dot under the `i`.
- Place typed marks in runs that shaping reads as Greek: the `grek` script in GPOS has only `kern`, so after `Ω` or `π` a typed mark is not placed (`Ω AV P̄` leaves the macron at offset 0 at Regular; `AV P̄` places it). Register `mark` and `mkmk` for `grek` as for `latn`.
- Add U+2010 hyphen and U+2011 non-breaking hyphen (as `hyphen`), U+2012 figure dash, U+2015 horizontal bar and `backslash.case`, and fill in PANOSE.
- Hint the static TTFs with ttfautohint, as Public Sans does (`autohintTTF` in `sources/config-OffentligSans.yaml`): without hinting, stems at 11 – 16 px come out one or two pixels wide at random in Windows' grid-fitting renderers. Check the result at 9 – 16 px.
- Raise `usWinAscent` above typed `Ṏ` (`O` + U+0303 + U+0308), whose diaeresis reaches 2333 at Black against 2315, so that Windows does not clip it, and have the vertical-metrics test check the typed stacks of letters Unicode encodes.
- Refit all kerning from zero after the drawn changes, to the floor plus 10 at the masters, over the widened floor test, with the word-space limits and the marked-letter rule. This also fixes the pairs listed in `tests/data/floor-baseline.tsv.gz` (old small-figure pairs, typed `ị ɨ į ı i̇` pairs, pairs with symbols, tabular figures and DIN 91379 sequences), the pairs under the marked-letter rule listed in `tests/data/marked-letter-baseline.tsv.xz`, `QI` with `cv05` at ExtraBold and `ƈT` at ExtraLight (38 per 1000 em against 30, and 0.25 units past its 5), and the pairs listed in `tests/data/limit-baseline.tsv.xz` that the floor does not hold over their limit, among them `⁄⁷` at Black (91 %) and Black Italic (84 %), five italic `T` forms with `tk02` before the dotless `į`, `Ű` before `ȉ`, `W.tk02` and `Ī` before `ȉ`, and `Ɨ` with `cv05` before `ì` and `ĩ` at Black Italic, under the floor as in 0.8.0. The floor and marked-letter baselines end empty, and the 1.0.0 release check fails on a floor baseline that lists anything.
- Follow the fixes this fork carries that Public Sans has not taken yet: uswds/public-sans PRs #396 (italic `å`), #397 (subscript digits) and #398 (Thin kerning of space and dashes), and issue #399 (typed accents on `į`). Checked at each release (see the release steps in [CONTRIBUTING.md](CONTRIBUTING.md#releases)).
- After 0.9.0, release only 0.9.x patches that leave layout unchanged. Changes that move text, including joined crossbars if chosen, wait for 1.0.0, after a final review of Offentlig Sans. A 0.10.0 is not planned.

<!-- vale HouseStyle.Headings = NO -->
### Offentlig Mono
<!-- vale HouseStyle.Headings = YES -->

- Adapt IBM Plex Mono, weights 100 – 700, with the round Offentlig dot in place of the Plex dot (D1).

<!-- vale HouseStyle.Headings = NO -->
### Offentlig Serif
<!-- vale HouseStyle.Headings = YES -->

- Adapt IBM Plex Serif, weights 100 – 700, with the round Offentlig dot in place of the Plex dot (D1).

## Icebox

<!-- vale HouseStyle.Headings = NO -->
### Offentlig Sans
<!-- vale HouseStyle.Headings = YES -->

- Cyrillic, to complete DIN 91379 (see public-sans issue #17). Before drawing, find an OFL font closer to Public Sans than Inter that has Cyrillic, to measure proportions from, and check whether issue #17 points to existing work. Reuse the letters Cyrillic shares with Latin, and build the lowercase letters shaped like small capitals from Offentlig's capitals, with the stroke weight corrected. For the rest, make a first draft: measure stem width, x-height, contrast, width and slant in the reference font and in Offentlig, apply those ratios to the reference font's letters as whole-letter changes, then redraw the curves and stroke ends in Offentlig's details. Check the reference font's licence first.
- Greek, to complete DIN 91379 (see public-sans issue #17). Before drawing, find an OFL font closer to Public Sans than Inter that has Greek, to measure proportions from. Reuse the capitals Greek shares with Latin, and draft the rest, above all the lowercase, the same way as Cyrillic: apply the measured ratios to the reference font's letters, then redraw them in Offentlig's details.

<!-- vale HouseStyle.Headings = NO -->
### Offentlig Serif
<!-- vale HouseStyle.Headings = YES -->

- A Black master of our own, extending the weight axis from 700 to 900 to match Offentlig Sans.
