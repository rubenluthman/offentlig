#!/usr/bin/env python3
"""Stamp of the sources a font build read: a hash of the content of `sources/`.

`make build` computes the hash before it starts and writes it to `build/sources-stamp` once the build succeeds;
`scripts/verify_commit.sh` compares it with the hash of the tree it sees. File times play no part, so a rebase or
`git stash apply` that rewrites a source file unchanged does not ask for a rebuild, and a changed byte does. Only
tracked and untracked files that git does not ignore count: the build writes ignored files into `sources/`.
Commands: `hash` (print it), `write [HASH]` (store HASH, or the current hash), `clean` (delete a stopped build's leftovers), `check` (exit 0 on a match).
`sources/<Family>/profile.toml` and `sources/<Family>/kerning.toml` are left out of the hash: they change no font.

`check` also fails while a build's intermediates exist: a finished build deletes them (`cleanUp: true`), so their presence
means a build stopped midway (or is running), and the fonts may be older than the sources.
"""
import hashlib
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STAMP = ROOT / "build" / "sources-stamp"
# What gftools builder leaves when a build stops midway (a finished build removes them). It writes the ninja files next to the
# config, in sources/, and each family's instance_ufos next to its designspace; glob patterns, relative to the repository.
INTERMEDIATES = ["sources/*/instance_ufos", "sources/build.ninja", "sources/.ninja_log"]


def intermediates():
    """The leftovers that exist now, as paths relative to the repository."""
    return [p.relative_to(ROOT).as_posix() for pattern in INTERMEDIATES for p in sorted(ROOT.glob(pattern))]


def sources_hash():
    listed = subprocess.run(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", "sources", ":(exclude,glob)sources/*/profile.toml", ":(exclude,glob)sources/*/kerning.toml"],
        cwd=ROOT, check=True, capture_output=True,
    ).stdout.decode().split("\0")
    digest = hashlib.sha256()
    # The index lists a deleted file until its deletion is staged; only files on disk count, so staging changes nothing.
    for name in sorted(n for n in listed if n and (ROOT / n).is_file()):
        digest.update(name.encode() + b"\0")
        digest.update(hashlib.sha256((ROOT / name).read_bytes()).digest())
    return digest.hexdigest()


def main(argv):
    command = argv[1] if len(argv) > 1 else ""
    if command == "hash":
        print(sources_hash())
    elif command == "write":
        STAMP.parent.mkdir(exist_ok=True)
        STAMP.write_text((argv[2] if len(argv) > 2 else sources_hash()) + "\n")
    elif command == "clean":
        for name in intermediates():
            path = ROOT / name
            shutil.rmtree(path) if path.is_dir() else path.unlink()
    elif command == "check":
        left = intermediates()
        if left:
            print(f"{', '.join(left)}: left by a font build that did not finish (or is still running); run 'make build'", file=sys.stderr)
            return 1
        return 0 if STAMP.is_file() and STAMP.read_text().strip() == sources_hash() else 1
    else:
        print("usage: sources_stamp.py hash|write [HASH]|clean|check", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
