r"""
company_profile.py - a company's profile, the facts the eligibility criteria are checked against
(DECISIONS.md, D3): one schema in two forms, an Excel workbook for users and JSON for tests and the tool.

    python company_profile.py --template my_company.xlsx     a new, empty workbook (refuses to overwrite)
    python company_profile.py --check my_company.xlsx        is it complete and in the form? (.xlsx or .json)
    python company_profile.py --to-json my_company.xlsx my_company.json
    python company_profile.py --to-excel profiles\company_a.json documents\company_a.xlsx

The workbook's sheets: Company and Declarations (one value per field), Turnover (one row per financial year),
Projects (one row per contract), Certificates (one row per certificate, registration or licence).
No identification numbers at all: no PAN, GSTIN, Udyam or registration number, only whether the company
holds each and until when. A profile a user gives is handled like the user's documents: read in memory,
never stored, never logged; --check prints the sheet, row and field of a problem, never a value.
Amounts are in rupees (5000000 for 50 lakh); dates are YYYY-MM-DD.
"""
import datetime
import json
import os
import re
import sys

FILES_VERSION = "2026-12-09d"
CONSTITUTIONS = ["Proprietorship", "Partnership", "LLP", "Private Limited", "Public Limited", "Society or Trust",
                 "Other"]
MSE = ["Micro", "Small", "Medium", "None"]
YES_NO = ["Yes", "No"]
CLIENT_TYPES = ["Central Government", "State Government", "PSU", "Autonomous Body", "Private", "Other"]
STATUSES = ["Completed", "Ongoing"]
STATES = [
    "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chhattisgarh", "Goa", "Gujarat", "Haryana",
    "Himachal Pradesh", "Jharkhand", "Karnataka", "Kerala", "Madhya Pradesh", "Maharashtra", "Manipur",
    "Meghalaya", "Mizoram", "Nagaland", "Odisha", "Punjab", "Rajasthan", "Sikkim", "Tamil Nadu", "Telangana",
    "Tripura", "Uttar Pradesh", "Uttarakhand", "West Bengal", "Andaman and Nicobar Islands", "Chandigarh",
    "Dadra and Nagar Haveli and Daman and Diu", "Delhi", "Jammu and Kashmir", "Ladakh", "Lakshadweep",
    "Puducherry"]

# (field, required, kind, hint); kind: text, date, choice list, whole number, states
COMPANY = [
    ("Name", True, "text", "the company's name"),
    ("Constitution", True, CONSTITUTIONS, "one of the list"),
    ("Incorporation date", True, "date", "YYYY-MM-DD, as on the certificate of incorporation or registration"),
    ("MSE category", True, MSE, "Micro, Small, Medium (Udyam registration) or None"),
    ("MSE valid until", False, "date", "YYYY-MM-DD, if the Udyam registration states one"),
    ("Startup recognised (DPIIT)", True, YES_NO, "Yes or No"),
    ("Startup recognition date", False, "date", "YYYY-MM-DD, if recognised"),
    ("Office states", True, "states", "the states or union territories with an office, separated by commas"),
    ("Staff count", False, "whole", "people on the company's own rolls"),
]
# Declarations the bidder signs (DECISIONS.md, 2026-12-09): the profile answers the common ones, so a criterion on
# them is checked in code; any other declaration is listed for the bidder to sign ("Declare").
DECLARATIONS = [
    ("Blacklisted, banned or debarred", True, YES_NO,
     "Yes if any ministry, department, PSU or other government body has blacklisted, banned or debarred the company "
     "and the ban is still in force"),
    ("Insolvency, liquidation or receivership", True, YES_NO,
     "Yes if the company is under insolvency, bankruptcy, liquidation or receivership proceedings"),
    ("Criminal case pending", True, YES_NO, "Yes if a criminal case is pending against the company or its owners"),
    ("From a country sharing a land border with India", True, YES_NO,
     "Yes if the company is from such a country (as GeM's land-border clause defines it)"),
]
KEY_VALUE = {"Company": ("company", COMPANY), "Declarations": ("declarations", DECLARATIONS)}
TABLES = {
    # sheet: [(column, required, kind, width, hint)]
    "Turnover": [
        ("Financial year", True, "fy", 14, "2024-25 (1 April 2024 to 31 March 2025)"),
        ("Turnover (rupees)", True, "amount", 20, "audited; 5000000 for 50 lakh"),
        ("Net worth (rupees)", False, "signed amount", 20, "at the end of that year; may be negative"),
    ],
    "Projects": [
        ("Client", True, "text", 42, "the organisation the work was for"),
        ("Client type", True, CLIENT_TYPES, 20, "one of the list"),
        ("Description", True, "text", 50, "the services, in a few words (e.g. 'security guards, 40 posts')"),
        ("Value (rupees)", True, "amount", 18, "the contract's value"),
        ("Start date", True, "date", 14, "YYYY-MM-DD"),
        ("Completion date", False, "date", 16, "YYYY-MM-DD; empty if ongoing"),
        ("Status", True, STATUSES, 12, "Completed or Ongoing"),
        ("Completion certificate", True, YES_NO, 24, "Yes if the client issued one"),
    ],
    "Certificates": [
        ("Name", True, "text", 40, "e.g. PAN, GST registration, EPF registration, PSARA licence, ISO 9001:2015"),
        ("State", False, "state", 20, "for a licence that is valid in one state (PSARA, labour licence)"),
        ("Valid until", False, "date", 14, "YYYY-MM-DD; empty if it does not expire"),
    ],
}
SHEETS = list(KEY_VALUE) + list(TABLES)
FY = re.compile(r"^(\d{4})-(\d{2})$")
README = [
    "A company's profile for the Tender Eligibility Checker (DECISIONS.md, D3).",
    "Company and Declarations: one value per field. Turnover, Projects, Certificates: one row per item, from row 3 (row 2 says",
    "what goes in each column). Fields and columns marked * must be filled; a choice takes one of the listed values.",
    "Amounts are in rupees (5000000 for 50 lakh). Dates are YYYY-MM-DD. Financial years are written 2024-25.",
    "Do not write any identification number (PAN, GSTIN, Udyam, registration or licence numbers): only the name",
    "of each certificate or registration the company holds, and until when it is valid.",
    "The checker reads this file in memory and does not keep it.",
]


class ProfileError(ValueError):
    """A profile that cannot be read at all (a missing sheet, a file that is not a workbook)."""


def _blank():
    return {**{key: {f: "" for f, *_ in fields} for key, fields in KEY_VALUE.values()}, **{s: [] for s in TABLES}}


def _date(v):
    if isinstance(v, datetime.datetime):
        return v.date().isoformat()
    if isinstance(v, datetime.date):
        return v.isoformat()
    return "" if v is None else str(v).strip()


def _cell(v):
    if isinstance(v, (datetime.date, datetime.datetime)):
        return _date(v)
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return "" if v is None else str(v).strip()


def _problem(kind, value, required):
    """Why a value does not fit its kind, or None. The message never repeats the value."""
    if value == "":
        return "is empty" if required else None
    if isinstance(kind, list):
        return None if value in kind else "is not one of the listed values"
    if kind == "date":
        try:
            datetime.date.fromisoformat(value)
        except ValueError:
            return "is not a date written YYYY-MM-DD"
        return None
    if kind in ("amount", "signed amount", "whole"):
        try:
            x = float(value.replace(",", ""))
        except ValueError:
            return "is not a number"
        if kind != "signed amount" and x < 0:
            return "is negative"
        if kind == "whole" and not x.is_integer():
            return "is not a whole number"
        return None
    if kind == "fy":
        m = FY.match(value)
        if not m or (int(m.group(1)) + 1) % 100 != int(m.group(2)):
            return "is not a financial year written like 2024-25"
        return None
    if kind == "state":
        return None if value in STATES else "is not a state or union territory of the list"
    if kind == "states":
        names = [s.strip() for s in value.split(",") if s.strip()]
        return None if names and all(s in STATES for s in names) else "names a state not in the list"
    return None


def check(profile) -> list:
    """The problems of a profile, each naming the sheet, the row and the field, never the value."""
    problems = []
    company = profile.get("company", {})
    for sheet, (key, fields) in KEY_VALUE.items():
        for field, required, kind, _hint in fields:
            p = _problem(kind, _cell(profile.get(key, {}).get(field, "")), required)
            if p:
                problems.append(f"{sheet}, {field}: {p}")
    if company.get("Startup recognised (DPIIT)") == "Yes" and not company.get("Startup recognition date"):
        problems.append("Company, Startup recognition date: is empty, but the company is recognised")
    for sheet, columns in TABLES.items():
        for i, row in enumerate(profile.get(sheet, []), 3):
            for col, required, kind, _w, _hint in columns:
                p = _problem(kind, _cell(row.get(col, "")), required)
                if p:
                    problems.append(f"{sheet}, row {i}, {col}: {p}")
            if sheet == "Projects":
                done, end = row.get("Status"), _cell(row.get("Completion date", ""))
                if done == "Completed" and not end:
                    problems.append(f"Projects, row {i}, Completion date: is empty, but the status is Completed")
                start = _cell(row.get("Start date", ""))
                if start and end and not _problem("date", start, True) and not _problem("date", end, True) \
                        and end < start:
                    problems.append(f"Projects, row {i}, Completion date: is before the start date")
    years = [r.get("Financial year") for r in profile.get("Turnover", [])]
    for y in sorted({y for y in years if years.count(y) > 1 and y}):
        problems.append(f"Turnover: the financial year {y} is given more than once")
    return problems


def _normal(profile) -> dict:
    """Every value as text, the way the workbook and the JSON give it; amounts without commas."""
    out = _blank()
    for key, fields in KEY_VALUE.values():
        for field, *_ in fields:
            out[key][field] = _cell(profile.get(key, {}).get(field, ""))
    for sheet, columns in TABLES.items():
        for row in profile.get(sheet, []):
            r = {col: _cell(row.get(col, "")) for col, *_ in columns}
            for col, _req, kind, *_ in columns:
                if kind in ("amount", "signed amount") and r[col]:
                    r[col] = r[col].replace(",", "")
            out[sheet].append(r)
    return out


def from_json(source) -> dict:
    """A profile from a JSON file's path or from its already-loaded dict."""
    data = source if isinstance(source, dict) else json.load(open(source, encoding="utf-8"))
    return _normal(data)


def from_excel(source) -> dict:
    """A profile from a workbook's path or from a file-like object holding it."""
    from openpyxl import load_workbook
    try:
        wb = load_workbook(source, read_only=True, data_only=True)
    except Exception as e:                                 # openpyxl raises several kinds
        raise ProfileError("the file is not an Excel workbook (.xlsx)") from e
    missing = [s for s in SHEETS if s not in wb.sheetnames]
    if missing:
        raise ProfileError(f"the workbook has no sheet {', '.join(missing)}")
    data = _blank()
    for sheet, (key, fields) in KEY_VALUE.items():
        names = {f for f, *_ in fields}
        for row in wb[sheet].iter_rows(min_row=2, values_only=True):
            if row and row[0] is not None:
                field = str(row[0]).rstrip(" *").strip()
                if field in names:
                    data[key][field] = row[1] if len(row) > 1 else ""
    for sheet, columns in TABLES.items():
        for row in wb[sheet].iter_rows(min_row=3, values_only=True):
            values = list(row[:len(columns)]) + [None] * (len(columns) - len(row[:len(columns)]))
            if any(v not in (None, "") for v in values):
                data[sheet].append(dict(zip([c for c, *_ in columns], values)))
    wb.close()
    return _normal(data)


def load(path) -> dict:
    return from_json(path) if str(path).lower().endswith(".json") else from_excel(path)


def to_excel(profile, path, overwrite=False):
    """The workbook of a profile (an empty profile gives the empty template)."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.datavalidation import DataValidation
    if os.path.exists(path) and not overwrite:
        raise FileExistsError(f"{path} exists: not overwritten")
    profile = _normal(profile)
    wb = Workbook()
    ws = wb.active
    ws.title = "Read me"
    for i, line in enumerate(README, 1):
        ws.cell(i, 1, line)
    ws.column_dimensions["A"].width = 110
    lists = wb.create_sheet("Lists")
    choice_lists = {"Constitution": CONSTITUTIONS, "MSE category": MSE, "Yes or No": YES_NO,
                    "Client type": CLIENT_TYPES, "Status": STATUSES, "State": STATES}
    where = {}
    for j, (name, values) in enumerate(choice_lists.items(), 1):
        lists.cell(1, j, name).font = Font(bold=True)
        for i, v in enumerate(values, 2):
            lists.cell(i, j, v)
        col = get_column_letter(j)
        where[tuple(values)] = f"=Lists!${col}$2:${col}${len(values) + 1}"
    lists.sheet_state = "hidden"                       # the drop-downs show the choices

    def validate(sheet, kind, cells):
        if isinstance(kind, list) or kind == "state":
            values = tuple(STATES if kind == "state" else kind)
            dv = DataValidation(type="list", formula1=where[values], allow_blank=True)
            sheet.add_data_validation(dv)
            dv.add(cells)

    for k, (sheet, (key, fields)) in enumerate(KEY_VALUE.items(), 1):
        c = wb.create_sheet(sheet, k)
        for j, title in enumerate(["Field", "Value", "What to write"], 1):
            c.cell(1, j, title).font = Font(bold=True)
        for i, (field, required, kind, hint) in enumerate(fields, 2):
            c.cell(i, 1, field + (" *" if required else ""))
            _put(c.cell(i, 2), profile[key][field], kind)
            c.cell(i, 3, hint)
            validate(c, kind, f"B{i}")
        width = 45 if key == "declarations" else 30
        c.column_dimensions["A"].width, c.column_dimensions["B"].width, c.column_dimensions["C"].width = width, 40, 70
    for k, (sheet, columns) in enumerate(TABLES.items(), len(KEY_VALUE) + 1):
        t = wb.create_sheet(sheet, k)
        for j, (col, required, kind, width, hint) in enumerate(columns, 1):
            t.cell(1, j, col + (" *" if required else "")).font = Font(bold=True)
            t.cell(2, j, hint).alignment = Alignment(wrap_text=True, vertical="top")
            t.column_dimensions[get_column_letter(j)].width = width
            letter = get_column_letter(j)
            validate(t, kind, f"{letter}3:{letter}500")
        t.freeze_panes = "A3"
        for i, row in enumerate(profile[sheet], 3):
            for j, (col, _req, kind, *_rest) in enumerate(columns, 1):
                _put(t.cell(i, j), row[col], kind)
    wb.save(path)


# Thousands separators. Not Indian grouping (16,00,000): Excel can do it only with conditional sections, and
# LibreOffice shows a negative amount in such a section without its minus sign (tried 2026-12-09).
AMOUNT_FORMAT = "#,##0"


def _put(cell, value, kind):
    """A value in its cell: a date as a date, an amount as a number with thousands separators, the rest as
    text."""
    if not value:
        return
    if kind == "date" and not _problem("date", value, True):
        cell.value, cell.number_format = datetime.date.fromisoformat(value), "yyyy-mm-dd"
    elif kind in ("amount", "signed amount", "whole") and not _problem(kind, value, True):
        x = float(value)
        cell.value = int(x) if x.is_integer() else x
        if kind != "whole":
            cell.number_format = AMOUNT_FORMAT
    else:
        cell.value = value


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) == 2 and args[0] == "--template":
        to_excel(_blank(), args[1])
        print(f"Wrote {args[1]}: fill it in, then run  python company_profile.py --check {args[1]}")
        return 0
    if len(args) == 2 and args[0] == "--check":
        try:
            p = load(args[1])
        except ProfileError as e:
            print(f"Not read: {e}.")
            return 1
        problems = check(p)
        counts = ", ".join(f"{len(p[s])} {s.lower()} rows" for s in TABLES)
        print(f"{counts}; {len(problems)} problem{'s' if len(problems) != 1 else ''}")
        for line in problems:
            print("  " + line)
        return 1 if problems else 0
    if len(args) == 3 and args[0] == "--to-json":
        if os.path.exists(args[2]):
            print(f"{args[2]} exists: not overwritten")
            return 1
        p = load(args[1])
        problems = check(p)
        if problems:
            print(f"{len(problems)} problems: run --check first; nothing written")
            return 1
        with open(args[2], "w", encoding="utf-8", newline="\n") as f:
            json.dump(p, f, ensure_ascii=False, indent=1)
        print(f"Wrote {args[2]}")
        return 0
    if len(args) == 3 and args[0] == "--to-excel":
        try:
            to_excel(load(args[1]), args[2])
        except FileExistsError as e:
            print(e)
            return 1
        print(f"Wrote {args[2]}")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
