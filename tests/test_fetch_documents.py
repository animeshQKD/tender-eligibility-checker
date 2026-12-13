"""fetch_documents.py with the network replaced by fake answers (no request leaves the test)."""
import json

import pymupdf

import fetch_documents as F


def _bid_bytes(number, atc_uri):
    d = pymupdf.open()
    p = d.new_page()
    p.insert_text((300, 50), f"Bid Number: {number}", fontsize=9)
    p.insert_text((40, 100), "Buyer Added Bid Specific Terms and Conditions", fontsize=9)
    p.insert_text((40, 120), "Buyer Added Bid Specific ATC", fontsize=9)
    p.insert_text((40, 140), "Buyer uploaded ATC document Click here to view the file.", fontsize=9)
    p.insert_link({"kind": pymupdf.LINK_URI, "from": pymupdf.Rect(160, 131, 260, 143), "uri": atc_uri})
    p.insert_text((40, 160), "Payment Terms:1779359680.pdf", fontsize=9)                  # not needed
    p.insert_link({"kind": pymupdf.LINK_URI, "from": pymupdf.Rect(120, 151, 200, 163),
                   "uri": "https://example.org/biddoc/1779359680.pdf"})
    return d.tobytes()


def _setup(tmp_path, answers, bids):
    root = tmp_path / "documents"
    root.mkdir()
    (root / "bids_to_fetch.json").write_text(json.dumps({"bids": bids}), encoding="utf-8")
    calls = []

    def fake_get(url):
        calls.append(url)
        return answers[url]
    return root, calls, fake_get


def test_downloads_the_bid_and_its_needed_documents(tmp_path, monkeypatch, capsys):
    bid_url, atc = "https://example.org/showbidDocument/1", "https://example.org/x?fileDownloadPath=P/ATC_1.pdf"
    answers = {bid_url: (_bid_bytes("GEM/2026/B/1111111", atc), "GeM-Bidding-1.pdf", "application/pdf"),
               atc: (b"%PDF-1.4 atc", None, "application/pdf")}
    root, calls, fake = _setup(tmp_path, answers, [{"bid": "GEM/2026/B/1111111", "folder": "GEM-2026-B-1111111",
                                                    "bid_url": bid_url}])
    monkeypatch.setattr(F, "get", fake)
    assert F.main([str(root)]) == 0
    folder = root / "GEM-2026-B-1111111"
    assert sorted(p.name for p in folder.iterdir()) == ["ATC_1.pdf", "GeM-Bidding-1.pdf"]
    assert calls == [bid_url, atc]                                   # payment terms: not needed, not asked for
    out = capsys.readouterr().out
    assert "Nothing to download by hand." in out
    calls.clear()
    assert F.main([str(root)]) == 0                                  # a second run asks for nothing
    assert calls == []


def test_a_web_page_instead_of_a_file_is_not_saved(tmp_path, monkeypatch, capsys):
    bid_url = "https://example.org/showbidDocument/2"
    answers = {bid_url: (b"<html><script>bot check</script></html>", None, "text/html")}
    root, calls, fake = _setup(tmp_path, answers, [{"bid": "GEM/2026/B/2222222", "folder": "GEM-2026-B-2222222",
                                                    "bid_url": bid_url}])
    monkeypatch.setattr(F, "get", fake)
    assert F.main([str(root)]) == 0
    assert list((root / "GEM-2026-B-2222222").iterdir()) == []
    out = capsys.readouterr().out
    assert "1 to download by hand" in out and "GeM answered with a web page, not a PDF" in out


def test_stops_after_three_failures_at_the_start(tmp_path, monkeypatch, capsys):
    bids = [{"bid": f"GEM/2026/B/{n}", "folder": f"GEM-2026-B-{n}", "bid_url": f"https://example.org/{n}"}
            for n in range(3333331, 3333336)]
    answers = {b["bid_url"]: (b"<html>check</html>", None, "text/html") for b in bids}
    root, calls, fake = _setup(tmp_path, answers, bids)
    monkeypatch.setattr(F, "get", fake)
    assert F.main([str(root)]) == 0
    assert len(calls) == 3
    assert "Stopped: the first requests all failed" in capsys.readouterr().out


def test_file_kinds_and_names():
    assert F.is_file_of_kind(b"%PDF-1.7 ...", "a.pdf") and not F.is_file_of_kind(b"  <html>", "a.pdf")
    assert F.is_file_of_kind(b"PK\x03\x04", "a.docx") and not F.is_file_of_kind(b"<html>", "a.xlsx")
    assert F.safe_name('a/b\\c:d*e?.pdf') == "c_d_e_.pdf"
    assert F.safe_name("") == "download"


def test_no_list(tmp_path):
    assert F.main([str(tmp_path)]) == 1


def test_with_all_the_documents_left_out_are_downloaded_too(tmp_path, monkeypatch, capsys):
    bid_url, atc = "https://example.org/showbidDocument/1", "https://example.org/x?fileDownloadPath=P/ATC_1.pdf"
    pay = "https://example.org/biddoc/1779359680.pdf"
    answers = {bid_url: (_bid_bytes("GEM/2026/B/1111111", atc), "GeM-Bidding-1.pdf", "application/pdf"),
               atc: (b"%PDF-1.4 atc", None, "application/pdf"), pay: (b"%PDF-1.4 pay", None, "application/pdf")}
    root, calls, fake = _setup(tmp_path, answers, [{"bid": "GEM/2026/B/1111111", "folder": "GEM-2026-B-1111111",
                                                    "bid_url": bid_url}])
    monkeypatch.setattr(F, "get", fake)
    assert F.main([str(root)]) == 0 and pay not in calls
    calls.clear()
    assert F.main(["--all", str(root)]) == 0
    assert calls == [pay]                                            # the bid and its ATC are here already
    assert (root / "GEM-2026-B-1111111" / "1779359680.pdf").read_bytes() == b"%PDF-1.4 pay"


def test_with_all_a_view_file_link_and_an_unlisted_folder_are_fetched(tmp_path, monkeypatch, capsys):
    view = "https://bidplus.gem.gov.in/resources/viewFile/8811"
    gtc = "https://assets-bg.gem.gov.in/resources/upload/shared_doc/GTC/GTC.pdf"
    d = pymupdf.open()
    p = d.new_page()
    p.insert_text((300, 50), "Bid Number: GEM/2026/B/2222222", fontsize=9)
    p.insert_text((40, 100), "Qualification Methodology Document | View File", fontsize=9)
    p.insert_link({"kind": pymupdf.LINK_URI, "from": pymupdf.Rect(250, 91, 300, 103), "uri": view})
    p.insert_text((40, 300), "General Terms and Conditions", fontsize=9)
    p.insert_link({"kind": pymupdf.LINK_URI, "from": pymupdf.Rect(40, 291, 200, 303), "uri": gtc})
    root, calls, fake = _setup(tmp_path, {view: (b"%PDF-1.4 method", None, "application/pdf")}, [])
    folder = root / "GEM-2026-B-2222222"                            # made by hand: not in the list
    folder.mkdir()
    (folder / "GeM-Bidding-2.pdf").write_bytes(d.tobytes())
    monkeypatch.setattr(F, "get", fake)
    assert F.main(["--all", str(root)]) == 0
    assert calls == [view]                                           # GeM's GTC is never fetched
    assert (folder / "linked_p1_1.pdf").read_bytes() == b"%PDF-1.4 method"
    calls.clear()
    assert F.main(["--all", str(root)]) == 0                         # a second run saves nothing new
    assert "a link on page 1 already here (linked_p1_1.pdf)" in capsys.readouterr().out
    assert sorted(x.name for x in folder.iterdir()) == ["GeM-Bidding-2.pdf", "linked_p1_1.pdf"]


def test_a_link_every_bid_form_has_is_not_fetched(tmp_path, monkeypatch, capsys):
    # GeM's ".../bidding/downloadOmppdfile/" is on page 4 of every bid form and answers with its login page
    omp = "https://bidplus.gem.gov.in/bidding/downloadOmppdfile/"
    root, calls, fake = _setup(tmp_path, {}, [])
    for n in range(1, 4):
        d = pymupdf.open()
        p = d.new_page()
        p.insert_text((300, 50), f"Bid Number: GEM/2026/B/333333{n}", fontsize=9)
        p.insert_text((40, 100), "Office memorandum on public procurement: click to download", fontsize=9)
        p.insert_link({"kind": pymupdf.LINK_URI, "from": pymupdf.Rect(300, 91, 400, 103), "uri": omp})
        folder = root / f"GEM-2026-B-333333{n}"
        folder.mkdir()
        (folder / f"GeM-Bidding-{n}.pdf").write_bytes(d.tobytes())
    monkeypatch.setattr(F, "get", fake)
    assert F.main(["--all", str(root)]) == 0
    assert calls == []
    assert "Nothing to download by hand." in capsys.readouterr().out


def test_a_document_link_without_a_file_name_is_not_saved_twice(tmp_path, monkeypatch, capsys):
    bid_url, ca = "https://example.org/showbidDocument/1", "https://bidplus.gem.gov.in/bidding/downloadCAApproval/1"
    d = pymupdf.open()
    p = d.new_page()
    p.insert_text((300, 50), "Bid Number: GEM/2026/B/4444444", fontsize=9)
    p.insert_text((40, 100), "Buyer uploaded ATC document Click here to view the file.", fontsize=9)
    p.insert_link({"kind": pymupdf.LINK_URI, "from": pymupdf.Rect(160, 91, 260, 103), "uri": ca})
    answers = {bid_url: (d.tobytes(), "GeM-Bidding-4.pdf", "application/pdf"),
               ca: (b"%PDF-1.4 ca", "1796360501_x.pdf", "application/pdf")}
    root, calls, fake = _setup(tmp_path, answers, [{"bid": "GEM/2026/B/4444444", "folder": "GEM-2026-B-4444444",
                                                    "bid_url": bid_url}])
    monkeypatch.setattr(F, "get", fake)
    assert F.main([str(root)]) == 0
    assert "saved (1796360501_x.pdf" in capsys.readouterr().out
    assert F.main([str(root)]) == 0
    assert "already here (1796360501_x.pdf)" in capsys.readouterr().out
