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


def _data_url(path):
    import base64
    return "data:application/pdf;base64," + base64.b64encode(open(path, "rb").read()).decode()


def test_the_mcp_tool_answers_in_json_and_keeps_nothing(tmp_path, fake_check, monkeypatch):
    import json
    monkeypatch.setattr(app.tempfile, "tempdir", str(tmp_path))      # every mkdtemp of the call goes here
    bid = _copy(tmp_path, "bid.pdf")
    out = json.loads(app.check_bid(_data_url(bid), _data_url(bid), "", "B", "", False))
    assert out["summary"].startswith("Bid")
    assert out["rows"] and set(out["rows"][0]) == set(app.SHOWN)
    assert "Your uploaded files have been deleted; upload them again for another check." in out["notes"]
    assert fake_check["company"] == "Invented Company B Private Limited" and len(fake_check["docs"]) == 1
    assert not [p for p in tmp_path.iterdir() if p.name.startswith(("mcp-", "matrix-"))]   # nothing kept


def test_the_mcp_tool_refuses_what_it_cannot_use(tmp_path, fake_check):
    import json
    bid = _data_url(_copy(tmp_path, "bid.pdf"))
    assert json.loads(app.check_bid(bid, "", "", "D", "", False))["summary"] == \
        'company must be "A", "B", "C" or "own".'
    out = json.loads(app.check_bid("C:/a/local/file.pdf", "", "", "A", "", False))["summary"]
    assert out.startswith("A document could not be fetched (ValueError: give each document as an https:// link")
    out = json.loads(app.check_bid("data:text/plain;base64,aGk=", "", "", "A", "", False))["summary"]
    assert "of a PDF (application/pdf) or a .docx" in out
    own = json.loads(app.check_bid(bid, "", "", "own", "{}", False))["summary"]
    assert own.startswith("The profile has") or own.startswith("The profile could not be read")
    assert fake_check == {}


def test_the_page_has_one_api_endpoint_the_mcp_tool():
    info = app.build().get_api_info()
    assert list(info["named_endpoints"]) == ["/check_bid"]
    params = [p["parameter_name"] for p in info["named_endpoints"]["/check_bid"]["parameters"]]
    assert params == ["bid_form", "other_documents", "corrigendum", "company", "profile_json", "use_model"]


def test_the_sweep_deletes_only_the_apps_old_folders(tmp_path, monkeypatch):
    import os
    import time
    monkeypatch.setattr(app.tempfile, "tempdir", str(tmp_path))
    for name, age in (("matrix-old", 4000), ("matrix-new", 10), ("profile-old", 4000), ("other-old", 4000)):
        (tmp_path / name).mkdir()
        t = time.time() - age
        os.utime(tmp_path / name, (t, t))
    assert app.sweep() == 2
    assert sorted(p.name for p in tmp_path.iterdir()) == ["matrix-new", "other-old"]


def test_try_mcp_sends_data_urls_and_refuses_held_out_bids(tmp_path):
    import json
    import try_mcp
    root = tmp_path / "documents"
    (root / "GEM-2026-B-2").mkdir(parents=True)
    (root / "sets.json").write_text(json.dumps({"development": [], "held_out": ["GEM/2026/B/2"]}), encoding="utf-8")
    pdf = root / "GEM-2026-B-2" / "x.pdf"
    pdf.write_bytes(b"%PDF-1.4")
    assert try_mcp.data_url(str(pdf)) == "data:application/pdf;base64,JVBERi0xLjQ="
    assert try_mcp.held_out(str(pdf), str(root)) is True
    assert try_mcp.held_out(str(tmp_path / "GEM-2026-B-3" / "x.pdf"), str(root)) is False
    assert try_mcp.tool_name(["tender_eligibility_checker_check_bid"]) == "tender_eligibility_checker_check_bid"
    assert try_mcp.tool_name(["check_bid"]) == "check_bid" and try_mcp.tool_name(["other"]) == ""
