r"""
pipeline.py - one tender's files and one company profile to the matrix and its summary: what the app runs
(DECISIONS.md, Phase 5). It works on file paths, not on the documents folder, so a user's uploads can be read
where they are and dropped after.

    python pipeline.py --bid-form PATH [--docs PATH ...] --profile PROFILE --out OUT.xlsx [--model]
                       [--corrigendum FILE] [--root documents]
        PROFILE: a workbook or JSON (company_profile.py). A held-out bid is refused (D11).

Steps: the bid form's fields and GeM's standard clauses (code); with --model, the buyer's own words in the bid
form and the other documents (llm_criteria.py) and the similarity of the company's projects (similarity.py);
the checks (matching.py); the matrix and its Excel file (matrix.py).
"""
import hashlib
import os
import sys

import bid_facts
import catalogue
import form_criteria
import gem_fields
import gem_text
import matching
import matrix
import text_criteria

FILES_VERSION = "2026-12-09a"


def sha(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def docx_paragraphs(path) -> list:
    import survey_reading
    return survey_reading.docx_paragraphs(path)


def buyer_sources(bid_form_name, gem_passages, paths, ocr=False, skip=()) -> tuple:
    """(sources, notes): the bid form's buyer sections and each distinct other document (a PDF by reader.py,
    a .docx by its paragraphs); another kind of file, or one that cannot be read, is named in the notes.
    skip: SHA-256s already read (the bid form's)."""
    import llm_criteria
    import reader
    sources = llm_criteria.from_bid_form(gem_passages, bid_form_name)
    notes, seen = [], set(skip)
    for full in sorted(paths, key=lambda p: os.path.basename(p)):
        f = os.path.basename(full)
        if not os.path.isfile(full) or f.lower() == catalogue.CORRIGENDUM_TXT:
            continue
        h = sha(full)
        if h in seen:
            continue
        seen.add(h)
        low = f.lower()
        try:
            if low.endswith(".pdf"):
                doc = reader.read(full, f"D{len(seen)}", f, ocr=ocr)
                sources += llm_criteria.from_reader(doc, f)
            elif low.endswith(".docx"):
                sources += llm_criteria.from_paragraphs(docx_paragraphs(full), f, f"W{len(seen)}")
            else:
                notes.append(f"{f}: not read (not a PDF or .docx)")
        except Exception as e:                           # one bad file must not stop the run
            notes.append(f"{f}: could not be read ({type(e).__name__})")
    return sources, notes


def criteria(bid_form_path, other_paths=(), model=None, ocr=False) -> dict:
    """{"read": the bid form's fields, "rows", "notes", "report"}."""
    import pymupdf
    name = os.path.basename(bid_form_path)
    doc = pymupdf.open(bid_form_path)
    read = gem_fields.read_gem_fields(doc)
    rows = form_criteria.criteria_from_fields(read["bid_number"], read["fields"], name)
    gem_passages = gem_text.read_gem_text(doc)["passages"]
    rows = text_criteria.add_standard_clauses(rows, gem_passages, name, read["bid_number"],
                                              [pg.get_text() for pg in doc])
    notes, report = [], None
    if model is not None:
        import llm_criteria
        sources, notes = buyer_sources(name, gem_passages, other_paths, ocr, skip={sha(bid_form_path)})
        rows, report = llm_criteria.extract(sources, model, rows, read["bid_number"])
    return {"read": read, "rows": rows, "notes": notes, "report": report}


def check(bid_form_path, other_paths, profile, model=None, corrigendum_text="", ocr=False, rows=None) -> dict:
    """Everything the app shows: {"facts", "rows", "matrix", "summary", "notes", "report", "sources"}.
    rows: criteria already extracted (the survey's saved rows), else extracted here."""
    import pymupdf
    name = os.path.basename(bid_form_path)
    got = criteria(bid_form_path, other_paths, model, ocr) if rows is None else {
        "read": gem_fields.read_gem_fields(pymupdf.open(bid_form_path)), "rows": rows, "notes": [], "report": None}
    corr = catalogue.parse_corrigendum(corrigendum_text) if corrigendum_text.strip() else None
    facts = bid_facts.bid_facts(got["read"], name, corr)
    facts["consignee_states"] = matching.consignee_states(got["rows"])
    if model is not None and facts["service"]["value"]:
        import similarity
        facts["similar"] = similarity.judge(facts["service"]["value"], profile["Projects"], model)
    mx = matrix.build(got["rows"], profile, facts)
    used = {r["File"] for r in got["rows"] if r.get("File")} | {name}
    sources = [(os.path.basename(p), sha(p)) for p in [bid_form_path, *other_paths]
               if os.path.basename(p) in used and os.path.isfile(p)]
    return {"facts": facts, "rows": got["rows"], "matrix": mx, "summary": matrix.summary(mx), "notes": got["notes"],
            "report": got["report"], "sources": sources}


def _held_out(bid, root) -> bool:
    if not bid or not os.path.isfile(os.path.join(root, "sets.json")):
        return False
    import survey_reading
    _dev, held = survey_reading.development_folders(root)
    return bid.replace("/", "-") in held


def main(argv=None) -> int:
    import company_profile
    args = list(sys.argv[1:] if argv is None else argv)
    opts, docs = {"--root": "documents"}, []
    if "--docs" in args:
        i = args.index("--docs")
        j = i + 1
        while j < len(args) and not args[j].startswith("--"):
            docs.append(args[j])
            j += 1
        del args[i:j]
    for flag in ("--bid-form", "--profile", "--out", "--corrigendum", "--root"):
        if flag in args:
            i = args.index(flag)
            if i + 1 >= len(args):
                print(f"{flag} needs a value.")
                return 2
            opts[flag] = args[i + 1]
            del args[i:i + 2]
    if not all(f in opts for f in ("--bid-form", "--profile", "--out")):
        print(__doc__)
        return 2
    if os.path.exists(opts["--out"]):
        print(f"{opts['--out']} exists: not overwritten")
        return 1
    import pymupdf
    bid = gem_fields.read_gem_fields(pymupdf.open(opts["--bid-form"])).get("bid_number")
    if _held_out(bid, opts["--root"]):
        print("Held out, not read.")
        return 3
    model = None
    if "--model" in args:
        import llm
        import llm_criteria
        model = llm.text_llm(max_tokens=llm_criteria.MAX_TOKENS)
    corr = open(opts["--corrigendum"], encoding="utf-8-sig").read() if "--corrigendum" in opts else ""
    profile = company_profile.load(opts["--profile"])
    problems = company_profile.check(profile)
    if problems:
        print(f"The profile has {len(problems)} problem{'s' if len(problems) != 1 else ''}: run "
              f"python company_profile.py --check {opts['--profile']}")
        return 1
    out = check(opts["--bid-form"], docs, profile, model, corr)
    matrix.write_excel(opts["--out"], out["matrix"], out["summary"], out["facts"], profile["company"]["Name"],
                       out["sources"])
    rep = out["report"]
    if rep:
        dropped = ", ".join(f"{n} {why}" for why, n in rep["dropped"].items()) or "none"
        print(f"  model: {rep['passages']} passages, {rep['candidates']} sent in {rep['calls']} calls; "
              f"{rep['proposed']} proposed, {rep['kept']} kept; dropped: {dropped}")
    for n in out["notes"]:
        print(f"  {n}")
    print(f"{bid}, {profile['company']['Name']}: {out['summary']['Verdict']} ({out['summary']['Why']})")
    print(f"Wrote {opts['--out']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
