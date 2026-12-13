"""Every .py file of the project compiles with no warning (an invalid escape such as '\\G' in a
docstring warns only when Python first compiles the file, so a test run can miss it)."""
import pathlib
import warnings

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
FILES = sorted(p for p in ROOT.rglob("*.py") if ".git" not in p.parts and "__pycache__" not in p.parts)


@pytest.mark.parametrize("path", FILES, ids=lambda p: str(p.relative_to(ROOT)))
def test_compiles_without_warnings(path):
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        compile(path.read_text(encoding="utf-8"), str(path), "exec")
