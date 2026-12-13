"""answers.py: the held-out answer form, its check (counts and row numbers only) and its freezing."""
import json

import openpyxl
import pytest

import answers as A

HELD = ["GEM/2026/B/1000001", "GEM/2026/B/2000002"]
SECRET = "average annual turnover of three years secret words"


def _setup(tmp_path):
    root = tmp_path / "documents"
    root.mkdir()
    (root / "sets.json").write_text(json.dumps({"development": [], "held_out": HELD}), encoding="utf-8")
    path = root / "answers_held_out.xlsx"
    assert A.main(["--template", str(path)]) == 0
    return root, path


def _fill(path, rows):
    wb = openpyxl.load_workbook(path)
    ws = wb[A.SHEET]
    for r in rows:
        ws.append(r)
    wb.save(path)


GOOD = [["GEM/2026/B/1000001", 1, "turnover", SECRET, "bid.pdf", 2, "Minimum Average Annual Turnover", 150,
         "lakh", "last 3 financial years", "Yes", "Yes", "Yes", "CA certificate", ""],
        ["GEM/2026/B/2000002", 1, "other", "No eligibility criterion", "bid.pdf", 1, "", "", "", "",
         "Not stated", "Not stated", "No", "", ""]]


def test_the_template_has_the_form_and_the_held_out_bids(tmp_path):
    root, path = _setup(tmp_path)
    wb = openpyxl.load_workbook(path)
    assert wb.sheetnames == ["Read me", "Criteria", "Bids", "Lists"]
    assert wb["Criteria"].cell(1, 3).value == "Kind *"
    assert [r[0].value for r in wb["Bids"].iter_rows(min_row=2)] == HELD
    assert A.main(["--template", str(path)]) == 1            # never overwritten


def test_a_complete_form_passes_and_no_row_text_is_printed(tmp_path, capsys):
    root, path = _setup(tmp_path)
    _fill(path, GOOD)
    assert A.main(["--check", str(path)]) == 0
    out = capsys.readouterr().out
    assert "2 rows" in out and "No problem found." in out and "secret" not in out


def test_problems_are_named_by_row_and_column_only(tmp_path, capsys):
    root, path = _setup(tmp_path)
    bad = [["GEM/2026/B/1000001", 1, "turnover (avg)", SECRET, "bid.pdf", "two", "", "150 lakh", "", "",
            "Yes", "", "Yes", "", ""],
           ["GEM/2026/B/9999999", 1, "EMD", SECRET, "x.pdf", 3, "", "", "", "", "No", "No", "Yes", "", ""]]
    _fill(path, bad)
    assert A.main(["--check", str(path)]) == 1
    out = capsys.readouterr().out
    for p in ["row 3: 'Kind' is not one of the listed values", "row 3: 'Page' is not a number",
              "row 3: 'Threshold' is not a number", "row 3: 'Relaxed for startup' is empty",
              "row 4: the bid is not a held-out bid", "GEM/2026/B/2000002: no row"]:
        assert p in out
    assert "secret" not in out


def test_freezing_records_the_sha256_once(tmp_path, capsys):
    root, path = _setup(tmp_path)
    _fill(path, GOOD)
    assert A.main(["--freeze", str(path)]) == 0
    rec = json.loads((root / "answers_frozen.json").read_text(encoding="utf-8"))
    assert rec["sha256"] == A.sha256(path) and rec["rows_per_bid"] == {HELD[0]: 1, HELD[1]: 1}
    assert A.main(["--freeze", str(path)]) == 1              # frozen once only


def test_a_form_with_problems_is_not_frozen(tmp_path):
    root, path = _setup(tmp_path)
    _fill(path, GOOD[:1])
    assert A.main(["--freeze", str(path)]) == 1
    assert not (root / "answers_frozen.json").exists()
