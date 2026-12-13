"""matrix.py: the matrix, its summary and its workbook, on invented rows and the invented profiles."""
import datetime
import os

import pytest

import company_profile as P
import matrix as X

HERE = os.path.join(os.path.dirname(__file__), "..", "profiles")
A, C = (P.load(os.path.join(HERE, f"company_{n}.json")) for n in "ac")
DT = datetime.datetime


def facts():
    return {"bid_number": "GEM/2026/B/1234567", "dated": {"value": datetime.date(2026, 12, 1), "where": "bid.pdf, p1"},
            "bid_end": {"value": DT(2027, 1, 4, 15), "where": "bid.pdf, p1, Bid End Date/Time"},
            "bid_opening": {"value": DT(2027, 1, 5, 15), "where": "bid.pdf, p1, Bid Opening Date/Time"},
            "estimated_value": {"value": None, "where": "not on the bid form"},
            "service": {"value": "Security Manpower Service", "where": "bid.pdf, p1"}, "amended": []}


def row(kind, req, **k):
    r = {"Kind": kind, "Requirement as written": req, "Threshold": "", "Unit": "", "Period": "", "File": "bid.pdf",
         "Page": "1", "Clause or field": "", "Relaxed for MSE": "Not stated", "Relaxed for startup": "Not stated",
         "Notes": "", "Documents asked": ""}
    r.update(k)
    return r


ROWS = [row("turnover", "Minimum Average Annual Turnover of the bidder (For 3 Years): 50 Lakh (s)", Threshold="50",
            Unit="lakh", Period="the last three years, ending on 31st March of the previous financial year"),
        row("registration or licence", "Valid PAN card."),
        row("declaration", "I/We are not related to any officer of the buyer."),
        row("solvency", "Bank solvency certificate of 20 lakh", Threshold="20", Unit="lakh")]


def test_the_matrix_and_the_summary():
    mx = X.build(ROWS, A, facts())
    assert [r["Verdict"] for r in mx] == ["Met", "Met", "Declare", "Unclear"]
    assert mx[3]["How decided"] == "not checked" and mx[3]["Threshold (computed)"] == "20 lakh"
    assert mx[0]["Clause and page"] == "bid.pdf, p1"
    s = X.summary(mx)
    assert s["Verdict"] == "Bid only after checking"
    assert s["Why"] == "1 criterion to check (row 4); 1 declaration to sign (row 3)"
    assert X.summary(mx[:3])["Verdict"] == "Bid, after signing 1 declaration"
    assert X.summary(mx[:2]) == {"Verdict": "Bid", "Why": "every criterion met",
                                 "Counts": {"Met": 2, "Not met": 0, "Unclear": 0, "Declare": 0}}
    c = X.summary(X.build(ROWS, C, facts()))
    assert c["Verdict"] == "No-bid" and c["Why"].startswith("1 criterion not met (row 1); 1 criterion to check")


def test_the_workbook_has_the_five_sheets(tmp_path):
    from openpyxl import load_workbook
    mx = X.build(ROWS, A, facts())
    out = tmp_path / "m.xlsx"
    X.write_excel(str(out), mx, X.summary(mx), facts(), A["company"]["Name"], [("bid.pdf", "ab" * 32)])
    wb = load_workbook(out)
    assert wb.sheetnames == ["Summary", "Matrix", "Documents checklist", "Key dates", "Sources"]
    assert [c.value for c in wb["Matrix"][1]] == X.COLUMNS
    assert wb["Matrix"].cell(4, 8).value == "Declare" and wb["Summary"].cell(4, 2).value == "Bid only after checking"
    assert wb["Key dates"].cell(3, 2).value == "2027-01-04 15:00"
    with pytest.raises(FileExistsError):
        X.write_excel(str(out), mx, X.summary(mx), facts(), "x", [])


def test_a_row_is_tall_enough_for_its_longest_cell():
    assert X.row_height(["short", "x" * 320], [60, 40]) == 15 * 10 + 3     # 32 characters a line: 10 lines
    assert X.row_height(["x" * 10000], [10]) == 409
