# AGENTS.md

Open-source font superfamily. Offentlig Sans is a renamed fork of Public Sans (upstream commit `e40fcf567`). Python 3.14, OFL 1.1. Tools: gftools builder, fontmake, ufo2ft, fontTools, uharfbuzz, numpy and pytest (`requirements.txt`); QA with Fontspector 1.9.3 and diffenator3 (`requirements-qa.txt`).

## Commands

- `scripts/install-hooks.sh` once after cloning; it installs the pinned betterleaks.
- `make verify` (`scripts/verify_commit.sh`) is the full gate (needs `vale`). CI runs the shared commit checks too.
- `make venv` creates `venv/`. Activate nothing: the Makefile puts `venv/bin` on `PATH`.
- `make build` runs gftools builder from the repository root on every `sources/config-*.yaml` and writes `fonts/<Family>/`.
- `make test` runs `pytest -n 4 --dist worksteal` locally (`PYTEST_JOBS=auto` in CI) against the built fonts. Build first. Each worker peaks at up to about 0.85 GB of process footprint, so a full run is a heavy job (see `CONTRIBUTING.md`). Slow measures are saved in `build/measures/` under a hash of the font and the measuring code (`tests/saved.py`). A green run writes `build/test-stamp`; `make verify` skips pytest when the stamp matches the tree exactly, and runs it after any change.
- `make qa` runs Fontspector (`venv/bin/fontspector`, universal and opentype profiles). `make diff-public-sans` and `make diff-main` compare builds with diffenator3; `make proof` makes proof pages.
- A doc a test or script reads (`ARCHITECTURE.md`, `CHANGELOG.md`) sits in `TRACKED` in `scripts/test_stamp.py` as well as under `docs_only.except`.

## Rules

- Sources are `sources/<Family>/*.designspace` and `sources/<Family>/*.ufo` only (D-001). Do not add `.glyphs` files.
- Never commit `fonts/` or `build/` (D-002).
- Keep the vertical metrics in `ARCHITECTURE.md` (`typo`/`hhea` shared; each family sets `win` to cover its own glyphs); a test enforces them.
- Keep `docs/design-decisions.md` and `ARCHITECTURE.md` in sync with code and test changes. Superfamily feature tags follow Sans (`ss01=g`, `ss02=l`, `ss03=square dots`, `cv04=a`, `zero=slashed 0`).
- Noto Serif's Glyphs sources and Plex Mono's `sources.zip` use `1000` UPM (scale 2× to `2000` UPM) and true italics (`12°` Serif, `9.5°` Mono; Mono has no `kern` table).
- Fix bugs here, those inherited from Public Sans too. Open no issue at uswds/public-sans: its README says the font is not actively developed or maintained.
- Remote CI (`ubuntu-latest`) is the only clean-build and Fontspector gate. Never remove it or gate it on repository visibility.
- One version covers all families. Bump the minor version for anything that moves existing text (widths, kerning, metrics, redrawn glyphs, renamed features), the patch version for fixes and additions that leave layout unchanged.
- Commits, PR descriptions and public docs state the change, its reason and its measurements, with PR and upstream links. Notes on process and review history go in `docs/private/`.

## Font work

- Measure every claim on the built fonts before acting on it or writing it down, including the reason for each entry in a test's exemption list. A review's verdict or an approval is not a measurement.
- For a rare letter, sequence or mark, start from the comparison fonts: find one that handles the case cleanly, measure its approach on every sequence at stake, and adopt it when it fits, before drawing or spacing a solution of our own. Measure each candidate across the whole set: a font that places one mark well can leave the next unattached.
- Apply and test every fix in all six masters, upright and italic, and with the alternate forms on.
- When a change narrows, moves or swaps a mark, scan the pairs on both sides of every base that uses it before showing the change for approval: a narrower mark changes which ink is nearest, so pairs kerned for the old mark can touch.
- Check that nothing became worse than Public Sans `e40fcf567` by accident: `make diff-public-sans` for outlines, widths, kerning and marks, plus measured counters, stroke weights and mark gaps.
- Public Sans is the starting point, not a standard to keep (P7 in `docs/design-decisions.md`). Its docs and issue history explain why a shape was drawn as it is. They inform a decision but never rule out an alternate, an improvement or a change of character.
- Added slashes and bars (`zero.slash`, `Ǥ ǥ Ɨ ɨ`, currency bars) stay lighter than the main stems in Bold and Black.
- Show drawn changes to the owner as before-and-after images, with the comparison fonts, before committing them.
- Run one font build, full test run or whole-font pair scan at a time: together they run out of memory. The Makefile queues each heavy step (a font build, `make test`, Fontspector, diffenator3) through `heavy-run` where it is installed; give a scan with several worker processes its own `heavy-run` call.
