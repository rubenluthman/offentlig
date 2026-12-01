# Roadmap

## Active

<!-- vale HouseStyle.Headings = NO -->
### Offentlig Sans
<!-- vale HouseStyle.Headings = YES -->

- seen: Dashes and `.case` delimiters next to marked letters pull the letter body 61 – 268 units closer than the plain letter (violating K24 item 5) – in Black Italic, set `ś-` (`40.4` body gap vs `308.3` for `s-`), `ś–` (`40.6` vs `305.6`), `ś` + em dash (`40.6` vs `290.6`), or with `case` set `ś-`, `ś–`, `ś` + em dash, `ť` + em dash (`40.0` vs `290.2`), `ź` + em dash, `ž` + em dash (`40.0` vs `253.9`), `(ḻ` (`61.4` vs `196.2`), or with `case` and `ss02` set `ḻ)` (`57.3` vs `195.5`) and `(ḻ` (`157.8` vs `218.6`); in Black with `case`, set `ť` + em dash (`40.0` vs `292.0`) or `(ḻ` (`66.6` vs `197.9`), or with `case` and `ss02` set `(ḻ`, `[ḻ`, `{ḻ`, and `¡ḻ` (`40.0` – `60.3` vs `220.0` – `240.0`). Commit `4ec7a6da` lowered these 19 keys below `v0.8.0`, `9782a5cc` left them untouched, and `test_marked_pairs_keep_the_body_gap_of_their_base_pair` checks only the pairs frozen in `tests/data/marked-letter-gaps.json.gz` (`sources/OffentligSans-{Black,BlackItalic}.ufo/kerning.plist`, `tests/test_marked_letter_gaps.py`).
- seen: Pairs under `cv01` alone, `cv05` alone, `ss01` alone, `onum` alone, `case` with `cv01`, and `case` with `cv04` or `ss02`+`ss03` fall below the nearest-ink floor (55.0 at Thin, 30.0 at Black, 29.7 at Black Italic) – enable `cv01` alone and set `ĴÏ` or `ĴḮ` in Black (`21.1`) or Black Italic (`22.2`), or `ĴȊ` in Thin (`27.4`); enable `cv05` alone and set `ĴĪ` (`20.7`) or `ĴÎ` (`29.0`) in Black; enable `ss01` alone and set `xġ`, `xģ` (`28.9`), or `ǵï` (`28.8`) in Black Italic; enable `onum` alone and set `6į̂` (new since 0.8.0, `28.2`) in Black Italic or `3ƒ` (`42.4`) in Thin; enable `case` with `cv04` and set `ấ}` (`25.4`) in Black; enable `case` with `ss02` and `ss03` and set `ŀ{` (`32.0`) in Thin; or enable `case` with `cv01` and set `Ĵ)` (`36.1`) in Thin. `FEATURE_SETS`, `SINGLE_SETS`, and `COMBINED_SETS` in `tests/test_ink_floor.py` bundle `cv01` with `cv05` and `ss01` with `ss03`, and omit `onum`, `case+letters`, and `case+alternates` (`sources/OffentligSans-*.ufo/kerning.plist`, `tests/test_ink_floor.py`).
- read: `scripts/verify_commit.sh` skips `pytest` after a `CHANGELOG.md` edit when `build/test-stamp` matches the last green run – change the top heading of `CHANGELOG.md` to `## [Unreleased]` or a version that disagrees with `openTypeNameVersion` and run `./scripts/verify_commit.sh`; `commit-checks docs-only` exits nonzero because `CHANGELOG.md` sits under `docs_only.except`, yet `TRACKED` in `scripts/test_stamp.py` omits `CHANGELOG.md`, so `test_stamp.py check` exits 0 and skips `test_version_matches_the_sources` and `test_variable_version_matches_the_sources` (`scripts/test_stamp.py`, `scripts/verify_commit.sh`, `tests/test_metrics_and_names.py`).
- seen: Precomposed `Ȉ` (`Idblgrave` and `Idblgrave.cv05`) uses `dblgravecomb.narrow` (commit `73945987`), whereas `ccmp_Other_2` omits `I` and `I.cv05` – in a renderer that does not NFC-compose `I` + U+030F before shaping (or when an intervening non-top mark blocks NFC, such as `I` + U+0323 + U+030F), the wide `dblgravecomb` stays instead of `dblgravecomb.narrow`, and `tests/test_double_grave.py` (`test_other_letters_keep_the_full_width_double_grave`) has no check for `Ȉ` (`sources/OffentligSans-*.ufo/features.fea`, `tests/test_double_grave.py`).
- seen: `_SegPen._closePath` in `tests/test_diagonal_gaps.py` appends `self._cur` without appending `self._cur[0]` – run `_contour_cache` on `OffentligSans-Black.ttf` and `1,634` of `2,920` contours remain unclosed (`c[0] != c[-1]`), so `outline_distance` (`tests/ink.py`) drops the closing straight segment of every contour and `_inside` ray-casts against open paths (`tests/test_diagonal_gaps.py`).
- `ARCHITECTURE.md` ("Marks and anchors") and `tests/test_double_grave.py` (`test_other_letters_keep_the_full_width_double_grave`) still state that every base outside `ȉ ȑ` (and typed `i ı r` / `ị į ɨ ṛ ṟ ŗ`) keeps the full-width `dblgravecomb`, contradicting `Idblgrave`, `docs/design-decisions.md` D37, and `CHANGELOG.md`.
- `ROADMAP.md` cites `(M8)` twice for freezing layout after 0.9.0 and skipping 0.10.0, whereas commit `1fff664c` rewrote `M8` in `docs/design-decisions.md` to describe the font revision release counter instead.

- Change the rarer letter of the pairs that the floor holds past their word-space limit (K24), in the final Offentlig Sans review before 1.0.0. The measure is `tests/open_pairs.py`; most of these pairs are at Black and Black Italic. They involve the typed `i̇` forms with a mark (`i̇̂ i̇̃ i̇̄ i̇̆ i̇̈ i̇̌ i̇̏`), the typed `ị į ɨ` forms with a mark, the double-grave letters (`ȁ ȅ Ȉ ȉ ȍ ȑ ȕ`), the horn letters (`Ơ Ư` and their relatives) and others, among them `í ď ĥ ĭ Ĵ ĵ ĺ ľ ő ŕ ř Ť ť ű Ŵ Ŷ ǐ ǰ Ḯ ḯ Ẇ ẇ Ẏ ẏ Ỳ Ỵ Ỷ`. Options to study per letter: a mark that sits lower on the letter, a narrower body for the rare form, or a different mark shape on that letter alone. D39 has no narrow circumflex and P14 keeps one mark shape, so none of the options is a narrower mark until the owner decides otherwise.
- Fix the real-word pairs over 50 % of a word space, which the floor holds there: `ĩĩ` (Mossi; 72 % at Black, 68 % at Black Italic), `ïi` (62 % at Black), `jï` and `jɨ̈` (58 % at Black), `fî` (Kurdish; 70 % at Black, 72 % at Black Italic) and `fɨ̀` and `Kɨ̀` (Aghem; up to 78 % at Black Italic).
- Refit all kerning from zero in the final review, so that every pair sits at the floor plus 10 at the masters, instead of keeping the earlier values that the 0.9.0 refit left where they cleared the floor.
- Check the possible pairs against word lists, to tell real-word pairs from artificial ones by attested use and not by alphabet alone. Pairs of a lowercase letter before a capital count as artificial today, though names and abbreviations use some of them; the word lists decide. This needs downloads of word-list data, which the owner has to approve first.
- Widen the floor test to every pair of encoded letters (now only `SET` and the review's extra columns), and fix what it finds in the final Offentlig Sans review before 1.0.0. Examples that are under the floor today: `łḯ` with `ss03` (7.0 at Black Italic against 29.7), `ṯǰ` (15.3 at Thin against 55.0), `ổǐ` (17.3 at Black) and `ưĦ` (24.4 at Thin).

- Fix the pairs listed in `tests/data/floor-baseline.json.gz` (K24) in the final Offentlig Sans review before 1.0.0: old small-figure pairs, typed `ị ɨ į ı i̇` pairs and some plain pairs under the nearest-ink floor. Layout is frozen until then (M8), so they wait. Rerun `scripts/write_floor_baseline.py` after each fix; the file is done when it lists nothing.
- Fix in the final Offentlig Sans review before 1.0.0 the pairs the 0.9.0 kerning leaves over their word-space limit or short of the marked-letter rule (K24): `⁄⁷` at Black (91 %) and Black Italic (84 %); 20 pairs raised to a gap of 400, the cap of the measure, because their base pair is wider than the cap (`Ɨ` with `cv05` before the `cv05` capitals with marks, `W.tk02` before `ȋ`, `Ī` before `ȉ`); the wide `Ɨ.cv05` base pairs are the fault and are redrawn or respaced with them; 6 pairs still over their limit after the raise (five italic `T` forms with `tk02` before the dotless `į`, and upright `Ű` before `ȉ`); 27 pairs the fit lowers but cannot bring under their real-word limit; 8 pair entries under the aim at Black and Black Italic, two of them (`Ɨ` with `cv05` before `ì` and `ĩ` at Black Italic) under the floor as in 0.8.0; and the marked pairs whose glyph has no plain base component, which the marked-letter test cannot check yet.
- Follow the three fixes this fork carries that Public Sans has not merged yet: uswds/public-sans PRs #396 (italic `å`), #397 (subscript digits) and #398 (Thin kerning of space and dashes). Checked at each release (see the release steps in [CONTRIBUTING.md](CONTRIBUTING.md#releases)).
- Study joined `f` and `t` crossbars (`ff ft tt`) as drawn ligatures, and other drawn letter pairs, after 0.9.0. Both crossbars end at the x-height in every master. Render the options before deciding.
- After 0.9.0, release only 0.9.x patches that leave layout unchanged (M8). Changes that move text, including joined crossbars if chosen, wait for 1.0.0, after a final review of Offentlig Sans. A 0.10.0 is not planned.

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
