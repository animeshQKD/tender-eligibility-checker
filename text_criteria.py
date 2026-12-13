"""
text_criteria.py - what GeM's own standard clauses in the bid form's text add to the criteria of its fields
(form_criteria.py). The clauses are GeM's fixed wording, the same in every bid that has them, so code reads
them (DECISIONS.md, D6); the buyer's own words (its added terms, its documents) are left for the model.

    add_standard_clauses(rows, passages, file_name) -> rows, with the clauses' values merged in

Clauses read (first words, as on the development bid forms, 2026-12-08):
  "Past Experience of Similar Services: The bidder must have successfully executed/completed similar
   Services over the last three years ... Three similar completed services costing not less than ... 40% ..."
  "Years of Past Experience required: The bidder must have experience ... to any Central / State Govt
   Organization / PSU ..."
  "The minimum average annual financial turnover of the bidder during the last three [financial] years, ending
   on 31st March of the previous financial year ..." (with "financial": GeM validates the turnover itself)
  "EMD EXEMPTION: ... Under MSE category, only manufacturers for goods and Service Providers for Services
   are eligible for exemption from EMD ..."
  "AVAILABILITY OF OFFICE OF SERVICE PROVIDER: An office of the Service Provider must be located in the
   state of Consignee ..."
  "Bidder financial standing: The bidder should not be under liquidation, court receivership or similar
   proceedings, should not be bankrupt ..."
  "In terms of GeM GTC clause 26 regarding Restrictions on procurement from a bidder of a country which shares a
   land border with India, ... only if the bidder is registered with the Competent Authority." (in the long
   passage after the buyer's terms; in all 8 development bid forms)
A clause and a field that state the same condition make one row (the other place goes into Notes).
"""
import re

FILES_VERSION = "2026-12-08c"
HOW = "code: GeM's standard clause"
_COUNT = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5}
_SIMILAR = re.compile(r"Past Experience of Similar Services\s*:\s*The bidder must have successfully", re.I)
_SIMILAR_PART = re.compile(r"(one|two|three|four|five)\s+similar\s+completed\s+services?\s+costing\s+not\s+less\s+"
                           r"than\s+the\s+amount\s+equal\s+to\s+(\d+)\s*%", re.I)
_SIMILAR_PERIOD = re.compile(r"over the last (\w+) years i\.e\. (the current financial year and the last \w+ "
                             r"financial years)", re.I)
_EXPERIENCE = re.compile(r"Years of Past Experience required\s*:\s*The bidder must have experience", re.I)
_CLIENTS = re.compile(r"services to (any Central\s*/\s*State Govt Organization\s*/\s*PSU)", re.I)
_TURNOVER = re.compile(r"The minimum average annual financial turnover of the bidder during the last (\w+) "
                       r"((?:financial )?years), ending on 31st March of the previous financial year", re.I)
_YOUNG = re.compile(r"less than (?:3-year-old|three years old)", re.I)
_GEM_DATA = re.compile(r"validated by the system based on the financial data available on the GeM portal", re.I)
_EMD = re.compile(r"EMD EXEMPTION\s*:", re.I)
_EMD_MSE = re.compile(r"Under MSE category, only manufacturers for goods and Service Providers for Services are "
                      r"eligible for exemption from EMD", re.I)
_OFFICE = re.compile(r"AVAILABILITY OF OFFICE OF SERVICE PROVIDER\s*:", re.I)
_STANDING = re.compile(r"Bidder financial standing\s*:", re.I)
_LAND = re.compile(r"In terms of GeM GTC clause 26 regarding Restrictions on procurement from a bidder of a country "
                   r"which shares a land border with India, .*?registered with the Competent Authority\.", re.I | re.S)


def _short(text, n=300):
    return text if len(text) <= n else text[:n].rstrip() + " ..."


def _clause_name(p):
    return f"bid clause {p.title}" if p.title and p.title[0].isdigit() else p.section


def _place(p, file_name):
    return {"File": file_name, "Page": str(p.pages[0]), "Clause or field": _clause_name(p)}


def _note(row, text):
    row["Notes"] = "; ".join(x for x in (row.get("Notes", ""), text) if x)


def _new(rows, bid, kind, p, file_name, **more):
    row = {"Bid number": bid, "Kind": kind, "Requirement as written": _short(p.text), "Threshold": "", "Unit": "",
           "Period": "", "Relaxed for MSE": "Not stated", "Relaxed for startup": "Not stated", "Mandatory": "Yes",
           "Documents asked": "", "Notes": "", "How decided": HOW, **_place(p, file_name)}
    row.update(more)
    rows.append(row)
    return row


def add_standard_clauses(rows, passages, file_name, bid=None, page_texts=None) -> list:
    """page_texts: the bid form's text page by page, to give a sentence inside a long passage its own page."""
    rows = [dict(r) for r in rows]
    bid = bid or (rows[0]["Bid number"] if rows else "")
    kind = {}
    for r in rows:
        kind.setdefault(r["Kind"], r)
    for p in passages:
        t = p.text
        if _SIMILAR.search(t):
            parts = [(_COUNT[c.lower()], int(pc)) for c, pc in _SIMILAR_PART.findall(t)]
            period = _SIMILAR_PERIOD.search(t)
            r = kind.get("similar work")
            if r is None:
                r = kind["similar work"] = _new(rows, bid, "similar work", p, file_name)
            else:                                   # the clause states it; the field only says Yes
                field_place = f"also the bid form's field '{r['Requirement as written']}' (p{r['Page']})"
                r.update({"Requirement as written": _short(t), "How decided": HOW, **_place(p, file_name)})
                r["Notes"] = field_place
            if parts:
                low = min(parts, key=lambda x: x[1])
                r.update({"Threshold": str(low[1]), "Unit": "percent"})
                _note(r, "of the estimated cost: " + ", or ".join(f"{n} service{'s' if n > 1 else ''} each at least {pc}%"
                                                                  for n, pc in parts))
            if period:
                r["Period"] = period.group(2)
        elif _EXPERIENCE.search(t) and "years of experience" in kind:
            r = kind["years of experience"]
            r["Period"] = "ending the March before the bid opening"
            m = _CLIENTS.search(t)
            if m:
                _note(r, f"for clients: {m.group(1)} ({_clause_name(p)}, p{p.pages[0]})")
        elif _TURNOVER.search(t) and "turnover" in kind:
            r = kind["turnover"]
            m = _TURNOVER.search(t)
            r["Period"] = f"the last {m.group(1)} {m.group(2)}, ending on 31st March of the previous financial year"
            if "Chartered Accountant" in t:
                r["Documents asked"] = "; ".join(x for x in (r["Documents asked"], "audited balance sheets or a "
                                                             "Chartered Accountant / Cost Accountant certificate") if x)
            if _GEM_DATA.search(t):
                r["Documents asked"] = "none: GeM validates it from the financial data on its portal"
                _note(r, f"if GeM has data for only two of the three years, their average ({_clause_name(p)})")
            if _YOUNG.search(t):
                _note(r, f"a bidder less than 3 years old: the average of its completed years ({_clause_name(p)})")
        elif _EMD.search(t) and "EMD" in kind:
            r = kind["EMD"]
            if _EMD_MSE.search(t):
                r["Relaxed for MSE"] = "Yes"
                r["Notes"] = f"exempt: MSE service providers, with the supporting document ({p.section}, " \
                             f"p{p.pages[0]})"
                r["Documents asked"] = "the supporting document for the exemption, if claimed"
        elif _OFFICE.search(t):
            r = kind.get("office location")
            if r is None:
                kind["office location"] = _new(rows, bid, "office location", p, file_name,
                                                **{"Documents asked": "documentary evidence"})
            else:
                _note(r, f"also in the buyer's terms (p{p.pages[0]}): documentary evidence to be submitted")
                r["Documents asked"] = r["Documents asked"] or "documentary evidence"
        elif _STANDING.search(t):
            _new(rows, bid, "declaration", p, file_name, **{"Documents asked": "an undertaking, with the bid"})
        if _LAND.search(t):
            words = " ".join(_LAND.search(t).group(0).split())
            page = next((i for i, pt in enumerate(page_texts or [], 1) if "GTC clause 26" in pt), p.pages[-1])
            _new(rows, bid, "local content or land border", p, file_name,
                 **{"Requirement as written": words, "Page": str(page),
                    "Documents asked": "an undertaking of compliance, when bidding"})
    for i, r in enumerate(rows, 1):
        r["No."] = str(i)
    return rows
