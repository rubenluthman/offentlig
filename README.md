# Offentlig

Offentlig is a planned open-source font superfamily. Offentlig Sans is the first member: a renamed fork of [Public Sans](https://github.com/uswds/public-sans) with correct Swedish letters. Mono is in progress, and Serif is planned.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/specimen-OffentligSans-dark.png">
  <img alt="Offentlig Sans specimen" src="docs/specimen-OffentligSans.png">
</picture>

## The name

*Offentlig* is Swedish for "public", so Offentlig Sans is Public Sans in Swedish. The name is Swedish because the project began with Swedish text: in Public Sans italic, `å` is drawn as `ǻ`, with an acute on the ring ([public-sans #262](https://github.com/uswds/public-sans/issues/262)), so Swedish words such as `på` and `år` come out misspelled in italics. Offentlig Sans began as a fork to fix that letter, and went on to the other Swedish letters and to wider coverage.

## Offentlig Sans

- Nine weights (Thin to Black) in upright and italic, plus variable fonts on the `wght` axis (default 400).
- Swedish letters `å ä ö` with a thicker ring, lower diaeresis dots and a drawn capital sharp s `ẞ` (U+1E9E). Uppercasing `ß` still produces `SS`; `ẞ` appears only when typed as U+1E9E.
- Coverage beyond Public Sans: pinyin tone letters, Latin letters of DIN 91379 (not Greek or Cyrillic), eight arrows, the Bitcoin sign `₿`, the prime marks `′ ″ ‴`, the small letters `ʰ ʳ ˢ ᵈ ᵗ ⁿ`, and superscript and subscript `+ − = ( )`, so `x⁽²⁾` and `H₍₂₎O` need no fallback font.
- Languages: the Latin alphabets listed in [docs/languages.md](docs/languages.md), Vietnamese and Northern, Lule and Southern Sami among them.
- Optional features, all off by default: `ss01` alternate `g`, `ss02` alternate `l`, `salt` both; `cv01` wider `J`, `cv03` round `G`, `cv04` single-storey `a`, `cv05` `I` with serifs, `cv06` `1` with a base; `zero` slashed `0`; `onum` oldstyle figures (with `tnum`, oldstyle figures of equal width); `ss03` square dots. Each letter form also changes the accented and barred letters built on it (`ĝ ľ ł Ǥ Ɨ`), so a word never mixes two designs.
- Formats: OTF, TTF, variable TTF and WOFF2.
- The variable font's default weight is Regular, where Public Sans has Thin, so an app that cannot vary the weight shows normal text, not hairlines.

Every difference from Public Sans, glyph by glyph, is in [docs/differences.md](docs/differences.md).

## Install

Download the zip from the Releases page and unpack it.

- macOS: open the `otf` folder, select all files and open them in Font Book, or copy them to `~/Library/Fonts`.
- Windows: open the `ttf` folder, select all files, right-click them and choose Install.

Offentlig Sans installs beside Public Sans without conflict because the family names differ.

## Use on the web

Self-host the WOFF2 files from the `webfonts` folder of the release.

```css
@font-face {
  font-family: "Offentlig Sans";
  src: url("OffentligSans[wght].woff2") format("woff2");
  font-weight: 100 900;
  font-style: normal;
}
@font-face {
  font-family: "Offentlig Sans";
  src: url("OffentligSans-Italic[wght].woff2") format("woff2");
  font-weight: 100 900;
  font-style: italic;
}
```

Where a browser draws the font another way than it asks, and what to do about it, is in [docs/engines.md](docs/engines.md).

## Credits and license

- Based on Public Sans by the Public Sans project authors and the [U.S. Web Design System](https://designsystem.digital.gov), commit `e40fcf567` of https://github.com/uswds/public-sans. The U.S. Government's changes are in the public domain; the combined work is used under the OFL.
- Public Sans is based on Libre Franklin by Pablo Impallari and Rodrigo Fuenzalida, a reinterpretation of Morris Fuller Benton's 1912 typeface.
- The cleaner Black `5` follows pull request [#194](https://github.com/uswds/public-sans/pull/194) by Cristiano Sobral, and the arrows are drawn by Wayne Shih for Public Sans.
- Offentlig Sans by Ruben Luthman.

Licensed under the SIL Open Font License 1.1, see [LICENSE](LICENSE). The font has no Reserved Font Name, so a web font made by subsetting Offentlig Sans needs no rename. Authors are listed in [AUTHORS.txt](AUTHORS.txt) and [CONTRIBUTORS.txt](CONTRIBUTORS.txt).
