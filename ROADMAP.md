# Roadmap

## Active

<!-- vale HouseStyle.Headings = NO -->
### Offentlig Sans
<!-- vale HouseStyle.Headings = YES -->

- Give the `ff ft tf tt` ligatures (and their three-letter forms) mark anchors before the next release: since a64ea380, which no tag holds yet, a mark typed after one falls on the next letter, so `aft̀a` reads as `aftà`. The paused typed-sequences build (S6) adds these anchors; release only once it lands or the ligatures are taken out.
- Give the superior letters `ʰ ʳ ˢ ᵈ ᵗ ⁿ` mark anchors: none of them has one in any master, in every release that has them, so a mark typed after one sits at the glyph's origin (`7t̀` with `sups` puts the grave at 0,0). The paused typed-sequences build (S6) takes this up with the ligature anchors. Done: each carries the anchors of its base letter, scaled to its size, in all six masters, and a test checks that every glyph a feature can put before a typed mark (`liga`, `sups`, `ordn` and the rest) carries the anchors that mark needs.
- Start every font build from clean intermediates, so that `make verify` can never pass on fonts made from older sources. A build that stops midway leaves `sources/instance_ufos/`, `sources/build.ninja` and `sources/.ninja_log`; the next `make build` makes the statics from those instance UFOs and still writes `build/sources-stamp`, so `make verify` passes on stale statics (seen on a build paused at a64ea380). `cleanUp: true` already makes gftools builder delete all three at the end of every build that finishes, so deleting them before it runs costs a finished build nothing. Done: `make build` deletes them first, and `scripts/sources_stamp.py check` fails while any of them exists, with a test for that case.
- Fix the real-word pairs over 50 % of a word space, which the floor holds there: `ĩĩ` (Mossi; 72 % at Black, 68 % at Black Italic), `ïi` (62 % at Black), `jï` and `jɨ̈` (58 % at Black), `fî` (Kurdish; 70 % at Black, 72 % at Black Italic) and `fɨ̀` and `Kɨ̀` (Aghem; up to 78 % at Black Italic).
- Redraw or respace the wide `Ɨ.cv05`, whose base pairs are wider than the word-space measure can count (`Ɨ` with `cv05` before the `cv05` capitals with marks).
- Change the rarer letter of the pairs that the floor holds past their word-space limit (K24), in the final Offentlig Sans review before 1.0.0. The measure is `tests/open_pairs.py`; most of these pairs are at Black and Black Italic. They involve the typed `i̇` forms with a mark (`i̇̂ i̇̃ i̇̄ i̇̆ i̇̈ i̇̌ i̇̏`), the typed `ị į ɨ` forms with a mark, the double-grave letters (`ȁ ȅ Ȉ ȉ ȍ ȑ ȕ`), the horn letters (`Ơ Ư` and their relatives) and others, among them `í ď ĥ ĭ Ĵ ĵ ĺ ľ ő ŕ ř Ť ť ű Ŵ Ŷ ǐ ǰ Ḯ ḯ Ẇ ẇ Ẏ ẏ Ỳ Ỵ Ỷ`. Options to study per letter: a mark that sits lower on the letter, a narrower body for the rare form, or a different mark shape on that letter alone. D39 has no narrow circumflex and P14 keeps one mark shape, so none of the options is a narrower mark until the owner decides otherwise.
- Compose the typed DIN 91379 sequences and typed `ṛ̏ ṟ̏ ŗ̏` that touch their neighbors to single kerned glyphs, as for the typed `i` forms, or kern their marks: `d̂Î`, `T̛T` and `Ík̀` measure 0 at Black.
- Smooth the corner where the head of the comma and the quotes meets the tail (7 – 8°, also in `;`, the low quotes and `ŉ`), and the other corners, short segments and missing extreme points that the drawn glyphs have and Public Sans does not, such as `₹`, `zero.slash`, `ʳ`, the ogonek joins at Black, `€`, `ø` and `ẞ`.
- Find prior work for the refit before its brief is written: search GitHub for open-source tools that kern every pair of a font to a minimum ink distance with an upper limit per pair, and read their code and issues. Done: each find is written into the refit item below with its license and file and line, and the refit's brief says what it reuses, or that none fits and why.
- Refit all kerning from zero after the drawn changes, to the floor plus 10 at the masters, over the widened floor test, with the word-space limits and the marked-letter rule. This also fixes the pairs listed in `tests/data/floor-baseline.tsv.xz` (old small-figure pairs, typed `ị ɨ į ı i̇` pairs, pairs with symbols, tabular figures and DIN 91379 sequences), the pairs under the marked-letter rule listed in `tests/data/marked-letter-baseline.tsv.xz`, `QI` with `cv05` at ExtraBold and `ƈT` at ExtraLight (38 per 1000 em against 30, and 0.25 units past its 5), and the pairs listed in `tests/data/limit-baseline.tsv.xz` that the floor does not hold over their limit, among them `⁄⁷` at Black (91 %) and Black Italic (84 %), five italic `T` forms with `tk02` before the dotless `į`, `Ű` before `ȉ`, `W.tk02` and `Ī` before `ȉ`, and `Ɨ` with `cv05` before `ì` and `ĩ` at Black Italic, under the floor as in 0.8.0, and the `backslash` pairs before the tabular slashed zero. It also empties `NEXT_TOO_CLOSE` in `tests/test_typed_accent_bases.py` (`v` and `ŋ` with a top mark before `T V W Y ) } ?`, where the base letter's kerning pulls the next glyph under the mark) and settles each pair in `CV05_UNLIKE_PLAIN` in `tests/test_letter_alternates.py` (`QĮ qĮ gĮ jĮ Įj Įy Ịj` with `cv05`, more than 30 per 1000 em from the plain pair). The floor, marked-letter, limit and over-kerning baselines (`tests/data/overkerned-baseline.tsv.xz`, the pairs over their limit that are kerned past what the floor needs), both lists and the `QI` and `ƈT` exceptions (`QI_AT_EXTRABOLD` in `tests/test_letter_alternates.py`, `HOOK_SHORT_AT_EXTRALIGHT` in `tests/test_spacing.py`) end empty. The 1.0.0 release check, which fails once `CHANGELOG.md` holds a dated 1.0.0 heading, covers only the floor, marked-letter and over-kerning baselines today: extend it to the limit baseline, both lists and both exceptions, so a release fails while any of them holds an entry.

<!-- vale HouseStyle.Headings = NO -->
### Offentlig Mono
<!-- vale HouseStyle.Headings = YES -->

- Make Offentlig Mono from IBM Plex Mono, weights 100 – 700, after Offentlig Sans 1.0.0: the round Offentlig dot in place of the Plex dot (D1), the shared line metrics, the superfamily's feature tags, and every character Offentlig Sans has (the DIN 91379 Latin letters and pinyin) plus Plex Mono's code and terminal characters, every spacing glyph 1,200 units wide. The extraction from Plex Mono's sources and the box drawing fitted to the shared line are done and not yet merged. Done: the Offentlig Sans drawing tests that apply to a monospace font pass on Mono, and no known-failure list holds an entry at its release.

<!-- vale HouseStyle.Headings = NO -->
### Offentlig Serif
<!-- vale HouseStyle.Headings = YES -->

- Make Offentlig Serif from IBM Plex Serif, weights 100 – 700, after Mono: the round Offentlig dot in place of the Plex dot (D1), the other changes the look study chose, the shared line metrics and feature tags, and every character Offentlig Sans has. The extraction from Plex Serif's sources is done and not yet merged. Done: the Offentlig Sans tests that apply pass on Serif, and no known-failure list holds an entry at its release.

## Waiting

- Compare each fix this fork sent to Public Sans with the upstream change once it merges or closes: pull requests [#396](https://github.com/uswds/public-sans/pull/396), [#397](https://github.com/uswds/public-sans/pull/397) and [#398](https://github.com/uswds/public-sans/pull/398) and issue [#399](https://github.com/uswds/public-sans/issues/399), all open with no comments when last checked on 2026-12-03. Until then the fixes stay in these sources (ADR-0001). Release step 1 in `CONTRIBUTING.md` checks them at each release.

## Icebox

<!-- vale HouseStyle.Headings = NO -->
### Offentlig Sans
<!-- vale HouseStyle.Headings = YES -->

- Greek and Cyrillic, to complete DIN 91379 (see public-sans issue #17); D15 leaves them out today. Before drawing, find OFL fonts closer to Public Sans than Inter that have Greek and Cyrillic, to measure proportions from, check their licences, and check whether issue #17 points to existing work. Reuse the letters each script shares with Latin, and build the Cyrillic lowercase letters shaped like small capitals from Offentlig's capitals, with the stroke weight corrected. For the rest, above all the Greek lowercase, make a first draft: measure stem width, x-height, contrast, width and slant in the reference font and in Offentlig, apply those ratios to the reference font's letters as whole-letter changes, then redraw the curves and stroke ends in Offentlig's details. Offentlig Mono and Serif then need them too, since each family keeps Offentlig Sans's character set.

<!-- vale HouseStyle.Headings = NO -->
### Offentlig Serif
<!-- vale HouseStyle.Headings = YES -->

- A Black master of our own, extending the weight axis from 700 to 900 to match Offentlig Sans.
