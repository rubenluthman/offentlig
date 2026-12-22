"""The shared code of the tests stays out of the test files, and the family's name is written once."""
import ast
import re

from conftest import FAMILY, ROOT


def test_shared_code_is_not_in_test_files_and_the_family_is_named_once():
    """No module in `tests/` or `scripts/` imports from a `test_*.py` file, and no file in `tests/` but `conftest.py` writes the family's
    name. `test_sources_stamp.py` may, where it only labels the files of its own temporary tree."""
    imports, names = [], []
    for path in sorted((ROOT / "tests").rglob("*.py")) + sorted((ROOT / "scripts").rglob("*.py")):
        text = path.read_text(encoding="utf-8")
        for node in ast.walk(ast.parse(text)):
            modules = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module or ""] if isinstance(node, ast.ImportFrom) else []
            imports += [f"{path.name}:{node.lineno} {m}" for m in modules if re.match(r"test_", m.split(".")[-1])]
        if path.parent.name == "tests" and path.name != "conftest.py":
            own = f"sources/{FAMILY}/instance_ufos" if path.name == "test_sources_stamp.py" else None
            names += [f"{path.name}:{n}" for n, line in enumerate(text.splitlines(), 1) if FAMILY in line and not (own and own in line)]
    assert imports == [], "imports from a test file"
    assert names == [], "the family's name, outside conftest.py"
