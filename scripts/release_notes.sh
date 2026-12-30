#!/bin/sh
# Part of the Font Software (SIL Open Font License 1.1, see OFL.txt).
# Prints the section of CHANGELOG.md for one version, the notes of its release: sh scripts/release_notes.sh v1.000
# It fails where CHANGELOG.md has no heading "## [1.000]" or nothing under it, so no release goes out without notes.
set -eu
cd "$(dirname "$0")/.."

version="${1:?usage: sh scripts/release_notes.sh <version or tag>}"
version="${version#v}"
notes=$(awk -v heading="## [$version]" '
  index($0, heading) == 1 { found = 1; next }
  found && /^## / { exit }
  found { print }
' CHANGELOG.md | sed '/./,$!d')

if [ -z "$(printf '%s' "$notes" | tr -d '[:space:]')" ]; then
  echo "CHANGELOG.md has no notes under \"## [$version]\"" >&2
  exit 1
fi
printf '%s\n' "$notes"
