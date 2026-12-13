"""verdicts.py: the held-out verdict form, its check (counts and row numbers only) and its freezing."""
import json

import openpyxl

import answers as A
import verdicts as V

HELD = ["GEM/2026/B/1000001", "GEM/2026/B/2000002"]
SECRET = "secret words of a requirement"
ROWS = [["GEM/2026/B/1000001", 1, "turnover", SECRET, "bid.pdf", 2, "", 150, "lakh", "", "Yes", "Yes", "Yes", "", ""],
        ["GEM/2026/B/1000001", 2, "EMD", "EMD Amount: 100000", "bid.pdf", 3, "", "", "", "", "No", "No", "Yes", "", ""],
        ["GEM/2026/B/2000002", 1, "other", "No eligibility criterion", "bid.pdf", 1, "", "", "", "",
         "Not stated", "Not stated", "No", "", ""]]


def _frozen_answers(tmp_path):
    root = tmp_path / "documents"
    root.mkdir()
    (root / "sets.json").write_text(json.dumps({"development": [], "held_out": HELD}), encoding="utf-8")
    path = root / "answers_held_out.xlsx"
    assert A.main(["--template", str(path)]) == 0
    wb = openpyxl.load_workbook(path)
    for r in ROWS:
        wb[A.SHEET].append(r)
    wb.save(path)
    assert A.main(["--freeze", str(path)]) == 0
    return root


def _fill(path, verdict="Met", why="the clause's words and the profile's fact", skip=None):
    wb = openpyxl.load_workbook(path)
    ws = wb[V.SHEET]
    for n in range(3, ws.max_row + 1):
        if n != skip:
            ws.cell(n, 8, verdict)
            ws.cell(n, 9, why)
    wb.save(path)


def test_the_form_copies_each_frozen_answer_for_each_company(tmp_path, capsys):
    root = _frozen_answers(tmp_path)
    form = root / "verdicts_held_out.xlsx"
    assert V.main(["--form", str(form)]) == 0
    assert "9 rows to fill (3 frozen answers x 3 companies)" in capsys.readouterr().out
    ws = openpyxl.load_workbook(form)[V.SHEET]
    assert [c.value for c in ws[1]] == [t for t, *_ in V.COLUMNS]
    assert [ws.cell(n, 7).value for n in range(3, 12)] == ["A"] * 3 + ["B"] * 3 + ["C"] * 3
    assert ws.cell(3, 2).value == "1" and ws.cell(11, 1).value == "GEM/2026/B/2000002"
    assert V.main(["--form", str(form)]) == 1                  # never overwritten


def test_the_form_needs_the_frozen_answers(tmp_path, capsys):
    root = _frozen_answers(tmp_path)
    wb = openpyxl.load_workbook(root / "answers_held_out.xlsx")
    wb[A.SHEET].cell(3, 4, "changed")
    wb.save(root / "answers_held_out.xlsx")
    assert V.main(["--form", str(root / "verdicts_held_out.xlsx")]) == 1
    assert "not the frozen one" in capsys.readouterr().out


def test_check_names_rows_and_never_their_text(tmp_path, capsys):
    root = _frozen_answers(tmp_path)
    form = root / "verdicts_held_out.xlsx"
    V.main(["--form", str(form)])
    _fill(form, skip=4)
    wb = openpyxl.load_workbook(form)
    wb[V.SHEET].cell(5, 4, "edited requirement")
    wb[V.SHEET].cell(6, 8, "Probably")
    wb.save(form)
    capsys.readouterr()
    assert V.main(["--check", str(form)]) == 1
    out = capsys.readouterr().out
    assert "row 4: 'Verdict' is empty" in out and "row 4: 'Why' is empty" in out
    assert "row 5: 'Requirement as written' differs from the frozen answers" in out
    assert "row 6: 'Verdict' is not one of the list" in out
    assert SECRET not in out and "edited requirement" not in out and "Probably" not in out


def test_a_complete_form_is_frozen_once(tmp_path, capsys):
    root = _frozen_answers(tmp_path)
    form = root / "verdicts_held_out.xlsx"
    V.main(["--form", str(form)])
    _fill(form)
    assert V.main(["--check", str(form)]) == 0
    assert "Company A: Met 3, Not met 0, Unclear 0, Declare 0" in capsys.readouterr().out
    assert V.main(["--freeze", str(form)]) == 0
    rec = json.load(open(root / "verdicts_frozen.json", encoding="utf-8"))
    assert rec["sha256"] == A.sha256(form) and rec["counts"]["C"]["Met"] == 3
    assert V.main(["--freeze", str(form)]) == 1


def test_the_summary_follows_the_checkers_rule():
    assert V.summary(["Met", "Not met", "Unclear"]) == "No-bid"
    assert V.summary(["Met", "Declare", "Unclear"]) == "Bid only after checking"
    assert V.summary(["Met", "Declare"]) == "Bid, after signing declarations"
    assert V.summary(["Met"]) == "Bid"
