"""score.py: answers found, rows that find one, repeats; with --held-out, numbers only and the frozen file only."""
import json

import openpyxl

import answers as A
import score as S

BID = "GEM/2026/B/1000001"


def _answers(tmp_path):
    root = tmp_path / "documents"
    root.mkdir()
    path = root / "answers.xlsx"
    A.make_template(str(path), [BID])
    wb = openpyxl.load_workbook(path)
    ws = wb[A.SHEET]
    for r in [[BID, 1, "turnover", "Minimum Average Annual Turnover of the bidder (For 3 Years): 50 Lakh (s)", "b.pdf",
               1, "", 50, "lakh", "", "Yes", "Yes", "Yes", "", ""],
              [BID, 2, "registration or licence", "Valid PSARA licence for operating in Tamil Nadu, secret words",
               "atc.pdf", 2, "3.1", "", "", "", "Not stated", "Not stated", "Yes", "", ""],
              [BID, 3, "declaration", "Our firm has not been blacklisted by any Ministry or PSU", "atc.pdf", 10, "",
               "", "", "", "Not stated", "Not stated", "Yes", "", ""]]:
        ws.append(r)
    wb.save(path)
    return root, path


def _rows(tmp_path, rows):
    p = tmp_path / "rows.json"
    p.write_text(json.dumps({"model": True, "rows": {BID: rows}}), encoding="utf-8")
    return p


def R(kind, words, thr="", unit="", mse="Not stated", su="Not stated"):
    return {"Kind": kind, "Requirement as written": words, "Threshold": thr, "Unit": unit, "Relaxed for MSE": mse,
            "Relaxed for startup": su, "How decided": "x"}


ROWS = [R("turnover", "Minimum Average Annual Turnover of the bidder (For 3 Years): 50 Lakh (s)", "50", "lakh",
          "Yes", "No"),
        R("registration or licence", "shall possess a valid PSARA licence for operating in Tamil Nadu"),
        R("registration or licence", "Valid PSARA Licence for Tamil Nadu"),                    # a copy: a repeat
        R("declaration", "will not charge any money from the employees"),                        # not an answer
        R("other", "not been blacklisted by any Ministry or PSU")]                              # the wrong kind


def test_recall_precision_repeats_and_agreement(tmp_path, capsys):
    root, path = _answers(tmp_path)
    assert S.main([str(path), str(_rows(tmp_path, ROWS))]) == 0
    out = capsys.readouterr().out
    assert f"{BID}: recall 2/3 (67 %), precision 3/5 (60 %), repeats 1, found with another kind 1" in out
    assert "missed   3. declaration | Our firm has not been blacklisted" in out
    assert "no match . declaration | will not charge any money" in out
    assert "threshold 1/1 (100 %), unit 1/1 (100 %), Relaxed for MSE 2/2 (100 %), Relaxed for startup 1/2 (50 %)" \
        in out


def test_held_out_scoring_prints_numbers_only_and_needs_the_frozen_file(tmp_path, capsys):
    root, path = _answers(tmp_path)
    rows = _rows(tmp_path, ROWS)
    assert S.main(["--held-out", str(path), str(rows)]) == 1                   # not frozen
    assert "not frozen" in capsys.readouterr().out
    assert A.main(["--freeze", str(path)]) == 0
    capsys.readouterr()
    assert S.main(["--held-out", str(path), str(rows)]) == 0
    out = capsys.readouterr().out
    assert "recall 2/3" in out and "secret" not in out and "blacklisted" not in out and "missed" not in out
    wb = openpyxl.load_workbook(path)
    wb[A.SHEET].cell(3, 15, "changed")
    wb.save(path)
    assert S.main(["--held-out", str(path), str(rows)]) == 1                   # not the frozen file any more
    assert "not the frozen one" in capsys.readouterr().out


def test_a_short_row_whose_words_are_all_in_the_answer_finds_it():
    a = {"Kind": "registration or licence", "Requirement as written": "b. Valid PAN card."}
    assert S.links(a, {"Kind": "registration or licence", "Requirement as written": "PAN Card"}) > 0
    assert S.links(a, {"Kind": "registration or licence", "Requirement as written": "GST Card"}) == 0


def test_percentages_round_half_up():
    assert S._pct(5, 8) == "5/8 (63 %)" and S._pct(14, 16) == "14/16 (88 %)" and S._pct(0, 0) == "-"
