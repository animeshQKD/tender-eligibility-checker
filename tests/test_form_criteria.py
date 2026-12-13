"""form_criteria.py on bid-form fields shaped like the development bids' (no real bid's text)."""
import answers
import form_criteria as C
from gem_fields import Field, key_of


def F(label, value, page=1):
    return Field(label, value, page, 1, key=key_of(label))


BID = "GEM/2026/B/1234567"
MANPOWER = [
    F("Minimum Average Annual Turnover of the bidder (For the last 3 Financial Years)", "100 Lakh (s)"),
    F("Years of Past Experience Required for same/similar service", "2 Year (s)"),
    F("Past Experience of Similar Services required", "Yes"),
    F("Turnover eligibility criteria", "GeM verified turnover"),
    F("MSE Relaxation for Years Of Experience and Turnover", "Yes | Complete"),
    F("Startup Relaxation for Years Of Experience and Turnover", "No"),
    F("Document required from seller", "Experience Criteria,Bidder Turnover,Certificate (Requested in ATC),"
      "OEM Authorization Certificate *In case any bidder is seeking exemption ..."),
    F("EMD Amount", "200000", 2),
    F("Is Geographical presence of the Service Provider registered office is required in the consignee's State",
      "Yes", 7),
    F("Name of states/ UT for geographical presence is required", "Delhi", 7),
    F("Is the Geographical presence of the Service Provider's office required in the consignee's State", "Yes", 11),
    F("Name of states/ UT for geographical presence is required", "Delhi", 11),
    F("Experience", "0 to 3 Years", 5),                          # the staff's, not the bidder's
]


def by_kind(rows):
    return {r["Kind"]: r for r in rows}


def test_the_fields_give_the_criteria_in_the_answer_form():
    rows = C.criteria_from_fields(BID, MANPOWER, "GeM-Bidding-1.pdf")
    assert [r["Kind"] for r in rows] == ["turnover", "years of experience", "similar work", "office location",
                                         "EMD", "certificate"]
    assert [r["No."] for r in rows] == ["1", "2", "3", "4", "5", "6"]
    for r in rows:
        assert set(t for t, *_ in answers.COLUMNS) <= set(r)
    k = by_kind(rows)
    t = k["turnover"]
    assert (t["Threshold"], t["Unit"], t["Period"]) == ("100", "lakh", "the last 3 financial years")
    assert (t["Relaxed for MSE"], t["Relaxed for startup"]) == ("Yes", "No")
    assert t["Requirement as written"].endswith(": 100 Lakh (s)") and t["Documents asked"] == "Bidder Turnover"
    assert "GeM verified turnover" in t["Notes"]
    assert (k["years of experience"]["Threshold"], k["years of experience"]["Unit"]) == ("2", "years")
    s = k["similar work"]                      # the relaxation fields name years of experience and turnover only
    assert (s["Relaxed for MSE"], s["Relaxed for startup"]) == ("Not stated", "Not stated")
    assert (k["EMD"]["Threshold"], k["EMD"]["Unit"], k["EMD"]["Page"]) == ("200000", "rupees", "2")
    o = k["office location"]
    assert o["Requirement as written"].endswith("Yes; states: Delhi") and o["Page"] == "7"
    assert o["Notes"] == "stated on pages 7, 11"                 # one row for both wordings, pages in number order
    assert all(r["How decided"] == C.HOW for r in rows)


def test_relaxation_for_turnover_alone_leaves_experience_not_stated():
    fields = [F("Minimum Average Annual Turnover of the bidder (For 3 Years)", "150 Lakh (s)"),
              F("Years of Past Experience Required for same/similar service", "5 Year (s)"),
              F("MSE Relaxation for Turnover", "Yes | Complete"), F("Startup Relaxation for Turnover", "Yes | Partial")]
    k = by_kind(C.criteria_from_fields(BID, fields, "b.pdf"))
    assert (k["turnover"]["Relaxed for MSE"], k["turnover"]["Relaxed for startup"]) == ("Yes", "Partial")
    assert k["turnover"]["Period"] == "3 years"
    e = k["years of experience"]
    assert (e["Relaxed for MSE"], e["Relaxed for startup"]) == ("Not stated", "Not stated")
    assert "turnover only" in e["Notes"]


def test_no_criterion_from_fields_that_do_not_ask_one():
    fields = [F("Past Experience of Similar Services required", "No"), F("EMD Amount", "0"),
              F("Is the Geographical presence of the Service Provider's office required in the consignee's State",
                "No"), F("MSE Relaxation for Years of Experience and Turnover", "No"),
              F("Document required from seller", "Additional Doc 1 (Requested in ATC)")]
    assert C.criteria_from_fields(BID, fields, "b.pdf") == []


def test_experience_asked_as_a_document_without_a_years_field_is_a_criterion():
    fields = [F("Document required from seller", "Experience Criteria,OEM Authorization Certificate *In case ...")]
    k = by_kind(C.criteria_from_fields(BID, fields, "b.pdf"))
    assert set(k) == {"years of experience", "certificate"}
    e = k["years of experience"]
    assert e["Requirement as written"] == "Document required from seller: Experience Criteria"
    assert (e["Threshold"], e["Documents asked"]) == ("", "Experience Criteria")
    with_years = MANPOWER                       # a years field: no second row from the document list
    assert [r["Kind"] for r in C.criteria_from_fields(BID, with_years, "b.pdf")].count("years of experience") == 1
