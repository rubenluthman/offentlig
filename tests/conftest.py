"""Shared fixtures. Tests run against the built fonts in fonts/OffentligSans (run `make build` first)."""
import ctypes
import gc
import plistlib
import sys
from functools import cache
from pathlib import Path

import pytest
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent
# The family these tests check: its sources and its built fonts. A second family needs its own tests, which import its own pair.
FAMILY = "OffentligSans"
SOURCES = ROOT / "sources" / FAMILY
BUILD = ROOT / "fonts" / FAMILY
WEIGHTS = ["Thin", "ExtraLight", "Light", "Regular", "Medium", "SemiBold", "Bold", "ExtraBold", "Black"]


def static_path(weight: str, italic: bool, kind: str = "ttf") -> Path:
    style = "Italic" if italic and weight == "Regular" else weight + ("Italic" if italic else "")
    return BUILD / kind / f"OffentligSans-{style}.{kind}"


@cache
def _production_names():
    lib = SOURCES / "OffentligSans-Regular.ufo" / "lib.plist"
    return plistlib.loads(lib.read_bytes())["public.postscriptNames"]


def built_name(source_name: str) -> str:
    """The name a source glyph has in the built fonts (`public.postscriptNames`; most glyphs keep their source name)."""
    return _production_names().get(source_name, source_name)


def _give_back_memory():
    """Return the pages a finished test freed to the system: the allocator keeps them otherwise, and a worker's footprint then only grows."""
    gc.collect()
    if sys.platform == "darwin":
        ctypes.CDLL("/usr/lib/libSystem.B.dylib").malloc_zone_pressure_relief(None, 0)


def pytest_runtest_teardown(item, nextitem):
    if nextitem is None or nextitem.module is not item.module or item.name.startswith("test_marked_pairs_keep"):
        _give_back_memory()


def pytest_configure(config):
    if not (BUILD / "ttf").is_dir():
        raise pytest.UsageError("fonts/OffentligSans is missing: run `make build` before `make test`.")


STATICS = [(w, i) for i in (False, True) for w in WEIGHTS]
STATIC_IDS = [f"{w}{'-italic' if i else ''}" for w, i in STATICS]


@pytest.fixture(params=STATICS, ids=STATIC_IDS)
def static_ttf(request):
    weight, italic = request.param
    return TTFont(static_path(weight, italic))


@pytest.fixture(params=[False, True], ids=["roman", "italic"])
def variable_path(request):
    name = "OffentligSans-Italic[wght].ttf" if request.param else "OffentligSans[wght].ttf"
    return BUILD / "variable" / name


@pytest.fixture
def variable_ttf(variable_path):
    return TTFont(variable_path)
