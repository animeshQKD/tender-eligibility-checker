"""deploy_space.py: what goes to the Space (a whitelist that holds every module the app imports, and nothing
from documents/), the key scan, the secrets and the Space card."""
import ast
import os
import sys

import deploy_space as D

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _imports(module):
    tree = ast.parse(open(os.path.join(ROOT, module + ".py"), encoding="utf-8").read())
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            yield from (a.name.split(".")[0] for a in n.names)
        elif isinstance(n, ast.ImportFrom) and n.module and not n.level:
            yield n.module.split(".")[0]


def test_every_module_the_app_imports_is_uploaded():
    local = {f[:-3] for f in os.listdir(ROOT) if f.endswith(".py")}
    seen, todo = set(), ["app"]
    while todo:
        m = todo.pop()
        if m not in seen:
            seen.add(m)
            todo += [x for x in _imports(m) if x in local]
    assert {m + ".py" for m in seen} <= set(D.APP_FILES)
    assert not any(f.startswith(("documents", "tests")) or "held_out" in f or f.endswith(".xlsx")
                   for f in D.APP_FILES + D.DATA_FILES)


def test_the_staged_folder_holds_only_the_whitelist(tmp_path, monkeypatch):
    monkeypatch.chdir(ROOT)
    files = D.stage(str(tmp_path), "Bid or No-Bid: Tender Eligibility Checker", {"HF_TOKEN": "x"})
    assert set(files) == set(D.APP_FILES + D.DATA_FILES) | {"README.md", "requirements.txt"}
    assert D.find_keys([str(tmp_path / f) for f in files]) == []
    card = (tmp_path / "README.md").read_text(encoding="utf-8")
    meta = D.card_yaml(card)                                     # parsed as YAML, as the Hub does
    assert meta["title"] == "Bid or No-Bid: Tender Eligibility Checker" and meta["app_file"] == "app.py"
    assert meta["short_description"] == D.SHORT_DESCRIPTION and meta["license"] == "agpl-3.0"
    assert meta["models"] == ["deepseek-ai/DeepSeek-V4-Flash-0731", "openai/gpt-oss-120b"]
    assert f'python_version: "{sys.version_info.major}.{sys.version_info.minor}"' in card
    assert "found 115 of the 176 criteria (65 %)" in card and "269 of 345" in card and "29 of the 36" in card
    assert "https://animeshqkd-tender-eligibility-checker.hf.space/gradio_api/mcp/" in card and "`check_bid` (listed as\n`tender_eligibility_checker_check_bid`)" in card
    assert "Groq" not in card and "GitHub" not in card    # no GROQ_API_KEY and no --github given
    assert "The README on GitHub (linked below)" in D.readme("T", {}, "https://github.com/a/b")
    assert "Groq's free tier" in D.readme("T", {"GROQ_API_KEY": "x"})
    assert len(D.SHORT_DESCRIPTION) <= 60


def test_keys_are_found_and_paid_keys_never_sent(tmp_path):
    p = tmp_path / "x.py"
    p.write_text("token = 'hf_" + "a" * 34 + "'\nurl = 'https://github.com/a/ask-quantum-physics-papers'\n")
    assert D.find_keys([str(p)]) == [str(p)]
    q = tmp_path / "y.py"
    q.write_text("url = 'https://github.com/a/ask-quantum-physics-papers-and-more'\n")
    assert D.find_keys([str(q)]) == []
    secrets, variables = D.settings({"HF_TOKEN": "h", "OPENAI_API_KEY": "o", "GOOGLE_API_KEY": "g"})
    assert secrets == {"HF_TOKEN": "h"} and variables["DAILY_HF_CALLS"] == "150"


def test_a_card_the_hub_would_refuse_stops_before_upload():
    import pytest
    with pytest.raises(ValueError, match="not valid"):
        D.card_yaml("---\ntitle: Bid or No-Bid: Tender Eligibility Checker\nsdk: gradio\n---\n# x\n")
