"""app.py's handler, without a browser and without a model: its answers, and that the uploads are deleted."""
import json
import shutil

import pytest

import app
import company_profile as P


@pytest.fixture(autouse=True)
def no_ocr_fetch(monkeypatch):
    monkeypatch.setattr(app, "_OCR", [False])          # tests never download Tesseract's file


@pytest.fixture
def fake_check(monkeypatch):
    import datetime
    seen = {}

    def check(bid_path, docs, profile, model, corrigendum, ocr=False):
        seen.update(bid=bid_path, docs=docs, model=model, company=profile["company"]["Name"], ocr=ocr)
        facts = {"bid_number": "GEM/2026/B/1", "amended": [], "service": {"value": "x"},
                 "dated": {"value": datetime.date(2026, 12, 1), "where": "p1"},
                 "bid_end": {"value": datetime.datetime(2027, 1, 4, 15), "where": "p1"},
                 "bid_opening": {"value": datetime.datetime(2027, 1, 5, 15), "where": "p1"}}
        mx = [{c: "" for c in app.matrix.COLUMNS} | {"No.": 1, "Verdict": "Met", "Criterion": "PAN"}]
        return {"facts": facts, "matrix": mx, "summary": app.matrix.summary(mx), "notes": ["a.xlsx: not read"],
                "sources": []}
    monkeypatch.setattr(app.pipeline, "check", check)
    return seen


def _copy(tmp_path, name, content=b"%PDF-1.4"):
    p = tmp_path / name
    p.write_bytes(content)
    return str(p)


def test_a_check_with_an_invented_company_deletes_the_uploads(tmp_path, fake_check):
    bid, doc = _copy(tmp_path, "bid.pdf"), _copy(tmp_path, "atc.pdf")
    summary, rows, xlsx, notes = app.run(bid, [doc], "", list(app.INVENTED)[1], None, False)
    assert summary.startswith("## Bid\n**GEM/2026/B/1** for **Invented Company B Private Limited**")
    assert rows[0][:2] == [1, "PAN"] and xlsx.endswith("matrix_GEM-2026-B-1.xlsx")
    assert "The language model was not used" in notes and "a.xlsx: not read" in notes
    assert "Your uploaded files have been deleted; upload them again for another check." in notes
    assert not (tmp_path / "bid.pdf").exists() and not (tmp_path / "atc.pdf").exists()
    assert fake_check["model"] is None
    shutil.rmtree(xlsx.rsplit("matrix_", 1)[0], ignore_errors=True)


def test_an_own_profile_with_problems_is_sent_back_and_deleted(tmp_path, fake_check):
    bid = _copy(tmp_path, "bid.pdf")
    prof = tmp_path / "mine.json"
    prof.write_text(json.dumps({"company": {"Name": "X"}}), encoding="utf-8")
    summary, rows, xlsx, _ = app.run(bid, None, "", app.OWN, str(prof), False)
    assert summary.startswith("The profile has 9 problem(s)") and "- Company, Constitution: is empty" in summary
    assert (rows, xlsx) == ([], None) and not prof.exists() and not (tmp_path / "bid.pdf").exists()
    assert fake_check == {}


def test_missing_inputs_and_an_absent_model(tmp_path, fake_check):
    assert app.run(None, None, "", list(app.INVENTED)[0], None, True)[0] == "Upload the GeM bid form (PDF) first."
    bid = _copy(tmp_path, "bid.pdf")
    assert app.run(bid, None, "", app.OWN, None, True)[0].startswith("Upload your company's profile")
    bid = _copy(tmp_path, "bid.pdf")
    out = app.run(bid, None, "", list(app.INVENTED)[0], None, True,
                  model_factory=lambda: (None, "The language model is not available (no key)"))
    assert "The language model is not available (no key)" in out[3]


def test_the_empty_template_is_a_profile_workbook():
    path = app.template()
    assert P.check(P.load(path))[0] == "Company, Name: is empty"
    shutil.rmtree(path.rsplit("company_profile.xlsx", 1)[0], ignore_errors=True)


def test_the_page_builds():
    pytest.importorskip("gradio")
    assert app.build() is not None


def test_a_file_deleted_by_an_earlier_check_is_asked_for_again(tmp_path, fake_check):
    bid = _copy(tmp_path, "bid.pdf")
    app.run(bid, None, "", list(app.INVENTED)[0], None, False)          # the first check deletes bid.pdf
    doc = _copy(tmp_path, "atc.pdf")
    summary = app.run(bid, [doc], "", list(app.INVENTED)[0], None, False)[0]   # the page still names bid.pdf
    assert summary == "bid.pdf: deleted after the previous check, as every upload is. Upload it again."
    assert not (tmp_path / "atc.pdf").exists()                          # the new upload is deleted too


def test_a_failing_check_says_so_and_deletes_the_uploads(tmp_path, monkeypatch):
    def broken(*a, **k):
        raise ConnectionError("lost")
    monkeypatch.setattr(app.pipeline, "check", broken)
    bid = _copy(tmp_path, "bid.pdf")
    summary = app.run(bid, None, "", list(app.INVENTED)[0], None, False)[0]
    assert summary.startswith("The check stopped (ConnectionError).") and not (tmp_path / "bid.pdf").exists()


def test_uploads_beyond_the_limits_are_refused_and_deleted(tmp_path, fake_check, monkeypatch):
    import pymupdf
    pdf = tmp_path / "bid.pdf"
    doc = pymupdf.open()
    for _ in range(3):
        doc.new_page()
    doc.save(pdf)
    monkeypatch.setattr(app, "MAX_PAGES", 2)
    summary = app.run(str(pdf), None, "", list(app.INVENTED)[0], None, False)[0]
    assert summary == "The PDFs have 3 pages together; at most 2 can be checked at once."
    assert not pdf.exists() and fake_check == {}
    monkeypatch.setattr(app, "MAX_OTHER_FILES", 1)
    docs = [_copy(tmp_path, "a.pdf"), _copy(tmp_path, "b.pdf")]
    assert app.run(_copy(tmp_path, "bid.pdf"), docs, "", list(app.INVENTED)[0], None, False)[0] == \
        "At most 1 other documents can be checked at once (2 uploaded)."


def test_without_ocr_the_notes_say_so(tmp_path, fake_check):
    notes = app.run(_copy(tmp_path, "bid.pdf"), None, "", list(app.INVENTED)[0], None, False)[3]
    assert "Scanned pages (pictures of text) were not read: OCR is not set up here." in notes
    assert fake_check["ocr"] is False
