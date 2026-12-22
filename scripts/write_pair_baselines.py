#!/usr/bin/env python3
"""Rewrite the baseline of the word-space limit (`limit`), of the marked-letter rule (`marked`) or of the pairs over their limit that are kerned
past what the floor needs (`overkerned`, by master, valued by kerning) from the built fonts (K24).

    heavy-run venv/bin/python scripts/write_pair_baselines.py limit [--jobs 3]
    heavy-run venv/bin/python scripts/write_pair_baselines.py marked [--jobs 3]
    heavy-run venv/bin/python scripts/write_pair_baselines.py overkerned [--jobs 3]

The list only shrinks: by default pairs that no longer fail leave it, listed values move to the better of the old and the new one, and a new
or worse pair stays out (or keeps its old value), so the test keeps failing on it. `--accept-new "reason"` takes the file from the fonts as
they are (`--only-first a,b` takes only the new or worse pairs whose first glyph is listed, so each group gets its own reason); the counts file `tests/data/pair-baseline-counts.tsv` records the reason with the number of pairs added and made worse. Use it
only when the pairs are known and meant to be fixed later.
"""
import argparse
import math
import sys
from multiprocessing import get_context
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))

import body_gap  # noqa: E402
import open_pairs as O  # noqa: E402
import test_open_pairs as T  # noqa: E402
from conftest import STATIC_IDS, STATICS  # noqa: E402

# kind -> (file, 1 where a larger value is worse and -1 where a smaller one is)
KINDS = {"limit": (O.LIMIT_BASELINE, 1), "marked": (O.MARKED_BASELINE, -1), "overkerned": (O.OVERKERNED_BASELINE, 1)}


def collect(job):
    kind, unit = job
    if kind == "overkerned":  # unit: a master; the value is the kerning of a kerning key pair
        found = {(x, y): value for x, y, value, *_ in T.over_kerned_pairs(unit)}
    else:
        weight, italic = unit
        found = O.Measure(weight, italic).over if kind == "limit" else body_gap.marked_violations(weight, italic)[0]
    # round towards the worse side, so a listed value never reads as better than the measure
    rounding = math.ceil if kind == "limit" else math.floor
    return {pair: int(rounding(value)) for pair, value in found.items()}


def better_of(worse, old, new):
    return min(old, new) if worse > 0 else max(old, new)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("kind", choices=KINDS)
    parser.add_argument("--accept-new", metavar="REASON", help="also list new and worse pairs, for the reason given")
    parser.add_argument("--only-first", metavar="GLYPHS", help="with --accept-new: take only new or worse pairs whose first glyph is in this comma list")
    parser.add_argument("--jobs", type=int, default=3)
    args = parser.parse_args()
    path, worse = KINDS[args.kind]
    old = O.load_baseline(path) if path.exists() else {}
    # A worker is replaced after three statics to bound its memory. `ProcessPoolExecutor(max_tasks_per_child=...)` hangs on
    # Python 3.14.0 once its first workers retire, so this uses a `multiprocessing` pool.
    with get_context("spawn").Pool(args.jobs, maxtasksperchild=3) as pool:
        ids, units = (list(T.MASTER_FILES), list(T.MASTER_FILES)) if args.kind == "overkerned" else (STATIC_IDS, STATICS)
        current = dict(zip(ids, pool.map(collect, [(args.kind, u) for u in units], chunksize=1)))
    listed, left_out, total_added, total_worse = {}, 0, 0, 0
    for static, found in current.items():
        before = old.get(static, {})
        new, gone = O.against_baseline(found, before, worse)
        only = set(args.only_first.split(",")) if args.only_first else None
        if args.accept_new and only is None:
            listed[static] = found
        elif args.accept_new:
            listed[static] = {pair: (value if pair[0] in only else better_of(worse, before[pair], value)) for pair, value in found.items()
                              if pair in before or pair[0] in only}
            left_out += sum(pair[0] not in only for pair, _ in (new.items() if isinstance(new, dict) else new))
        else:
            better = min if worse > 0 else max
            listed[static] = {pair: better(before[pair], value) for pair, value in found.items() if pair in before}
            left_out += len(new)
        added = sum(pair not in before for pair in listed[static])
        made_worse = sum(pair in before and worse * (value - before[pair]) > 0 for pair, value in listed[static].items())
        total_added, total_worse = total_added + added, total_worse + made_worse
        print(f"{static}: {len(listed[static])} listed, {len(gone)} left, {added} added, {made_worse} made worse")
    O.dump_baseline(path, listed)
    accepted, counts = O.read_counts()
    counts[args.kind] = O.baseline_counts(listed)
    if args.accept_new and (total_added or total_worse):
        accepted.append(f"accepted\t{args.kind}\t{total_added} added\t{total_worse} made worse\t{args.accept_new}")
    O.write_counts(accepted, counts)
    if left_out:
        print(f"{left_out} new or worse pairs are not listed: the test fails for them until they are fixed (or accepted with --accept-new)",
              file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
