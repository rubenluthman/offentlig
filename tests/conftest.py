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
    elif hasattr(ctypes.CDLL(None), "malloc_trim"):
        ctypes.CDLL(None).malloc_trim(0)


def _forget_tables():
    """Empty the bounded caches of the modules in this folder. They hold whole tables, and the pairs of one font take over 100 MB."""
    here = str(Path(__file__).parent)
    for module in list(sys.modules.values()):
        if (getattr(module, "__file__", None) or "").startswith(here):
            for value in vars(module).values():
                if hasattr(value, "cache_parameters") and value.cache_parameters()["maxsize"] is not None:
                    value.cache_clear()


def pytest_runtest_teardown(item, nextitem):
    if nextitem is None or nextitem.module is not item.module:
        _forget_tables()
    if nextitem is None or nextitem.module is not item.module or item.name.startswith(LONGEST):
        _give_back_memory()


def _font_of(item):
    """The parameters of a test that name its font: all of one font's tests share them."""
    given = getattr(item, "callspec", None)
    return tuple((name, str(value)) for name, value in sorted(given.params.items()) if name in FONT_PARAMETERS) if given else ()


def _spread(items, prefix):
    """`items` with the tests whose name starts with `prefix` at even distances."""
    some = [item for item in items if item.name.startswith(prefix)]
    others = [item for item in items if not item.name.startswith(prefix)]
    cuts = [n * len(others) // max(len(some), 1) for n in range(len(some) + 1)]
    return [item for one, start, end in zip(some, cuts, cuts[1:]) for item in (one, *others[start:end])] or others


def pytest_collection_modifyitems(items):
    """The tests of one font run after each other within each file, so a table that two of them read is worked out once. The longest tests
    take up to 100 seconds each: they are spread over the run, or some workers would wait at its end while another finishes them."""
    order = {}
    for item in items:
        order.setdefault((item.path, _font_of(item)), len(order))
    files = {}
    for item in items:
        files.setdefault(item.path, len(files))
    items.sort(key=lambda item: (files[item.path], order[item.path, _font_of(item)]))
    items[:] = _spread(items, LONGEST)


def pytest_configure(config):
    if not hasattr(config, "workerinput"):  # once a run, not once a worker
        from saved import forget_old  # here, since `saved` imports this module
        forget_old()
    if not (BUILD / "ttf").is_dir():
        raise pytest.UsageError(f"fonts/{FAMILY} is missing: run `make build` before `make test`.")


LONGEST = "test_marked_pairs_keep"  # the tests that measure every marked letter of a font
FONT_PARAMETERS = {"weight", "italic", "master", "target", "static_ttf", "variable_path"}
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
