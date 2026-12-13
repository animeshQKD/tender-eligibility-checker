"""measure.py: refuses unless both answer files are frozen, measures once, and scores verdicts and summaries."""
import json

import answers
import measure as M


def _ans(no, kind, text):
    return {"Bid number": "GEM/2026/B/1", "No.": str(no), "Kind": kind, "Requirement as written": text,
            "Threshold": "", "Unit": "", "Relaxed for MSE": "No", "Relaxed for startup": "No"}


def _row(kind, text):
    return {"Kind": kind, "Requirement as written": text, "Threshold": "", "Unit": "", "Relaxed for MSE": "No",
            "Relaxed for startup": "No"}


ANS = {"GEM/2026/B/1": [_ans(1, "turnover", "Minimum average annual turnover 50 lakh"),
                        _ans(2, "registration or licence", "Valid PSARA licence for the state"),
                        _ans(3, "declaration", "Not blacklisted by any government department")]}
ROWS = {"GEM/2026/B/1": [_row("turnover", "Minimum Average Annual Turnover of the bidder: 50 Lakh"),
                         _row("registration or licence", "valid PSARA licence issued for the state"),
                         _row("other", "Audited balance sheets")]}          # answer 3 is not found


def test_verdicts_false_met_and_summaries_are_counted():
    truth = {("GEM/2026/B/1", "1", "A"): "Met", ("GEM/2026/B/1", "2", "A"): "Met", ("GEM/2026/B/1", "3", "A"): "Met",
             ("GEM/2026/B/1", "1", "C"): "Not met", ("GEM/2026/B/1", "2", "C"): "Not met",
             ("GEM/2026/B/1", "3", "C"): "Not met"}
    checker = {"GEM/2026/B/1": {"A": {"verdicts": ["Met", "Unclear", "Unclear"], "summary": "Bid only after checking"},
                                "C": {"verdicts": ["Not met", "Met", "Met"], "summary": "No-bid"}}}
    text = "\n".join(M.score_all(ANS, truth, ROWS, checker))
    assert "ALL: recall 2/3 (67 %), precision 2/3 (67 %)" in text
    assert "Company A: right 1/2 (50 %); false Met 0 (right verdict Not met 0, Unclear 0, Declare 0); answers not " \
           "found 1, of which Not met 0" in text
    assert "Company C: right 1/2 (50 %); false Met 1 (right verdict Not met 1, Unclear 0, Declare 0); answers not " \
           "found 1, of which Not met 1" in text
    assert "ALL: right 2/4 (50 %); false Met 1" in text
    assert "right 1/2 (50 %); false Bid 0" in text                 # A's right summary is Bid; C's is No-bid
    assert "Bid: Bid 0, Bid, after signing declarations 0, Bid only after checking 1, No-bid 0" in text


def test_false_bid_and_the_short_summary():
    truth = {("GEM/2026/B/1", str(n), "B"): v for n, v in ((1, "Met"), (2, "Not met"), (3, "Declare"))}
    checker = {"GEM/2026/B/1": {"B": {"verdicts": ["Met", "Met", "Declare"],
                                      "summary": M.short("Bid, after signing 1 declaration")}}}
    assert "false Bid 1" in "\n".join(M.score_all(ANS, truth, ROWS, checker))
    assert M.short("Bid, after signing 3 declarations") == "Bid, after signing declarations"


def test_nothing_runs_unless_both_are_frozen_and_it_runs_once(tmp_path, capsys):
    root = tmp_path / "documents"
    root.mkdir()
    assert M.main(["--root", str(root), "--score"]) == 1
    assert "no answers_frozen.json" in capsys.readouterr().out
    for name, rec in (("answers_held_out.xlsx", "answers_frozen.json"), ("verdicts_held_out.xlsx", "verdicts_frozen.json")):
        (root / name).write_bytes(b"frozen")
        (root / rec).write_text(json.dumps({"sha256": answers.sha256(root / name)}), encoding="utf-8")
    assert M.frozen(str(root)) == ""
    (root / "verdicts_held_out.xlsx").write_bytes(b"changed")
    assert "verdicts_held_out.xlsx is not the frozen file" in M.frozen(str(root))
    (root / "verdicts_held_out.xlsx").write_bytes(b"frozen")
    (root / M.ROWS_JSON).write_text("{}", encoding="utf-8")
    assert M.main(["--root", str(root), "--run"]) == 1
    assert "measured already; not run again" in capsys.readouterr().out
