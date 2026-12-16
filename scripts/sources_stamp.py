#!/usr/bin/env python3
"""Stamp of the sources a font build read: a hash of the content of `sources/`.

`make build` computes the hash before it starts and writes it to `build/sources-stamp` once the build succeeds;
`scripts/verify_commit.sh` compares it with the hash of the tree it sees. File times play no part, so a rebase or
`git stash apply` that rewrites a source file unchanged does not ask for a rebuild, and a changed byte does. Only
tracked and untracked files that git does not ignore count: the build writes ignored files into `sources/`.
Commands: `hash` (print it), `write [HASH]` (store HASH, or the current hash), `check` (exit 0 on a match).

`check` also fails while a build's intermediates exist: a finished build deletes them (`cleanUp: true`), so their presence
means a build stopped midway (or is running), and the fonts may be older than the sources.
"""
import hashlib
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STAMP = ROOT / "build" / "sources-stamp"
# What gftools builder leaves in sources/ when a build stops midway.
INTERMEDIATES = ["sources/instance_ufos", "sources/build.ninja", "sources/.ninja_log"]


def sources_hash():
    listed = subprocess.run(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", "sources"],
        cwd=ROOT, check=True, capture_output=True,
    ).stdout.decode().split("\0")
    digest = hashlib.sha256()
    for name in sorted(n for n in listed if n):
        path = ROOT / name
        digest.update(name.encode() + b"\0")
        digest.update(hashlib.sha256(path.read_bytes()).digest() if path.is_file() else b"missing")
    return digest.hexdigest()


def main(argv):
    command = argv[1] if len(argv) > 1 else ""
    if command == "hash":
        print(sources_hash())
    elif command == "write":
        STAMP.parent.mkdir(exist_ok=True)
        STAMP.write_text((argv[2] if len(argv) > 2 else sources_hash()) + "\n")
    elif command == "check":
        left = [name for name in INTERMEDIATES if (ROOT / name).exists()]
        if left:
            print(f"{', '.join(left)}: left by a font build that did not finish (or is still running); run 'make build'", file=sys.stderr)
            return 1
        return 0 if STAMP.is_file() and STAMP.read_text().strip() == sources_hash() else 1
    else:
        print("usage: sources_stamp.py hash|write [HASH]|check", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
