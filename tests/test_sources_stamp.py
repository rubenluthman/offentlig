"""`scripts/sources_stamp.py check` refuses fonts that a stopped build may have left stale."""
import importlib.util
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("sources_stamp", ROOT / "scripts" / "sources_stamp.py")
sources_stamp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sources_stamp)


@pytest.fixture
def tree(tmp_path, monkeypatch):
    """A temporary checkout with a matching stamp. It has the real .gitignore, so intermediates leave the hash unchanged."""
    for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"):
        monkeypatch.delenv(name, raising=False)
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    shutil.copy(ROOT / ".gitignore", tmp_path)
    (tmp_path / "sources").mkdir()
    (tmp_path / "sources" / "a.designspace").write_text("a")
    monkeypatch.setattr(sources_stamp, "ROOT", tmp_path)
    monkeypatch.setattr(sources_stamp, "STAMP", tmp_path / "build" / "sources-stamp")
    sources_stamp.main(["sources_stamp.py", "write"])
    return tmp_path


def check():
    return sources_stamp.main(["sources_stamp.py", "check"])


def test_check_passes_on_a_clean_tree(tree):
    assert check() == 0


@pytest.mark.parametrize(
    "name, made",
    [
        ("sources/OffentligSans/instance_ufos", "sources/OffentligSans/instance_ufos/a.ufo/metainfo.plist"),
        ("sources/Second/instance_ufos", "sources/Second/instance_ufos/a.ufo/metainfo.plist"),
        ("sources/build.ninja", "sources/build.ninja"),
        ("sources/.ninja_log", "sources/.ninja_log"),
    ],
)
def test_check_fails_on_a_leftover(tree, capsys, name, made):
    before = sources_stamp.sources_hash()
    path = tree / made
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("left over")
    assert sources_stamp.sources_hash() == before, "the failure must come from the leftover, not from a changed hash"
    assert check() == 1
    message = capsys.readouterr().err
    assert name in message
    assert "make build" in message


def test_clean_deletes_each_leftover_and_nothing_else(tree):
    made = ["sources/OffentligSans/instance_ufos/a.ufo/metainfo.plist", "sources/build.ninja", "sources/.ninja_log"]
    for name in made:
        (tree / name).parent.mkdir(parents=True, exist_ok=True)
        (tree / name).write_text("left over")
    assert check() == 1
    assert sources_stamp.main(["sources_stamp.py", "clean"]) == 0
    assert not any((tree / name).exists() for name in made)
    assert (tree / "sources" / "a.designspace").is_file()
    assert check() == 0


def test_a_profile_changes_no_hash(tree):
    before = sources_stamp.sources_hash()
    (tree / "sources" / "Fam").mkdir()
    (tree / "sources" / "Fam" / "profile.toml").write_text("[offers]\n")
    (tree / "sources" / "Fam" / "kerning.toml").write_text("[values]\n")  # the numbers of the kerning fit
    assert sources_stamp.sources_hash() == before
    (tree / "sources" / "Fam" / "Fam.designspace").write_text("x")
    assert sources_stamp.sources_hash() != before


def test_the_stamp_of_a_deletion_holds_when_it_is_staged(tree):
    subprocess.run(["git", "-C", str(tree), "add", "sources"], check=True)
    assert check() == 0
    (tree / "sources" / "a.designspace").unlink()
    assert check() == 1  # the fonts were built with the file
    sources_stamp.main(["sources_stamp.py", "write"])
    subprocess.run(["git", "-C", str(tree), "add", "sources/a.designspace"], check=True)
    assert check() == 0
