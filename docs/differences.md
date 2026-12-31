# Differences from Public Sans

Offentlig Sans starts from Public Sans `develop` at `e40fcf567`. Sizes are in font units of 2000 per em. The table lists what a reader of text sees. The floor of a weight is a quarter of the ink distance in `oo` at that weight: 55 units at Thin, 30 at Black; the pairs still under it are listed for the 1.0.0 review.

| | Public Sans | Offentlig Sans |
| --- | --- | --- |
| Italic `å` | Renders as `ǻ` | Renders as `å` |
| Accented letters next to their neighbors (`Yö`, `Tè`, `"în`, `(sí)`, `fî`, `ĴÏ`) | Accent touches a capital's arm, a quote, a bracket, an `f` or another accent, worst in Black | Kerned apart: every pair with an accented letter keeps at least the floor of its weight, or the gap of the same pair without accents where that is smaller, at every weight |
| Ring of `å Å ů Ů` | Thin ring at Black, narrower than tall in the light italics (364 by 386 at Thin Italic) | Thicker round ring (Black stroke 164, hole 200), an upright circle in the italics too; `Å Ů` have a round ring of their own that stays below the descenders of the line above |
| Acute and grave (`é à É`, `ő ű`, `ȁ ȅ ȍ ȕ`) | Narrow and steep on `í ì` only; on other letters 416 wide at Regular against 337 | The narrow, steep mark of `í ì` on every letter and capital, typed or not; upright `ő ű` and every double grave but the narrow one of `ȉ ȑ Ȉ` are two of them |
| Circumflex, caron and breve (`ê š ă`) | End below the acute in all weights but Black: by 101 (`ê š`) and 117 (`ă`) at Thin, 66 and 77 at Regular | The circumflex and the caron end level with the acute at every weight, the breve at most 24 lower; the mark of `ȃ` is that breve turned over |
| Marks over `ĺ` and upright `Ý Ŷ Ÿ` | Over `ĺ` about 80 higher than over capitals; over `Y` to the right of the stem, by 48 at Black | As high as over capitals; centered on the stem of `Y` |
| Diaeresis | Dots high above the letter, closer together in the italic | Lower at Thin (54) and Regular (34), and as far apart in the italic as upright |
| Dots (period, comma, colon, `i j`, diaeresis, dot accents) | Square | Round, the dot Offentlig Serif and Mono will share; `ss03` gives the square dots |
| Middle dot `·`, the dot of `ŀ` and the dot below a letter (`ḍ ṭ`) | Sizes of their own: `·` is 39 wider than the period at Thin and 48 narrower at Black | `·` and the dot of `ŀ` are the period, the dot below is the dot of `i`; `ŀ` is wider in the heavy styles (82 at Black, 44 at Black Italic) to make room |
| Comma forms (`;`, `ģ`, `‘`) | The comma of `;` hangs up to 40 lower than `,`, the comma over `ģ` is up to 80 taller than the one under `ķ`, and upright `‘` stands about 60 higher than `“` | One comma: `;` has the comma itself, `ģ` that of `ķ` turned over, and `‘` stands level with `“` |
| Hyphen, dashes, `@` and colon next to capitals and figures (`2026-11-18`, `A–Ö`, `@HEJ`, `12:30`) | At lowercase height, so they look low | Raised to the capital center by `calt`; `E-post` and `12-tal` keep the low forms. Apps can turn `calt` off |
| Brackets `( ) [ ] { }`, guillemets `« » ‹ ›`, `¡ ¿` and the slash in all-capital text (`(HEJ)`, `«HEJ»`, `¿QUÉ?`, `A/B`) | At lowercase height (the slash hangs below the baseline), so they look low | Raised to the capital center (`¡ ¿` to the baseline, the slash fitted between baseline and cap height) by the `case` feature (turn it on for capital text); by default they stay as they were, so a pair never mismatches |
| Em dash | Built-in space of 371 per side at Regular, narrowed by a `calt` rule when spaces are typed around it, so both look the same ([#146](https://github.com/uswds/public-sans/issues/146)); in Safari the rule fails when the dash or a space around it is in another element, such as a link ([#151](https://github.com/uswds/public-sans/issues/151)) | Side bearings of the en dash (124) in every context; no `calt` rule narrows it |
| Spaced en dash | Kerning removes most of the space in every weight except Black | Spaces kept |
| Tilde on the small `i` (`ĩ`, and typed on `ị į ɨ`) | Full width, on a letter of up to 790 at Black, so two in a row stand far apart | 83 % of the full width, on the width of `i` |
| Double grave on `ȉ ȑ Ȉ` | Full-width mark that overhangs the letter by up to 390 units in Black | Narrow mark centered on the letter, so neighbors keep at least the floor of the weight |
| Plain pairs that touch (`Ax` in Black, `ƒ ₣ ¥ Æ Ł` next to their neighbors) | Some pairs touch or nearly touch in Black and the thinnest weights | At least the floor of the weight |
| `A` before `m n r p h b` | Not kerned | Kerned, never tighter than before `o` |
| Pinyin and DIN 91379 | Pinyin tone letters, many Latin Extended letters and several combining marks missing | 164 composite letters, the pinyin tone letters among them, drawn `Ƈ ƈ` (hook to the right), `Ɨ ɨ Ǥ ǥ Ʒ ʒ` and the combining marks they need; stacked marks land where the precomposed letter puts them |
| Typed letters with an accent that have no character of their own (`j̃ į̇̃ Ị́ s̄ ɨ̧̀`) | Spaced as the bare letter, so the accents of two neighbors can touch | 170 of them have room for the accent beside the letters of their languages |
| Letters typed with a horn, an ogonek or a cedilla (`K̛ T̛ k̛ t̛ S̛ s̛ l̛`, `Y̨ y̨ Ə̨ ə̨`, `Ḩ ḩ`) | The horn and the ogonek stand loose after the letter, or on top of `ə`; the cedilla of `Ḩ ḩ` hangs loose between the stems | Each is joined to a stroke of its letter, and the horned letters have room for the horn |
| `Ş ş Ţ ţ` in Romanian text | Keep the cedilla unless the language is tagged Moldavian | Take the comma below in both, also when typed in parts and in Apple's apps |
| Dotless `ı` and the Turkish `i` | Narrower than `i` (17 units at Thin, 11 at Regular), so Turkish text sets `i` narrower | Same advance as `i` at every weight |
| Stem of the italic `i` | Not that of `ı` and `í`: 6 thinner at Regular and 18 at Black, 1 thicker at Thin, so `i` beside `í` looks lighter | One stem for `i ı í` and the letters built on them at every weight |
| Accented italic letters | Many are wider or narrower than their plain letter, so `när` is spaced unlike `nar` | The width of the plain letter at every weight; `ď ľ ť ŀ` keep room for their mark |
| Widths of `ȷ ĵ`, upright `ě Ữ` and italic `ŧ` | Up to 47 narrower or wider than `j e Ư t` | The width of `j e Ư t` |
| `ẞ` and `5` | No drawn `ẞ`; the lower end of `5` is cut at a slant, and Black `5` has a notch at the join | `ẞ` drawn in every weight, with a plain corner at the shoulder; `5` ends level, as `3` and `S` do, with no notch |
| Bars of `Đ Ð Ŧ ŧ`, slashes of `Ł ł Ø` | `Đ Ð Ŧ` have a heavier bar than `Ħ` (274 against 202 at Black); the slash of `ł` is far steeper than that of `Ł`; at Thin the slash of `Ø` is heavier than that of `ø` | `Đ Ð Ŧ` have the bar of `Ħ`; that of `ŧ` is 180 at Black (was 210); `Ł ł` have one slope, and a thinner stroke from Regular up; at Thin the slash of `Ø` is nearly as light as that of `ø` |
| `^` and `µ` | `^` sits at the height of small letters; `µ` is 26 taller than `u` | `^` is a small arrowhead that ends at the cap height; `µ` is as tall as `u` |
| Oldstyle figures (`onum`) | Components of the lining figures, so nothing changes | Ten drawn oldstyle figures, also on the tabular width with `tnum` |
| Subscript digits `₀` – `₉` | Drawn, not mapped to U+2080 – U+2089 | Mapped |
| Spaces U+2007, U+2008, U+2009, U+202F | Missing | Added: figure space (tabular figure width), punctuation space (width of the period), thin space and narrow no-break space; none kerns |
| Capital `Ǔ` (U+01D3) | Missing | Added |
| Prime marks `′ ″ ‴` and small letters `ʰ ʳ ˢ ᵈ ᵗ ⁿ` | Missing | Added; the letters have the size and stem weight of `ª º` and stand on the baseline of the superior figures, and `sups` sets typed h r s d t n as them after a superior figure, so `1st 2nd 3rd 4th` becomes ¹ˢᵗ ²ⁿᵈ ³ʳᵈ ⁴ᵗʰ |
| Arrows `← ↑ → ↓ ↖ ↗ ↘ ↙` | Missing | Added, drawn by Wayne Shih for Public Sans |
| `™ ℠ ₿ $ ¢` | Marks sit low, `₿` missing, `$` and `¢` heavy in Bold and Black | Marks at cap height, `™ ℠` as heavy as the small figures, `₿` added, lighter `$ ¢ ₿` strokes (about 0.56 of the `H` stem at Bold, 0.50 at Black) |
| Alternates `cv01` `cv03` `cv04` `cv05` `cv06` `zero` | None | Optional forms, with matching accented letters and figure variants |
| `{ }` | The white behind the point starts as a slit with nearly parallel sides, which fills in at text sizes | It opens at once, 23° to each side |
| `π` | A small rounded nick where the legs meet the bar | A plain corner |
| `¥` | The left arm is 14 to 25 % heavier than the right | Both arms have the mean of the two, as in `Y` |
| `¥` on the tabular width (`tnum`) | The outline of `¥`, uneven arms included, wider than the figure width in Black, so two side by side meet at ExtraBold and overlap by 63 at Black | Even arms too, with their tips up to 52 closer to the stem from Medium up, so two side by side stay 40 apart at Black |
| `∞` | Its middle is 191 below that of `+ − =`, and its loops differ by up to 18 | On the middle of `+ − =`, with two equal loops |
| `%` `‰` `~` `≈` | Thin slash, thin wave in Black | Thicker slash in Regular and Black, stronger Black wave |
| Tilde, macron and hook above a breve | Black tilde and macron heavy, tilde close to the macron, hook above a breve taller than above a circumflex | Black strokes of 200, a wider tilde wave, a lower hook above a breve |
| Weight of the small figures (`m² H₂O ½`) | 0.74 of the full figure's stroke at Thin, 0.67 at Regular and 0.63 at Black; 0.63 in every italic | 0.96 at Thin, 0.79 at Regular and 0.63 at Black, the same in the italic; `ⁿ ª º ™` and the small signs have it too |
| Italic superior figures | Left of the slant by about 29 units | On the slant, as the subscripts are |
| `+ − = ( )` as superscript and subscript | Missing | Added |
| Accents on italic letters | Off their letter in some weights, up to 169 units (`ž ź š ś Ȓ Â` and 32 more) | On the letter's anchor |
| Caron on `ď ľ ť Ľ` | Curved, runs into a following `b h l` in Black | Straight wedge; `ď ľ` wider so it clears the next letter |
| Marks typed below `J W f g w x y Q` | No anchor below, so a typed dot or macron stays beside the letter | Anchored under the letter and clear of the descender |
| `ȓ` | Breve not where typed `r` + U+0311 puts it | Breve on the anchor of `r`, as in `ȃ ȇ ȏ` |
| Italic `ờ ừ` and the other o-horn and u-horn letters with a stacked mark | A further typed mark lands beside the accent | `top` anchor on the accent, on the slant |
| `Ω` (U+03A9) | Not mapped; only U+2126 is | Both code points use the same glyph |
| `₩ ₦` | Heavy bars close to each other, small counters | Lighter bars set apart, so no counter is a pinhole |
| Diaeresis pairs `ïï ïĩ ïī īï` and thin doubled daggers `†† †‡ ‡† ‡‡` | Marks run into each other in the italic; the daggers meet in Thin | Kerned to at least the floor of the weight |
| Stylistic sets | `ss01` switches `g` and `l` | `ss01` switches `g`, `ss02` switches `l`, `salt` both |
| `ff` in `liga` | Separate letters | Joined crossbars, also in `fff`; the letters keep their spacing |
| `ft tt tf` in `dlig` | Separate letters | Separate letters; `dlig` joins the crossbars, also in three-letter chains such as `fft` |
| `frac` | Every figure becomes a numerator and every slash a fraction slash, so `1984` and `and/or` change | Only a slash between two figures becomes a fraction slash, and only the figures beside it change |
| Hyphen U+2010, non-breaking hyphen U+2011, figure dash U+2012, horizontal bar U+2015 | Missing | Added |
| Backslash in all-capital text (`case`) | No case form | Case form, kerned wider beside `Æ Ǣ Ǽ £ ₤` |
| `usWinAscent` | 2315, so Windows clips typed `Ṏ` in Black | 2370 |
| `usWinDescent` | 495 | 638, so Windows does not clip the hook of typed `y̨` |
| PANOSE | All zero | Set in the Thin, Regular and Black masters |
| Variable font default | Thin (100) | Regular (400) |

An app that uses the variable font without choosing a weight, or that cannot vary it, shows the default weight. In Public Sans that is Thin, so the text comes out as hairlines; in Offentlig Sans it is Regular, as in Inter, Noto Sans, IBM Plex Sans and Atkinson Hyperlegible Next. Web browsers are not affected: they apply the page's weight, 400 unless set.

The fixes for italic `å`, the subscript digits and the spaced en dash went to Public Sans as pull requests [#396](https://github.com/uswds/public-sans/pull/396), [#397](https://github.com/uswds/public-sans/pull/397) and [#398](https://github.com/uswds/public-sans/pull/398). The `Ǔ` addition is noted on issue [#258](https://github.com/uswds/public-sans/issues/258), and the typed accents on `į` on issue [#399](https://github.com/uswds/public-sans/issues/399).
