"""survey_criteria.py: development bids only; one line per criterion from the bid form's fields."""
import json

import pymupdf

import survey_criteria as S


def _root(tmp_path):
    root = tmp_path / "documents"
    for n in ("1111111", "2222222"):
        (root / f"GEM-2026-B-{n}").mkdir(parents=True)
    d = pymupdf.open()
    p = d.new_page()
    p.insert_text((300, 50), "Bid Number: GEM/2026/B/1111111", fontsize=9)
    (root / "GEM-2026-B-1111111" / "GeM-Bidding-1.pdf").write_bytes(d.tobytes())
    (root / "sets.json").write_text(json.dumps({"development": ["GEM/2026/B/1111111"],
                                                "held_out": ["GEM/2026/B/2222222"]}), encoding="utf-8")
    return root


def test_a_held_out_bid_is_refused(tmp_path, capsys):
    root = _root(tmp_path)
    assert S.main(["--root", str(root), "GEM/2026/B/2222222"]) == 3
    assert "Held out, not read" in capsys.readouterr().out


def test_a_development_bid_is_listed(tmp_path, capsys):
    root = _root(tmp_path)
    out = tmp_path / "c.txt"
    assert S.main(["--root", str(root), "--out", str(out)]) == 0
    assert out.read_text(encoding="utf-8").startswith(
        "GEM/2026/B/1111111 (GeM-Bidding-1.pdf): 0 criteria from the bid form's fields and GeM's standard clauses")


def test_with_a_model_the_buyer_documents_are_read_and_reported(tmp_path, monkeypatch):
    import llm
    root = _root(tmp_path)
    folder = root / "GEM-2026-B-1111111"
    d = pymupdf.open()
    p = d.new_page()
    p.insert_text((50, 80), "14. Office Location: The bidder must have an operational office in Delhi.", fontsize=10)
    data = d.tobytes()                       # (two tobytes() calls give different bytes)
    (folder / "ATC_1.pdf").write_bytes(data)
    (folder / "copy_of_ATC.pdf").write_bytes(data)                            # the same file: read once
    (folder / "wages.xlsx").write_bytes(b"PK")
    reply = json.dumps({"criteria": [{"passage": "D2-p1-1", "kind": "office location",
                                      "requirement": "The bidder must have an operational office in Delhi"}]})

    class Fake:
        def invoke(self, messages):
            return type("R", (), {"content": reply})()
    monkeypatch.setattr(llm, "text_llm", lambda **kw: Fake())
    out = tmp_path / "m.txt"
    assert S.main(["--root", str(root), "--model", "--out", str(out)]) == 0
    text = out.read_text(encoding="utf-8")
    assert "1 criterion from the bid form's fields and GeM's standard clauses and the model" in text
    assert ("model: 1 passages, 1 sent in 1 calls (0 replies cut off, 0 not JSON, 0 batches split); 1 proposed, "
            "1 kept; dropped: none") in text
    assert "wages.xlsx: not read (not a PDF or .docx)" in text
    assert "1. office location | The bidder must have an operational office in Delhi | ATC_1.pdf, p1 | model" in text
