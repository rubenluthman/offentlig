"""`scripts/test_stamp.py check` compares the files on disk, whatever is staged, so a green run counts until a file changes."""
import importlib.util
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("test_stamp", ROOT / "scripts" / "test_stamp.py")
stamp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stamp)


def git(tree, *arguments):
    identity = ["-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "core.hooksPath=/dev/null", "-c", "commit.gpgsign=false"]
    subprocess.run(["git", "-C", str(tree), *identity, *arguments], check=True, capture_output=True)


@pytest.fixture
def tree(tmp_path, monkeypatch):
    """A temporary checkout with two committed test files and one built font."""
    for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"):
        monkeypatch.delenv(name, raising=False)
    for name in ("tests/a.py", "tests/b.py", "fonts/A.ttf"):
        path = tmp_path / name
        path.parent.mkdir(exist_ok=True)
        path.write_text(name)
    git(tmp_path, "init", "-q")
    git(tmp_path, "add", "tests")
    git(tmp_path, "commit", "-qm", "start")
    monkeypatch.setattr(stamp, "ROOT", tmp_path)
    monkeypatch.setattr(stamp, "STAMP", tmp_path / "build" / "test-stamp")
    return tmp_path


def run(command):
    return stamp.main(["test_stamp.py", command])


def test_the_stamp_of_a_deletion_holds_when_it_is_staged_and_committed(tree):
    (tree / "tests/b.py").unlink()
    run("write")
    assert run("check") == 0
    git(tree, "add", "tests/b.py")
    assert run("check") == 0
    git(tree, "commit", "-qm", "delete")
    assert run("check") == 0


@pytest.mark.parametrize("name", ["tests/a.py", "fonts/A.ttf"])
def test_a_changed_or_deleted_file_breaks_the_stamp(tree, name):
    run("write")
    assert run("check") == 0
    (tree / name).write_text("changed")
    assert run("check") == 1
    (tree / name).unlink()
    assert run("check") == 1


def test_a_new_file_breaks_the_stamp(tree):
    run("write")
    (tree / "tests/c.py").write_text("new")
    assert run("check") == 1
