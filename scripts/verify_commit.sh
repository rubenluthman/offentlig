#!/bin/sh
# Pre-commit verification: tests (skipped when build/test-stamp shows a green `make test` on this exact tree) and the shared commit checks (relative Markdown links, the house style check with Vale, secrets and the rest).
main() {
set -eu
cd "$(dirname "$0")/.."
fail=0

# Only the test step is heavy: it queues on the machine-wide lock where `heavy-run` is installed (not in CI).
heavy() { if command -v heavy-run >/dev/null 2>&1; then heavy-run "$@"; else "$@"; fi; }

# Docs-only changes skip the build checks and the tests. The command prints its own reason.
if scripts/commit-checks docs-only; then DOCS_ONLY=1; else DOCS_ONLY=0; fi

echo "== tests"
built=$(ls fonts/*/ttf/*-Regular.ttf 2>/dev/null | head -n 1)
if [ "$DOCS_ONLY" = 1 ]; then
  echo "Skipped (fonts/ build checks and pytest): docs-only change."
elif [ -z "$built" ]; then
  echo "fonts/ missing: run 'make build' first" >&2
  fail=1
elif ! python3 scripts/sources_stamp.py check; then
  # The tests read the built fonts, so a build of other sources reports false failures. build/sources-stamp holds a hash of the
  # content of sources/ from the last `make build`; file times do not count, so a rebase or `git stash apply` that rewrites a file unchanged passes.
  echo "fonts/ may not match the current sources/ (a changed source, a missing build/sources-stamp or a stopped build): run 'make build' first" >&2
  fail=1
elif [ -z "${CI:-}" ] && python3 scripts/test_stamp.py check; then
  # `make test` passed on exactly this tree (sources, tests, requirements, Makefile, ARCHITECTURE.md, CHANGELOG.md, proof text and built fonts).
  echo "Skipped pytest: build/test-stamp matches this tree, so the last green 'make test' covers it."
else
  PATH="$PWD/venv/bin:$PATH" heavy pytest -q -n "${PYTEST_JOBS:-4}" --dist worksteal tests || fail=1
fi

echo "== shared commit checks (links, house style with Vale, secrets, home paths, emails, private names, conflict markers, hooks)"
./scripts/commit-checks verify || fail=1

[ "$fail" -eq 0 ] && echo "verify: ok" || { echo "verify: FAILED" >&2; exit 1; }
}
main "$@"; exit
