r"""
answers.py - the right answers for the held-out bids (DECISIONS.md, D7 and D11): one row per eligibility
criterion, in an Excel file that lives only in documents\ (never committed, never published).

    python answers.py --template documents\answers_held_out.xlsx    a new, empty form (refuses to overwrite)
    python answers.py --check documents\answers_held_out.xlsx       is every row complete and in the form?
    python answers.py --freeze documents\answers_held_out.xlsx      record its date and SHA-256 for good

--check and --freeze print counts and problems by sheet row only, never the text of a row: the answers
must not reach the person or the program that builds extraction before the held-out bids are measured.
--freeze writes documents\answers_frozen.json; once it exists the file must not change (a changed file
gives a different SHA-256, and measuring refuses it).
"""
import datetime
import hashlib
import json
import os
import re
import sys

FILES_VERSION = "2026-12-07a"
SHEET = "Criteria"
KINDS = ["turnover", "years of experience", "similar work", "office location", "registration or licence",
         "certificate", "solvency", "net worth", "declaration", "local content or land border", "EMD",
         "other"]
COLUMNS = [
    # (title, required, width, help)
    ("Bid number", True, 22, "GEM/2026/B/1234567, as printed on the bid form"),
    ("No.", True, 5, "1, 2, 3 ... within the bid"),
    ("Kind", True, 26, "one of the list"),
    ("Requirement as written", True, 70, "the words of the bid, copied exactly (shortened with ... if long)"),
    ("File", True, 30, "the file it is in: the bid form or a buyer's document, by its file name"),
    ("Page", True, 6, "page number in that file"),
    ("Clause or field", False, 22, "the clause number, or the bid form's field label"),
    ("Threshold", False, 12, "the number only (150 for '150 Lakh')"),
    ("Unit", False, 10, "lakh, crore, rupees, years, months, percent, number"),
    ("Period", False, 22, "e.g. 'last 3 financial years', 'last 7 years', 'at the bid end date'"),
    ("Relaxed for MSE", True, 12, "Yes, No, Partial or Not stated"),
    ("Relaxed for startup", True, 12, "Yes, No, Partial or Not stated"),
    ("Mandatory", True, 10, "Yes or No"),
    ("Documents asked", False, 40, "what the bidder must upload to show it"),
    ("Notes", False, 40, "anything else: a conflict between documents, an unclear point"),
]
CHOICES = {"Kind": KINDS, "Relaxed for MSE": ["Yes", "No", "Partial", "Not stated"],
           "Relaxed for startup": ["Yes", "No", "Partial", "Not stated"], "Mandatory": ["Yes", "No"],
           "Unit": ["lakh", "crore", "rupees", "years", "months", "percent", "number"]}
BID = re.compile(r"^GEM/20\d\d/B/\d{5,8}$")
README = [
    "The right answers for the held-out bids (DECISIONS.md, D7 and D11).",
    "One row per eligibility criterion: a condition the bidder must meet to be eligible (turnover, years of",
    "experience, similar work, office location, a registration or licence, a certificate, solvency, net worth, a",
    "declaration such as not blacklisted, local content or land border, EMD). Not a criterion: duties after award,",
    "payment terms, penalties, the scope of work.",
    "Read both the bid form (its fields and its text) and every buyer document it points to. A condition stated in",
    "two places is one row, with the other place in Notes; two places that disagree are one row, with the",
    "disagreement in Notes. A condition the bid form states only by a field (e.g. 'Minimum Average Annual",
    "Turnover of the bidder (For 3 Years): 50 Lakh (s)') is copied as 'label: value'.",
    "Staff qualifications per post ('Experience: 0 to 3 Years' in a manpower bid's specification) are about the",
    "staff, not the bidder: not a criterion.",
    "Columns marked * must be filled. Kind, the relaxations, Mandatory and Unit take one of the listed values.",
    "A bid with no criterion at all gets one row of Kind 'other' saying so.",
    "Once checked by Animesh, the file is frozen (python answers.py --freeze ...) and must not change again.",
]


def make_template(path, bids=None):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font
    from openpyxl.worksheet.datavalidation import DataValidation
    from openpyxl.utils import get_column_letter
    if os.path.exists(path):
        raise FileExistsError(f"{path} exists: not overwritten")
    wb = Workbook()
    ws = wb.active
    ws.title = "Read me"
    for i, line in enumerate(README, 1):
        ws.cell(i, 1, line)
    ws.column_dimensions["A"].width = 110
    lists = wb.create_sheet("Lists")
    for j, (name, values) in enumerate(CHOICES.items(), 1):
        lists.cell(1, j, name).font = Font(bold=True)
        for i, v in enumerate(values, 2):
            lists.cell(i, j, v)
    c = wb.create_sheet(SHEET, 1)
    for j, (title, required, width, hint) in enumerate(COLUMNS, 1):
        cell = c.cell(1, j, title + (" *" if required else ""))
        cell.font = Font(bold=True)
        c.cell(2, j, hint).alignment = Alignment(wrap_text=True, vertical="top")
        c.column_dimensions[get_column_letter(j)].width = width
    c.freeze_panes = "A3"
    for j, (title, *_rest) in enumerate(COLUMNS, 1):
        if title in CHOICES:
            k = list(CHOICES).index(title) + 1
            col = get_column_letter(k)
            dv = DataValidation(type="list", formula1=f"=Lists!${col}$2:${col}${len(CHOICES[title]) + 1}",
                                allow_blank=True)
            c.add_data_validation(dv)
            dv.add(f"{get_column_letter(j)}3:{get_column_letter(j)}2000")
    b = wb.create_sheet("Bids", 2)
    b.append(["Bid number", "Criteria rows", "Read from (files)"])
    for bid in bids or []:
        b.append([bid, "", ""])
    wb.save(path)


def _rows(path):
    from openpyxl import load_workbook
    wb = load_workbook(path, read_only=True, data_only=True)
    ws = wb[SHEET]
    out = []
    for n, row in enumerate(ws.iter_rows(min_row=3, values_only=True), 3):
        values = [("" if v is None else str(v).strip()) for v in row[:len(COLUMNS)]]
        values += [""] * (len(COLUMNS) - len(values))
        if any(values):
            out.append((n, dict(zip([t for t, *_ in COLUMNS], values))))
    return out


def check(path, held_out=None) -> tuple:
    """(problems, rows per bid). A problem names the sheet row and the column, never the row's text."""
    problems, per_bid = [], {}
    seen = set()
    for n, r in _rows(path):
        for title, required, _w, _h in COLUMNS:
            if required and not r[title]:
                problems.append(f"row {n}: '{title}' is empty")
            if r[title] and title in CHOICES and r[title] not in CHOICES[title]:
                problems.append(f"row {n}: '{title}' is not one of the listed values")
        bid = r["Bid number"]
        if bid and not BID.match(bid):
            problems.append(f"row {n}: the bid number is not of the form GEM/2026/B/1234567")
        if held_out is not None and bid and bid not in held_out:
            problems.append(f"row {n}: the bid is not a held-out bid")
        if r["Page"] and not r["Page"].isdigit():
            problems.append(f"row {n}: 'Page' is not a number")
        if r["Threshold"]:
            try:
                float(r["Threshold"].replace(",", ""))
            except ValueError:
                problems.append(f"row {n}: 'Threshold' is not a number")
            if not r["Unit"]:
                problems.append(f"row {n}: a threshold without a unit")
        if (bid, r["No."]) in seen:
            problems.append(f"row {n}: the number {r['No.']} is used twice in its bid")
        seen.add((bid, r["No."]))
        per_bid[bid] = per_bid.get(bid, 0) + 1
    for bid in held_out or []:
        if bid not in per_bid:
            problems.append(f"{bid}: no row")
    return problems, per_bid


def sha256(path) -> str:
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def _held_out(root="documents"):
    p = os.path.join(root, "sets.json")
    if not os.path.isfile(p):
        return None
    return json.load(open(p, encoding="utf-8"))["held_out"]


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 2 or args[0] not in ("--template", "--check", "--freeze"):
        print(__doc__)
        return 2
    what, path = args
    root = os.path.dirname(path) or "."
    held = _held_out(root)
    if what == "--template":
        try:
            make_template(path, held)
        except FileExistsError as e:
            print(e)
            return 1
        print(f"Wrote {path}: an empty form" + (f" for the {len(held)} held-out bids." if held else "."))
        return 0
    problems, per_bid = check(path, held)
    print(f"{sum(per_bid.values())} rows: " + ", ".join(f"{b} {n}" for b, n in sorted(per_bid.items())))
    for p in problems:
        print("  " + p)
    if what == "--check":
        print("No problem found." if not problems else f"{len(problems)} problem(s).")
        return 0 if not problems else 1
    frozen = os.path.join(root, "answers_frozen.json")
    if os.path.exists(frozen):
        print(f"{frozen} exists: the answers were frozen already; not changed")
        return 1
    if problems:
        print("Not frozen: put the problems right first.")
        return 1
    record = {"file": os.path.basename(path), "sha256": sha256(path),
              "frozen_on": datetime.date.today().isoformat(), "rows_per_bid": per_bid,
              "files_version": FILES_VERSION}
    with open(frozen, "w", encoding="utf-8") as f:
        json.dump(record, f, indent=2)
    print(f"Frozen: SHA-256 {record['sha256']}, {record['frozen_on']}; written to {frozen}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
