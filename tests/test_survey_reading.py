"""survey_reading.py on synthetic folders: development bids only, held-out ones refused."""
import json
import zipfile

import pymupdf

import survey_reading as S


def _pdf(path, lines):
    d = pymupdf.open()
    p = d.new_page()
    for i, t in enumerate(lines):
        p.insert_text((72, 100 + 18 * i), t, fontsize=10)
    d.save(path)


def _docx(path, paras):
    body = "".join(f"<w:p><w:r><w:t>{t}</w:t></w:r></w:p>" for t in paras)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("word/document.xml", f'<w:document xmlns:w="x"><w:body>{body}</w:body></w:document>')


def _root(tmp_path):
    root = tmp_path / "documents"
    dev, held = root / "GEM-2026-B-1000001", root / "GEM-2026-B-2000002"
    dev.mkdir(parents=True)
    held.mkdir()
    (root / "sets.json").write_text(json.dumps({"development": ["GEM/2026/B/1000001"],
                                                "held_out": ["GEM/2026/B/2000002"]}), encoding="utf-8")
    _pdf(dev / "bid.pdf", ["Bid Number: GEM/2026/B/1000001", "Bid Details"])
    _pdf(dev / "atc.pdf", ["2. ELIGIBILITY CRITERIA:",
                           "a) The bidder must have seven years of experience in the field.",
                           "3. PAYMENT TERMS", "a) No advance payment."])
    (dev / "copy.pdf").write_bytes((dev / "atc.pdf").read_bytes())
    _docx(dev / "form.docx", ["Bank guarantee format", "Bidders not blacklisted &amp; with a turnover of Rs. 1 crore."])
    (dev / "old.doc").write_bytes(b"\xd0\xcf\x11\xe0")
    (dev / "price.xlsx").write_bytes(b"PK")
    _pdf(held / "secret.pdf", ["held out"])
    return root


def test_surveys_a_development_bid(tmp_path, capsys):
    root = _root(tmp_path)
    out = tmp_path / "s.txt"
    assert S.main(["--root", str(root), "--out", str(out)]) == 0
    text = out.read_text(encoding="utf-8")
    assert "bid.pdf: GeM's bid form" in text
    assert "copy.pdf: the same file as atc.pdf (not read again)" in text
    assert "passages that speak of eligibility: 1" in text and "seven years of experience" in text
    assert "form.docx: Word file, 2 paragraphs" in text and "not blacklisted & with a turnover" in text
    assert "\n    outline: " in text                 # its clauses come from reader.py, tested on its own
    assert "old.doc: old Word .doc file: not read" in text and "price.xlsx: spreadsheet: not read" in text
    assert "secret" not in text and "GEM-2026-B-2000002" not in text


def test_a_held_out_bid_is_refused(tmp_path, capsys):
    root = _root(tmp_path)
    assert S.main(["--root", str(root), "GEM/2026/B/2000002"]) == 3
    assert "Held out, not read: GEM-2026-B-2000002" in capsys.readouterr().out
    assert S.main(["--root", str(root), "GEM-2026-B-9999999"]) == 3


def test_needs_sets_json(tmp_path, capsys):
    assert S.main(["--root", str(tmp_path)]) == 1


def test_ocr_asked_for_but_not_set_up_stops_before_reading(tmp_path, capsys, monkeypatch):
    root = _root(tmp_path)
    monkeypatch.setattr(S.ocr_module, "available", lambda *a: False)
    out = tmp_path / "s.txt"
    assert S.main(["--root", str(root), "--ocr", "--out", str(out)]) == 1
    assert "run  python fetch_ocr_data.py  first" in capsys.readouterr().out
    assert not out.exists()
