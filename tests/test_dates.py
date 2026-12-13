"""The date tools for tenders (dates.py) and the dates read from a text."""
import datetime

import pytest

import dates

ON = datetime.date(2026, 12, 4)


# ---------------- financial years ("the last three years, ending on 31st March of the previous financial year")

@pytest.mark.parametrize("on, count, years, first, last", [
    ("2026-12-04", 3, ["2023-24", "2024-25", "2025-26"], "1 April 2023", "31 March 2026"),
    ("2026-04-01", 3, ["2023-24", "2024-25", "2025-26"], "1 April 2023", "31 March 2026"),   # first day of FY
    ("2026-03-31", 3, ["2022-23", "2023-24", "2024-25"], "1 April 2022", "31 March 2025"),   # last day of FY
    ("2026-01-15", 1, ["2024-25"], "1 April 2024", "31 March 2025"),
    ("15/06/2026", 5, ["2021-22", "2022-23", "2023-24", "2024-25", "2025-26"], "1 April 2021", "31 March 2026"),
    ("2000-05-01", 1, ["1999-00"], "1 April 1999", "31 March 2000"),                         # 2000 -> "00"
])
def test_financial_years(on, count, years, first, last):
    r = dates.financial_years(on, count)
    assert (r["years"], r["from"], r["to"]) == (years, first, last)


def test_financial_years_working():
    assert dates.financial_years("2026-12-04", 3)["working"] == (
        "4 December 2026 is in financial year 2026-27; the 3 financial years before it, ending on "
        "31 March 2026: 2023-24, 2024-25, 2025-26 (1 April 2023 to 31 March 2026)")
    assert "the 1 financial year before it" in dates.financial_years("2026-12-04", 1)["working"]


def test_financial_year_of():
    assert dates.financial_year_of(datetime.date(2026, 3, 31)) == 2025
    assert dates.financial_year_of(datetime.date(2026, 4, 1)) == 2026
    assert dates.fy_label(2025) == "2025-26" and dates.fy_label(2099) == "2099-00"


@pytest.mark.parametrize("on, count, says", [
    ("March 2026", 3, "one date"), ("2026-12-04", 0, "1 or more"), ("2026-12-04", 2.5, "whole number"),
    ("2026-12-04", "three", "whole number"), ("2026-12-04", 26, "more than 25"),
])
def test_financial_years_refuses(on, count, says):
    r = dates.financial_years(on, count)
    assert set(r) == {"error"} and says in r["error"]


# ---------------- windows of years ("completed during the last 7 years ending ...")

@pytest.mark.parametrize("end, kw, first, last", [
    ("2026-11-30", {"years": 7}, "1 December 2019", "30 November 2026"),
    ("2026-03-31", {"years": 3}, "1 April 2023", "31 March 2026"),
    ("2024-02-29", {"years": 1}, "1 March 2023", "29 February 2024"),     # a leap day as the end
    ("2025-02-28", {"years": 1}, "1 March 2024", "28 February 2025"),     # 29 February 2024 is inside
    ("2026-01-30", {"months": 1}, "31 December 2025", "30 January 2026"),
    ("2026-03-30", {"months": 1}, "1 March 2026", "30 March 2026"),       # no "31 February": never longer
    ("2026-03-31", {"months": 12}, "1 April 2025", "31 March 2026"),
    ("30.11.2026", {"years": "7"}, "1 December 2019", "30 November 2026"),   # day first; a number as text
])
def test_window_back(end, kw, first, last):
    r = dates.window_back(end, **kw)
    assert (r["from"], r["to"]) == (first, last)


def test_window_back_working():
    assert dates.window_back("2026-11-30", years=7)["working"] == (
        "the 7 years ending on 30 November 2026 run from 1 December 2019 to 30 November 2026, both days included")
    assert dates.window_back("2026-03-31", years=1)["working"].startswith("the 1 year ending on 31 March 2026 runs")


@pytest.mark.parametrize("kw, says", [
    ({"end": "2026-11-30"}, "one unit only"), ({"end": "2026-11-30", "years": 7, "months": 3}, "one unit only"),
    ({"end": "November 2026", "years": 7}, "one date"), ({"end": "2026-11-30", "years": -1}, "0 or more"),
    ({"end": "2026-11-30", "years": 30}, "more than 25"),
])
def test_window_back_refuses(kw, says):
    r = dates.window_back(**kw)
    assert set(r) == {"error"} and says in r["error"]


@pytest.mark.parametrize("on, end", [
    ("2026-12-04", "30 November 2026"), ("2026-03-15", "28 February 2026"), ("2024-03-01", "29 February 2024"),
    ("2026-01-31", "31 December 2025"),
])
def test_end_of_previous_month(on, end):
    assert dates.end_of_previous_month(on)["date"] == end


def test_a_project_in_the_window():
    w = dates.window_back(dates.end_of_previous_month("2026-12-04")["iso"], years=7)
    assert dates.within("2019-12-01", w["from_iso"], w["to_iso"])["inside"] is True       # first day
    assert dates.within("2019-11-30", w["from_iso"], w["to_iso"])["inside"] is False      # one day early
    assert dates.within("2026-11-30", w["from_iso"], w["to_iso"])["inside"] is True       # last day
    assert dates.within("2026-12-01", w["from_iso"], w["to_iso"])["working"] == (
        "1 December 2026 is outside 1 December 2019 to 30 November 2026")
    assert "start must not be after end" in dates.within("2026-01-01", "2026-02-01", "2026-01-01")["error"]


# ---------------- bid validity and deadlines

@pytest.mark.parametrize("start, n, date", [
    ("2026-12-20", 90, "20 March 2027"), ("2026-12-20", 0, "20 December 2026"), ("2027-12-31", 60, "29 February 2028"),
    ("2026-02-28", 1, "1 March 2026"), ("25-04-2025", 180, "22 October 2025"),
])
def test_days_after(start, n, date):
    assert dates.days_after(start, n)["date"] == date


def test_days_after_working():
    assert dates.days_after("2026-12-20", 90)["working"] == (
        "90 days after 20 December 2026 (the day after it as day 1) is 20 March 2027")
    assert "whole number" in dates.days_after("2026-12-20", "ninety")["error"]


def test_days_left():
    r = dates.days_left("2026-12-20", today=ON)
    assert (r["days"], r["passed"], r["on"]) == (16, False, "4 December 2026")
    assert r["working"] == "16 days from 4 December 2026 to 20 December 2026"
    assert dates.days_left("2026-12-05", on="2026-12-04")["working"] == "1 day from 4 December 2026 to 5 December 2026"
    assert dates.days_left("2026-12-04", today=ON)["working"] == "the deadline 4 December 2026 is today (4 December 2026)"
    r = dates.days_left("2026-12-03", today=ON)
    assert (r["days"], r["passed"]) == (-1, True)
    assert r["working"] == "the deadline 3 December 2026 passed 1 day before 4 December 2026"
    assert "one date" in dates.days_left("soon", today=ON)["error"]


# ---------------- dates in a text (project 4's test, and GeM's "14-Mar-2026")

def test_dates_in_a_text():
    text = ("From 1st March 2025 to February 28, 2027; 01/03/2025, 2027-02-28 and 3 March, 2025. "
            "Not dates: March 2025, 24/36 months, Rs. 5.000, clause 4.1.1, 31/02/2025.")
    assert [(d.text, d.value.isoformat()) for d in dates.find_dates(text)] == [
        ("1st March 2025", "2025-03-01"), ("February 28, 2027", "2027-02-28"), ("01/03/2025", "2025-03-01"),
        ("2027-02-28", "2027-02-28"), ("3 March, 2025", "2025-03-03")]
    assert dates.parse_date(" 1 March 2025 ") == datetime.date(2025, 3, 1)
    assert dates.parse_date("01.03.2025") == datetime.date(2025, 3, 1)
    assert dates.parse_date("1 March 2025 and 2 May 2025") is None and dates.parse_date("") is None


def test_gem_dates():
    text = ("Bid End Date/Time 25-04-2025 19:00:00; Bid Opening Date : 2025-04-25 19:30:00; "
            "extended to 14-Mar-2026, then 1-September-2026. Not read: 17-Aug-26 (a year of two digits), 31-Feb-2026.")
    assert [(d.text, d.value.isoformat()) for d in dates.find_dates(text)] == [
        ("25-04-2025", "2025-04-25"), ("2025-04-25", "2025-04-25"), ("14-Mar-2026", "2026-03-14"),
        ("1-September-2026", "2026-09-01")]
