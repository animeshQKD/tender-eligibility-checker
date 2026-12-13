"""reader.py on the way buyers number their ATC clauses (synthetic pages shaped like the development bids)."""
import pymupdf

import reader


def _read(tmp_path, lines):
    d = pymupdf.open()
    p = d.new_page()
    for i, t in enumerate(lines):
        p.insert_text((50, 60 + 20 * i), t, fontsize=10)
    path = str(tmp_path / "atc.pdf")
    d.save(path)
    return reader.read(path, "A", "atc")


HEAD = ["Terms and conditions of the tender",
        "1. Description of Work: Hiring of manpower for the hospital.",
        "2. Scope of Work: The contractor shall provide staff.",
        "3. Taxes: The rates shall include GST.",
        "4. Bid Security: In lieu of EMD, bidders must submit a declaration."]


def test_a_skipped_number_does_not_stop_the_count(tmp_path):
    # CRPF's ATC goes from 6 to 8; its clauses 8 to 22 had been read as part of clause 6
    d = _read(tmp_path, HEAD + ["6. Performance Security: The successful bidder must deposit 5%.",
                                "7. Payment Terms: The payment will be made quarterly.",
                                "8. Conditional tender will not be accepted."])
    assert [p.ref for p in d.passages if p.ref] == ["1", "2", "3", "4", "6", "7", "8"]


def test_a_repeated_number_with_another_label_is_a_clause_of_its_own(tmp_path):
    # CRPF: "14. Liquidated Damages: ..." then "14. Office Location: The bidder must have an office in Delhi"
    d = _read(tmp_path, HEAD + ["5. Liquidated Damages: Applicable as per the manual.",
                                "5. Office Location: The bidder must have an office in Delhi.",
                                "6. Site Visit: Bidders may visit the site."])
    clauses = [(p.ref, p.title) for p in d.passages if p.ref]
    assert ("5", "Office Location: The bidder must have an office in Delhi.") in clauses
    assert [r for r, _t in clauses] == ["1", "2", "3", "4", "5", "5", "6"]


def test_a_skip_without_a_label_or_a_list_item_stays_text(tmp_path):
    d = _read(tmp_path, HEAD + ["6. the list goes on with a small letter",
                                "7 Liquidated Damages: no full stop after the number",
                                "5. Payment Terms: The payment will be made quarterly."])
    assert [p.ref for p in d.passages if p.ref] == ["1", "2", "3", "4", "5"]
    assert "6. the list goes on" in next(p.text for p in d.passages if p.ref == "4")


def test_the_same_clause_printed_again_is_not_a_second_clause(tmp_path):
    d = _read(tmp_path, HEAD + ["4. Bid Security: (continued from the page before)",
                                "5. Payment Terms: The payment will be made quarterly."])
    assert [p.ref for p in d.passages if p.ref] == ["1", "2", "3", "4", "5"]


def _grid(page, x0, y0, widths, rows, h=16):
    """A ruled table: every cell boxed, its text inside."""
    for i, row in enumerate(rows):
        x = x0
        for w, text in zip(widths, row):
            r = pymupdf.Rect(x, y0 + i * h, x + w, y0 + (i + 1) * h)
            page.draw_rect(r, width=0.8)
            page.insert_text((r.x0 + 3, r.y1 - 4), text, fontsize=8)
            x += w


def test_a_header_printed_as_a_table_on_every_page_is_not_a_passage(tmp_path):
    # NTPC: "BIDDING DOCUMENT NO.: CS-8029 -714-9 | INSTRUCTIONS TO BIDDERS | Page 3 of 25" at each page foot
    d = pymupdf.open()
    titles = ["Scope of Work", "Eligibility of Bidders", "Payment Terms", "Penalty for Delay"]
    for n, title in enumerate(titles, 1):
        p = d.new_page()
        p.insert_text((50, 80), f"{n}. {title.upper()}", fontsize=10)
        p.insert_text((50, 100), f"The text of the clause on {title.lower()} goes here.", fontsize=10)
        _grid(p, 50, 770, [200, 200, 100], [["BIDDING DOCUMENT NO.: CS-8029", "INSTRUCTIONS TO BIDDERS",
                                             f"Page {n} of 25"], ["PACKAGE", "Feasibility study", "Volume I"]])
    path = str(tmp_path / "itb.pdf")
    d.save(path)
    doc = reader.read(path, "A", "itb")
    assert not any("BIDDING DOCUMENT" in p.text for p in doc.passages)
    assert [p.ref for p in doc.passages if p.ref] == ["1", "2", "3", "4"]


def test_a_table_of_contents_gives_no_clause_headings(tmp_path):
    # NTPC p 8: "Sl. No. | Description | 1.0 | Disclaimer | 2.0 | Definition of Terms ..." before the clauses
    d = pymupdf.open()
    p = d.new_page()
    p.insert_text((50, 60), "TABLE OF CONTENTS", fontsize=10)
    _grid(p, 50, 80, [60, 300], [["Sl. No.", "Description"], ["1.0", "Disclaimer"],
                                 ["2.0", "Definition of Terms"], ["3.0", "Introduction"]])
    p = d.new_page()
    p.insert_text((50, 80), "1.0 DISCLAIMER", fontsize=10)
    p.insert_text((50, 100), "This document is not an agreement.", fontsize=10)
    p.insert_text((50, 120), "2.0 DEFINITION OF TERMS", fontsize=10)
    p.insert_text((50, 140), "Owner means NTPC Limited.", fontsize=10)
    p.insert_text((50, 160), "3.0 INTRODUCTION", fontsize=10)
    p.insert_text((50, 180), "The plant has two units.", fontsize=10)
    path = str(tmp_path / "toc.pdf")
    d.save(path)
    doc = reader.read(path, "A", "toc")
    first = [p for p in doc.passages if p.page == 1]
    assert first and all(p.ref == "" for p in first)                  # the contents are under no clause
    assert [(p.ref, p.page) for p in doc.passages if p.ref] == [("1.0", 2), ("2.0", 2), ("3.0", 2)]
