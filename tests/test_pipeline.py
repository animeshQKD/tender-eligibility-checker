"""pipeline.py: the buyer's other files as sources, the held-out guard, a pasted corrigendum (invented texts)."""
import json
import zipfile

import catalogue
import pipeline


def _docx(path, paragraphs):
    body = "".join(f"<w:p><w:r><w:t>{p}</w:t></w:r></w:p>" for p in paragraphs)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("word/document.xml", '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/'
                   f'2006/main"><w:body>{body}</w:body></w:document>')


def test_other_files_are_read_once_and_the_rest_named(tmp_path):
    a, b = tmp_path / "atc.docx", tmp_path / "copy of atc.docx"
    _docx(a, ["The bidder shall have a valid PSARA licence for Delhi."])
    b.write_bytes(a.read_bytes())                                   # the same file twice: read once
    (tmp_path / "rates.xlsx").write_bytes(b"not read")
    (tmp_path / "broken.pdf").write_bytes(b"not a PDF")
    sources, notes = pipeline.buyer_sources("bid.pdf", [], [str(p) for p in sorted(tmp_path.iterdir())])
    assert [s["file"] for s in sources] == ["atc.docx"]
    assert notes == ["broken.pdf: could not be read (FileDataError)", "rates.xlsx: not read (not a PDF or .docx)"]


def test_a_held_out_bid_is_refused(tmp_path):
    (tmp_path / "sets.json").write_text(json.dumps({"development": ["GEM-2026-B-1"], "held_out": ["GEM-2026-B-2"]}))
    assert pipeline._held_out("GEM/2026/B/2", str(tmp_path)) and not pipeline._held_out("GEM/2026/B/1", str(tmp_path))
    assert not pipeline._held_out("GEM/2026/B/2", str(tmp_path / "nowhere"))


def test_a_pasted_corrigendum_is_read_like_the_file():
    text = ("Modified On: 2026-11-28 18:44:53\nBid extended to 2026-12-05 18:00:00\nBid Opening Date: 2026-12-06 "
            "18:00:00\nModified On: 2026-12-02 18:47:25\nBid extended to 2027-01-04 15:00:00\n"
            "Bid Opening Date: 2027-01-05 15:00:00\n")
    c = catalogue.parse_corrigendum(text)
    assert (c["current_end"], c["current_opening"]) == ("2027-01-04 15:00:00", "2027-01-05 15:00:00")
