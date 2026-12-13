r"""
score.py - extraction's rows against the right answers (DECISIONS.md, D7 and D11), bid by bid.

    python score.py documents\answers_development.xlsx documents\rows_development.json [--out score.txt]
    python score.py --held-out documents\answers_held_out.xlsx documents\rows_held_out.json     (Phase 6 only)

A right answer is FOUND when a row of the same kind states it: their words overlap (at least half of the
words of one are in the other, and 3 words or more, or all the words of a shorter one: "PAN Card" in "Valid PAN
card"; changed 2026-12-08 on the development bids, before any held-out score), or, for a kind a bid states once (turnover, years of
experience, office location, EMD, net worth, solvency), any row of that kind. One row may state several
answers (a sentence that lists PAN and GST) and several rows one answer (copies): a row that finds only answers
an earlier row found already is counted as a REPEAT.
    recall    = answers found / answers
    precision = rows that find an answer / rows           (repeats included; their number is given apart)
Field agreement, on each answer found, with the row that shares most words: the threshold (for turnover, years
of experience, EMD, net worth and solvency only: a criterion with alternatives, such as GeM's 3 x 40 % / 2 x 50 % /
1 x 80 %, has no single threshold), the unit, the MSE and startup relaxations.

With --held-out the answers file must be the frozen one (its SHA-256 as in answers_frozen.json), and only numbers
are printed: no answer's words reach the screen (D11).
"""
import json
import os
import re
import sys

import answers

FILES_VERSION = "2026-12-12a"
SINGLE = {"turnover", "years of experience", "office location", "EMD", "net worth", "solvency"}
THRESHOLD_KINDS = {"turnover", "years of experience", "EMD", "net worth", "solvency"}
STOP = set("""a an the of and or to in for by with be shall should must is are was any as on at from this that which
these those its it their his her all such other per under upon into than not no if will may can has have had been
being do does bidder bidders firm firms""".split())


def words(text: str) -> set:
    return {w for w in re.findall(r"[a-z0-9]+(?:\.[0-9]+)?", (text or "").lower()) if w not in STOP and len(w) > 1}


def overlap(a: set, b: set) -> tuple:
    common = len(a & b)
    return common, (common / len(a) if a else 0.0), (common / len(b) if b else 0.0)


def links(answer, row) -> float:
    """How strongly a row states an answer: 0 if not at all."""
    if answer["Kind"] != row["Kind"]:
        return 0.0
    wa, wr = words(answer["Requirement as written"]), words(row["Requirement as written"])
    common, of_a, of_r = overlap(wa, wr)
    if common >= min(3, len(wa), len(wr)) and common and max(of_a, of_r) >= 0.5:
        return 1.0 + common / 1000
    if answer["Kind"] in SINGLE:
        return 0.5 + common / 1000
    return 0.0


def _num(s):
    try:
        return float(str(s).replace(",", ""))
    except ValueError:
        return None


def score_bid(ans, rows) -> dict:
    found = {}                               # answer index -> best row index
    row_hits = []                            # for each row, the answers it states
    for j, r in enumerate(rows):
        hits = [i for i, a in enumerate(ans) if links(a, r) > 0]
        row_hits.append(hits)
        for i in hits:
            if i not in found or links(ans[i], r) > links(ans[i], rows[found[i]]):
                found[i] = j
    covered, repeats = set(), 0
    for hits in row_hits:
        if hits and set(hits) <= covered:
            repeats += 1
        covered |= set(hits)
    agree = {"threshold": [0, 0], "unit": [0, 0], "Relaxed for MSE": [0, 0], "Relaxed for startup": [0, 0]}
    for i, j in found.items():
        a, r = ans[i], rows[j]
        if a["Kind"] in THRESHOLD_KINDS and a["Threshold"]:
            agree["threshold"][1] += 1
            agree["threshold"][0] += _num(a["Threshold"]) == _num(r.get("Threshold", ""))
            agree["unit"][1] += 1
            agree["unit"][0] += a["Unit"] == r.get("Unit", "")
        for k in ("Relaxed for MSE", "Relaxed for startup"):
            agree[k][1] += 1
            agree[k][0] += a[k] == r.get(k, "")
    wrong_kind = sum(1 for i, a in enumerate(ans) if i not in found and any(
        overlap(words(a["Requirement as written"]), words(r["Requirement as written"]))[1] >= 0.6 for r in rows))
    return {"answers": len(ans), "rows": len(rows), "found": len(found),
            "rows that find": sum(1 for h in row_hits if h), "repeats": repeats, "wrong kind": wrong_kind,
            "agree": agree, "missed": [i for i in range(len(ans)) if i not in found], "best row": dict(found),
            "unlinked": [j for j, h in enumerate(row_hits) if not h]}


def _pct(a, b):
    return f"{a}/{b} ({(200 * a + b) // (2 * b)} %)" if b else "-"     # half up: 5/8 is 63 %, as 14/16 is 88 %


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    held = "--held-out" in args
    args = [a for a in args if a != "--held-out"]
    out_path = None
    if "--out" in args:
        i = args.index("--out")
        out_path = args[i + 1] if i + 1 < len(args) else None
        del args[i:i + 2]
    if len(args) != 2:
        print(__doc__)
        return 2
    ans_path, rows_path = args
    if held:
        rec_path = os.path.join(os.path.dirname(ans_path) or ".", "answers_frozen.json")
        if not os.path.isfile(rec_path):
            print("No answers_frozen.json: the held-out answers are not frozen; not scored.")
            return 1
        rec = json.load(open(rec_path, encoding="utf-8"))
        if answers.sha256(ans_path) != rec["sha256"]:
            print("The answers file is not the frozen one (its SHA-256 differs); not scored.")
            return 1
    by_bid = {}
    for _n, a in answers._rows(ans_path):
        by_bid.setdefault(a["Bid number"], []).append(a)
    extracted = json.load(open(rows_path, encoding="utf-8"))["rows"]
    tot = {"answers": 0, "rows": 0, "found": 0, "rows that find": 0, "repeats": 0, "wrong kind": 0}
    agree_tot = {}
    out = []
    for bid in sorted(by_bid):
        ans, rows = by_bid[bid], extracted.get(bid, [])
        s = score_bid(ans, rows)
        for k in tot:
            tot[k] += s[k]
        for k, (a, b) in s["agree"].items():
            agree_tot.setdefault(k, [0, 0])
            agree_tot[k][0] += a
            agree_tot[k][1] += b
        out.append(f"{bid}: recall {_pct(s['found'], s['answers'])}, precision {_pct(s['rows that find'], s['rows'])}"
                   f", repeats {s['repeats']}, found with another kind {s['wrong kind']}"
                   + ("" if bid in extracted else "  (no rows for this bid)"))
        if not held:
            for i in s["missed"]:
                a = ans[i]
                out.append(f"    missed   {a['No.']}. {a['Kind']} | {a['Requirement as written'][:150]}")
            for j in s["unlinked"]:
                r = rows[j]
                out.append(f"    no match {r.get('No.', '')}. {r['Kind']} | {r['Requirement as written'][:150]} "
                           f"| {r.get('How decided', '')}")
    out.append(f"ALL: recall {_pct(tot['found'], tot['answers'])}, precision {_pct(tot['rows that find'], tot['rows'])}"
               f", repeats {tot['repeats']}, found with another kind {tot['wrong kind']}")
    out.append("agreement on the answers found: " + ", ".join(f"{k} {_pct(a, b)}" for k, (a, b) in agree_tot.items()))
    text = "\n".join(out) + "\n"
    if out_path:
        with open(out_path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        print(out[-2] + "\n" + out[-1] + f"\nWrote {out_path}")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
