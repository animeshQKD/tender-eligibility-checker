r"""
bid_facts.py - the facts of a bid that matching counts from (DECISIONS.md, Phase 3): its bid number and
date, its bid end and opening date-times as the latest corrigendum leaves them, and its estimated value.

    python bid_facts.py [--root documents] [--out bid_facts.txt] [bid ...]     the development bids, one line each

The windows of years a criterion asks for are counted from these dates ("the last three financial years,
ending on 31st March of the previous financial year"; "ending month of March prior to the bid opening"),
and the share of similar work from the estimated value ("costing not less than 40% of the estimated cost").
Each fact keeps where it was read, for the matrix's "Clause and page" and "Amended by" columns.
Development bids only, as survey_reading.py (D7).
"""
import datetime
import os
import re
import sys

FILES_VERSION = "2026-12-09c"
_FORM_DT = re.compile(r"(\d{2})-(\d{2})-(\d{4})(?:\s+(\d{2}):(\d{2})(?::(\d{2}))?)?")
_ISO_DT = re.compile(r"(\d{4})-(\d{2})-(\d{2})(?:\s+(\d{2}):(\d{2})(?::(\d{2}))?)?")


def form_datetime(text):
    """'02-03-2026 17:00:00' (day first, as the bid form prints it) -> datetime, or None."""
    m = _FORM_DT.search(text or "")
    if not m:
        return None
    d, mo, y, h, mi, s = m.groups()
    try:
        return datetime.datetime(int(y), int(mo), int(d), int(h or 0), int(mi or 0), int(s or 0))
    except ValueError:
        return None


def iso_datetime(text):
    """'2027-01-04 15:00:00' (as GeM's corrigendum box prints it) -> datetime, or None."""
    m = _ISO_DT.search(text or "")
    if not m:
        return None
    y, mo, d, h, mi, s = m.groups()
    try:
        return datetime.datetime(int(y), int(mo), int(d), int(h or 0), int(mi or 0), int(s or 0))
    except ValueError:
        return None


def rupees(text):
    """'2264000', '22,64,000' or '22,64,000.50' -> 2264000.0; None when there is no number."""
    m = re.search(r"\d[\d,]*(?:\.\d+)?", text or "")
    if not m:
        return None
    try:
        return float(m.group(0).replace(",", ""))
    except ValueError:
        return None


def bid_facts(read, file_name, corrigendum=None) -> dict:
    """The facts, from gem_fields.read_gem_fields()'s result and catalogue.read_corrigendum()'s (or None).
    Each fact: {"value": ..., "where": ...}; a fact the bid form does not give has value None."""
    first = {}
    for f in read["fields"]:
        if f.key and f.key not in first:
            first[f.key] = f

    def from_form(key, parse):
        f = first.get(key)
        if not f:
            return {"value": None, "where": "not on the bid form"}
        v = parse(f.value)
        return {"value": v, "where": f"{file_name}, p{f.page}, {f.label}" if v is not None else
                f"{file_name}, p{f.page}, {f.label}: not read as a value"}

    dated = form_datetime(read.get("dated") or "")
    facts = {"bid_number": read.get("bid_number"),
             "dated": {"value": dated.date() if dated else None, "where": f"{file_name}, p1"},
             "bid_end": from_form("bid_end", form_datetime),
             "bid_opening": from_form("bid_opening", form_datetime),
             "estimated_value": from_form("estimated_value", rupees),
             "service": _service(first, file_name),
             "amended": []}
    if corrigendum and corrigendum.get("changes"):
        latest = max(corrigendum["changes"], key=lambda c: c["modified_on"])
        for key, field in (("bid_end", "bid_extended_to"), ("bid_opening", "bid_opening")):
            v = iso_datetime(latest.get(field) or "")
            if v is not None and v != facts[key]["value"]:
                facts["amended"].append(f"{key.replace('_', ' ')}: {_show(facts[key]['value'])} -> {_show(v)} "
                                        f"(corrigendum modified on {latest['modified_on']})")
                facts[key] = {"value": v, "where": f"corrigendum modified on {latest['modified_on']}"}
    return facts


def _service(first, file_name):
    """The services the bid buys: the bid form's item category (and its similar category, if any)."""
    f = first.get("item_category")
    if not f:
        return {"value": None, "where": "not on the bid form"}
    sim = first.get("similar_category")
    value = f.value + (f"; similar category: {sim.value}" if sim and sim.value else "")
    return {"value": value, "where": f"{file_name}, p{f.page}, {f.label}"}


def _show(v):
    if v is None:
        return "-"
    if isinstance(v, datetime.datetime):
        return v.strftime("%Y-%m-%d %H:%M")
    if isinstance(v, datetime.date):
        return v.isoformat()
    if isinstance(v, float):
        return f"{v:,.0f}" if v.is_integer() else f"{v:,.2f}"        # 4,637,018.71, never rounded away
    return str(v)


def line(facts) -> str:
    out = [f"{facts['bid_number']}: dated {_show(facts['dated']['value'])}",
           f"end {_show(facts['bid_end']['value'])}", f"opening {_show(facts['bid_opening']['value'])}",
           f"estimated value {_show(facts['estimated_value']['value'])} ({facts['estimated_value']['where']})"]
    s = ", ".join(out)
    for a in facts["amended"]:
        s += f"\n    amended: {a}"
    return s


def main(argv=None) -> int:
    import pymupdf
    import catalogue
    import fetch_documents
    import gem_fields
    import survey_reading
    args = list(sys.argv[1:] if argv is None else argv)
    root, out_path = "documents", None
    for flag in ("--root", "--out"):
        if flag in args:
            i = args.index(flag)
            if i + 1 >= len(args):
                print(f"{flag} needs a value.")
                return 2
            if flag == "--root":
                root = args[i + 1]
            else:
                out_path = args[i + 1]
            del args[i:i + 2]
    if not os.path.isfile(os.path.join(root, "sets.json")):
        print(f"No {os.path.join(root, 'sets.json')}: run python split_sets.py first.")
        return 1
    dev, held = survey_reading.development_folders(root)
    wanted = [a.replace("/", "-") for a in args] or dev
    refused = [f for f in wanted if f in held]
    if refused:
        print(f"Held out, not read: {', '.join(refused)}")
        return 3
    lines = []
    for folder in wanted:
        path = os.path.join(root, folder)
        bid = catalogue.bid_number_of(folder)
        name = fetch_documents.has_bid_pdf(path, bid)
        if not name:
            lines.append(f"{bid}: no bid form PDF in its folder")
            continue
        read = gem_fields.read_gem_fields(pymupdf.open(os.path.join(path, name)))
        corr = os.path.join(path, catalogue.CORRIGENDUM_TXT)
        c = catalogue.read_corrigendum(corr) if os.path.isfile(corr) else None
        lines.append(line(bid_facts(read, name, c)))
    text = "\n".join(lines) + "\n"
    if out_path:
        with open(out_path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        print(f"Wrote {out_path}")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
