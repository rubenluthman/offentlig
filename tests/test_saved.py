"""A saved measure is read again only for the same font, arguments and code, and the screen of the alternate pairs hides no finding."""
import os
import pickle
import shutil
import time
from dataclasses import replace

import numpy as np
import pytest
from typeface_production.checks import pair_rules as R

import feature_pairs
import floor
import open_pairs
import saved
from conftest import static_path
from feature_pairs import FeaturePairs, tight_against_default

FONT = static_path("Black", True)


@pytest.fixture(autouse=True)
def own_folder(tmp_path, monkeypatch):
    monkeypatch.setattr(saved, "FOLDER", tmp_path / "measures")


def sizes(path):
    return path.stat().st_size


def test_the_file_name_follows_the_font_and_the_arguments(tmp_path):
    copy = tmp_path / FONT.name
    shutil.copy(FONT, copy)
    place = lambda *args: saved.place(floor.F.suite_found, *args)
    same = place(copy, {"ss03": True})
    assert same == place(FONT, {"ss03": True})  # the content counts, not the folder
    assert same != place(copy, {"ss03": False})
    data = bytearray(copy.read_bytes())
    data[-1] ^= 1
    copy.write_bytes(data)
    assert same != place(copy, {"ss03": True})


def test_the_file_name_follows_the_code(monkeypatch):
    before = saved.place(floor.F.suite_found, FONT)
    monkeypatch.setattr(saved, "CODE", "another version")
    assert before != saved.place(floor.F.suite_found, FONT)


@pytest.mark.parametrize("name", ["floor.py", "accents.py", "saved.py"])
def test_the_code_hash_covers_the_helpers(tmp_path, monkeypatch, name):
    copy = tmp_path / saved.HERE.name
    copy.mkdir()
    for file in saved.HERE.glob("*.py"):
        shutil.copy(file, copy)
    monkeypatch.setattr(saved, "HERE", copy)
    before = saved._code()
    assert before == saved.CODE
    with (copy / name).open("a") as out:
        out.write("# changed\n")
    assert before != saved._code()


@pytest.mark.parametrize("library", saved.LIBRARIES)
def test_the_code_hash_covers_the_libraries(monkeypatch, library):
    version = saved.metadata.version
    monkeypatch.setattr(saved.metadata, "version", lambda name: "0" if name == library else version(name))
    assert saved._code() != saved.CODE


def test_the_order_of_a_set_does_not_matter_and_an_unnamed_value_is_refused():
    assert saved._spelled({"b", "a"}) == saved._spelled({"a", "b"})
    assert saved._spelled((1, "1")) != saved._spelled(("1", 1))
    assert saved._spelled(["a", "b"]) != saved._spelled(["a, b"])
    for value in (lambda: 1, sizes, object(), np.zeros(2)):
        with pytest.raises(TypeError):
            saved._spelled(value)


def test_a_measure_in_a_test_file_is_refused():
    with pytest.raises(TypeError, match="test file"):
        saved.saved(sizes, FONT)


def test_a_file_cut_short_is_measured_again():
    whole = saved.saved(open_pairs.spacing, True)
    file = saved.place(open_pairs.spacing, True)
    data = file.read_bytes()
    damaged = pickle.dumps("e").replace(b"\x01e", b"\x01\xff")  # raises UnicodeDecodeError
    for cut in (b"", data[: len(data) // 2], bytes(len(data)), damaged):
        file.write_bytes(cut)
        assert saved.saved(open_pairs.spacing, True) == whole
        assert file.read_bytes() == data


def test_a_saved_result_is_read_and_old_files_go():
    args = (FONT, open_pairs.spacing(True))
    file = saved.place(open_pairs._over_limit, *args)
    file.parent.mkdir()
    file.write_bytes(saved.pickle.dumps("read from the file"))
    assert saved.saved(open_pairs._over_limit, *args) == "read from the file"
    saved.forget_old()
    assert file.exists()
    old = time.time() - (saved.KEPT_DAYS + 1) * 86400
    os.utime(file, (old, old))
    saved.forget_old()
    assert not file.exists()


@pytest.mark.parametrize("focus", [(), ("H", "’"), "all", "meeting"], ids=["changed", "two texts", "all", "meeting"])
def test_the_screen_of_the_alternate_pairs_hides_no_finding(monkeypatch, focus):
    """With the floor raised to 90 units many pairs fail; the screened pairs give every finding that measuring each pair gives."""
    monkeypatch.setattr(feature_pairs, "FLOOR", 90)
    texts = list("AJGIVTYÁÀĴǦÍÏaáälgjtrfvy1470.,’“(⁄H")
    on, off = (FeaturePairs("Black", True, features, texts) for features in ({"cv01": True, "cv03": True, "cv04": True, "ss03": True}, {}))
    on.rules = replace(on.rules, floor=90)
    screened = on.violations(focus), tight_against_default(on, off, focus)
    monkeypatch.setattr(FeaturePairs, "pair_chunks", R.FeaturePairs.pair_chunks)
    every = on.violations(focus), tight_against_default(on, off, focus)
    assert every[0] and every[1]
    assert screened == every
