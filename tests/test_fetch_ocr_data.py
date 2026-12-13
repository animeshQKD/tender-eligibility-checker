"""fetch_ocr_data.py without the network: Python's own urllib, the file kept only if it is the right one."""
import hashlib
import io

import fetch_ocr_data as F


class _Answer(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


def _serve(monkeypatch, tmp_path, data):
    monkeypatch.setattr(F, "FOLDER", str(tmp_path / "tessdata"))
    monkeypatch.setitem(F.FILES, "eng", ("https://example.test/eng.traineddata",
                                         hashlib.sha256(b"the right file").hexdigest(), 14))
    asked = []
    monkeypatch.setattr(F.urllib.request, "urlopen", lambda req, timeout: asked.append(req) or _Answer(data))
    return asked


def test_the_right_file_is_saved_without_the_requests_package(monkeypatch, tmp_path, capsys):
    asked = _serve(monkeypatch, tmp_path, b"the right file")
    assert F.main([]) == 0
    assert (tmp_path / "tessdata" / "eng.traineddata").read_bytes() == b"the right file"
    assert "SHA-256 as expected" in capsys.readouterr().out
    assert asked[0].get_header("User-agent").startswith("tender-eligibility-checker")
    assert F.main([]) == 0 and "is here and is the right file" in capsys.readouterr().out


def test_another_file_is_not_saved(monkeypatch, tmp_path, capsys):
    _serve(monkeypatch, tmp_path, b"something else")
    assert F.main([]) == 1
    assert "is not the expected one" in capsys.readouterr().out
    assert not (tmp_path / "tessdata" / "eng.traineddata").exists()
    assert F.main(["--check"]) == 1
