# Contributing

## Environment

Python 3.14 on macOS.

```bash
make venv
```

QA tools: `make venv` installs diffenator3 (`requirements-qa.txt`). Fontspector 1.9.3 is a release binary from https://github.com/fonttools/fontspector/releases, saved as `venv/bin/fontspector`.

## Build, test, verify

```bash
make build     # fonts/OffentligSans/{otf,ttf,variable,webfonts}
make qa        # Fontspector universal and OpenType profiles, expected 0 FAIL
make proof     # a diffenator3 proof page per font in build/proof
make social-preview  # build/social-preview.png, 1280 x 640, uploaded by hand under Settings > General > Social preview
make diff-public-sans  # diffenator3 comparison with Public Sans at e40fcf567 (cloned into build/public-sans-reference), in build/diff-public-sans
make diff-main  # diffenator3 comparison with origin/main (a plain copy of its files built in build/main-reference, rebuilt when origin/main moves), in build/diff-main. Both comparisons replace their earlier report. summary.txt has a line per font, and each font's folder has changes.txt and a page
make install   # copies the OTF files to ~/Library/Fonts
make clean     # deletes fonts/ and build/
make verify    # the fonts match the sources, links, house style, conflict markers, paths and secrets
```

To try the fonts after a build, open `docs/specimen-OffentligSans.html` in a browser: it reads them from `fonts/` and has a text field, sliders for weight and size, and a box per feature.

`make verify` can also run tests kept outside this repository: `git config fonttests.path FOLDER` names their folder, and verify calls `make verify` there with `OFFENTLIG_PATH` set to this checkout.

Each heavy step (`build`, `qa`, `proof`, `diff-public-sans`, `diff-main`) runs one at a time: when a `heavy-run` command is installed it queues on a shared lock, and where it is not (CI) it runs directly.

## Editing sources

Edit the UFO files in `sources/OffentligSans/` with any UFO editor (see D-001). The Regular master is a regular master: a change to Thin or Black must be repeated in Regular. Keep Thin, Regular and Black compatible (same contours, same point order) and keep the vertical metrics in `ARCHITECTURE.md`.

## Credits

Anyone whose drawings ship in the fonts goes in `AUTHORS.txt` as well as `CONTRIBUTORS.txt`, because the OFL copyright notice lists the authors of the drawings.

## Bug fixes

Fix bugs here. When the bug also exists in Public Sans and https://github.com/uswds/public-sans has no issue for it, open one.

## House style

<!-- house-style-paragraph:start -->
This project follows a shared house style for wording, punctuation, and headings. It asks for concrete properties instead of claims of quality, and for facts instead of filler. Parenthetical breaks require a spaced en dash ( – ) instead of an em dash, following Swedish and British typographic standards. Headings use sentence case, as in American technical style guides. [Vale](https://vale.sh) enforces these checks via the [commit-checks](https://github.com/rubenluthman/commit-checks) package, and each rule's message gives its reason.
<!-- house-style-paragraph:end -->

## Branches and commits

- Work on a branch and open a pull request into `main`.
- Use Conventional Commits.
- Run `make verify` before committing. It fails when `fonts/` is missing or was not built from the current `sources/`. `make build` stores a hash of the content of `sources/` and `scripts/overlap_flag.py` in `build/sources-stamp` and verify compares it, so file times play no part (`scripts/sources_stamp.py`). A build that stops midway leaves `sources/OffentligSans/instance_ufos/`, `sources/build.ninja` and `sources/.ninja_log`; verify fails while any of them exists, and the next `make build` deletes them first, so it never makes fonts from old intermediates. It runs the house style check (through the shared commit checks) with `vale` ([install](https://vale.sh/docs/install)), and skips it with a notice when `vale` is missing, because CI runs it too. The rules are described under [House style](#house-style).

## Releases

1. Check that the version is open. When work on a version starts, one `chore(release): open X.Y.Z` commit sets the version in all six `sources/OffentligSans/*.ufo/fontinfo.plist` files (`versionMajor`, `versionMinor` and `openTypeNameVersion`) and adds `## [X.Y.Z] - Unreleased` to `CHANGELOG.md`. At release, replace `Unreleased` in that heading with the date (`YYYY-MM-DD`). The font version is a release counter: `versionMinor` goes up by one with each release (`0.9.0` is `0.900`, `1.0.0` is `1.000`; see `ARCHITECTURE.md`).
2. Run `make build verify qa`, and check that name ID 5 of the built fonts has the new version.
3. Refresh the pictures and the tester page in `docs/specimen-OffentligSans*`, and run `make social-preview` to write `build/social-preview.png`, and upload the preview by hand.
4. Run `scripts/release_notes.sh X.Y.Z` to check the release notes before tagging: the release job fails without them, and a tag is never moved.
5. Commit the release, then tag it as an annotated tag named `vX.Y.Z` with the release commit's subject as the message (`git tag -a vX.Y.Z -m "<subject>"`), and push the tag. Tags are never moved or reused.
6. CI builds the fonts, runs Fontspector, zips `fonts/OffentligSans/` and `LICENSE` as `OffentligSans-X.Y.Z.zip` and creates a draft GitHub release with the zip attached (D-002) and that version's `CHANGELOG.md` section as its notes. The release job fails if the section is missing or empty.
7. Review the draft release and publish it.

CI runs on pushes and pull requests to `main` that touch `sources/`, `scripts/`, `CHANGELOG.md`, `Makefile`, `requirements*.txt` or `.github/`, and fails on a failed build or any Fontspector FAIL. Every run that is not a tag push also builds the zip and uploads it as the `release-zip` workflow artifact, so the release job's input can be inspected without a tag. The workflow can also be started manually (`workflow_dispatch`).

A second workflow, commit-checks, runs the shared commit checks on every push and pull request to `main`: secrets, home paths, emails, private names, leftover conflict markers, relative links and the house style check on `.md` and `.txt` files (all but `LICENSE`, `AUTHORS.txt` and `CONTRIBUTORS.txt`). It installs a pinned Vale release and checks its SHA-256 first.

Versioning:

| Bump | When | Examples |
| --- | --- | --- |
| Patch `0.1.x` | Fixes and additions that leave existing text laid out the same | A glyph bug, a missing Unicode value, new glyphs, a new feature |
| Minor `0.x.0` | A milestone, or anything that moves existing text | Changed widths, kerning or vertical metrics, a redrawn glyph, a renamed feature, a new family |
