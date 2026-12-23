#!/usr/bin/env python3
"""Write tests/data/floor-baseline.tsv.xz and its counts file: the pairs under the nearest-ink floor in the built fonts.

`tests/test_ink_floor.py` lets a pair listed here stay under the floor. Run it after a build once the pairs you fixed are fixed:

    heavy-run venv/bin/python scripts/write_floor_baseline.py [--jobs 3]

The list only shrinks. `--new-to FILE` writes every new and closer entry to FILE and changes no list. Once FILE is read and cut to what may
enter, `--accept-new "reason" --from FILE` lists what it names, and writes nothing if any other entry is new or closer. Accept only pairs that
are known and meant to be fixed later.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tests"))

from typeface_production.checks.write_lists import write_floor  # noqa: E402

import kerning_values  # noqa: E402

if __name__ == "__main__":
    sys.exit(write_floor(*kerning_values.FLOOR_WRITE))
