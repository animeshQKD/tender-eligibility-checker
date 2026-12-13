"""llm_criteria.py with a fake model: what the model proposes is kept only when code can check it."""
import json

import llm_criteria as L
from gem_text import Passage

BID = "GEM/2026/B/1234567"


class FakeModel:
    def __init__(self, *replies):
        self.replies, self.seen = list(replies), []

    def invoke(self, messages):
        self.seen.append(messages)
        return type("Reply", (), {"content": self.replies.pop(0)})()


ATC = [L.source("A-p4-11", "atc.pdf", 4, "5.10", "5.10 Financial Turnover: The bidders/ firm should have the "
                "average annual financial turnover of Rs. 1,50,00,000/- of three years, duly certified by a "
                "Chartered Accountant."),
       L.source("A-p5-9", "atc.pdf", 5, "14", "14. Office Location: The bidder must have an operational office "
                "in Delhi."),
       L.source("A-p5-10", "atc.pdf", 5, "15", "15. Site Visit: Potential bidders may visit the site."),
       L.source("A-p9-1", "atc.pdf", 9, "", "ANNEXURE - IV: TURNOVER CERTIFICATE ...", template=True)]


def test_quoted_words_must_be_in_the_passage():
    t = "14. Office Location: The bidder must have an operational office in Delhi."
    assert L.quoted_in("The bidder must have an operational office in Delhi", t)
    assert L.quoted_in("Office Location: ... office in Delhi", t)               # parts in order
    assert L.quoted_in("the bidder must have an operational office in delhi", t.replace(" ", "  "))
    assert not L.quoted_in("office in Delhi ... Office Location", t)            # out of order
    assert not L.quoted_in("The bidder must have an office in Mumbai", t)
    assert L.quoted_in("Bidder’s office – Delhi", "Bidder's office - Delhi")    # curly quote, dash


def test_a_threshold_must_be_in_the_quoted_words():
    assert L.threshold_in("15000000", "Rs. 1,50,00,000/-") and L.threshold_in("15", "15 Lakh")
    assert L.threshold_in("1.5", "Rs 1.5 crore")
    assert not L.threshold_in("150", "Rs. 1,50,00,000/-")                     # a part of a number is not it
    assert not L.threshold_in("150", "turnover of three years") and L.threshold_in("", "anything")


def test_candidates_and_batches():
    assert [s["id"] for s in L.candidates(ATC)] == ["A-p4-11", "A-p5-9", "A-p9-1"]   # not the site visit
    assert [len(b) for b in L.batches(ATC, limit=250)] == [1, 2, 1]           # 211 | 113 + 93 | 79 characters
    p = L.prompt(ATC[:2])
    assert "[A-p4-11] (atc.pdf, page 4, clause 5.10)" in p and "[A-p5-9]" in p


def test_the_bid_form_sources_leave_out_gem_clauses_and_file_links():
    ps = [Passage("B-p6-20", "Buyer Added Bid Specific Terms and Conditions", "Generic",
                  ["AVAILABILITY OF OFFICE OF SERVICE PROVIDER: An office ... in the state of Consignee."], [6]),
          Passage("B-p6-21", "Buyer Added Bid Specific Terms and Conditions", "Generic",
                  ["Buyer uploaded ATC document Click here to view the file."], [6]),
          Passage("B-p6-22", "Buyer Added Bid Specific Terms and Conditions", "Generic",
                  ["Bidders shall be registered with the Labour Department of Delhi."], [6]),
          Passage("B-p4-15", "Additional Qualification/Data Required", "",
                  ["Scope of work & Job description:1771579132.pdf"], [4]),
          Passage("B-p3-7", "Bid clauses", "1", ["1. If the bidder is a Micro or Small Enterprise ..."], [3])]
    assert [s["id"] for s in L.from_bid_form(ps, "bid.pdf")] == ["B-p6-22"]


def test_extract_keeps_only_what_code_can_check():
    reply = json.dumps({"criteria": [
        {"passage": "A-p5-9", "kind": "office location", "requirement": "The bidder must have an operational "
         "office in Delhi", "mandatory": "Yes"},
        {"passage": "A-p4-11", "kind": "turnover", "requirement": "average annual financial turnover of Rs. "
         "1,50,00,000/- of three years", "threshold": "150", "unit": "lakh"},            # 150 is not in the words
        {"passage": "A-p5-9", "kind": "certificate", "requirement": "ISO 9001 certificate"},   # invented
        {"passage": "A-p7-1", "kind": "EMD", "requirement": "EMD of Rs 50,000"},              # no such passage
        {"passage": "A-p9-1", "kind": "turnover (avg)", "requirement": "TURNOVER CERTIFICATE",
         "relaxed_for_mse": "maybe"}]})
    model = FakeModel(reply)
    rows, report = L.extract(ATC, model, bid=BID)
    assert report == {"passages": 4, "candidates": 3, "calls": 1, "proposed": 5, "kept": 3, "cut off": 0,
                      "not JSON": 0, "split": 0,
                      "dropped": {"quoted words not in the passage": 1, "names no passage of its batch": 1}}
    office, turnover, other = rows
    assert (office["Kind"], office["Page"], office["Clause or field"], office["How decided"]) == \
        ("office location", "5", "14", L.HOW)
    assert turnover["Threshold"] == "" and "'150' is not in the quoted words" in turnover["Notes"]
    assert (other["Kind"], other["Relaxed for MSE"]) == ("other", "Not stated")    # unlisted values replaced
    assert [r["No."] for r in rows] == ["1", "2", "3"]
    assert model.seen[0][0].content == L.SYSTEM


def test_a_criterion_code_already_has_adds_its_place():
    code = [{"Bid number": BID, "Kind": "office location", "Requirement as written": "Is the Geographical "
             "presence ... required: Yes; states: Delhi", "File": "bid.pdf", "Page": "5", "Threshold": "",
             "Notes": "", "How decided": "code: the bid form's field", "No.": "1"}]
    reply = json.dumps({"criteria": [{"passage": "A-p5-9", "kind": "office location",
                                      "requirement": "must have an operational office in Delhi"}]})
    rows, report = L.extract(ATC, FakeModel(reply), code_rows=code, bid=BID)
    assert len(rows) == 1 and rows[0]["Notes"] == "also in atc.pdf, p5, 14" and report["kept"] == 1


def test_a_reply_that_is_not_json_gives_nothing():
    rows, report = L.extract(ATC[:1], FakeModel("Sorry, I cannot help."), bid=BID)
    assert rows == [] and report["proposed"] == 0 and report["not JSON"] == 1


class Cut:
    """Replies cut off (finish_reason "length") while a batch has more than one passage."""
    def __init__(self, good):
        self.good, self.calls = good, []

    def invoke(self, messages):
        text = messages[1].content
        self.calls.append(text.count("\n[") + 1)
        if text.count("[A-p") > 1:
            return type("R", (), {"content": '{"criteria": [{"passage": "A-p', "response_metadata":
                                  {"finish_reason": "length"}})()
        return type("R", (), {"content": self.good, "response_metadata": {"finish_reason": "stop"}})()


def test_a_reply_cut_off_is_asked_again_in_halves():
    good = json.dumps({"criteria": [{"passage": "A-p5-9", "kind": "office location",
                                     "requirement": "The bidder must have an operational office in Delhi"}]})
    model = Cut(good)
    rows, report = L.extract(ATC[:2], model, bid=BID)
    assert (report["calls"], report["cut off"], report["split"]) == (3, 1, 1)
    assert [r["Kind"] for r in rows] == ["office location"]


def test_a_wrong_passage_id_is_mended_by_the_quoted_words():
    reply = json.dumps({"criteria": [{"passage": "D2-p5-9", "kind": "office location",
                                      "requirement": "must have an operational office in Delhi"}]})
    rows, report = L.extract(ATC, FakeModel(reply), bid=BID)
    assert rows[0]["Source passage"] == "A-p5-9" and not report["dropped"]


def test_a_sentence_that_only_refers_elsewhere_is_dropped():
    src = [L.source("S-p3-5", "sla.pdf", 3, "5.1", "5.1 The BIDDER shall deposit the Earnest Money Deposit (EMD), "
                    "wherever applicable, in the amount and manner specified in the tender document.")]
    reply = json.dumps({"criteria": [{"passage": "S-p3-5", "kind": "EMD", "requirement": "shall deposit the "
                                      "Earnest Money Deposit (EMD), wherever applicable, in the amount and manner "
                                      "specified in the tender document"}]})
    rows, report = L.extract(src, FakeModel(reply), bid=BID)
    assert rows == [] and report["dropped"] == {"only refers to the tender document": 1}


def test_merging_needs_the_same_criterion_not_only_the_same_kind():
    code = [{"Bid number": BID, "Kind": "similar work", "Requirement as written": "Past Experience of Similar "
             "Services: ...", "Threshold": "40", "Unit": "percent", "Notes": "", "How decided": "code"},
            {"Bid number": BID, "Kind": "declaration", "Requirement as written": "Bidder financial standing: ...",
             "Threshold": "", "Unit": "", "Notes": "", "How decided": "code"},
            {"Bid number": BID, "Kind": "office location", "Requirement as written": "Is the Geographical ...: Yes",
             "Threshold": "", "Unit": "", "Notes": "", "How decided": "code"}]
    m = lambda kind, req, thr="", unit="", page="11": {
        "Kind": kind, "Requirement as written": req, "Threshold": thr, "Unit": unit, "File": "atc.pdf",
        "Page": page, "Clause or field": "2", "Notes": "", "How decided": L.HOW}
    rows = L.merge(code, [m("similar work", "at least one order ... network size >=1500 nodes", "1500", "number"),
                          m("declaration", "Do not stand declared ineligible/ blacklisted"),
                          m("office location", "an office in Indore"), m("office location", "an office in Indore")])
    assert [r["Kind"] for r in rows] == ["similar work", "declaration", "office location", "similar work",
                                         "declaration"]
    assert rows[2]["Notes"] == "also in atc.pdf, p11, 2"                      # once, not twice


def test_copies_of_one_condition_are_one_row_and_a_row_does_not_cite_itself():
    m = lambda req, file, page, clause, kind="declaration": {
        "Kind": kind, "Requirement as written": req, "Threshold": "", "Unit": "", "File": file, "Page": page,
        "Clause or field": clause, "Notes": "", "How decided": L.HOW}
    rows = L.merge([], [
        m("Criminal Liability Undertaking Certificate on Stamp Paper of Rs 100/-.", "a.pdf", "1", "1.6"),
        m("1.6 Criminal Liability Undertaking Certificate on Stamp Paper of Rs 100/-. As per format attached as "
          "Annexure II.", "atc.pdf", "1", "1.6"),                                 # the same, with its number
        m("Criminal Liabilty Undertaking Certificat on Stamp Paper of Rs 100/-", "soc.pdf", "7", "1.6"),  # OCR'd
        m("Criminal Liability Undertaking Certificate on Stamp Paper of Rs 100/-.", "a.pdf", "1", "1.6"),  # itself
        m("GST Registration Certificate of firm.", "a.pdf", "1", "1.3", "registration or licence"),
        m("PAN Card", "atc.pdf", "31", "Annexure G", "registration or licence")])
    assert [r["Requirement as written"][:20] for r in rows] == ["Criminal Liability U", "GST Registration Cer",
                                                                 "PAN Card"]
    assert rows[0]["Notes"] == "also in atc.pdf, p1, 1.6; also in soc.pdf, p7, 1.6"


def test_the_staffs_qualifications_are_not_the_bidders():
    src = [L.source("S-p3-1", "sow.pdf", 3, "", "Security Guard: Should be minimum 10th Pass. Should have a valid "
                    "gun license. The service provider shall have a valid PSARA licence.")]
    reply = json.dumps({"criteria": [
        {"passage": "S-p3-1", "kind": "other", "requirement": "Should be minimum 10th Pass"},
        {"passage": "S-p3-1", "kind": "registration or licence", "requirement": "Should have a valid gun license"},
        {"passage": "S-p3-1", "kind": "registration or licence",
         "requirement": "The service provider shall have a valid PSARA licence"}]})
    rows, report = L.extract(src, FakeModel(reply), bid=BID)
    assert [r["Requirement as written"] for r in rows] == ["The service provider shall have a valid PSARA licence"]
    assert report["dropped"] == {"about the staff, not the bidder": 2}


def test_rows_of_one_topic_are_one_row_whatever_their_words():
    m = lambda kind, req, page: {"Kind": kind, "Requirement as written": req, "Threshold": "", "Unit": "",
                                 "File": "itb.pdf", "Page": page, "Clause or field": "", "Notes": "", "How decided": L.HOW}
    rows = L.merge([], [
        m("local content or land border", "Any Bidder from a country which shares a land border with India will be "
          "eligible to bid only if registered with the Competent Authority", "29"),
        m("registration or licence", "Any bidder from a country which shares a land border with India ... registered "
          "with the Competent Authority, specified in Annexure I", "93"),
        m("declaration", "The bidder has not been Banned/Blacklisted as on date of submission of bid", "16"),
        m("declaration", "Bidder have not been Banned/Blacklisted by Ministry of Power or Deptt. of Expenditure", "28"),
        m("declaration", "The Bidder shall not be eligible if subject of proceedings under any insolvency laws", "35")])
    assert [r["Page"] for r in rows] == ["29", "16", "28", "35"]       # two blacklisting rules stay two
    assert rows[0]["Notes"] == "also in itb.pdf, p93"


def test_the_land_border_certificate_and_psara_licences_merge_by_topic():
    m = lambda kind, req, page: {"Kind": kind, "Requirement as written": req, "Threshold": "", "Unit": "",
                                 "File": "atc.pdf", "Page": page, "Clause or field": "", "Notes": "", "How decided": L.HOW}
    rows = L.merge([], [
        m("local content or land border", "Any bidder from a country which shares a land border with India", "6"),
        m("local content or land border", "We certify that we are not from such a country or, if from such a "
          "country, have been registered with the Competent Authority", "124"),
        m("registration or licence", "The Service Provider shall possess a valid licence under the Private Security "
          "Agencies (Regulation) Act, 2005 (PSARA)", "2"),
        m("registration or licence", "Valid PSARA Licence for Tamil Nadu (security service)", "31"),
        m("other", "The Service Provider shall have his own Training institute recognized under Private Security "
          "Agencies (Regulation) Act 2005", "7")])
    assert [r["Page"] for r in rows] == ["6", "2", "7"]
    assert rows[1]["Notes"] == "also in atc.pdf, p31"


def test_the_prompt_keeps_registrations_and_a_qualifying_score():
    assert "PAN, GST, EPF, ESI" in L.SYSTEM and "minimum technical score" in L.SYSTEM


def _r(kind, req, page, thr="", unit=""):
    return {"Kind": kind, "Requirement as written": req, "Threshold": thr, "Unit": unit, "File": "atc.pdf",
            "Page": page, "Clause or field": "", "Notes": "", "How decided": L.HOW}


def test_one_registration_named_in_several_places_is_one_row():
    rows = L.merge([], [
        _r("registration or licence", "Valid PAN card.", "10"),
        _r("registration or licence", "Valid GST registration certificate, wherever applicable.", "10"),
        _r("registration or licence", "PAN Number", "25"),
        _r("registration or licence", "GST Registration Number", "25"),
        _r("registration or licence", "must provide GSTIN and MSME", "2"),            # two: its own row
        _r("declaration", "no case pertaining to violation of Income Tax Act/Service Tax/GST is pending", "10")])
    assert [r["Requirement as written"] for r in rows] == [
        "Valid PAN card.", "Valid GST registration certificate, wherever applicable.", "must provide GSTIN and MSME",
        "no case pertaining to violation of Income Tax Act/Service Tax/GST is pending"]
    assert rows[0]["Notes"] == "also in atc.pdf, p25"


def test_a_debarment_naming_local_content_is_not_the_class_i_rule():
    rows = L.merge([], [
        _r("local content or land border", "'Class-I local suppliers' only are eligible to participate", "4"),
        _r("declaration", "A supplier who has been debarred by any other procuring entity for violation of the "
           "Public Procurement (Preference to Make In India) Order, for false declaration of local content", "33")])
    assert [r["Page"] for r in rows] == ["4", "33"]


def test_gem_duties_after_award_and_the_buyers_undertaking_are_dropped():
    src = [L.source("B-p7-1", "bid.pdf", 7, "Buyer Added Bid Specific Terms and Conditions",
                    "Escalation Matrix For Service Support : Bidder/OEM must provide Escalation Matrix of Telephone "
                    "Numbers for Service Support. Dedicated /toll Free Telephone No. for Service Support : BIDDER/OEM "
                    "must have Dedicated/toll Free Telephone No. for Service Support. Undertaking of Competent "
                    "Authority is mandatory to create Custom Bid for Services.")]
    reply = json.dumps({"criteria": [
        {"passage": "B-p7-1", "kind": "other", "requirement": "Bidder/OEM must provide Escalation Matrix of "
                                                              "Telephone Numbers for Service Support."},
        {"passage": "B-p7-1", "kind": "other", "requirement": "BIDDER/OEM must have Dedicated/toll Free Telephone "
                                                              "No. for Service Support."},
        {"passage": "B-p7-1", "kind": "declaration", "requirement": "Undertaking of Competent Authority is "
                                                                    "mandatory to create Custom Bid for Services."}]})
    rows, report = L.extract(src, FakeModel(reply), bid=BID)
    assert rows == []
    assert report["dropped"] == {"a duty after the award": 2, "a condition on the buyer": 1}


def test_one_threshold_with_and_without_its_unit_is_one_row():
    rows = L.merge([], [_r("other", "Total Minimum Qualifying Marks for Technical Score: 60", "4", "60", "number"),
                        _r("other", "bidders who have scored at least 60 marks will be considered", "12", "60", "")])
    assert len(rows) == 1 and rows[0]["Notes"] == "also in atc.pdf, p12"
