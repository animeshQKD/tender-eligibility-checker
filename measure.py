r"""
measure.py - Phase 6: the checker on the 12 held-out bids, once, scored against the frozen answers and verdicts
(DECISIONS.md, D7 and D11).

    python measure.py --run      extraction (with the model) and the checks for the 3 invented companies; writes
                                 documents\rows_held_out.json and documents\checker_held_out.json; refuses if they
                                 exist (the held-out bids are measured once); needs .env; costs a little
    python measure.py --score    the numbers: writes documents\measure_held_out.txt and prints it

The only program that reads the held-out bids, and only when both the criterion answers and the verdicts are
frozen and unchanged (answers_frozen.json, verdicts_frozen.json). Nothing it prints or writes to the .txt holds a
word of a bid, an answer or a verdict: only bid numbers and counts. The two .json files hold extraction's rows
and the checker's verdicts: they stay in documents\ and are not opened while the checker can still change.

Scored:
  criteria   recall, precision, repeats and field agreement, as score.py (an answer is FOUND by a row)
  verdicts   for each answer found, the checker's verdict on the row that finds it against the frozen verdict,
             per company: right, a table of right verdict x checker's verdict, and "false Met" (the checker says
             Met where the right verdict is not Met) on its own line; for answers not found, how many have the
             right verdict Not met (a missed criterion that should have stopped the bid)
  summaries  for each bid and company, the checker's summary against the one the frozen verdicts give by the
             same rule (verdicts.summary); "false Bid": the checker says Bid (or Bid, after signing) where the
             right summary is No-bid or Bid only after checking
"""
import json
import os
import sys

import answers
import score
import verdicts

FILES_VERSION = "2026-12-12a"
KINDS = verdicts.VERDICTS
SUMMARIES = ["Bid", "Bid, after signing declarations", "Bid only after checking", "No-bid"]
ROWS_JSON, CHECKER_JSON, REPORT = "rows_held_out.json", "checker_held_out.json", "measure_held_out.txt"


def frozen(root) -> str:
    """'' when both answer files are frozen and unchanged, else why not."""
    for name, rec in (("answers_held_out.xlsx", "answers_frozen.json"), ("verdicts_held_out.xlsx", "verdicts_frozen.json")):
        r = os.path.join(root, rec)
        if not os.path.isfile(r):
            return f"no {rec}: not frozen"
        if answers.sha256(os.path.join(root, name)) != json.load(open(r, encoding="utf-8"))["sha256"]:
            return f"{name} is not the frozen file (its SHA-256 differs)"
    return ""


def short(summary_verdict: str) -> str:
    """matrix.summary's verdict -> one of SUMMARIES ('Bid, after signing 3 declarations' -> '... declarations')."""
    return "Bid, after signing declarations" if summary_verdict.startswith("Bid, after signing") else summary_verdict


# ---------------------------------------------------------------- the run

def run(root, model, ocr, profiles, progress=print) -> dict:
    """Extraction and the checks on every held-out bid. profiles: {"A": profile, ...}."""
    import pymupdf

    import bid_facts
    import catalogue
    import fetch_documents
    import gem_fields
    import matching
    import matrix
    import pipeline
    import survey_reading
    _dev, held = survey_reading.development_folders(root)
    rows_out, checker = {}, {}
    for i, folder in enumerate(sorted(held), 1):
        bid = catalogue.bid_number_of(folder)
        path = os.path.join(root, folder)
        name = fetch_documents.has_bid_pdf(path, bid)
        if not name:
            progress(f"[{i}/{len(held)}] {folder}: no bid form PDF")
            continue
        others = [os.path.join(path, f) for f in sorted(os.listdir(path))
                  if f not in (name, catalogue.CORRIGENDUM_TXT)]
        got = pipeline.criteria(os.path.join(path, name), others, model, ocr)
        rows = got["rows"]
        corr = os.path.join(path, catalogue.CORRIGENDUM_TXT)
        facts = bid_facts.bid_facts(gem_fields.read_gem_fields(pymupdf.open(os.path.join(path, name))), name,
                                    catalogue.read_corrigendum(corr) if os.path.isfile(corr) else None)
        facts["consignee_states"] = matching.consignee_states(rows)
        rows_out[bid] = rows
        checker[bid] = {}
        for c, profile in profiles.items():
            f = dict(facts)
            if model is not None and facts["service"]["value"]:
                import similarity
                f["similar"] = similarity.judge(facts["service"]["value"], profile["Projects"], model)
            mx = matrix.build(rows, profile, f)
            checker[bid][c] = {"verdicts": [r["Verdict"] for r in mx], "summary": short(matrix.summary(mx)["Verdict"])}
        progress(f"[{i}/{len(held)}] {folder}: {len(rows)} rows" + (f", {len(got['notes'])} note(s)" if got["notes"] else ""))
    return {"rows": rows_out, "checker": checker}


# ---------------------------------------------------------------- the score

def _pct(a, b):
    return score._pct(a, b)


def score_all(ans_by_bid, truth, rows_by_bid, checker) -> list:
    """The report's lines. truth: {(bid, No., company): verdict}; checker: {bid: {company: {verdicts, summary}}}."""
    out = ["Criteria (score.py's rules)"]
    tot = {"answers": 0, "rows": 0, "found": 0, "rows that find": 0, "repeats": 0, "wrong kind": 0}
    agree = {}
    found_by_bid = {}
    for bid in sorted(ans_by_bid):
        s = score.score_bid(ans_by_bid[bid], rows_by_bid.get(bid, []))
        found_by_bid[bid] = s
        for k in tot:
            tot[k] += s[k]
        for k, (a, b) in s["agree"].items():
            agree.setdefault(k, [0, 0])
            agree[k][0] += a
            agree[k][1] += b
        out.append(f"  {bid}: recall {_pct(s['found'], s['answers'])}, precision {_pct(s['rows that find'], s['rows'])}"
                   f", repeats {s['repeats']}" + ("" if bid in rows_by_bid else "  (no rows)"))
    out.append(f"  ALL: recall {_pct(tot['found'], tot['answers'])}, precision {_pct(tot['rows that find'], tot['rows'])}"
               f", repeats {tot['repeats']}, found with another kind {tot['wrong kind']}")
    out.append("  agreement on the answers found: " + ", ".join(f"{k} {_pct(a, b)}" for k, (a, b) in agree.items()))
    companies = sorted({c for (_b, _n, c) in truth})
    out.append("Verdicts, on the answers found (the row that finds each answer)")
    all_right = all_n = all_false = 0
    for c in companies:
        table = {t: {k: 0 for k in KINDS} for t in KINDS}
        missed_not_met = missed = 0
        for bid, ans in sorted(ans_by_bid.items()):
            s = found_by_bid[bid]
            mine = checker.get(bid, {}).get(c, {}).get("verdicts", [])
            best = s["best row"]                                      # answer index -> the row that finds it best
            for i, a in enumerate(ans):
                t = truth[(bid, a["No."], c)]
                if i not in best or best[i] >= len(mine):
                    missed += 1
                    missed_not_met += t == "Not met"
                    continue
                table[t][mine[best[i]]] += 1
        n = sum(sum(v.values()) for v in table.values())
        right = sum(table[k][k] for k in KINDS)
        false_met = sum(table[t]["Met"] for t in KINDS if t != "Met")
        all_right, all_n, all_false = all_right + right, all_n + n, all_false + false_met
        out.append(f"  Company {c}: right {_pct(right, n)}; false Met {false_met} "
                   f"(right verdict Not met {table['Not met']['Met']}, Unclear {table['Unclear']['Met']}, "
                   f"Declare {table['Declare']['Met']}); answers not found {missed}, of which Not met {missed_not_met}")
        out.append("    right \\ checker: " + "; ".join(
            f"{t}: " + ", ".join(f"{k} {table[t][k]}" for k in KINDS) for t in KINDS))
    out.append(f"  ALL: right {_pct(all_right, all_n)}; false Met {all_false}")
    out.append("Summaries (bid x company)")
    table = {t: {k: 0 for k in SUMMARIES} for t in SUMMARIES}
    for bid, ans in sorted(ans_by_bid.items()):
        for c in companies:
            t = verdicts.summary([truth[(bid, a["No."], c)] for a in ans])
            mine = checker.get(bid, {}).get(c, {}).get("summary")
            if mine in SUMMARIES:
                table[t][mine] += 1
    n = sum(sum(v.values()) for v in table.values())
    right = sum(table[k][k] for k in SUMMARIES)
    false_bid = sum(table[t][k] for t in ("No-bid", "Bid only after checking") for k in ("Bid", "Bid, after signing declarations"))
    out.append(f"  right {_pct(right, n)}; false Bid {false_bid}")
    out.append("  right \\ checker: " + "; ".join(f"{t}: " + ", ".join(f"{k} {table[t][k]}" for k in SUMMARIES)
                                                for t in SUMMARIES))
    return out


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    root = "documents"
    if "--root" in args:
        i = args.index("--root")
        root = args[i + 1]
        del args[i:i + 2]
    if args not in (["--run"], ["--score"]):
        print(__doc__)
        return 2
    why = frozen(root)
    if why:
        print(f"Not measured: {why}.")
        return 1
    rows_path, checker_path = os.path.join(root, ROWS_JSON), os.path.join(root, CHECKER_JSON)
    if args == ["--run"]:
        if os.path.exists(rows_path) or os.path.exists(checker_path):
            print(f"{rows_path} or {checker_path} exists: the held-out bids were measured already; not run again.")
            return 1
        import company_profile
        import llm
        import llm_criteria
        import ocr as ocr_module
        model = llm.text_llm(max_tokens=llm_criteria.MAX_TOKENS)
        profiles = {c: company_profile.load(os.path.join("profiles", f)) for c, f in verdicts.COMPANIES.items()}
        got = run(root, model, ocr_module.available(), profiles)
        with open(rows_path, "w", encoding="utf-8") as f:
            json.dump({"model": True, "rows": got["rows"]}, f, ensure_ascii=False, indent=1)
        with open(checker_path, "w", encoding="utf-8") as f:
            json.dump({"checker": got["checker"], "files_version": FILES_VERSION}, f, ensure_ascii=False, indent=1)
        u = llm.USAGE
        print(f"Wrote {rows_path} and {checker_path}. Model calls by provider: {u['by_provider']}; tokens in "
              f"{u.get('input_tokens', 0):,}, out {u.get('output_tokens', 0):,}")
        return 0
    if not (os.path.isfile(rows_path) and os.path.isfile(checker_path)):
        print("Not scored: run python measure.py --run first.")
        return 1
    ans_by_bid = {}
    for _n, a in answers._rows(os.path.join(root, "answers_held_out.xlsx")):
        ans_by_bid.setdefault(a["Bid number"], []).append(a)
    truth = {(r["Bid number"], r["No."], r["Company"]): r["Verdict"]
             for _n, r in verdicts._filled(os.path.join(root, "verdicts_held_out.xlsx"))}
    rows_by_bid = json.load(open(rows_path, encoding="utf-8"))["rows"]
    checker = json.load(open(checker_path, encoding="utf-8"))["checker"]
    lines = score_all(ans_by_bid, truth, rows_by_bid, checker)
    text = "\n".join(lines) + "\n"
    with open(os.path.join(root, REPORT), "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    sys.stdout.write(text + f"Wrote {os.path.join(root, REPORT)}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
