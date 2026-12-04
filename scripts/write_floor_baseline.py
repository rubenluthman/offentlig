#!/usr/bin/env python3
"""Write tests/data/floor-baseline.tsv.gz and its counts file: the pairs under the nearest-ink floor in the built fonts.

`tests/test_ink_floor.py` lets a pair listed here stay under the floor. The list only shrinks: by default this drops the pairs
that now clear the floor and adds nothing, and a listed pair that moved closer keeps its old distance, so the test goes on failing
for it. Run it after a build once the pairs you fixed are fixed:

    heavy-run venv/bin/python scripts/write_floor_baseline.py [--jobs 3]

`--accept-new "reason"` also adds every other pair under the floor and takes the closer distances. The counts file records the
reason with the number of pairs added and moved closer; use it only when the pairs are known and meant to be fixed later.
"""
import argparse
import gzip
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))

import test_ink_floor as T  # noqa: E402

HEADER = ("# Pairs listed in floor-baseline.tsv.gz: font, suite, feature set, pairs. Written by scripts/write_floor_baseline.py.\n"
          "# An `accepted` line records a run that added pairs or moved listed ones closer.\n")


def collect(target):
    return target, {(suite, name): T.suite_found(target, suite, name) for t, suite, name in T.cases() if t == target}


def merge(held, found, accept):
    """(new list of one case, pairs added, pairs moved closer, pairs kept out): `held` and `found` are {text: distance}."""
    new, closer, _ = T.compare(held, found)
    if accept:
        return found, len(new), len(closer), 0
    # a listed pair keeps the larger of its two distances: a pair that moved closer stays failing, one that opened is held to it
    return {t: max(d, held[t]) for t, d in found.items() if t in held}, 0, 0, len(new) + len(closer)


def accepted_lines():
    if not T.COUNTS.exists():
        return []
    return [line for line in T.COUNTS.read_text(encoding="utf-8").splitlines() if line.startswith("accepted")]


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--jobs", type=int, default=3)
    parser.add_argument("--accept-new", metavar="REASON", help="add the pairs that are not listed, for the reason given")
    args = parser.parse_args()
    held = {}
    if T.BASELINE.exists():
        for case, text, d in T.baseline_lines():
            held.setdefault(case, {})[text] = d
    sizes, lines, added, closer, kept_out = {}, [], 0, 0, 0
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        for target, found in pool.map(collect, list(T.targets())):
            total = 0
            for (suite, name), pairs in sorted(found.items()):
                texts, a, c, k = merge(held.get((target, suite, name), {}), pairs, args.accept_new)
                added, closer, kept_out = added + a, closer + c, kept_out + k
                if texts:
                    sizes[(target, suite, name)] = len(texts)
                    lines += [f"{target}\t{suite}\t{name}\t{t}\t{d}\n" for t, d in sorted(texts.items())]
                    total += len(texts)
            print(target, total, flush=True)
    accepted = accepted_lines()
    if args.accept_new and (added or closer):
        accepted.append(f"accepted\t{added} added\t{closer} moved closer\t{args.accept_new}")
    T.BASELINE.parent.mkdir(parents=True, exist_ok=True)
    # mtime=0 keeps the bytes the same for the same content
    with open(T.BASELINE, "wb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", mtime=0, compresslevel=9) as f:
        f.write("".join(lines).encode("utf-8"))
    T.COUNTS.write_text(HEADER + "".join(line + "\n" for line in accepted + T.count_lines(sizes)), encoding="utf-8")
    print(f"{T.count_lines(sizes)[-1]}; added {added}, moved closer {closer}")
    if kept_out:
        print(f"{kept_out} pairs under the floor are not listed or moved closer: the test fails for them until they are fixed "
              "(or accepted with --accept-new)")


if __name__ == "__main__":
    main()
