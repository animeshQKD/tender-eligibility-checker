"""company_profile.py on an invented company (no real company's data)."""
import io
import json

import pytest

import company_profile as P

GOOD = {
    "company": {"Name": "Example Facility Services", "Constitution": "Private Limited",
                "Incorporation date": "2016-07-01", "MSE category": "Small", "MSE valid until": "",
                "Startup recognised (DPIIT)": "No", "Startup recognition date": "",
                "Office states": "Delhi, Tamil Nadu", "Staff count": 120},
    "declarations": {"Blacklisted, banned or debarred": "No", "Insolvency, liquidation or receivership": "No",
                     "Criminal case pending": "No", "From a country sharing a land border with India": "No"},
    "Turnover": [{"Financial year": "2023-24", "Turnover (rupees)": 7500000, "Net worth (rupees)": 2100000},
                 {"Financial year": "2024-25", "Turnover (rupees)": "8,200,000", "Net worth (rupees)": -50000}],
    "Projects": [{"Client": "A central ministry", "Client type": "Central Government",
                  "Description": "housekeeping, 30 posts", "Value (rupees)": 4000000, "Start date": "2022-04-01",
                  "Completion date": "2024-03-31", "Status": "Completed", "Completion certificate": "Yes"},
                 {"Client": "A state hospital", "Client type": "State Government", "Description": "security",
                  "Value (rupees)": 2500000, "Start date": "2024-06-01", "Completion date": "",
                  "Status": "Ongoing", "Completion certificate": "No"}],
    "Certificates": [{"Name": "PSARA licence", "State": "Tamil Nadu", "Valid until": "2028-05-31"},
                     {"Name": "PAN", "State": "", "Valid until": ""}],
}


def test_a_complete_profile_has_no_problem_and_its_values_become_text():
    p = P.from_json(GOOD)
    assert P.check(p) == []
    assert p["company"]["Staff count"] == "120"
    assert p["Turnover"][1]["Turnover (rupees)"] == "8200000"
    assert p["Turnover"][1]["Net worth (rupees)"] == "-50000"


def test_problems_name_the_place_never_the_value():
    bad = json.loads(json.dumps(GOOD))
    bad["company"]["Constitution"] = "Firm"
    bad["company"]["Office states"] = "Delhi, Bombay"
    bad["company"]["Startup recognised (DPIIT)"] = "Yes"
    bad["Turnover"].append({"Financial year": "2024-26", "Turnover (rupees)": "-3"})
    bad["Turnover"].append({"Financial year": "2023-24", "Turnover (rupees)": "1"})
    bad["Projects"][0]["Completion date"] = "2021-01-01"
    bad["Projects"][1]["Status"] = "Completed"
    bad["Certificates"][0]["Valid until"] = "31/05/2028"
    problems = P.check(P.from_json(bad))
    assert problems == [
        "Company, Constitution: is not one of the listed values",
        "Company, Office states: names a state not in the list",
        "Company, Startup recognition date: is empty, but the company is recognised",
        "Turnover, row 5, Financial year: is not a financial year written like 2024-25",
        "Turnover, row 5, Turnover (rupees): is negative",
        "Projects, row 3, Completion date: is before the start date",
        "Projects, row 4, Completion date: is empty, but the status is Completed",
        "Certificates, row 3, Valid until: is not a date written YYYY-MM-DD",
        "Turnover: the financial year 2023-24 is given more than once",
    ]
    assert not any(v in " ".join(problems) for v in ("Firm", "Bombay", "31/05/2028"))


def test_the_workbook_and_the_json_hold_the_same_profile(tmp_path):
    path = tmp_path / "company.xlsx"
    P.to_excel(GOOD, str(path))
    back = P.load(str(path))
    assert back == P.from_json(GOOD)
    with pytest.raises(FileExistsError):
        P.to_excel(GOOD, str(path))
    with open(path, "rb") as f:                         # as the app gets an upload: bytes, no file kept
        assert P.from_excel(io.BytesIO(f.read())) == back


def test_the_empty_template_lists_every_missing_field(tmp_path, capsys):
    path = tmp_path / "template.xlsx"
    assert P.main(["--template", str(path)]) == 0
    assert P.main(["--check", str(path)]) == 1
    out = capsys.readouterr().out
    assert "0 turnover rows, 0 projects rows, 0 certificates rows; 10 problems" in out
    assert "Company, Name: is empty" in out and "Declarations, Criminal case pending: is empty" in out


def test_a_file_that_is_not_a_workbook_is_refused(tmp_path, capsys):
    path = tmp_path / "notes.xlsx"
    path.write_text("not a workbook", encoding="utf-8")
    assert P.main(["--check", str(path)]) == 1
    assert "Not read: the file is not an Excel workbook (.xlsx)." in capsys.readouterr().out


def test_to_json_writes_only_a_profile_without_problems(tmp_path):
    src, out = tmp_path / "c.xlsx", tmp_path / "c.json"
    P.to_excel(GOOD, str(src))
    assert P.main(["--to-json", str(src), str(out)]) == 0
    assert json.load(open(out, encoding="utf-8")) == P.from_json(GOOD)
    assert P.main(["--to-json", str(src), str(out)]) == 1          # not overwritten


def test_dates_are_date_cells_and_amounts_have_separators(tmp_path):
    import datetime
    from openpyxl import load_workbook
    path = tmp_path / "c.xlsx"
    P.to_excel(GOOD, str(path))
    ws = load_workbook(path)["Projects"]
    start, value = ws.cell(3, 5), ws.cell(3, 4)
    assert isinstance(start.value, datetime.datetime) and start.number_format == "yyyy-mm-dd"
    assert value.value == 4000000 and value.number_format == "#,##0"
    assert load_workbook(path)["Lists"].sheet_state == "hidden"
