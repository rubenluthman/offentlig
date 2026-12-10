# Roadmap

## Active

- Re-check these items, which a sort across projects took off this list because only an unusual input seemed to reach them. That call was made from each item's wording, which can undersell it. For each, look at the code and at how the font is used: put it back in this list if it was seen or ordinary use reaches it, and delete it if not.
  - Fix the real-word pairs over 50 % of a word space, which the floor holds there: `ĩĩ` (Mossi; 72 % at Black, 68 % at Black Italic), `ïi` (62 % at Black), `jï` and `jɨ̈` (58 % at Black), `fî` (Kurdish; 70 % at Black, 72 % at Black Italic) and `fɨ̀` and `Kɨ̀` (Aghem; up to 78 % at Black Italic).
  - Redraw or respace the wide `Ɨ.cv05`, whose base pairs are wider than the word-space measure can count (`Ɨ` with `cv05` before the `cv05` capitals with marks).
<!-- vale HouseStyle.Headings = NO -->
### Offentlig Sans
<!-- vale HouseStyle.Headings = YES -->

- Give the `ff ft tf tt` ligatures (and their three-letter forms) mark anchors before the next release: since a64ea380, which no tag holds yet, a mark typed after one falls on the next letter, so `aft̀a` reads as `aftà`. The paused typed-sequences build (S6) adds these anchors; release only once it lands or the ligatures are taken out.
- Make a stopped build invalidate the sources stamp: when `make build` stops midway it leaves the instance UFOs, and the next build makes the statics from them and still writes `build/sources-stamp`, so `make verify` passes on stale statics (seen on a build paused at a64ea380). Write the stamp only after a build that started clean, or delete it before `gftools builder` runs, and add a test that a stopped build leaves no stamp.
- Change the rarer letter of the pairs that the floor holds past their word-space limit (K24), in the final Offentlig Sans review before 1.0.0. The measure is `tests/open_pairs.py`; most of these pairs are at Black and Black Italic. They involve the typed `i̇` forms with a mark (`i̇̂ i̇̃ i̇̄ i̇̆ i̇̈ i̇̌ i̇̏`), the typed `ị į ɨ` forms with a mark, the double-grave letters (`ȁ ȅ Ȉ ȉ ȍ ȑ ȕ`), the horn letters (`Ơ Ư` and their relatives) and others, among them `í ď ĥ ĭ Ĵ ĵ ĺ ľ ő ŕ ř Ť ť ű Ŵ Ŷ ǐ ǰ Ḯ ḯ Ẇ ẇ Ẏ ẏ Ỳ Ỵ Ỷ`. Options to study per letter: a mark that sits lower on the letter, a narrower body for the rare form, or a different mark shape on that letter alone. D39 has no narrow circumflex and P14 keeps one mark shape, so none of the options is a narrower mark until the owner decides otherwise.
- Compose the typed DIN 91379 sequences and typed `ṛ̏ ṟ̏ ŗ̏` that touch their neighbors to single kerned glyphs, as for the typed `i` forms, or kern their marks: `d̂Î`, `T̛T` and `Ík̀` measure 0 at Black.
- Smooth the corner where the head of the comma and the quotes meets the tail (7 – 8°, also in `;`, the low quotes and `ŉ`), and the other corners, short segments and missing extreme points that the drawn glyphs have and Public Sans does not, such as `₹`, `zero.slash`, `ʳ`, the ogonek joins at Black, `€`, `ø` and `ẞ`.
- Refit all kerning from zero after the drawn changes, to the floor plus 10 at the masters, over the widened floor test, with the word-space limits and the marked-letter rule. This also fixes the pairs listed in `tests/data/floor-baseline.tsv.xz` (old small-figure pairs, typed `ị ɨ į ı i̇` pairs, pairs with symbols, tabular figures and DIN 91379 sequences), the pairs under the marked-letter rule listed in `tests/data/marked-letter-baseline.tsv.xz`, `QI` with `cv05` at ExtraBold and `ƈT` at ExtraLight (38 per 1000 em against 30, and 0.25 units past its 5), and the pairs listed in `tests/data/limit-baseline.tsv.xz` that the floor does not hold over their limit, among them `⁄⁷` at Black (91 %) and Black Italic (84 %), five italic `T` forms with `tk02` before the dotless `į`, `Ű` before `ȉ`, `W.tk02` and `Ī` before `ȉ`, and `Ɨ` with `cv05` before `ì` and `ĩ` at Black Italic, under the floor as in 0.8.0, and the `backslash` pairs before the tabular slashed zero. It also empties `NEXT_TOO_CLOSE` in `tests/test_typed_accent_bases.py` (`v` and `ŋ` with a top mark before `T V W Y ) } ?`, where the base letter's kerning pulls the next glyph under the mark) and settles each pair in `CV05_UNLIKE_PLAIN` in `tests/test_letter_alternates.py` (`QĮ qĮ gĮ jĮ Įj Įy Ịj` with `cv05`, more than 30 per 1000 em from the plain pair). The floor, marked-letter and over-kerning baselines (`tests/data/overkerned-baseline.tsv.xz`, the pairs over their limit that are kerned past what the floor needs) and both lists end empty, and the 1.0.0 release check fails on any of them that lists anything.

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
