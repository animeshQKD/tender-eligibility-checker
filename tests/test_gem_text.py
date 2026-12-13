"""gem_text.py: passages and external documents from lines shaped like those of two real GeM services
bids (Phase 0). The sentences here are short stand-ins written for the tests, not the bids' text."""
import pymupdf

import gem_text as T

LINES = [
    (1, "Bid Number: GEM/2026/B/1234567"),
    (2, "EMD Detail"), (2, "ePBG Detail"),
    (3, "EMD EXEMPTION: a stand-in sentence."), (3, "Bid splitting not applied."),
    (3, "MII Compliance"), (3, "MII Compliance"), (3, "Yes"),
    (3, "1. If the bidder is a Micro or Small Enterprise, relaxation one."),
    (3, "2. Relaxation two."), (3, "3. Relaxation three."), (3, "4. Relaxation four."),
    (3, "5. The minimum average annual financial turnover of the bidder during the last three years,"),
    (4, "continues on the next page."),                                         # over a page break
    (4, "6. Years of Past Experience required: stand-in."), (4, "7. Estimated Bid Value: stand-in."),
    (4, "8. Past Experience of Similar Services: the bidder must have completed (ending March): -"),
    (4, "1. Three similar completed services of 40% of the estimated cost; or"),
    (4, "2. Two similar completed services of 50%; or"), (4, "3. One similar completed service of 80%."),
    (4, "Additional Qualification/Data Required"),
    (4, "The Bidder should have executed at least X No. projects ... in last N financial years:5 Number"),
    (4, "Scope of Work:1779359673.pdf"),
    (4, "Technical Specifications"), (4, "Specification"), (4, "Values"),
    (5, "Buyer Added Bid Specific Terms and Conditions"),
    (5, "1. Generic"), (5, "OPTION CLAUSE: stand-in."),
    (5, "2. Generic"), (5, "Bidder financial standing: no liquidation; upload an undertaking."),
    (5, "Service & Support"), (5, "An office of the Service Provider must be in the state of Consignee."),
    (5, "6. Buyer Added Bid Specific ATC"), (5, "Buyer uploaded ATC document Click here to view the file."),
    (6, "Generic"),
    (6, "1. The Seller shall not assign the Contract in whole or part without the prior written consent of"),
    (6, "buyer."), (6, "2. The Seller shall not sub-contract the Contract without the prior written consent."),
    (6, "Disclaimer"), (6, "The additional terms were added by the buyer."),
    (6, "1. A numbered notice."), (7, "Thank You---"),
]


def _by_title(ps):
    return {(p.section, p.title): p for p in ps}


def test_gem_clauses_and_their_list():
    ps = T.passages_from_lines(LINES)
    clauses = [p for p in ps if p.section == T.BID_CLAUSES]
    assert [p.title for p in clauses] == ["1", "2", "3", "4", "5", "6", "7", "8"]
    five = _by_title(ps)[(T.BID_CLAUSES, "5")]
    assert five.pages == [3, 4] and five.where == "pages 3-4" and five.text.endswith("on the next page.")
    eight = _by_title(ps)[(T.BID_CLAUSES, "8")]
    assert "1. Three similar" in eight.text and "3. One similar completed service of 80%." in eight.text
    assert eight.id == "B-p4-" + eight.id.split("-")[-1] and eight.pages == [4]


def test_sections_and_the_buyer_terms():
    ps = T.passages_from_lines(LINES)
    t = _by_title(ps)
    assert t[(T.BID_HEADER, "")].text == "Bid Number: GEM/2026/B/1234567"
    emd = t[("ePBG Detail", "EMD EXEMPTION")]                       # its own passage, titled by its label
    assert emd.text == "EMD EXEMPTION: a stand-in sentence. Bid splitting not applied."
    mii = [p for p in ps if p.section == "MII Compliance"]
    assert [(p.kind, p.text) for p in mii] == [("clause", "Yes")]   # the heading printed twice: one passage
    assert "X No. projects" in t[("Additional Qualification/Data Required", "Additional Qualification/Data Required")].text
    buyer = [p for p in ps if p.section == T.BUYER_TERMS and p.kind == "clause"]
    assert [p.title for p in buyer] == ["Generic", "Generic", "Service & Support", "Buyer Added Bid Specific ATC",
                                        "Generic"]
    assert buyer[2].text == "An office of the Service Provider must be in the state of Consignee."
    assert "1. The Seller shall not assign" in buyer[4].text and "2. The Seller" in buyer[4].text    # not headings
    assert buyer[4].pages == [6]


def test_notices_are_marked():
    ps = T.passages_from_lines(LINES)
    notices = [p for p in ps if p.kind == "notice"]
    assert notices and all(p.section == T.NOTICE for p in notices)
    assert "1. A numbered notice." in notices[-1].text and "Thank You---" in notices[-1].text
    assert all(p.section == T.NOTICE for p in ps[ps.index(notices[0]):])                     # nothing after


def test_ids_are_unique_and_ordered():
    ps = T.passages_from_lines(LINES)
    assert all(p.pages and p.where for p in ps)                     # a heading with no text has its page too
    ids = [p.id for p in ps]
    assert len(ids) == len(set(ids))
    assert [int(i.split("-")[-1]) for i in ids] == list(range(1, len(ids) + 1))


def test_external_documents():
    r = pymupdf.Rect
    lines = [(4, "Scope of Work:1779359673.pdf", r(40, 100, 300, 110)),
             (4, "Undertaking of Competent Authority is mandatory. Please", r(40, 120, 400, 130)),
             (4, "download standard format document and upload:1779337693.pdf", r(40, 130, 400, 140)),
             (4, "CA approval document link : View file", r(40, 150, 300, 160)),
             (5, "5. Buyer Added Bid Specific Scope Of Work(SOW)", r(40, 100, 300, 110)),
             (5, "File Attachment Click here to view the file.", r(40, 110, 300, 120)),
             (5, "An ordinary line.", r(40, 130, 300, 140))]
    docs = T.external_documents(lines)
    assert [(d.title, d.file, d.page) for d, _ in docs] == [
        ("Scope of Work", "1779359673.pdf", 4),
        ("Undertaking of Competent Authority is mandatory. Please download standard format document and upload",
         "1779337693.pdf", 4),
        ("CA approval document link", None, 4), ("File Attachment", None, 5)]
    assert [d.context for d, _ in docs] == ["", "", "", "5. Buyer Added Bid Specific Scope Of Work(SOW)"]
    links = [(4, "https://x.example/a/1779359673.pdf", r(120, 101, 200, 109)),
             (4, "https://x.example/table-cell", r(300, 400, 340, 410)),            # in a table: no line
             (4, "https://x.example/ca", r(200, 151, 240, 159)),
             (5, "https://x.example/sow", r(150, 111, 220, 119))]
    other = T.attach_links(docs, links)
    assert [d.uri for d, _ in docs] == ["https://x.example/a/1779359673.pdf", None, "https://x.example/ca",
                                        "https://x.example/sow"]
    assert other == [(4, "https://x.example/table-cell")]


def test_read_a_synthetic_pdf(tmp_path):
    d = pymupdf.open()
    p = d.new_page()
    p.insert_text((40, 100), "Buyer Added Bid Specific Terms and Conditions", fontsize=9)
    p.insert_text((40, 120), "Generic", fontsize=9)
    p.insert_text((40, 135), "Bidder financial standing: an undertaking with the bid.", fontsize=9)
    p.insert_text((40, 160), "Buyer uploaded ATC document Click here to view the file.", fontsize=9)
    p.insert_link({"kind": pymupdf.LINK_URI, "from": pymupdf.Rect(160, 151, 260, 163),
                   "uri": "https://example.org/atc.pdf"})
    p.insert_text((40, 180), "L", fontsize=9)                                    # a stray mark: dropped
    path = tmp_path / "bid.pdf"
    d.save(path)
    r = T.read_gem_text(pymupdf.open(path))
    titles = [(x.title, x.kind) for x in r["passages"]]
    assert titles == [(T.BUYER_TERMS, "heading-only"), ("Generic", "clause")]
    assert r["passages"][1].text.startswith("Bidder financial standing")
    assert [(e.title, e.uri) for e in r["external"]] == [("Buyer uploaded ATC document", "https://example.org/atc.pdf")]
    assert r["other_links"] == []
    assert all(t != "L" for x in r["passages"] for t in x.lines)
