"""The three invented profiles: complete, and every fact profiles/README.md states about them."""
import os

import pytest

import company_profile as P

HERE = os.path.join(os.path.dirname(__file__), "..", "profiles")


def load(name):
    return P.load(os.path.join(HERE, f"company_{name}.json"))


def avg(p, years):
    t = {r["Financial year"]: float(r["Turnover (rupees)"]) for r in p["Turnover"]}
    return sum(t[y] for y in years) / len(years)


LAST3 = ["2023-24", "2024-25", "2025-26"]


@pytest.mark.parametrize("name", "abc")
def test_each_profile_is_complete_and_holds_no_identification_number(name):
    p = load(name)
    assert P.check(p) == []
    assert p["company"]["Name"].startswith(f"Invented Company {name.upper()}")
    text = repr(p)
    assert not any(ch.isdigit() for r in p["Certificates"] for ch in r["Name"].replace("9001:2015", ""))
    assert "GSTIN" not in text and "Udyam number" not in text


def test_company_a():
    a = load("a")
    assert (a["company"]["MSE category"], a["company"]["Startup recognised (DPIIT)"]) == ("Medium", "No")
    assert round(avg(a, LAST3) / 1e7, 2) == 22.76
    assert all(float(r["Net worth (rupees)"]) > 0 for r in a["Turnover"])
    done = [r for r in a["Projects"] if r["Status"] == "Completed"]
    assert (len(a["Projects"]), len(done)) == (7, 6) and all(r["Completion certificate"] == "Yes" for r in done)
    assert max(float(r["Value (rupees)"]) for r in a["Projects"]) == 3.2e7
    assert len(a["company"]["Office states"].split(",")) == 12
    assert {r["State"] for r in a["Certificates"] if r["Name"] == "PSARA licence"} == {"Tamil Nadu", "Delhi", "Kerala"}


def test_company_b():
    b = load("b")
    assert b["company"]["MSE category"] == "Micro"
    assert (b["company"]["Startup recognised (DPIIT)"], b["company"]["Startup recognition date"]) == ("Yes", "2024-11-20")
    assert [(r["Financial year"], r["Turnover (rupees)"]) for r in b["Turnover"]] == [("2024-25", "3800000"),
                                                                                     ("2025-26", "6000000")]
    assert [(r["Status"], r["Value (rupees)"]) for r in b["Projects"]] == [("Completed", "1200000"), ("Ongoing", "1800000")]


def test_company_c_near_misses():
    c = load("c")
    assert c["company"]["MSE category"] == "None"
    assert avg(c, LAST3) == 4.95e6
    assert min(r["Start date"] for r in c["Projects"]) == "2021-06-15"
    assert "2023-03-25" in [r["Completion date"] for r in c["Projects"]]
    done = [float(r["Value (rupees)"]) for r in c["Projects"] if r["Status"] == "Completed"]
    assert len(done) == 5 and sum(v >= 1.5e6 for v in done) == 4 and 1.49e6 in done
    assert [r["Financial year"] for r in c["Turnover"] if float(r["Net worth (rupees)"]) < 0] == ["2024-25"]
    assert "Tamil Nadu" not in c["company"]["Office states"]
    until = {(r["Name"], r["State"]): r["Valid until"] for r in c["Certificates"]}
    assert until[("PSARA licence", "Tamil Nadu")] == "2026-10-31" and until[("ISO 9001:2015", "")] == "2026-11-30"


def test_a_profile_becomes_a_workbook_and_back(tmp_path):
    out = tmp_path / "a.xlsx"
    assert P.main(["--to-excel", os.path.join(HERE, "company_a.json"), str(out)]) == 0
    assert P.load(str(out)) == load("a")
    assert P.main(["--to-excel", os.path.join(HERE, "company_a.json"), str(out)]) == 1
