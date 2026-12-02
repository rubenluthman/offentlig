# Roadmap

## Active

<!-- vale HouseStyle.Headings = NO -->
### Offentlig Sans
<!-- vale HouseStyle.Headings = YES -->

- Change the rarer letter of the pairs that the floor holds past their word-space limit (K24), in the final Offentlig Sans review before 1.0.0. The measure is `tests/open_pairs.py`; most of these pairs are at Black and Black Italic. They involve the typed `i̇` forms with a mark (`i̇̂ i̇̃ i̇̄ i̇̆ i̇̈ i̇̌ i̇̏`), the typed `ị į ɨ` forms with a mark, the double-grave letters (`ȁ ȅ Ȉ ȉ ȍ ȑ ȕ`), the horn letters (`Ơ Ư` and their relatives) and others, among them `í ď ĥ ĭ Ĵ ĵ ĺ ľ ő ŕ ř Ť ť ű Ŵ Ŷ ǐ ǰ Ḯ ḯ Ẇ ẇ Ẏ ẏ Ỳ Ỵ Ỷ`. Options to study per letter: a mark that sits lower on the letter, a narrower body for the rare form, or a different mark shape on that letter alone. D39 has no narrow circumflex and P14 keeps one mark shape, so none of the options is a narrower mark until the owner decides otherwise.
- Fix the real-word pairs over 50 % of a word space, which the floor holds there: `ĩĩ` (Mossi; 72 % at Black, 68 % at Black Italic), `ïi` (62 % at Black), `jï` and `jɨ̈` (58 % at Black), `fî` (Kurdish; 70 % at Black, 72 % at Black Italic) and `fɨ̀` and `Kɨ̀` (Aghem; up to 78 % at Black Italic).
- Refit all kerning from zero in the final review, so that every pair sits at the floor plus 10 at the masters, instead of keeping the earlier values that the 0.9.0 refit left where they cleared the floor.
- Check the possible pairs against word lists, to tell real-word pairs from artificial ones by attested use and not by alphabet alone. Pairs of a lowercase letter before a capital count as artificial today, though names and abbreviations use some of them; the word lists decide. This needs downloads of word-list data, which the owner has to approve first.
- Widen the floor test to every pair of encoded letters (now only `SET` and the review's extra columns), and fix what it finds in the final Offentlig Sans review before 1.0.0. Examples that are under the floor today: `łḯ` with `ss03` (7.0 at Black Italic against 29.7), `ṯǰ` (15.3 at Thin against 55.0), `ổǐ` (17.3 at Black) and `ưĦ` (24.4 at Thin). Also set the spacing marks and symbols against the letters: the spacing cedilla before `Į` is 38.6 at Thin against 55.0.

- Fix the pairs listed in `tests/data/floor-baseline.json.gz` (K24) in the final Offentlig Sans review before 1.0.0: old small-figure pairs, typed `ị ɨ į ı i̇` pairs and some plain pairs under the nearest-ink floor. Layout is frozen until then, so they wait. Rerun `scripts/write_floor_baseline.py` after each fix; the file is done when it lists nothing. In the 1.0.0 refit, also run `tests/test_ink_floor.py` with `cv01`, `cv05`, `ss01` and `onum` each alone and `case` with the letter and alternate sets, and fix what they find. Examples under the floor today: `ĴÏ` with `cv01` (21.1 at Black), `ĴĪ` with `cv05` (20.7 at Black), `xġ` with `ss01` (28.9 at Black Italic) and `3ƒ` with `onum` (42.4 at Thin). Have the test also fail on an entry that now clears the floor, so the file only shrinks; today such an entry stays unnoticed until the file is rewritten.
- Fix in the final Offentlig Sans review before 1.0.0 the pairs the 0.9.0 kerning leaves over their word-space limit or short of the marked-letter rule (K24): `⁄⁷` at Black (91 %) and Black Italic (84 %); 20 pairs raised to a gap of 400, the cap of the measure, because their base pair is wider than the cap (`Ɨ` with `cv05` before the `cv05` capitals with marks, `W.tk02` before `ȋ`, `Ī` before `ȉ`); the wide `Ɨ.cv05` base pairs are the fault and are redrawn or respaced with them; 6 pairs still over their limit after the raise (five italic `T` forms with `tk02` before the dotless `į`, and upright `Ű` before `ȉ`); 27 pairs the fit lowers but cannot bring under their real-word limit; 8 pair entries under the aim at Black and Black Italic, two of them (`Ɨ` with `cv05` before `ì` and `ĩ` at Black Italic) under the floor as in 0.8.0; and the marked pairs whose glyph has no plain base component, which the marked-letter test cannot check yet.
- Follow the fixes this fork carries that Public Sans has not taken yet: uswds/public-sans PRs #396 (italic `å`), #397 (subscript digits) and #398 (Thin kerning of space and dashes), and issue #399 (typed accents on `į`). Checked at each release (see the release steps in [CONTRIBUTING.md](CONTRIBUTING.md#releases)).
- Study joined `f` and `t` crossbars (`ff ft tt`) as drawn ligatures, and other drawn letter pairs, after 0.9.0. Both crossbars end at the x-height in every master. Render the options before deciding.
- After 0.9.0, release only 0.9.x patches that leave layout unchanged. Changes that move text, including joined crossbars if chosen, wait for 1.0.0, after a final review of Offentlig Sans. A 0.10.0 is not planned.

<!-- vale HouseStyle.Headings = NO -->
### Offentlig Serif
<!-- vale HouseStyle.Headings = YES -->

- Adapt IBM Plex Serif, weights 100 – 700, with the round Offentlig dot in place of the Plex dot (D1).

<!-- vale HouseStyle.Headings = NO -->
### Offentlig Mono
<!-- vale HouseStyle.Headings = YES -->

- Adapt IBM Plex Mono, weights 100 – 700, with the round Offentlig dot in place of the Plex dot (D1).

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
