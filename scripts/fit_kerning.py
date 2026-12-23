"""Fit the kerning of the three masters of each slant to the rules of K3 and K24, in one pass.

    venv/bin/python scripts/fit_kerning.py --out build/kerning-fit [--slant upright] [--jobs 3] [--since FOLDER] [--all]

Build first. It reads `sources/` and the built fonts and writes to the output folder, never to `sources/`. The fit is
`typeface_production.kerning.refit`; this font's values for it are in `tests/kerning_values.py`.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tests"))

from typeface_production.kerning import refit  # noqa: E402

import conftest  # noqa: E402
import kerning_values  # noqa: E402

if __name__ == "__main__":
    refit.command(kerning_values.SLANTS, conftest.BUILD, conftest.SOURCES)
