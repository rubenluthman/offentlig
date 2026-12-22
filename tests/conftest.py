"""Shared fixtures. Tests run against the built fonts of the family named below (run `make build` first)."""
import ctypes
import gc
import plistlib
import sys
from functools import cache, lru_cache
from pathlib import Path

import pytest
from fontTools.ttLib import TTFont
from typeface_production.checks.spans import Shaper

ROOT = Path(__file__).resolve().parent.parent
# The family these tests check: its sources and its built fonts. A second family needs its own tests, which import its own pair.
FAMILY = "OffentligSans"
SOURCES = ROOT / "sources" / FAMILY
BUILD = ROOT / "fonts" / FAMILY
WEIGHTS = ["Thin", "ExtraLight", "Light", "Regular", "Medium", "SemiBold", "Bold", "ExtraBold", "Black"]
MASTERS = ["Thin", "Regular", "Black", "ThinItalic", "RegularItalic", "BlackItalic"]
ALL_FONTS = [(w, i) for i in (False, True) for w in WEIGHTS]
ALL_IDS = [f"{w}{'-italic' if i else ''}" for w, i in ALL_FONTS]
WEIGHT = {"Thin": 100, "ExtraLight": 220, "Light": 300, "Regular": 375, "Medium": 450, "SemiBold": 525, "Bold": 650, "ExtraBold": 775, "Black": 900}
# master -> [(neighbouring master, the statics between the two)]
SIDES = {"Thin": [("Regular", ["ExtraLight", "Light"])],
         "Regular": [("Thin", ["ExtraLight", "Light"]), ("Black", ["Medium", "SemiBold", "Bold", "ExtraBold"])],
         "Black": [("Regular", ["Medium", "SemiBold", "Bold", "ExtraBold"])]}
MASTER_FILES = {"Thin": ("Thin", False), "Regular": ("Regular", False), "Black": ("Black", False),
                "ThinItalic": ("Thin", True), "RegularItalic": ("Regular", True), "BlackItalic": ("Black", True)}


def static_path(weight: str, italic: bool, kind: str = "ttf") -> Path:
    style = "Italic" if italic and weight == "Regular" else weight + ("Italic" if italic else "")
    return BUILD / kind / f"{FAMILY}-{style}.{kind}"


@lru_cache(maxsize=2)  # a static's shaper holds its outline rows: keep two, not eighteen
def shaper(weight, italic):
    return Shaper(static_path(weight, italic))


def ufo_path(style: str) -> Path:
    """The source of one master: `Regular`, `ThinItalic` and so on."""
    return SOURCES / f"{FAMILY}-{style}.ufo"


def variable_file(italic: bool) -> str:
    """The file name of a variable font."""
    return f"{FAMILY}-Italic[wght].ttf" if italic else f"{FAMILY}[wght].ttf"


@cache
def _production_names():
    lib = ufo_path("Regular") / "lib.plist"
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
        raise pytest.UsageError(f"fonts/{FAMILY} is missing: run `make build` before `make test`.")


STATICS = [(w, i) for i in (False, True) for w in WEIGHTS]
STATIC_IDS = [f"{w}{'-italic' if i else ''}" for w, i in STATICS]


@pytest.fixture(params=STATICS, ids=STATIC_IDS)
def static_ttf(request):
    weight, italic = request.param
    return TTFont(static_path(weight, italic))


@pytest.fixture(params=[False, True], ids=["roman", "italic"])
def variable_path(request):
    return BUILD / "variable" / variable_file(request.param)


@pytest.fixture
def variable_ttf(variable_path):
    return TTFont(variable_path)
