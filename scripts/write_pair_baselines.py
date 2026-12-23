#!/usr/bin/env python3
"""Rewrite the baseline of the word-space limit (`limit`), of the marked-letter rule (`marked`) or of the pairs over their limit that are kerned
past what the floor needs (`overkerned`, by master, valued by kerning) from the built fonts (K24).

    heavy-run venv/bin/python scripts/write_pair_baselines.py limit [--jobs 3]
    heavy-run venv/bin/python scripts/write_pair_baselines.py marked [--jobs 3]
    heavy-run venv/bin/python scripts/write_pair_baselines.py overkerned [--jobs 3]

The list only shrinks. `--new-to FILE` writes every new and worse entry to FILE and changes no list. Once FILE is read and cut to what may
enter, `--accept-new "reason" --from FILE` lists what it names, and writes nothing if any other entry is new or worse. The first line of
FILE names its list, so each list has its own file. Accept only pairs that are known and meant to be fixed later.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tests"))

from typeface_production.checks.write_lists import write_pairs  # noqa: E402

import kerning_values  # noqa: E402

if __name__ == "__main__":
    sys.exit(write_pairs(*kerning_values.PAIR_WRITE))
