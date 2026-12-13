"""catalogue.py on synthetic bid folders (no third-party document in the repo)."""
import json

import pymupdf

import catalogue as C


def _bid_pdf(path, number, atc_uri=None):
    d = pymupdf.open()
    p = d.new_page()
    p.insert_text((300, 50), f"Bid Number: {number}", fontsize=9)
    p.insert_text((40, 100), "Buyer Added Bid Specific Terms and Conditions", fontsize=9)
    p.insert_text((40, 120), "Buyer Added Bid Specific ATC", fontsize=9)
    p.insert_text((40, 140), "Buyer uploaded ATC document Click here to view the file.", fontsize=9)
    if atc_uri:
        p.insert_link({"kind": pymupdf.LINK_URI, "from": pymupdf.Rect(160, 131, 260, 143), "uri": atc_uri})
    p.insert_text((40, 160), "Payment Terms:1779359680.pdf", fontsize=9)
    p.insert_link({"kind": pymupdf.LINK_URI, "from": pymupdf.Rect(120, 151, 200, 163),
                   "uri": "https://example.org/biddoc/1779359680.pdf"})
    p.insert_text((40, 180), "Qualification Criteria:1793284466.pdf", fontsize=9)
    p.insert_link({"kind": pymupdf.LINK_URI, "from": pymupdf.Rect(150, 171, 250, 183),
                   "uri": "https://example.org/biddoc/1793284466.pdf"})
    d.save(path)


def _plain_pdf(path, text):
    d = pymupdf.open()
    d.new_page().insert_text((72, 100), text, fontsize=10)
    d.save(path)


def test_link_file_name():
    assert C.link_file_name("https://x/resources/bid-1/1779359673.pdf") == "1779359673.pdf"
    assert C.link_file_name("https://x/slafds?fileDownloadPath=A/B/SOW_a7_Shivk.pdf") == "SOW_a7_Shivk.pdf"
    assert C.link_file_name("https://x/downloadCAApprovalQCBS/9351453") is None
    assert C.link_file_name(None) is None
    assert C.link_file_name("https://x/slafds?fileDownloadPath=A/BGFORMAT_b0_Asst.docx") == "BGFORMAT_b0_Asst.docx"
    assert C.bid_number_of("GEM-2026-B-8270550") == "GEM/2026/B/8270550"
    assert C.bid_number_of("GEM/2026") is None


def test_scan(tmp_path, capsys):
    root = tmp_path / "documents"
    ok = root / "GEM-2026-B-1111111"
    ok.mkdir(parents=True)
    _bid_pdf(ok / "GeM-Bidding-1.pdf", "GEM/2026/B/1111111", "https://example.org/x?fileDownloadPath=P/ATC_1.pdf")
    _plain_pdf(ok / "ATC_1.pdf", "2. ELIGIBILITY CRITERIA")
    _plain_pdf(ok / "1793284466.pdf", "Qualification criteria")
    _plain_pdf(ok / "corrigendum.pdf", "Corrigendum 1")
    missing = root / "GEM-2026-B-2222222"
    missing.mkdir()
    _bid_pdf(missing / "GeM-Bidding-2.pdf", "GEM/2026/B/2222222", "https://example.org/x?fileDownloadPath=P/ATC_2.pdf")
    wrong = root / "GEM-2026-B-3333333"
    wrong.mkdir()
    _bid_pdf(wrong / "GeM-Bidding-3.pdf", "GEM/2026/B/3333334")             # a mistyped folder name
    (root / "notes").mkdir()

    report_file = tmp_path / "report.txt"
    assert C.main(["--out", str(report_file), str(root)]) == 0
    assert "Wrote" in capsys.readouterr().out
    out = report_file.read_text(encoding="utf-8")
    assert "…" in out                                               # written in UTF-8 by the script itself
    cat = json.loads((root / "catalogue.json").read_text(encoding="utf-8"))
    by = {e["folder"]: e for e in cat["folders"]}

    assert by["GEM-2026-B-1111111"]["bid"] == "GeM-Bidding-1.pdf"
    assert by["GEM-2026-B-1111111"]["others"] == ["corrigendum.pdf"]
    refs = next(i for i in by["GEM-2026-B-1111111"]["pdfs"] if i["file"] == "GeM-Bidding-1.pdf")["refers_to"]
    assert [(r["title"], r["status"], r["needed"]) for r in refs] == [
        ("Buyer uploaded ATC document", "present", True), ("Payment Terms", "MISSING", False),
        ("Qualification Criteria", "present", True)]                             # can hold eligibility
    assert "BID          GeM-Bidding-1.pdf" in out and "referred to  ATC_1.pdf" in out

    problems = cat["problems"]
    assert "GEM-2026-B-2222222: needed document missing: Buyer uploaded ATC document (page 1, file ATC_2.pdf)" in problems
    assert "GEM-2026-B-3333333: GeM-Bidding-3.pdf is bid GEM/2026/B/3333334, not GEM/2026/B/3333333" in problems
    assert "GEM-2026-B-3333333: no bid PDF of GEM/2026/B/3333333 in the folder" in problems
    assert "notes: the folder's name is not GEM-YYYY-B-NNNNNNN" in problems
    assert not any("Payment Terms" in p for p in problems)                       # not needed: no problem
    assert f"problems: {len(problems)}" in out


def test_links_that_cannot_be_checked(tmp_path, capsys):
    root = tmp_path / "documents"
    f = root / "GEM-2026-B-4444444"
    f.mkdir(parents=True)
    _bid_pdf(f / "bid.pdf", "GEM/2026/B/4444444", "https://example.org/bidding/downloadBuyerDoc/4444444")
    g = root / "GEM-2026-B-5555555"
    g.mkdir()
    _bid_pdf(g / "bid.pdf", "GEM/2026/B/5555555")                          # a copy that lost its links
    assert C.main([str(root)]) == 0
    problems = json.loads((root / "catalogue.json").read_text(encoding="utf-8"))["problems"]
    assert any("4444444: needed document with a link that names no file: Buyer uploaded ATC document" in p
               for p in problems)
    assert "GEM-2026-B-5555555: needed document with no link in the bid's copy: Buyer uploaded ATC document (page 1)" \
        in problems


def test_no_documents_folder(tmp_path, capsys):
    assert C.main([str(tmp_path / "none")]) == 1
    assert C.main(["--out"]) == 2


def test_identical_misplaced_and_other_files(tmp_path):
    root = tmp_path / "documents"
    a = root / "GEM-2026-B-6666666"
    a.mkdir(parents=True)
    _bid_pdf(a / "bid.pdf", "GEM/2026/B/6666666")
    _plain_pdf(a / "1.pdf", "the same page")
    (a / "2.pdf").write_bytes((a / "1.pdf").read_bytes())          # the same file under two names
    _plain_pdf(a / "new-GTC-on-1774431996.pdf", "general terms")
    (a / "corrigendum_details.png").write_bytes(b"not a pdf")
    b = root / "GEM-2026-B-7777777"
    b.mkdir()
    _bid_pdf(b / "bid.pdf", "GEM/2026/B/7777777")
    (b / "1793284447.pdf").write_bytes((a / "1.pdf").read_bytes())  # a file of folder A, saved in folder B
    assert C.main([str(root)]) == 0
    cat = json.loads((root / "catalogue.json").read_text(encoding="utf-8"))
    problems = cat["problems"]
    folder_a = next(e for e in cat["folders"] if e["folder"] == "GEM-2026-B-6666666")
    assert folder_a["notes"] == ["identical files (same SHA-256): 1.pdf, 2.pdf"]      # a note, not a problem
    assert not any("identical files" in p for p in problems)
    assert any(p.startswith("GEM-2026-B-6666666: new-GTC-on-1774431996.pdf looks like GeM's General Terms")
               for p in problems)
    assert any(p.startswith("GEM-2026-B-6666666: corrigendum_details.png is a picture") for p in problems)
    assert ("the same file is in 2 bid folders: GEM-2026-B-6666666\\1.pdf, GEM-2026-B-6666666\\2.pdf, "
            "GEM-2026-B-7777777\\1793284447.pdf") in problems
    assert next(e for e in cat["folders"] if e["folder"] == "GEM-2026-B-6666666")["not_pdf"] == ["corrigendum_details.png"]


def test_a_word_file_and_a_corrigendum(tmp_path):
    root = tmp_path / "documents"
    f = root / "GEM-2026-B-8888888"
    f.mkdir(parents=True)
    _bid_pdf(f / "bid.pdf", "GEM/2026/B/8888888", "https://example.org/x?fileDownloadPath=P/BGFORMAT_1.docx")
    (f / "BGFORMAT_1.docx").write_bytes(b"PK word")
    (f / "1793284466.pdf").write_bytes((f / "bid.pdf").read_bytes()[:0] or b"%PDF-1.4")       # a stand-in
    (f / "corrigendum.txt").write_text("Corrigendum Details\nModified On: 2026-11-20 16:15:06  Bid extended to "
                                       "2027-01-20 09:00:00\nBid Opening Date: 2027-01-21 09:00:00\n", encoding="utf-8")
    assert C.main([str(root)]) == 0
    cat = json.loads((root / "catalogue.json").read_text(encoding="utf-8"))
    e = cat["folders"][0]
    assert e["not_pdf"] == ["BGFORMAT_1.docx"]                                   # corrigendum.txt is not listed
    assert e["corrigendum"]["current_end"] == "2027-01-20 09:00:00"
    assert e["corrigendum"]["current_opening"] == "2027-01-21 09:00:00"
    assert e["corrigendum"]["changes"] == [{"modified_on": "2026-11-20 16:15:06",
                                            "bid_extended_to": "2027-01-20 09:00:00",
                                            "bid_opening": "2027-01-21 09:00:00"}]
    refs = next(i for i in e["pdfs"] if i["file"] == "bid.pdf")["refers_to"]
    assert refs[0]["status"] == "present" and refs[0]["link_file"] == "BGFORMAT_1.docx"
    assert not any("BGFORMAT" in p for p in cat["problems"])


def test_the_latest_change_decides_not_the_first_in_the_text(tmp_path):
    p = tmp_path / "corrigendum.txt"
    p.write_text("Corrigendum Details\nModified On: 2026-12-02 18:47:25\nBid extended to 2027-01-04 15:00:00\n \n"
                 "Bid Opening Date: 2027-01-05 15:00:00\nModified On: 2026-12-02 18:44:53\n"
                 "Bid extended to 2026-12-05 18:00:00 (Auto Extension)\n \n"
                 "Bid Opening Date: 2026-12-06 18:00:00 (Auto Extension)\n", encoding="utf-8")
    c = C.read_corrigendum(str(p))
    assert (c["current_end"], c["current_opening"]) == ("2027-01-04 15:00:00", "2027-01-05 15:00:00")
    assert [x["modified_on"] for x in c["changes"]] == ["2026-12-02 18:47:25", "2026-12-02 18:44:53"]
    p.write_text("Modified On: 2026-10-07 14:56:00\nBid extended to 2026-11-23 12:00:00\n"
                 "Modified On: 2026-11-20 17:26:41\nBid extended to 2027-01-05 12:00:00\n", encoding="utf-8")
    assert C.read_corrigendum(str(p))["current_end"] == "2027-01-05 12:00:00"           # oldest listed first
