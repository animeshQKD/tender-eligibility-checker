"""matching.py: the invented profiles against criteria shaped like GeM's bid-form rows (no real bid's text)."""
import datetime
import os

import pytest

import company_profile as P
import matching as M

HERE = os.path.join(os.path.dirname(__file__), "..", "profiles")
A, B, C = (P.load(os.path.join(HERE, f"company_{n}.json")) for n in "abc")


def facts(opening="2027-01-05 15:00", end="2027-01-04 15:00"):
    dt = lambda s: datetime.datetime.fromisoformat(s)
    return {"bid_end": {"value": dt(end)}, "bid_opening": {"value": dt(opening)}}


def row(kind, **k):
    r = {"Kind": kind, "Requirement as written": "", "Threshold": "", "Unit": "", "Period": "",
         "Relaxed for MSE": "Not stated", "Relaxed for startup": "Not stated", "Notes": "", "Documents asked": ""}
    r.update(k)
    return r


TURNOVER = row("turnover", Threshold="50", Unit="lakh", **{
    "Requirement as written": "Minimum Average Annual Turnover of the bidder (For 3 Years): 50 Lakh (s)",
    "Period": "the last three years, ending on 31st March of the previous financial year",
    "Relaxed for MSE": "Yes", "Relaxed for startup": "Yes",
    "Notes": "a bidder less than 3 years old: the average of its completed years (bid clause 5)"})


def test_inr_groups_as_in_india():
    assert M.inr(5000000) == "₹50,00,000" and M.inr(241700000) == "₹24,17,00,000"
    assert M.inr(4637018.71) == "₹46,37,018.71" and M.inr(-120000) == "-₹1,20,000" and M.inr(999) == "₹999"


def test_turnover_average_of_the_last_three_financial_years():
    a = M.check(TURNOVER, A, facts())
    assert a["Verdict"] == "Met" and "average ₹22,76,00,000" in a["Company evidence"]
    assert a["Threshold (computed)"] == "50 lakh = ₹50,00,000, average of 2023-24, 2024-25, 2025-26"
    c = M.check(TURNOVER, C, facts())
    assert c["Verdict"] == "Not met"
    assert c["Working"] == "average of 3 years = ₹49,50,000 < ₹50,00,000"


def test_a_young_company_counts_only_its_completed_years_after_incorporation():
    b = M.check(TURNOVER, B, facts())
    assert b["Verdict"] == "Met" and b["Company evidence"] == "2025-26: ₹60,00,000; average ₹60,00,000"
    assert b["Working"].startswith("the company was incorporated on 2024-08-01, less than 3 years before")
    assert "counting also 2024-25, the part year in which the company was incorporated" in b["Working"]
    assert "relaxed: the company is a Micro enterprise" in b["Working"]   # the readings differ; the MSE relaxation decides
    none = dict(TURNOVER, **{"Relaxed for MSE": "No", "Relaxed for startup": "No"})
    v = M.check(none, B, facts())                      # 60 lakh (2025-26 alone) or 49 lakh (with 2024-25)
    assert v["Verdict"] == "Unclear" and "average of 2 years = ₹49,00,000 < ₹50,00,000" in v["Working"]
    assert M.check(dict(none, Threshold="40"), B, facts())["Verdict"] == "Met"   # both readings meet 40 lakh


def test_a_relaxation_the_bid_form_grants_meets_the_criterion():
    big = dict(TURNOVER, Threshold="150")
    b = M.check(big, B, facts())
    assert b["Verdict"] == "Met" and "relaxed: the company is a Micro enterprise" in b["Working"]
    assert M.check(dict(big, **{"Relaxed for MSE": "Partial", "Relaxed for startup": "No"}), B, facts())["Verdict"] == "Unclear"
    assert M.check(dict(big, **{"Relaxed for MSE": "No", "Relaxed for startup": "No"}), B, facts())["Verdict"] == "Not met"


def test_turnover_window_follows_the_bid_opening_date():
    early = facts(opening="2026-03-02 17:30", end="2026-03-02 17:00")
    assert "average of 2022-23, 2023-24, 2024-25" in M.check(TURNOVER, A, early)["Threshold (computed)"]
    split = facts(opening="2026-04-01 10:00", end="2026-03-31 17:00")
    assert M.check(TURNOVER, A, split)["Verdict"] == "Unclear"


EXPERIENCE = row("years of experience", Threshold="5", Unit="years",
                 Notes="for clients: any Central / State Govt Organization / PSU (bid clause 4, p4)")


def test_experience_needs_government_work_in_each_financial_year():
    a = M.check(EXPERIENCE, A, facts())                 # without the model: met only if the services are similar
    assert a["Verdict"] == "Unclear" and a["Threshold (computed)"].startswith("5 financial years: 2021-22, ")
    assert a["Working"].startswith("services to a Central / State Govt Organization / PSU needed in each of the 5 "
                                   "financial years 2021-22 to 2025-26 (up to March before the bid opening, ")
    assert "not judged without the model" in a["Working"]
    every = {i: ("similar", "") for i in range(len(A["Projects"]))}
    assert M.check(EXPERIENCE, A, dict(facts(), similar=every))["Verdict"] == "Met"
    c = M.check(EXPERIENCE, C, facts())                 # first project 15 June 2021: within 2021-22
    assert c["Verdict"] == "Unclear"
    assert M.check(EXPERIENCE, C, dict(facts(), similar={i: ("similar", "") for i in range(9)}))["Verdict"] == "Met"
    b = M.check(dict(EXPERIENCE, Threshold="3"), B, facts())
    assert b["Verdict"] == "Not met" and "no project in 2023-24" in b["Working"]
    assert M.check(dict(EXPERIENCE, Threshold="3", **{"Relaxed for MSE": "Yes"}), B, facts())["Verdict"] == "Met"


def test_a_year_covered_only_by_an_autonomous_body_is_unclear():
    only_autonomous = dict(B, Projects=[dict(B["Projects"][0], **{"Start date": "2025-04-01",
                                                                  "Completion date": "2026-03-31"})])
    v = M.check(dict(EXPERIENCE, Threshold="1"), only_autonomous, facts())
    assert v["Verdict"] == "Unclear" and "autonomous body" in v["Working"]


@pytest.mark.parametrize("text, verdicts", [
    ("Is the Geographical presence of the Service Provider's office required in the consignee's State: Yes; "
     "states: Kerala", ("Met", "Not met", "Met")),
    ("The Bidder must have a full functioning Office in the state of Madhya Pradesh.", ("Met", "Not met", "Not met")),
    ("Office required: Yes; states: Kerala, Tamil Nadu", ("Met", "Unclear", "Unclear")),
    ("an office near the consignee", ("Unclear",) * 3)])
def test_office_location(text, verdicts):
    r = row("office location", **{"Requirement as written": text})
    assert tuple(M.check(r, p, facts())["Verdict"] for p in (A, B, C)) == verdicts


def test_emd_exemption_for_mse_service_providers():
    r = row("EMD", Threshold="170000", Unit="rupees",
            Notes="exempt: MSE service providers, with the supporting document (ePBG Detail, p3)")
    a, b, c = (M.check(r, p, facts()) for p in (A, B, C))
    assert (a["Verdict"], b["Verdict"], c["Verdict"]) == ("Met", "Met", "Met")
    assert b["Working"].startswith("exempt from the EMD of ₹1,70,000")
    assert a["Documents to upload"] == "the EMD" and "MSE category: Medium" in a["Company evidence"]
    lapsed = dict(B, company=dict(B["company"], **{"MSE valid until": "2026-12-31"}))
    assert M.check(r, lapsed, facts())["Documents to upload"] == "the EMD"


def test_a_kind_not_checked_yet_gives_none():
    assert M.check(row("solvency"), A, facts()) is None


SIMILAR = row("similar work", Notes="also the bid form's field 'Past Experience of Similar Services required: Yes' "
              "(p1); of the estimated cost: 3 services each at least 40%, or 2 services each at least 50%, "
              "or 1 service each at least 80%")


def with_value(v, **k):
    f = facts(**k)
    f["estimated_value"] = {"value": v}
    return f


def test_similar_work_counts_completed_projects_by_share_of_the_estimated_cost():
    alike = lambda p: {i: ("similar", "") for i in range(len(p["Projects"]))}
    a = M.check(SIMILAR, A, dict(with_value(4500000.0), similar=alike(A)))
    assert a["Verdict"] == "Met" and a["Working"].startswith("5 projects completed from 2023-04-01 to the bid opening")
    unjudged = M.check(SIMILAR, A, with_value(4500000.0))    # enough by value; similarity not judged
    assert unjudged["Verdict"] == "Unclear" and "not judged without the model" in unjudged["Working"]
    c = M.check(SIMILAR, C, dict(with_value(3000000.0), similar=alike(C)))  # 40 % = 12 lakh; 25 March 2023 is out
    assert c["Verdict"] == "Met" and "3 projects" in c["Working"]
    c2 = M.check(SIMILAR, C, with_value(3800000.0))  # 40 % = 15.2 lakh: 15.2 and 14.9 lakh fall short
    assert c2["Verdict"] == "Not met"
    assert ("1 at 40% (₹15,20,000), 0 at 50% (₹19,00,000), 0 at 80% (₹30,40,000) of the estimated cost ₹38,00,000"
            in c2["Working"]) and "too few even if every project's services are similar" in c2["Working"]
    assert M.check(SIMILAR, A, with_value(None))["Verdict"] == "Unclear"
    assert M.check(row("similar work", Notes="IIM's own clause"), A, with_value(1e6)) is None


def test_a_registration_named_in_the_row_is_looked_for_in_the_profile():
    f = facts()
    pan_gst = row("registration or licence", **{"Requirement as written": "possess a valid PAN and GST certificate"})
    assert M.check(pan_gst, C, f)["Verdict"] == "Met"
    psara = row("registration or licence", **{"Requirement as written": "a valid licence under the Private Security "
                                                                       "Agencies (Regulation) Act for Tamil Nadu"})
    assert [M.check(psara, p, f)["Verdict"] for p in (A, B, C)] == ["Met", "Met", "Not met"]
    lapsed = M.check(psara, C, f)
    assert lapsed["Working"] == "PSARA licence (Tamil Nadu): valid until 2026-10-31, before the bid end (2027-01-04)"
    assert lapsed["Company evidence"] == "PSARA licence (Tamil Nadu): valid until 2026-10-31"
    training = row("other", **{"Requirement as written": "a Training institute recognized under Private Security "
                                                         "Agencies (Regulation) Act"})
    assert M.check(dict(training, Kind="certificate"), A, f) is None
    assert M.check(row("certificate", **{"Requirement as written": "OEM Authorization Certificate"}), A, f) is None


def test_a_state_bound_licence_with_no_state_takes_the_consignees():
    labour = row("registration or licence", **{"Requirement as written": "Valid Labour License under the Contract "
                                                                        "Labour (Regulation & Abolition) Act"})
    assert M.check(labour, A, facts())["Verdict"] == "Unclear"
    f = dict(facts(), consignee_states=M.consignee_states([row("office location", **{
        "Requirement as written": "Is the Geographical presence of the Service Provider's office required in the "
                                  "consignee's State: Yes; states: Delhi"})]))
    assert [M.check(labour, p, f)["Verdict"] for p in (A, B, C)] == ["Met", "Not met", "Not met"]


def test_an_msme_registration_the_company_lacks_is_unclear():
    r = row("registration or licence", **{"Requirement as written": "must provide GSTIN and MSME"})
    assert [M.check(r, p, facts())["Verdict"] for p in (A, B, C)] == ["Met", "Met", "Unclear"]


def test_declarations_the_profile_answers():
    d = lambda text, kind="declaration": row(kind, **{"Requirement as written": text})
    f = facts()
    assert M.check(d("Our firm has not been blacklisted or debarred by any Ministry"), C, f)["Verdict"] == "Met"
    banned = dict(C, declarations=dict(C["declarations"], **{"Blacklisted, banned or debarred": "Yes"}))
    v = M.check(d("Our firm has not been blacklisted or debarred by any Ministry"), banned, f)
    assert v["Verdict"] == "Not met" and v["Working"] == "the profile answers Yes to: Blacklisted, banned or debarred"
    unanswered = dict(C, declarations=dict(C["declarations"], **{"Criminal case pending": ""}))
    assert M.check(d("That no Criminal case is pending against the firm."), unanswered, f)["Verdict"] == "Unclear"
    border = dict(C, declarations=dict(C["declarations"], **{"From a country sharing a land border with India": "Yes"}))
    lb = d("any bidder from a country which shares a land border with India will be eligible only if registered "
           "with the Competent Authority", "local content or land border")
    assert M.check(lb, border, f)["Verdict"] == "Unclear" and M.check(lb, C, f)["Verdict"] == "Met"


def test_a_declaration_the_profile_does_not_answer_is_for_the_bidder_to_declare():
    d = lambda text, kind="declaration": row(kind, **{"Requirement as written": text})
    f = facts()
    v = M.check(d("I/We certify that I/We am/are not related to any officer serving in the buyer's office."), A, f)
    assert (v["Verdict"], v["How decided"]) == ("Declare", "needs a declaration")
    mixed = M.check(d("we have NOT been involved in any Litigation / Arbitration AND NOT been Black listed"), A, f)
    assert mixed["Verdict"] == "Declare" and "litigation, arbitration" in mixed["Working"]
    wages = M.check(d("Undertaking for minimum wages, Labour laws & Liquidated damages (Annexure III)"), A, f)
    assert wages["Verdict"] == "Declare" and "Insolvency" not in wages["Company evidence"]
    assert M.check(d("No consortium allowed", "other"), A, f) is None


def test_only_projects_judged_similar_count():
    f = with_value(4500000.0)
    # A's projects: 0 housekeeping, 1 security, 2 manpower, 3 IT FMS, 4 security+housekeeping, 5 sweepers, 6 FM
    only_security = {i: ("similar" if i in (1, 4) else "not similar", "") for i in range(7)}
    v = M.check(SIMILAR, A, dict(f, similar=only_security))
    assert v["Verdict"] == "Met" and v["Working"].startswith("2 projects") and "50%" in v["Working"]
    assert v["How decided"] == "checked in code; similar services: the model's judgement"
    none = {i: ("not similar", "") for i in range(7)}
    assert M.check(SIMILAR, A, dict(f, similar=none))["Verdict"] == "Not met"
    doubt = {i: ("unclear", "") for i in range(7)}
    assert M.check(SIMILAR, A, dict(f, similar=doubt))["Verdict"] == "Unclear"
    e = M.check(EXPERIENCE, A, dict(facts(), similar=none))
    assert e["Verdict"] == "Not met" and "no project in 2021-22" in e["Working"]
    assert M.check(EXPERIENCE, A, dict(facts(), similar=doubt))["Verdict"] == "Unclear"


def test_a_certificate_of_incorporation_or_registration():
    r = row("registration or licence", **{"Requirement as written": "Registration/Incorporation Certificate"})
    assert [M.check(r, p, facts())["Verdict"] for p in (A, B, C)] == ["Met", "Met", "Met"]
