# Architecture

This repository holds Offentlig Sans and has one SemVer version. Other families of Offentlig get repositories of their own. The build takes any family that has a folder in `sources/` (`sources/<Family>/`), a config (`sources/config-<Family>.yaml`) and a folder in the build output (`fonts/<Family>/`). Units are font units of 2000 per em unless a number says otherwise.

## Layout

```text
sources/
  config-OffentligSans.yaml        gftools builder configuration, one per family; `make build` builds every sources/config-*.yaml from the repository root
  room_values.py                   fontmake filter: gives each static font the values of its own weight in the accent room (see OpenType features)
  OffentligSans/
    OffentligSans.designspace, OffentligSans-Italic.designspace
    OffentligSans-{Thin,Regular,Black}.ufo, OffentligSans-{ThinItalic,RegularItalic,BlackItalic}.ufo
Makefile                           venv, build, qa, proof, diff-public-sans, diff-main, social-preview, install, verify, clean
requirements.txt, requirements-qa.txt   Python dependencies for the build and for QA
scripts/verify_commit.sh           pre-commit verification
scripts/install-hooks.sh           points Git at the tracked hooks; run once after cloning
scripts/commit-checks              loader for the shared commit-checks package: secrets, home paths, emails, private names, conflict markers, relative links, house style (Vale), hooks (pinned in .commit-checks.json)
scripts/release_notes.sh           CHANGELOG.md section for one version, used as the release notes
scripts/social_preview.py          build/social-preview.png, the picture of a shared link (make social-preview)
scripts/overlap_flag.py            marks the glyphs whose shapes overlap; `make build` runs it last
scripts/sources_stamp.py           hash of the content of sources/ and of scripts/overlap_flag.py that `make build` stores in build/sources-stamp and verify compares; check also fails while a stopped build's intermediates remain
scripts/compare_fonts.py           compares two builds of a family font by font: tables, outlines, kerning, words (make diff-public-sans, make diff-main)
scripts/engine_check.py            draws docs/engines.html in a browser and compares the pictures with the outlines in the built fonts
scripts/WebKitShots.swift          the pictures from the WebKit of macOS, in a window that is never on screen
scripts/windows/                   the texts of the page through GDI and DirectWrite, for the Engines workflow
scripts/fsp_summary.py             FAIL and WARN counts per Fontspector profile, then the FAIL checks (make qa)
.github/workflows/ci.yaml          CI: build, Fontspector; draft release with zip and LICENSE on v* tags
.github/workflows/engines.yml      CI, started by hand: the page on Windows, in three browsers, GDI and DirectWrite
.github/workflows/commit-checks.yml   CI: the shared commit checks, including conflict markers and the house style check (Vale)
CONTRIBUTING.md                    contributor guide
docs/                              docs/decisions/, docs/differences.md, docs/languages.md (the languages the built fonts support), docs/engines.md (how text engines draw the font) and its test page docs/engines.html, docs/proof/ (text the fonts must cover), the README specimens and the tester page docs/specimen-OffentligSans.html
fonts/OffentligSans/{otf,ttf,variable,webfonts}/    build output, gitignored
build/                             Fontspector, proof and diffenator3 output and the reference builds they compare against, gitignored
```

`make build` builds every family that has a `sources/<Family>/` folder and a `sources/config-<Family>.yaml`, so another family needs no edit to it.

## Build pipeline

```mermaid
flowchart LR
  A[designspace + UFO masters] --> B[gftools builder]
  B --> C[fontmake: variable TTF]
  B --> D[fontmake: static TTF and OTF]
  C --> E[STAT table, gftools-fix-font]
  D -->|static TTF| H[ttfautohint]
  H --> E
  D -->|OTF| E
  E --> F[WOFF2]
  E --> G[overlap flag]
  F --> G
```

- Each style (upright, italic) has three masters on the `wght` axis: Thin (design 100), Regular (design 375) and Black (design 900). The layers `won-medium` (design 450) and `won-extrabold` (design 775) of the Regular master are two partial sources that correct single glyphs between the masters. The axis map sends user weights 100 – 900 to design coordinates 100, 220, 300, 375, 450, 525, 650, 775 and 900.
- The variable fonts keep the shapes of a glyph apart, so each can move, while the static fonts have them merged, except the cedilla of `Ȩ ȩ Ḝ ḝ Ḩ ḩ ḑ`, a component that lies over the letter. `scripts/overlap_flag.py` sets the overlap flag of the `glyf` table on every glyph whose shapes share ink at the default or in any master. Without it FreeType draws a dark spot where two shapes cross, and other renderers may leave a white hole. The outlines, advances and kerning stay as they are.
- Glyph names: the shipped names stand in `public.postscriptNames` in every master's `lib.plist` and follow the Adobe Glyph List specification, so a PDF reader that goes by the names gives back the text. `T_horncomb` ships as `T_uni031B`, and `i.dotless` and `j.dotless`, drawn as `ı ȷ`, stand for a typed `i` and `j` under a mark. A new glyph needs such a name.
- The variable default is Regular (400). Static instances are declared in each designspace.
- The `STAT` table comes from `config-OffentligSans.yaml`. Regular links to Bold.
- Font version is a release counter, not the SemVer digits. `versionMajor` is the SemVer major; `versionMinor` counts releases within that major (0 for `X.0.0`, then one more for each release). The sources carry both in every master's `fontinfo.plist`. Mapping: `0.9.0` is `0.900` (continuing the earlier `0.(X × 100 + Y)` rule), a `0.9.1` would have been `0.901`, and `1.0.0` is `1.000`. Name ID 5 reads `Version X.NNN; X.Y.Z`, followed in hinted fonts by the tag of Hinting below (`NNN` padded to three digits; installers read the first number, the SemVer after `;` is for people) and `head.fontRevision` is `X.NNN`.
- Field limits: `versionMinor` is at most 999. Name ID 5 is read as two integers, each below 65,535. `head.fontRevision` is 16.16 fixed point, which holds three decimals; ufo2ft writes `"%d.%03d"`, and only at exactly three minor digits do the name and the revision agree. The commit-checks `versions` check with `release.build` enforces that the counter is higher than at the last release tag.

## Hinting

The 18 static TTFs, and the static WOFF2 files compressed from them, carry TrueType hints from ttfautohint (`autohintTTF: true` in `sources/config-OffentligSans.yaml`), as the statics of Public Sans do.

- gftools builder runs ttfautohint with no options, as Public Sans's build script does, so the defaults of `ttfautohint-py` (pinned in `requirements.txt`) apply: hints for 8 – 50 px, none above 200 px, x-height rounded up more often up to 14 px, default script `latn` with no fallback script, stem width mode quantized for grayscale and DirectWrite ClearType and strong for GDI ClearType, and composite glyphs hinted through their components.
- ttfautohint moves points vertically only. In renderers that run TrueType instructions, horizontal strokes, the x-height and the capital height land on whole pixels. Outlines in font units, advances and kerning are the same as without hinting. macOS ignores the instructions.
- ttfautohint appends `; ttfautohint (vN)` to name ID 5. The builder passes `--fail-ok`, which keeps the unhinted font when ttfautohint fails, so check that every static TTF has that tag and an `fpgm` table.
- The variable fonts stay unhinted, as Public Sans's do: ttfautohint takes its control values from the default outlines and writes no `cvar` table to vary them with the weight.
- The OTFs are not run through ttfautohint, which hints TrueType outlines only. Their CFF tables carry the alignment zones and standard stem widths of the sources, and no per-glyph stem hints, as in Public Sans.

## Shared vertical metrics

These values are identical in every master. They stay as in Public Sans and become the shared values for later families.

| Key | Value |
| --- | --- |
| `unitsPerEm` | 2000 |
| `typoAscender` | 1900 |
| `typoDescender` | -450 |
| `typoLineGap` | 0 |
| `hheaAscender` | 1900 |
| `hheaDescender` | -450 |
| `hheaLineGap` | 0 |
| `winAscent` | 2370 |
| `winDescent` | 638 |

`USE_TYPO_METRICS` is set in every font. With it set, `win` controls clipping on Windows only.

`winAscent` covers every encoded letter typed as a base and combining marks, and every letter of the Latin languages the fonts support that has no code point of its own, with the alternate forms on, at every static and along both variable fonts. The highest is Lithuanian `J̇̃` (`J`, U+0307, U+0303) in Black Italic, which reaches 2362. Public Sans sets 2315. `winDescent` covers every encoded letter and Elfdalian `y̨` (`y`, U+0328), the lowest, which reaches -638 in Thin. A mark typed under a letter that has a tail hangs lower: the dot of `g̣`, `j̣` and `p̣` reaches -649, -639 and -629 at Thin and -837, -827 and -817 at Black, within 2 units of that in the italics, and that of `Ŋ̣`, under the longest hook, -777 and -965. No other single mark reaches below -965. Windows can clip what passes `winDescent`, up to 327 units at Black. Covering it would open the line spacing of Windows programs that read `winDescent`, for a few rare letters.

PANOSE is set in the Thin, Regular and Black masters (Public Sans leaves it all zero). Values, in order (family, serif, weight, proportion, contrast, stroke variation, arm style, letterform, midline, x-height): Thin `2 11 3 4 2 2 2 2 2 4`, Regular `2 11 5 4 3 5 2 2 2 4`, Black `2 11 8 4 3 5 2 2 2 4`; the italics are the same with letterform `9` (oblique, contact). The italics take the roman proportion and contrast because the measured ratios of the deskewed italics sit on the borders of the PANOSE classes. The build copies the values of the Regular master to both variable fonts, and the default master's values with weight, contrast and stroke variation set to `0` (any) to the seven statics between masters, which keep proportion, arm style, midline, x-height and letterform.

## OpenType features

| Tag | Effect |
| --- | --- |
| `ss01` | Alternate `g` (`g.ss01`), also in every accented `g` (`ĝ ğ ġ ģ ǧ ǵ ḡ`), so one word never shows both forms of `g`; `ǥ` is already built on `g.ss01` |
| `ss02` | Alternate `l` (`l.ss02`), also in the `fl` ligature (`fl.ss02`), the Catalan `ŀ` (`ldot.ss02`, `ldot.ss02.ss03` under `ss03`) and every accented `l` and `ł` (`ĺ ļ ľ ł ḷ ḹ ḻ`, typed `l̥ l̥̄ l̛`), so one word never shows both forms of `l` |
| `salt` | Both alternates, with the `fl`, `ŀ` and accented forms of `ss01` and `ss02`, and nothing else, as in Public Sans. Apps that offer one alternates button use `salt`, so it keeps doing what it did there; later alternates are reached only by their own tags. |
| `cv01` | Wider `J` (`J.cv01`, `Jcircumflex.cv01`) and the Ĳ forms that use it |
| `cv03` | Round `G` without spur, with its accented forms and the barred `Ǥ` |
| `cv04` | Single-storey `a`, with its accented forms |
| `cv05` | `I` with serifs, with its accented forms, the barred `Ɨ` and the Ĳ forms that use it |
| `ss03` | Square dots (the dots of Public Sans) in place of the round default: `i`, `j`, the dot accents and diaeresis with every letter built on them, `. : ; ! ? ¡ ¿ ÷ …` and the comma heads, each as its own `.ss03` glyph. It runs after the `cv` features, so a dotted letter alternate has its own square-dot form (`adieresis.cv04.ss03`) and `ss03` keeps the alternate |
| `cv06` | `1` with a base (`one.cv06`, `one.cv06.osf`); the tabular `1` already has its own base. Also the superscript, subscript, numerator and denominator `1` (`onesuperior.cv06`, `one.cv06.subs`, `one.cv06.numr`, `one.cv06.dnom`) and the fractions `½ ¼ ⅛ ⅓` (`onehalf.cv06`, `onequarter.cv06`, `oneeighth.cv06`, `onethird.cv06`) |
| `zero` | Slashed `0` (`zero.slash`, `zero.slash.tf`, `zero.slash.osf`, `zero.slash.tf.osf`), also the superscript, subscript, numerator and denominator `0` (`zerosuperior.slash`, `zero.slash.subs`, `zero.slash.numr`, `zero.slash.dnom`) |
| `frac` | Builds fractions. `/` becomes the fraction slash only between two figures; figures after a fraction slash (typed U+2044 too) become denominators and the figures before it numerators. Every other figure and slash stays (`1984`, `and/or`, the `1` of `1 1/2`). The figures of a name stay too: a letter with figures after it, or with a hyphen, an underscore or `++` between (`é1/2`, `UTF-8/16`, `AES_128/256`, `C++11/14`); up to five letters after a fraction are its unit or an x (`1/4 in-1/2 in`, `1/2x3/4`), and `Ø` and `ƒ` make no name. `1/2/3` is read as a chain, so a date set in `frac` still turns into fractions |
| `dlig` | Joins the crossbars of `ft tt tf` and of every three-letter chain with a `t`, and keeps the letters' spacing. Off unless asked for. It runs before `liga`, so `fft` joins whole; without it `fft` joins its `ff` only |
| `liga` | `fi`, `fl`, and the joined crossbars of `ff` and `fff`, which keep the letters' spacing. A mark typed before the last letter stops the ligature, so that the mark stays on its letter |
| `onum` | Oldstyle figures: `0 1 2` at x-height, `3 4 5 7 9` hanging below the baseline, `6 8` at full height (`zero.osf` to `nine.osf`). With `tnum` also on, the same figures on the tabular advance (`zero.tf.osf` to `nine.tf.osf`) |
| `case` | Case forms for apps with an all-caps switch: the hyphen, en dash, em dash, `( ) [ ] { }`, `« » ‹ ›`, `¡ ¿` (`.ss03` forms under `ss03`), `/`, `\`, `@` and the colon (`colon.ss03` under `ss03`) swap for their `.case` forms, which have the same advance and sit with their ink centre on the capital centre (723 at every weight) instead of at lowercase height. The exceptions: `¡ ¿` rise until their lowest point is on the baseline (322 and 342 units), and the slash and backslash are the same stroke scaled in height to run from the baseline to the cap height (the plain forms hang 77 units below the baseline at Regular and 118 at Thin). It runs after `ss03`, so the square-dot colon has its own raised form (`colon.ss03.case`). In the italic each `.case` form sits along the slant: it is its base moved up and right by the rise times tan 8° (`« »` 30 units, `¡` 45, `¿` 48, the hyphen 29), and the slash and backslash are the plain italic strokes with the shear taken out, rescaled in height and sheared again |
| `calt` | The same case forms, applied by context so that default text looks right next to capitals and figures; apps can turn it off. A dash, hyphen or colon is raised when both neighbours are capitals (accented capitals and their `cv` and `ss03` forms included) or lining figures (`ABC-123`, `2026-11-18`, `A–Ö`, `12:30`), not otherwise (`E-post`, `12-tal`, `KL:s`). `@` is raised before a capital. Parentheses, square brackets, braces, guillemets, `¡ ¿`, the slash and the backslash are not in `calt`: raising each by its own neighbours left one of a pair high and the other low (`(9:00)`, `(född 1984)`, `«Hej»`), `¿` would sit on the baseline in nearly every Spanish sentence (`¿Qué?`) and the slash would be clipped in ordinary text (`24/7`, `22/11`), so they rise in `case` only. No comparison font swaps any of them by context. The bullet has no case form: its ink centre is 735 against the capital centre 723 at every weight. Marks between the characters are ignored; oldstyle figures count as lowercase and raise nothing. |
| `rclt` | Typed-accent helper capitals: a capital of the `T V W Y` kerning groups followed by one of the covered lowercase bases and a grave, macron, tilde, breve or caron is replaced by a copy that draws the same (`T.tk01`, `Y.tk03`), which has its own kerning. It runs after `locl`, `ss03` and the `cv` and `ss` features, so the copy keeps their forms |
| `kern` | Kerning, and before it the accent room: kerning skips combining marks, so rules that see the marks open the pairs in which the accent of a typed letter with no character of its own (`s̄`, `j̃`, `į̇̃`, `Ị́`) would reach its neighbor. The rules stand at the end of each `features.fea`, with a value for each master, and before `mark`, because Core Text places a mark by the width its letter has at that point |
| `aalt` | Collects every single-substitution feature in the font (`locl`, `subs`, `sinf`, `sups`, `numr`, `dnom`, `frac`, `ordn`, `lnum`, `pnum`, `tnum`, `onum`, `salt`, `ss01`, `ss02`, `ss03`, `cv01`, `cv03`, `cv04`, `cv05`, `cv06`, `zero`, `case`) |

## Documents

See [CONTRIBUTING.md](CONTRIBUTING.md) for workflow and [docs/decisions/README.md](docs/decisions/README.md) for decision records.
