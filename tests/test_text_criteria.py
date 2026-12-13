"""text_criteria.py: GeM's standard clauses merged into the criteria of the bid form's fields."""
import form_criteria as C
import text_criteria as T
from gem_fields import Field, key_of
from gem_text import Passage

BID = "GEM/2026/B/1234567"


def F(label, value, page=1):
    return Field(label, value, page, 1, key=key_of(label))


def P(pid, section, title, text, page):
    return Passage(pid, section, title, lines=[text], pages=[page])


FIELDS = [F("Minimum Average Annual Turnover of the bidder (For 3 Years)", "50 Lakh (s)"),
          F("Years of Past Experience Required for same/similar service", "3 Year (s)"),
          F("Past Experience of Similar Services required", "Yes"), F("EMD Amount", "170000", 2)]
SIMILAR = ("Past Experience of Similar Services: The bidder must have successfully executed/completed similar "
           "Services over the last three years i.e. the current financial year and the last three financial "
           "years(ending month of March prior to the bid opening): - 1. Three similar completed services costing "
           "not less than the amount equal to 40% (forty percent) of the estimated cost; or 2. Two similar "
           "completed services costing not less than the amount equal to 50% (fifty percent) of the estimated "
           "cost; or 3. One similar completed service costing not less than the amount equal to 80% (eighty "
           "percent) of the estimated cost.")
PASSAGES = [
    P("B-p3-4", "ePBG Detail", "", "EMD EXEMPTION: The bidder seeking EMD exemption, must submit the valid supporting "
      "document for the relevant category as per GeM GTC with the bid. Under MSE category, only manufacturers for "
      "goods and Service Providers for Services are eligible for exemption from EMD.", 3),
    P("B-p3-11", "Bid clauses", "5", "The minimum average annual financial turnover of the bidder during the last "
      "three years, ending on 31st March of the previous financial year, should be as indicated above. A certificate "
      "from the Chartered Accountant ... In case the date of constitution / incorporation of the bidder is less than "
      "3-year-old, the average turnover ...", 3),
    P("B-p4-12", "Bid clauses", "6", "Years of Past Experience required: The bidder must have experience for number "
      "of years as indicated above in bid document of providing similar type of services to any Central / State "
      "Govt Organization / PSU.", 4),
    P("B-p4-14", "Bid clauses", "8", SIMILAR, 4),
    P("B-p6-20", "Buyer Added Bid Specific Terms and Conditions", "Generic", "AVAILABILITY OF OFFICE OF SERVICE "
      "PROVIDER: An office of the Service Provider must be located in the state of Consignee. DOCUMENTARY EVIDENCE "
      "TO BE SUBMITTED.", 6),
    P("B-p7-22", "Buyer Added Bid Specific Terms and Conditions", "Generic", "Bidder financial standing: The bidder "
      "should not be under liquidation, court receivership or similar proceedings, should not be bankrupt.", 7),
]


def rows():
    r = C.criteria_from_fields(BID, FIELDS, "bid.pdf")
    return {x["Kind"]: x for x in T.add_standard_clauses(r, PASSAGES, "bid.pdf", BID)}


def test_the_similar_services_clause_gives_the_values_and_the_place():
    s = rows()["similar work"]
    assert (s["Threshold"], s["Unit"]) == ("40", "percent")
    assert s["Period"] == "the current financial year and the last three financial years"
    assert (s["Clause or field"], s["Page"], s["How decided"]) == ("bid clause 8", "4", T.HOW)
    assert s["Requirement as written"].startswith("Past Experience of Similar Services: The bidder")
    assert s["Requirement as written"].endswith(" ...")                     # shortened, marked
    assert "also the bid form's field 'Past Experience of Similar Services required: Yes' (p1)" in s["Notes"]
    assert ("3 services each at least 40%, or 2 services each at least 50%, or 1 service each at least 80%"
            in s["Notes"])


def test_turnover_experience_and_emd_are_completed():
    k = rows()
    assert k["turnover"]["Period"].startswith("the last three years, ending on 31st March")
    assert "Chartered Accountant" in k["turnover"]["Documents asked"]
    assert "for clients: any Central / State Govt Organization / PSU" in k["years of experience"]["Notes"]
    assert k["EMD"]["Relaxed for MSE"] == "Yes" and k["EMD"]["Relaxed for startup"] == "Not stated"


def test_office_and_financial_standing_become_rows_and_numbers_follow():
    allrows = T.add_standard_clauses(C.criteria_from_fields(BID, FIELDS, "bid.pdf"), PASSAGES, "bid.pdf", BID)
    kinds = [r["Kind"] for r in allrows]
    assert kinds == ["turnover", "years of experience", "similar work", "EMD", "office location", "declaration"]
    assert [r["No."] for r in allrows] == ["1", "2", "3", "4", "5", "6"]
    assert allrows[4]["Page"] == "6" and allrows[5]["Documents asked"].startswith("an undertaking")


def test_no_clause_no_change():
    r = C.criteria_from_fields(BID, FIELDS, "bid.pdf")
    assert T.add_standard_clauses(r, [], "bid.pdf", BID) == r


def test_the_gem_verified_turnover_clause():
    clause = P("B-p4-11", "Bid clauses", "5", "The minimum average annual financial turnover of the bidder during "
               "the last three financial years, ending on 31st March of the previous financial year, should be as "
               "indicated in the bid document. The turnover of the bidder shall be validated by the system based on "
               "the financial data available on the GeM portal. ... In case the date of constitution / incorporation "
               "of the bidder is less than three years old, the average turnover ... No separate documentary "
               "evidence is required to be uploaded by the bidder for this criterion.", 4)
    r = C.criteria_from_fields(BID, FIELDS, "bid.pdf")
    t = {x["Kind"]: x for x in T.add_standard_clauses(r, [clause], "bid.pdf", BID)}["turnover"]
    assert t["Period"] == "the last three financial years, ending on 31st March of the previous financial year"
    assert t["Documents asked"].startswith("none: GeM validates it")
    assert "only two of the three years" in t["Notes"] and "less than 3 years old" in t["Notes"]


def test_gems_land_border_clause_inside_a_long_passage_gets_its_own_page():
    text = ("The additional terms and conditions have been incorporated by the Buyer ... In terms of GeM GTC clause "
            "26 regarding Restrictions on procurement from a bidder of a country which shares a land border with "
            "India, any bidder from a country which shares a land border with India will be eligible to bid in this "
            "tender only if the bidder is registered with the Competent Authority. While participating in bid, ...")
    p = Passage("B-p9-30", "Disclaimer", "Disclaimer", lines=[text], pages=[9, 10, 11])
    pages = ["...", "...", "...", "...", "...", "...", "...", "...", "terms and conditions ...",
             "... In terms of GeM GTC clause 26 regarding ...", "Thank You"]
    rows = T.add_standard_clauses([], [p], "bid.pdf", BID, pages)
    (r,) = rows
    assert r["Kind"] == "local content or land border" and r["Page"] == "10"
    assert r["Requirement as written"].startswith("In terms of GeM GTC clause 26")
    assert r["Requirement as written"].endswith("registered with the Competent Authority.")
