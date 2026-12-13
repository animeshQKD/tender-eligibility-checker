"""
form_criteria.py - the eligibility criteria a GeM bid form states in its own labelled fields, made by code
(DECISIONS.md, D6: code reads GeM's labelled fields; the model reads only free text). Each criterion is a
row of the form in D11 (answers.COLUMNS), so that it compares with the held-out answers row by row, plus
"How decided".

    criteria_from_fields(bid_number, fields, file_name) -> list of dicts

Fields used (gem_fields.FIELDS keys): min_avg_turnover, years_experience, similar_experience_required,
office_presence_required (+ office_presence_states), emd_amount, oem_avg_turnover, documents_required
(its "OEM Authorization Certificate", and the documents asked for turnover and experience), and the
relaxations (mse_relaxation, startup_relaxation: "for Years of Experience and Turnover"; or the
_turnover ones: "for Turnover" alone).
"""
import re

FILES_VERSION = "2026-12-08c"
HOW = "code: the bid form's field"

_AMOUNT = re.compile(r"(?P<num>\d+(?:\.\d+)?)\s*(?P<unit>lakh|crore)", re.I)
_YEARS = re.compile(r"(?P<num>\d+)\s*year", re.I)
_PERIOD = re.compile(r"\(for (?P<p>(?:the )?last \d+ (?:financial )?years|\d+ years)\)", re.I)


def _relaxation(value):
    """'Yes | Complete' -> Yes; 'Yes | Partial' -> Partial; 'No' -> No; else Not stated."""
    v = (value or "").strip().lower()
    if v.startswith("yes"):
        return "Partial" if "partial" in v else "Yes"
    if v.startswith("no"):
        return "No"
    return "Not stated"


def _row(bid, kind, field, file_name, **more):
    row = {"Bid number": bid, "Kind": kind, "Requirement as written": f"{field.label}: {field.value}",
           "File": file_name, "Page": str(field.page), "Clause or field": field.label, "Threshold": "",
           "Unit": "", "Period": "", "Relaxed for MSE": "Not stated", "Relaxed for startup": "Not stated",
           "Mandatory": "Yes", "Documents asked": "", "Notes": "", "How decided": HOW}
    row.update(more)
    return row


def criteria_from_fields(bid, fields, file_name) -> list:
    first = {}
    every = {}
    for f in fields:
        if f.key:
            first.setdefault(f.key, f)
            every.setdefault(f.key, []).append(f)
    docs = first["documents_required"].value if "documents_required" in first else ""
    asked = [d.strip() for d in docs.split("*", 1)[0].split(",") if d.strip()]

    def relaxed(who, also_experience):
        both, turnover_only = first.get(f"{who}_relaxation"), first.get(f"{who}_relaxation_turnover")
        if both:
            return _relaxation(both.value)
        if turnover_only and not also_experience:
            return _relaxation(turnover_only.value)
        return "Not stated"

    rows = []
    f = first.get("min_avg_turnover")
    if f:
        m, p = _AMOUNT.search(f.value), _PERIOD.search(f.label)
        notes = []
        if "turnover_criteria" in first:
            notes.append(f"{first['turnover_criteria'].label}: {first['turnover_criteria'].value}")
        rows.append(_row(bid, "turnover", f, file_name, Threshold=m.group("num") if m else "",
                         Unit=m.group("unit").lower() if m else "",
                         Period=p.group("p").lower() if p else "",
                         **{"Relaxed for MSE": relaxed("mse", False), "Relaxed for startup": relaxed("startup", False),
                            "Documents asked": "Bidder Turnover" if "Bidder Turnover" in asked else "",
                            "Notes": "; ".join(notes)}))
    f = first.get("years_experience")
    if f:
        m = _YEARS.search(f.value)
        note = "" if first.get("mse_relaxation") or not first.get("mse_relaxation_turnover") else \
            "the bid form's relaxation fields name turnover only"
        rows.append(_row(bid, "years of experience", f, file_name, Threshold=m.group("num") if m else "",
                         Unit="years" if m else "",
                         **{"Relaxed for MSE": relaxed("mse", True), "Relaxed for startup": relaxed("startup", True),
                            "Documents asked": "Experience Criteria" if "Experience Criteria" in asked else "",
                            "Notes": note}))
    f = first.get("similar_experience_required")
    if f and f.value.strip().lower().startswith("yes"):
        rows.append(_row(bid, "similar work", f, file_name,          # the relaxation fields name "Years of
                         **{"Documents asked": "Experience Criteria" if "Experience Criteria" in asked else "",
                            "Notes": "the values and the period are in the bid form's text"}))   # Experience and
        # Turnover": past similar services are not named, so "Not stated" (the answer form's Read me, 2026-12-08)
    yes = [f for f in every.get("office_presence_required", []) if f.value.strip().lower().startswith("yes")]
    if yes:
        states = sorted({s.value.strip() for s in every.get("office_presence_states", []) if s.value.strip()})
        pages = [str(p) for p in sorted({f.page for f in yes})]
        rows.append(_row(bid, "office location", yes[0], file_name,
                         **{"Requirement as written": f"{yes[0].label}: {yes[0].value}" +
                            (f"; states: {', '.join(states)}" if states else ""),
                            "Notes": f"stated on pages {', '.join(pages)}" if len(pages) > 1 else ""}))
    f = first.get("emd_amount")
    if f and re.fullmatch(r"\d+(?:\.\d+)?", f.value.strip()) and float(f.value) > 0:
        rows.append(_row(bid, "EMD", f, file_name, Threshold=f.value.strip(), Unit="rupees",
                         Notes="exemptions, if any, are in the bid form's text"))
    if "OEM Authorization Certificate" in asked:
        d = first["documents_required"]
        rows.append(_row(bid, "certificate", d, file_name,
                         **{"Requirement as written": f"{d.label}: OEM Authorization Certificate",
                            "Documents asked": "OEM Authorization Certificate"}))
    if "Experience Criteria" in asked and not first.get("years_experience") and not first.get("similar_experience_required"):
        d = first["documents_required"]            # 8239114: the document is asked, the years' clause unread
        rows.append(_row(bid, "years of experience", d, file_name,
                         **{"Requirement as written": f"{d.label}: Experience Criteria",
                            "Relaxed for MSE": relaxed("mse", True), "Relaxed for startup": relaxed("startup", True),
                            "Documents asked": "Experience Criteria",
                            "Notes": "the bid form has no years field; the years, if any, are in its text"}))
    f = first.get("oem_avg_turnover")
    if f:
        m = _AMOUNT.search(f.value)
        rows.append(_row(bid, "turnover", f, file_name, Threshold=m.group("num") if m else "",
                         Unit=m.group("unit").lower() if m else "", Notes="the OEM's turnover",
                         **{"Documents asked": "OEM Annual Turnover" if "OEM Annual Turnover" in asked else ""}))
    for i, r in enumerate(rows, 1):
        r["No."] = str(i)
    return rows
