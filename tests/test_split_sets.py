"""split_sets.py: the fixed split of the new bids."""
import json

import split_sets as S


def test_the_split_is_fixed():
    dev, held = S.split()
    assert dev == ["GEM/2026/B/8239114", "GEM/2026/B/8294654", "GEM/2026/B/8022385", "GEM/2026/B/8142674",
                   "GEM/2026/B/8352250", "GEM/2026/B/8119822"]
    assert len(held) == 12 and not set(dev) & set(held) and set(dev) | set(held) == set(S.NEW_BIDS)
    assert S.split(list(reversed(S.NEW_BIDS))) == (dev, held)          # the order of the list does not matter


def test_writes_sets_json(tmp_path, capsys):
    assert S.main([str(tmp_path)]) == 0
    sets = json.loads((tmp_path / "sets.json").read_text(encoding="utf-8"))
    assert sets["development"][:2] == S.PHASE0_DEVELOPMENT and len(sets["development"]) == 8
    assert len(sets["held_out"]) == 12 and sets["reading_test"] == ["GEM/2026/B/7885661"]
    assert "folders not found" in capsys.readouterr().out           # an empty folder in the test


def test_a_bid_listed_twice():
    import pytest
    with pytest.raises(ValueError):
        S.split(["GEM/2026/B/1", "GEM/2026/B/1"])
