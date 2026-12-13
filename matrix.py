r"""
matrix.py - the compliance matrix and its summary for one bid and one company profile (DECISIONS.md, D4), and
the Excel file of them: sheets Summary, Matrix, Documents checklist, Key dates, Sources.

    python matrix.py --bid GEM/2026/B/8352250 --profile profiles\company_b.json --rows documents\rows_development.json
                     --out documents\matrix.xlsx [--model] [--root documents]
        a development bid's saved criteria (survey_criteria.py --rows) against one profile; --model: the model
        judges similar services (similarity.py)

The summary is set by code, never by the model: a "Not met" gives "No-bid"; else an "Unclear" gives "Bid only
after checking"; else declarations to sign give "Bid, after signing N declarations"; else "Bid". A criterion of
a kind no check covers yet is Unclear: read it.
"""
import hashlib
import os
import sys

import matching

FILES_VERSION = "2026-12-09b"
COLUMNS = ["No.", "Criterion", "Requirement as written", "Clause and page", "Threshold (computed)",
           "Company evidence", "Working", "Verdict", "How decided", "Documents to upload", "Amended by (corrigendum)"]
WIDTHS = [7, 18, 60, 30, 28, 40, 60, 10, 26, 30, 22]


def row_height(values, widths) -> float:
    """Points for a row whose cells wrap: Excel does not grow a row to its longest cell when the file was written
    by openpyxl (the Company evidence and Documents cells were cut, 2026-12-09). About 0.8 characters per unit of
    column width, 15 points a line, at most Excel's 409."""
    import math
    lines = 1
    for v, w in zip(values, widths):
        per = max(1, int(w * 0.8))
        n = sum(max(1, math.ceil(len(part) / per)) for part in str(v or "").split("\n"))
        lines = max(lines, n)
    return min(409, 15 * lines + 3)
NOT_CHECKED = matching.verdict("Unclear", "-", "no check covers this kind of criterion yet: read the requirement and "
                                               "decide", how="not checked")


def _where(row):
    parts = [row.get("File", ""), f"p{row['Page']}" if row.get("Page") else "", row.get("Clause or field", "")]
    return ", ".join(p for p in parts if p)


def _threshold(row):
    t = " ".join(x for x in (row.get("Threshold", ""), row.get("Unit", "")) if x)
    return "; ".join(x for x in (t, row.get("Period", "")) if x)


def build(rows, profile, facts) -> list:
    """The matrix: one dict per criterion, with the columns of COLUMNS."""
    out = []
    for i, row in enumerate(rows, 1):
        v = matching.check(row, profile, facts) or NOT_CHECKED
        out.append({"No.": i, "Criterion": row.get("Kind", ""), "Requirement as written": row.get("Requirement as written", ""),
                    "Clause and page": _where(row), "Threshold (computed)": v["Threshold (computed)"] or _threshold(row),
                    "Company evidence": v["Company evidence"], "Working": v["Working"], "Verdict": v["Verdict"],
                    "How decided": v["How decided"], "Documents to upload": v["Documents to upload"],
                    "Amended by (corrigendum)": ""})
    return out


def summary(matrix) -> dict:
    by = {v: [r["No."] for r in matrix if r["Verdict"] == v] for v in ("Met", "Not met", "Unclear", "Declare")}
    rows = lambda ns: f"row{'s' if len(ns) != 1 else ''} {', '.join(str(n) for n in ns)}"
    n = lambda ns, one, many: f"{len(ns)} {one if len(ns) == 1 else many}"
    parts = []
    if by["Not met"]:
        verdict = "No-bid"
        parts.append(f"{n(by['Not met'], 'criterion', 'criteria')} not met ({rows(by['Not met'])})")
    if by["Unclear"]:
        verdict = verdict if parts else "Bid only after checking"
        parts.append(f"{n(by['Unclear'], 'criterion', 'criteria')} to check ({rows(by['Unclear'])})")
    if by["Declare"]:
        if not parts:
            verdict = f"Bid, after signing {n(by['Declare'], 'declaration', 'declarations')}"
        parts.append(f"{n(by['Declare'], 'declaration', 'declarations')} to sign ({rows(by['Declare'])})")
    if not parts:
        verdict, parts = "Bid", ["every criterion met"]
    why = "; ".join(parts)
    return {"Verdict": verdict, "Why": why, "Counts": {k: len(v) for k, v in by.items()}}


def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def write_excel(path, matrix, summ, facts, company_name, sources):
    """sources: [(file name, sha256)] of the bid's files read."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    if os.path.exists(path):
        raise FileExistsError(f"{path} exists: not overwritten")
    bold = Font(bold=True)
    wrap = Alignment(wrap_text=True, vertical="top")
    colour = {"Met": "C6EFCE", "Not met": "FFC7CE", "Unclear": "FFEB9C", "Declare": "DDEBF7"}
    wb = Workbook()
    s = wb.active
    s.title = "Summary"
    lines = [("Bid", facts.get("bid_number") or ""), ("Service", facts["service"]["value"] or "-"),
             ("Company", company_name), ("Summary", summ["Verdict"]), ("Why", summ["Why"]),
             ("Criteria", ", ".join(f"{k}: {v}" for k, v in summ["Counts"].items())),
             ("Note", "The checker reads the tender's own words and the company's profile; it does not give legal "
                      "advice. Read every row against the tender before bidding.")]
    for i, (k, v) in enumerate(lines, 1):
        s.cell(i, 1, k).font = bold
        s.cell(i, 2, v).alignment = wrap
    s.column_dimensions["A"].width, s.column_dimensions["B"].width = 14, 100
    m = wb.create_sheet("Matrix")
    for j, (c, w) in enumerate(zip(COLUMNS, WIDTHS), 1):
        m.cell(1, j, c).font = bold
        m.column_dimensions[get_column_letter(j)].width = w
    for i, r in enumerate(matrix, 2):
        for j, c in enumerate(COLUMNS, 1):
            cell = m.cell(i, j, r[c])
            cell.alignment = wrap
            if c == "Verdict" and r[c] in colour:
                cell.fill = PatternFill("solid", fgColor=colour[r[c]])
        m.row_dimensions[i].height = row_height([r[c] for c in COLUMNS], WIDTHS)
    m.freeze_panes = "B2"
    m.auto_filter.ref = f"A1:{get_column_letter(len(COLUMNS))}{len(matrix) + 1}"
    d = wb.create_sheet("Documents checklist")
    for j, c in enumerate(["Document", "For rows"], 1):
        d.cell(1, j, c).font = bold
    docs = {}
    for r in matrix:
        if r["Documents to upload"] and r["Verdict"] in ("Met", "Declare", "Unclear"):
            docs.setdefault(r["Documents to upload"], []).append(str(r["No."]))
    for i, (doc, ns) in enumerate(docs.items(), 2):
        d.cell(i, 1, doc).alignment = wrap
        d.cell(i, 2, int(ns[0]) if len(ns) == 1 else ", ".join(ns))     # one row: a number, not text
    d.column_dimensions["A"].width, d.column_dimensions["B"].width = 80, 20
    k = wb.create_sheet("Key dates")
    for j, c in enumerate(["Date", "Value", "Where read"], 1):
        k.cell(1, j, c).font = bold
    for i, (label, key) in enumerate((("Bid dated", "dated"), ("Bid end", "bid_end"), ("Bid opening", "bid_opening")), 2):
        v = facts[key]["value"]
        k.cell(i, 1, label)
        k.cell(i, 2, v.strftime("%Y-%m-%d %H:%M") if hasattr(v, "hour") else (v.isoformat() if v else "-"))
        k.cell(i, 3, facts[key]["where"])
    for i, a in enumerate(facts.get("amended", []), 5):
        k.cell(i, 1, "Amended")
        k.cell(i, 2, a)
    for col, w in zip("ABC", (14, 70, 50)):
        k.column_dimensions[col].width = w
    src = wb.create_sheet("Sources")
    for j, c in enumerate(["File", "SHA-256"], 1):
        src.cell(1, j, c).font = bold
    for i, (name, sha) in enumerate(sources, 2):
        src.cell(i, 1, name)
        src.cell(i, 2, sha)
    n = len(sources) + 3
    src.cell(n, 1, "Corrigenda applied").font = bold
    src.cell(n, 2, "; ".join(facts.get("amended", [])) or "none")
    src.cell(n + 1, 1, "Checker version").font = bold
    src.cell(n + 1, 2, f"matrix {FILES_VERSION}, matching {matching.FILES_VERSION}")
    src.column_dimensions["A"].width, src.column_dimensions["B"].width = 60, 70
    wb.save(path)


def main(argv=None) -> int:
    import json
    import pymupdf
    import bid_facts
    import catalogue
    import company_profile
    import fetch_documents
    import gem_fields
    import survey_reading
    args = list(sys.argv[1:] if argv is None else argv)
    opts = {"--root": "documents"}
    for flag in ("--bid", "--profile", "--rows", "--out", "--root"):
        if flag in args:
            i = args.index(flag)
            if i + 1 >= len(args):
                print(f"{flag} needs a value.")
                return 2
            opts[flag] = args[i + 1]
            del args[i:i + 2]
    use_model = "--model" in args
    if not all(f in opts for f in ("--bid", "--profile", "--rows", "--out")):
        print(__doc__)
        return 2
    root, bid = opts["--root"], opts["--bid"].replace("-", "/")
    folder = bid.replace("/", "-")
    dev, held = survey_reading.development_folders(root)
    if folder in held:
        print("Held out, not read.")
        return 3
    if os.path.exists(opts["--out"]):
        print(f"{opts['--out']} exists: not overwritten")
        return 1
    rows = json.load(open(opts["--rows"], encoding="utf-8"))["rows"].get(bid)
    if rows is None:
        print(f"No rows for {bid} in {opts['--rows']}.")
        return 1
    profile = company_profile.load(opts["--profile"])
    path = os.path.join(root, folder)
    name = fetch_documents.has_bid_pdf(path, bid)
    corr = os.path.join(path, catalogue.CORRIGENDUM_TXT)
    facts = bid_facts.bid_facts(gem_fields.read_gem_fields(pymupdf.open(os.path.join(path, name))), name,
                                catalogue.read_corrigendum(corr) if os.path.isfile(corr) else None)
    facts["consignee_states"] = matching.consignee_states(rows)
    if use_model and facts["service"]["value"]:
        import llm
        import similarity
        facts["similar"] = similarity.judge(facts["service"]["value"], profile["Projects"],
                                            llm.text_llm(max_tokens=4000))
    mx = build(rows, profile, facts)
    summ = summary(mx)
    files = sorted({r["File"] for r in rows if r.get("File")} | {name})
    sources = [(f, _sha(os.path.join(path, f))) for f in files if os.path.isfile(os.path.join(path, f))]
    write_excel(opts["--out"], mx, summ, facts, profile["company"]["Name"], sources)
    print(f"{bid}, {profile['company']['Name']}: {summ['Verdict']} ({summ['Why']})")
    print(f"Wrote {opts['--out']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
