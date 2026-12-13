r"""
verdicts.py - the right verdicts for the held-out bids, one per frozen criterion answer and invented company
(DECISIONS.md, D7 and D11). Like the criterion answers, the file lives only in documents\ and is drafted by a
separate agent, checked by another, then frozen; the Claude that builds the checker never sees it.

    python verdicts.py --form documents\verdicts_held_out.xlsx     the form: one row per frozen answer and company
    python verdicts.py --check documents\verdicts_held_out.xlsx    is every row filled, and the form unchanged?
    python verdicts.py --freeze documents\verdicts_held_out.xlsx   record its date and SHA-256 for good

The form copies each frozen answer's bid number, No., kind, requirement, file and page, for each of the three
invented companies (profiles\company_a.json, company_b.json, company_c.json). The bid's summary is not
written: it follows from the rows by the rule the checker uses (summary()).
--form needs documents\answers_held_out.xlsx to be the frozen file (answers_frozen.json). Every command
prints counts and problems by sheet row only, never the text of a row.
"""
import datetime
import json
import os
import sys

import answers

FILES_VERSION = "2026-12-11a"
SHEET = "Verdicts"
COMPANIES = {"A": "company_a.json", "B": "company_b.json", "C": "company_c.json"}
VERDICTS = ["Met", "Not met", "Unclear", "Declare"]
COPIED = ["Bid number", "No.", "Kind", "Requirement as written", "File", "Page"]
COLUMNS = [
    # (title, width, help)
    ("Bid number", 20, "copied from the frozen answers: do not change"),
    ("No.", 5, "copied: do not change"),
    ("Kind", 18, "copied: do not change"),
    ("Requirement as written", 60, "copied: do not change"),
    ("File", 24, "copied: do not change"),
    ("Page", 6, "copied: do not change"),
    ("Company", 9, "A, B or C: do not change"),
    ("Verdict *", 11, "Met, Not met, Unclear or Declare"),
    ("Why *", 60, "one or two sentences: the clause's words that decide it and the profile's fact"),
]
README = [
    "The right verdicts for the held-out bids (DECISIONS.md, D7 and D11). One row per criterion of the frozen",
    "answers and per invented company. Fill 'Verdict' and 'Why' only; the other columns are copied and must not",
    "change (--check compares them with the frozen answers).",
    "",
    "Judge each row from two things only: the tender (the bid form, every buyer document in the bid's folder, and",
    "any corrigendum there, the latest change prevailing) and the company's profile (profiles\\company_a.json,",
    "company_b.json, company_c.json, as given to you). The profile is all that is known about the company.",
    "Dates: count periods from the bid's own dates (its bid end or bid opening date, as the clause says), after",
    "any corrigendum.",
    "",
    "Met: the profile shows the criterion is satisfied, by its words; also when the bid form relaxes this",
    "  criterion for a Micro or Small Enterprise or a DPIIT startup and the company is one (by the profile), or",
    "  when it exempts such a company (e.g. from the EMD). A requirement to pay or submit something the bidder",
    "  can do at bidding (an EMD it is not exempt from) is Met. A declaration whose subject the profile answers",
    "  (the four Declarations) is Met when the company can truthfully sign it.",
    "Not met: the profile shows the criterion is not satisfied (a value below the threshold, a year with no",
    "  qualifying work, a licence that lapses before the date the clause sets, a missing office or registration",
    "  the clause requires without condition, a declaration the profile answers 'Yes' to that excludes it).",
    "Unclear: the tender or the profile leaves real doubt a careful reader cannot resolve: the clause's words",
    "  allow two readings that give different verdicts; the profile does not record the fact (e.g. it has no",
    "  audited balance sheets or tax returns, only turnover figures); whether a project's services are similar",
    "  to the bid's is doubtful from its description; a relaxation is granted only in part.",
    "Declare: a declaration or undertaking whose subject the profile does not answer; the bidder signs it if",
    "  true.",
    "",
    "Why: name the clause's deciding words and the profile's fact, e.g. 'average of 2023-24 to 2025-26 is 49.5",
    "lakh, below 50 lakh'. Do not judge the checker's output; you do not see it.",
]


def _held_rows(answers_path):
    """The frozen answers' rows, in order, or raise ValueError when the file is not the frozen one."""
    rec = os.path.join(os.path.dirname(answers_path) or ".", "answers_frozen.json")
    if not os.path.isfile(rec):
        raise ValueError("no answers_frozen.json: the criterion answers are not frozen")
    if answers.sha256(answers_path) != json.load(open(rec, encoding="utf-8"))["sha256"]:
        raise ValueError("the answers file is not the frozen one (its SHA-256 differs)")
    return [r for _n, r in answers._rows(answers_path)]


def make_form(path, answers_path):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.datavalidation import DataValidation
    if os.path.exists(path):
        raise FileExistsError(f"{path} exists: not overwritten")
    rows = _held_rows(answers_path)
    wb = Workbook()
    ws = wb.active
    ws.title = "Read me"
    for i, line in enumerate(README, 1):
        ws.cell(i, 1, line)
    ws.column_dimensions["A"].width = 115
    v = wb.create_sheet(SHEET)
    for j, (title, width, hint) in enumerate(COLUMNS, 1):
        v.cell(1, j, title).font = Font(bold=True)
        v.cell(2, j, hint).alignment = Alignment(wrap_text=True, vertical="top")
        v.column_dimensions[get_column_letter(j)].width = width
    v.freeze_panes = "A3"
    n = 2
    for company in COMPANIES:
        for r in rows:
            n += 1
            for j, title in enumerate(COPIED, 1):
                v.cell(n, j, r[title])
            v.cell(n, 7, company)
            v.cell(n, 4).alignment = Alignment(wrap_text=True, vertical="top")
    lists = wb.create_sheet("Lists")
    for i, x in enumerate(VERDICTS, 1):
        lists.cell(i, 1, x)
    dv = DataValidation(type="list", formula1=f"=Lists!$A$1:$A${len(VERDICTS)}", allow_blank=True)
    v.add_data_validation(dv)
    dv.add(f"H3:H{n}")
    wb.save(path)
    return len(rows), n - 2


def _filled(path):
    from openpyxl import load_workbook
    ws = load_workbook(path, read_only=True, data_only=True)[SHEET]
    out = []
    for n, row in enumerate(ws.iter_rows(min_row=3, values_only=True), 3):
        values = [("" if x is None else str(x).strip()) for x in row[:len(COLUMNS)]]
        values += [""] * (len(COLUMNS) - len(values))
        if any(values):
            out.append((n, dict(zip(COPIED + ["Company", "Verdict", "Why"], values))))
    return out


def check(path, answers_path) -> tuple:
    """(problems, counts). A problem names the sheet row and column, never the row's text."""
    want = [(c, r) for c in COMPANIES for r in _held_rows(answers_path)]
    got = _filled(path)
    problems = []
    if len(got) != len(want):
        problems.append(f"{len(got)} rows, but {len(want)} expected ({len(want) // len(COMPANIES)} answers x 3)")
    counts = {c: {v: 0 for v in VERDICTS} for c in COMPANIES}
    for (n, r), (company, a) in zip(got, want):
        for title in COPIED:
            if r[title] != a[title]:
                problems.append(f"row {n}: '{title}' differs from the frozen answers")
        if r["Company"] != company:
            problems.append(f"row {n}: 'Company' should be {company}")
        if r["Verdict"] not in VERDICTS:
            problems.append(f"row {n}: 'Verdict' is " + ("empty" if not r["Verdict"] else "not one of the list"))
        elif company in counts:
            counts[company][r["Verdict"]] += 1
        if not r["Why"]:
            problems.append(f"row {n}: 'Why' is empty")
    return problems, counts


def summary(verdicts) -> str:
    """The bid's summary from its rows' verdicts, by the checker's rule (matrix.summary)."""
    if "Not met" in verdicts:
        return "No-bid"
    if "Unclear" in verdicts:
        return "Bid only after checking"
    if "Declare" in verdicts:
        return "Bid, after signing declarations"
    return "Bid"


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 2 or args[0] not in ("--form", "--check", "--freeze"):
        print(__doc__)
        return 2
    what, path = args
    root = os.path.dirname(path) or "."
    answers_path = os.path.join(root, "answers_held_out.xlsx")
    try:
        if what == "--form":
            n_answers, n_rows = make_form(path, answers_path)
            print(f"Wrote {path}: {n_rows} rows to fill ({n_answers} frozen answers x {len(COMPANIES)} companies).")
            return 0
        problems, counts = check(path, answers_path)
    except (FileExistsError, ValueError) as e:
        print(f"Not done: {e}.")
        return 1
    for c, k in counts.items():
        print(f"Company {c}: " + ", ".join(f"{v} {n}" for v, n in k.items()))
    for p in problems[:50]:
        print("  " + p)
    if len(problems) > 50:
        print(f"  ... and {len(problems) - 50} more")
    if what == "--check":
        print("No problem found." if not problems else f"{len(problems)} problem(s).")
        return 0 if not problems else 1
    frozen = os.path.join(root, "verdicts_frozen.json")
    if os.path.exists(frozen):
        print(f"{frozen} exists: the verdicts were frozen already; not changed")
        return 1
    if problems:
        print("Not frozen: put the problems right first.")
        return 1
    record = {"file": os.path.basename(path), "sha256": answers.sha256(path),
              "answers_sha256": answers.sha256(answers_path), "frozen_on": datetime.date.today().isoformat(),
              "counts": counts, "files_version": FILES_VERSION}
    with open(frozen, "w", encoding="utf-8") as f:
        json.dump(record, f, indent=2)
    print(f"Frozen: SHA-256 {record['sha256']}, {record['frozen_on']}; written to {frozen}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
