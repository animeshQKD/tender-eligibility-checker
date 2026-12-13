"""bid_facts.py on invented fields and an invented corrigendum box (no real bid's text)."""
import datetime

import bid_facts as B
import catalogue
from gem_fields import Field, key_of


def F(label, value, page=1):
    return Field(label, value, page, 1, key=key_of(label))


READ = {"bid_number": "GEM/2026/B/1234567", "dated": "10-11-2026",
        "fields": [F("Bid End Date/Time", "01-12-2026 15:00:00"), F("Bid Opening Date/Time", "01-12-2026 15:30:00"),
                   F("Estimated Bid Value", "22,64,000", 2),
                   F("Item Category", "Security Manpower Service (Version 2.0) - Unarmed Security Guard")]}


def test_the_bid_forms_dates_and_value():
    f = B.bid_facts(READ, "bid.pdf")
    assert f["dated"]["value"] == datetime.date(2026, 11, 10)
    assert f["bid_end"]["value"] == datetime.datetime(2026, 12, 1, 15, 0)
    assert f["bid_opening"] == {"value": datetime.datetime(2026, 12, 1, 15, 30),
                                "where": "bid.pdf, p1, Bid Opening Date/Time"}
    assert f["estimated_value"]["value"] == 2264000.0 and f["amended"] == []
    assert f["service"] == {"value": "Security Manpower Service (Version 2.0) - Unarmed Security Guard",
                            "where": "bid.pdf, p1, Item Category"}


def test_a_missing_value_says_so():
    read = dict(READ, fields=READ["fields"][:2])
    assert B.bid_facts(read, "bid.pdf")["estimated_value"] == {"value": None, "where": "not on the bid form"}
    assert B.form_datetime("31-02-2026 10:00:00") is None and B.rupees("NA") is None


def test_the_latest_corrigendum_decides_the_dates(tmp_path):
    p = tmp_path / "corrigendum.txt"
    p.write_text("Corrigendum Details\nModified On: 2026-12-02 18:47:25\nBid extended to 2027-01-04 15:00:00\n \n"
                 "Bid Opening Date: 2027-01-05 15:00:00\nModified On: 2026-11-28 18:44:53\n"
                 "Bid extended to 2026-12-05 18:00:00 (Auto Extension)\n \n"
                 "Bid Opening Date: 2026-12-06 18:00:00 (Auto Extension)\n", encoding="utf-8")
    f = B.bid_facts(READ, "bid.pdf", catalogue.read_corrigendum(str(p)))
    assert f["bid_end"] == {"value": datetime.datetime(2027, 1, 4, 15, 0),
                            "where": "corrigendum modified on 2026-12-02 18:47:25"}
    assert f["bid_opening"]["value"] == datetime.datetime(2027, 1, 5, 15, 0)
    assert f["amended"] == [
        "bid end: 2026-12-01 15:00 -> 2027-01-04 15:00 (corrigendum modified on 2026-12-02 18:47:25)",
        "bid opening: 2026-12-01 15:30 -> 2027-01-05 15:00 (corrigendum modified on 2026-12-02 18:47:25)"]
    assert "amended: bid end" in B.line(f)


def test_paise_are_shown_not_rounded():
    assert B._show(4637018.71) == "4,637,018.71" and B._show(4500000.0) == "4,500,000"
