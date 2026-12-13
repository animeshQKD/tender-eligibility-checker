"""probe_pdf.py on a synthetic PDF (no third-party document in the repo)."""
import pymupdf

import probe_pdf


def test_devanagari_share_and_private_use():
    assert probe_pdf.devanagari_share("Bid") == 0
    assert probe_pdf.devanagari_share("अनुबंध") == 1
    assert probe_pdf.devanagari_share("12 34") == 0
    assert probe_pdf.private_count("\ue001बड\ue03fBid") == 2


def _table_pdf(path):
    d = pymupdf.open()
    p = d.new_page()
    p.insert_text((300, 50), "Bid Number: GEM/2026/B/1234567", fontsize=9)       # a GeM bid: not the reader
    rows = [("Bid End Date/Time", "02-03-2026 17:00:00"), ("Minimum Average Annual Turnover of the bidder (For 3 Years)", "50 Lakh (s)")]
    for i, (label, value) in enumerate(rows):
        y = 100 + 30 * i
        for x0, x1, text in ((40, 380, label), (380, 560, value)):
            p.draw_rect(pymupdf.Rect(x0, y, x1, y + 30), color=(0, 0, 0), width=0.8)
            p.insert_text((x0 + 4, y + 19), text, fontsize=9)
    p.insert_text((72, 200), "The Tender Document is subject to copyright and must not be shared.", fontsize=10)
    p.insert_text((72, 220), "Third Party Inspection release note", fontsize=10)    # not a notice
    p.insert_text((72, 250), "Removed parts shall be the property of the provider; data is confidential "
                  "and must not be disclosed.", fontsize=7)                     # a contractor's duty: not a notice
    p.insert_link({"kind": pymupdf.LINK_URI, "from": pymupdf.Rect(72, 230, 200, 245),
                   "uri": "https://example.org/atc.pdf"})
    for c, x in enumerate((72, 200, 330, 460)):                                       # a table of 3 columns
        for r, y in enumerate((300, 330)):
            if c < 3:
                p.draw_rect(pymupdf.Rect(x, y, x + 128, y + 30), color=(0, 0, 0), width=0.8)
                p.insert_text((x + 4, y + 19), f"r{r + 1}c{c + 1}", fontsize=9)
    d.save(path)


def test_probe_a_synthetic_pdf(tmp_path, capsys):
    pdf = tmp_path / "synthetic.pdf"
    _table_pdf(pdf)
    out = tmp_path / "probe.txt"
    assert probe_pdf.main(["--out", str(out), str(tmp_path / "*.pdf")]) == 0      # the * expanded by the script
    assert "Wrote" in capsys.readouterr().out
    text = out.read_text(encoding="utf-8")
    assert "pages 1" in text and "private-use characters    0" in text
    assert "lines about copying or sharing: 1" in text
    assert "p1: The Tender Document is subject to copyright and must not be shared." in text
    assert "2 fields read from tables" in text
    assert "min_avg_turnover" in text and "Minimum Average Annual Turnover of the bidder (For 3 Years) = 50 Lakh (s)   [page 1, table 1, row 2]" in text


def test_bad_arguments(capsys):
    assert probe_pdf.main(["no_such_file.pdf"]) == 1
    assert probe_pdf.main(["--out"]) == 2


def test_english_text_outside_the_tables(tmp_path):
    pdf = tmp_path / "synthetic.pdf"
    _table_pdf(pdf)                     # a table, a copyright line, a "Third Party Inspection" line
    out = tmp_path / "probe.txt"
    assert probe_pdf.main(["--text", "--out", str(out), str(pdf)]) == 0
    text = out.read_text(encoding="utf-8")
    assert "passages of the text outside the tables: 1" in text, text
    assert "| The Tender Document is subject to copyright and must not be shared." in text
    assert "| Third Party Inspection release note" in text
    assert "| Bid End Date/Time" not in text                     # inside the table: not repeated
    assert "table 2: 2 rows x 3 columns" in text and "row 2: r2c1 | r2c2 | r2c3" in text
    assert "documents the bid refers to: 0" in text
    assert "other links (on no such line): 1" in text and "p1: https://example.org/atc.pdf" in text


def test_a_buyer_document_is_read_by_the_reader(tmp_path):
    d = pymupdf.open()
    p = d.new_page()
    p.insert_text((72, 100), "2. ELIGIBILITY CRITERIA:", fontsize=10)
    p.insert_text((72, 120), "a) The bidder must have five years of experience in the field.", fontsize=10)
    pdf = tmp_path / "atc.pdf"
    d.save(pdf)
    out = tmp_path / "probe.txt"
    assert probe_pdf.main(["--out", str(out), str(pdf)]) == 0
    text = out.read_text(encoding="utf-8")
    assert "no GeM bid number on page 1: read by reader.py" in text
    assert "five years of experience" in text
