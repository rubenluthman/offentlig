#!/bin/sh
# Pre-commit verification: the fonts match the sources, the outside tests if this checkout names any, and the shared commit checks
# (relative Markdown links, the house style check with Vale, secrets and the rest).
main() {
set -eu
cd "$(dirname "$0")/.."
fail=0

# Docs-only changes skip the build checks and the tests. The command prints its own reason.
if scripts/commit-checks docs-only; then DOCS_ONLY=1; else DOCS_ONLY=0; fi

echo "== fonts"
built=$(ls fonts/*/ttf/*-Regular.ttf 2>/dev/null | head -n 1)
# `git config fonttests.path FOLDER` names a folder of tests kept outside this repository; its `make verify` tests the fonts built here.
tests=$(git config --get --type=path fonttests.path || true)
if [ "$DOCS_ONLY" = 1 ]; then
  echo "Skipped: docs-only change."
elif [ -z "$built" ]; then
  echo "fonts/ missing: run 'make build' first" >&2
  fail=1
elif ! python3 scripts/sources_stamp.py check; then
  # build/sources-stamp holds a hash of the content of sources/ from the last `make build`; file times do not count, so a rebase or
  # `git stash apply` that rewrites a file unchanged passes.
  echo "fonts/ may not match the current sources/ (a changed source, a missing build/sources-stamp or a stopped build): run 'make build' first" >&2
  fail=1
elif [ -z "$tests" ]; then
  echo "The fonts match the sources. No outside tests are named (git config fonttests.path)."
else
  make -C "$tests" verify OFFENTLIG_PATH="$PWD" || fail=1
fi

echo "== shared commit checks (links, house style with Vale, secrets, home paths, emails, private names, conflict markers, hooks)"
./scripts/commit-checks verify || fail=1

[ "$fail" -eq 0 ] && echo "verify: ok" || { echo "verify: FAILED" >&2; exit 1; }
}
main "$@"; exit
