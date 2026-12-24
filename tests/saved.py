"""Slow measures, saved on disk: a run on the same fonts reads them instead of working them out again.

A measure is a function at the top level of a helper module (not of a `test_` file) whose result depends on its arguments
alone. Its file is named after a hash of everything that can change the result: the content of every font given as a path, the
other arguments, every helper module of `tests/`, the `typeface_production` package, and the versions of Python and of the
libraries that shape and measure or hold their letters. A build, an edit to a rule or a new library therefore finds nothing saved, and the measure runs.

The files are in `build/measures/`; delete the folder to measure from nothing.
"""
import hashlib
import inspect
import os
import pickle
import sys
import tempfile
import time
from dataclasses import fields, is_dataclass
from functools import lru_cache
from importlib import metadata
from pathlib import Path

import typeface_production

import conftest

HERE = Path(__file__).parent
FOLDER = conftest.ROOT / "build" / "measures"
LIBRARIES = ("fonttools", "gflanguages", "numpy", "uharfbuzz")  # gflanguages: the letters that count beside punctuation
KEPT_DAYS = 3


@lru_cache(maxsize=64)
def _content(path, size, changed):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _file(path):
    """The name of a file and the hash of its content. The hash is worked out again when the file's size or time changes."""
    state = path.stat()
    return f"{path.name}={_content(path, state.st_size, state.st_mtime_ns)}"


def _in_a_test_file(function):
    return Path(inspect.getfile(function)).name.startswith("test_")


def _spelled(value):
    """`value` as text that is the same in every process. A path stands for its content, a function for its name."""
    if isinstance(value, Path):
        return _file(value)
    if is_dataclass(value):
        return f"{type(value).__qualname__}({', '.join(f'{f.name}={_spelled(getattr(value, f.name))}' for f in fields(value))})"
    if isinstance(value, dict):
        return "{" + ", ".join(f"{_spelled(k)}: {_spelled(v)}" for k, v in value.items()) + "}"
    if isinstance(value, (set, frozenset)):
        return "{" + ", ".join(sorted(map(_spelled, value))) + "}"
    if isinstance(value, (list, tuple)):
        return "[" + ", ".join(map(_spelled, value)) + "]"
    if value is None or isinstance(value, (str, int, float)):
        return repr(value)
    if inspect.isfunction(value) and "<" not in value.__qualname__ and not _in_a_test_file(value):
        return f"{value.__module__}.{value.__qualname__}"
    raise TypeError(f"{value!r} cannot name a saved measure")


def _code():
    """The hash of the code a measure can run: every helper module of `tests/`, the package, and the versions of Python and the libraries."""
    package = Path(typeface_production.__file__).parent
    files = [*(p for p in HERE.glob("*.py") if not p.name.startswith("test_")), *(p for p in package.rglob("*") if p.is_file() and p.suffix != ".pyc")]
    text = "\n".join([sys.version, *(f"{name} {metadata.version(name)}" for name in LIBRARIES), *sorted(f"{p.parent.name}/{_file(p)}" for p in files)])
    return hashlib.sha256(text.encode()).hexdigest()


CODE = _code()  # at import: a file edited while the tests run is not the code that runs


def place(measure, *args):
    """The file that holds `measure(*args)`."""
    if _in_a_test_file(measure):
        raise TypeError(f"{measure.__name__} is in a test file, whose code is not part of the hash")
    text = f"{_spelled(measure)} {CODE} {_spelled(args)}"
    return FOLDER / f"{measure.__name__}-{hashlib.sha256(text.encode()).hexdigest()}.pickle"


def saved(measure, *args):
    """`measure(*args)`, read from its file when it has one."""
    file = place(measure, *args)
    try:
        result = pickle.loads(file.read_bytes())
        os.utime(file)  # `forget_old` keeps what is still read
        return result
    except Exception:  # damaged bytes can raise any error in pickle
        pass  # not saved yet, or cut short by a power loss: measure, which writes the file anew
    result = measure(*args)
    FOLDER.mkdir(parents=True, exist_ok=True)
    handle, part = tempfile.mkstemp(dir=FOLDER, suffix=".part")
    with os.fdopen(handle, "wb") as out:
        pickle.dump(result, out)
    os.replace(part, file)  # in one step: another worker never reads half a file
    return result


def forget_old():
    """Remove the files no run has read for `KEPT_DAYS`: each build leaves its own behind."""
    for file in FOLDER.glob("*.p*"):
        try:
            if file.stat().st_mtime < time.time() - KEPT_DAYS * 86400:
                file.unlink()
        except FileNotFoundError:
            pass  # another run renamed or removed it
