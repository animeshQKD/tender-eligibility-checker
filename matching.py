r"""
matching.py - a criterion against a company profile, by code (DECISIONS.md, D4 and Phase 3).

    python matching.py --rows documents\rows_development.json [--out matching.txt] [--model] [bid ...]
        the development bids' criteria against the three invented profiles (profiles\), one line each;
        --model: the model judges whether each project's services are similar to the bid's (similarity.py)

Each check gives a verdict (Met, Not met, Unclear, or Declare: a declaration for the bidder to sign), the company's evidence, and the working in words, so
the matrix can show how each verdict was reached; never a verdict the code cannot show. The rules are the
tender's own words, as GeM's bid form states them (the clause is named in the working):
  * turnover: "the minimum average annual financial turnover of the bidder during the last three years,
    ending on 31st March of the previous financial year"; "In case the date of constitution / incorporation
    of the bidder is less than 3-year-old, the average turnover in respect of the completed financial years
    after the date of constitution shall be taken into account";
  * years of experience: "experience for number of years as indicated above in bid document (ending month of
    March prior to the bid opening) of providing similar type of services to any Central / State Govt
    Organization / PSU ... in support of having provided services during each of the Financial year";
  * the relaxations: "If the bidder is a Micro or Small Enterprise (MSE) as per latest orders issued by
    Ministry of MSME, the bidder shall be relaxed from the eligibility criteria of 'Bidder Turnover'" (and
    of "Experience Criteria"), and the same for "a DPIIT registered Startup", where the bid form says so;
  * office location: the states the bid form names;
  * EMD: its amount, and the exemption the bid form states for MSE service providers.
Whether the services are SIMILAR to the bid's is the model's judgement (similarity.py), given in facts["similar"];
without it a criterion that is met only if the services are similar is Unclear, and one that is not met even
if every project is similar is Not met. A young company's turnover is Unclear when counting the part year of
its incorporation changes the verdict (the clause does not say whether that year counts).
"""
import datetime
import json
import os
import re
import sys

import company_profile
import dates

FILES_VERSION = "2026-12-11b"
HOW = "checked in code"
UNITS = {"lakh": 1e5, "crore": 1e7, "rupees": 1.0}
GOVT = ("Central Government", "State Government", "PSU")
_NUMBER_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
                 "nine": 9, "ten": 10}


def inr(x) -> str:
    """Rupees with Indian grouping: 5000000 -> '₹50,00,000'; paise kept when there are any."""
    neg, x = x < 0, abs(x)
    whole, paise = int(x), round((x - int(x)) * 100)
    if paise == 100:
        whole, paise = whole + 1, 0
    s = str(whole)
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        s = ",".join(([head] if head else []) + groups) + "," + tail
    return ("-" if neg else "") + "₹" + s + (f".{paise:02d}" if paise else "")


def verdict(v, evidence, working, how=HOW, threshold="", documents=""):
    return {"Verdict": v, "Company evidence": evidence, "Working": working, "How decided": how,
            "Threshold (computed)": threshold, "Documents to upload": documents}


def _rupees(row):
    try:
        n = float(str(row.get("Threshold", "")).replace(",", ""))
    except ValueError:
        return None
    factor = UNITS.get((row.get("Unit") or "").lower())
    return None if factor is None else n * factor


def _years_in(text):
    m = re.search(r"\b(\d{1,2}|one|two|three|four|five|six|seven|eight|nine|ten)\s+(?:financial\s+)?years?\b",
                  text or "", re.I)
    if not m:
        return None
    w = m.group(1).lower()
    return int(w) if w.isdigit() else _NUMBER_WORDS[w]


def _date(s):
    try:
        return datetime.date.fromisoformat(s)
    except (TypeError, ValueError):
        return None


def _mse(profile, on):
    """(is an MSE on that date, why): Micro or Small, as the bid's clause says; a registration that ends
    before the date does not count."""
    c = profile["company"]
    cat = c.get("MSE category")
    if cat not in ("Micro", "Small"):
        return False, f"MSE category: {cat or 'not given'} (the bid's MSE terms are for a Micro or Small Enterprise)"
    until = _date(c.get("MSE valid until"))
    if until and until < on:
        return False, f"{cat} enterprise, but its registration is valid only until {until.isoformat()}"
    return True, f"{cat} enterprise"


def _startup(profile):
    c = profile["company"]
    if c.get("Startup recognised (DPIIT)") == "Yes":
        return True, f"DPIIT-recognised startup since {c.get('Startup recognition date') or '(date not given)'}"
    return False, "not a DPIIT-recognised startup"


def _a(word):
    return ("an " if word[0] in "AEFHILMNORSX" or word[0] in "aeiou" else "a ") + word      # "an MSE", "a startup"


def _relax(row, profile, on, what):
    """(verdict or None, working): Met through a relaxation the bid form grants, Unclear when it is partial,
    None when none applies."""
    notes = []
    for who, field, test in (("MSE", "Relaxed for MSE", lambda: _mse(profile, on)),
                             ("startup", "Relaxed for startup", lambda: _startup(profile))):
        status = row.get(field, "Not stated")
        ok, why = test()
        if not ok or status in ("No", "Not stated"):
            continue
        if status == "Yes":
            return "Met", (f"relaxed: the company is a {why}, and the bid form relaxes {what} for {_a(who)} "
                           f"(subject to meeting the quality and technical specifications; upload the "
                           f"supporting documents)")
        notes.append(f"the bid form relaxes {what} only in part for {_a(who)}, and the company is a {why}")
    if notes:
        return "Unclear", "; ".join(notes) + ": what part is relaxed is not stated"
    return None, ""


def check_turnover(row, profile, facts):
    if "OEM" in (row.get("Notes", "") + row.get("Requirement as written", "")):
        return verdict("Unclear", "-", "the OEM's turnover is not in the profile")
    need = _rupees(row)
    years = _years_in(row.get("Period", "")) or _years_in(row.get("Requirement as written", ""))
    opening = facts["bid_opening"]["value"]
    if need is None or not years or opening is None:
        return verdict("Unclear", "-", "the threshold, the number of years or the bid opening date is not read")
    on = opening.date()
    end = facts["bid_end"]["value"]
    if end is not None and dates.financial_year_of(end.date()) != dates.financial_year_of(on):
        return verdict("Unclear", "-", "the bid end and opening dates fall in different financial years, so "
                                       "'the previous financial year' is not certain")
    window = dates.financial_years(on.isoformat(), years)["years"]
    have = {r["Financial year"]: float(r["Turnover (rupees)"]) for r in profile["Turnover"]}
    incorporated = _date(profile["company"].get("Incorporation date"))
    young = bool(incorporated) and incorporated > dates.add_months(on, -36) and \
        "less than 3 years old" in row.get("Notes", "")
    if young:
        counted = [y for y in window if datetime.date(int(y[:4]), 4, 1) >= incorporated]
        rule = (f"the company was incorporated on {incorporated.isoformat()}, less than 3 years before the bid "
                f"opening ({on.isoformat()}): the bid counts only the completed financial years after that date")
    else:
        counted, rule = window, ""
    threshold = f"{row['Threshold']} {row['Unit']} = {inr(need)}, average of {', '.join(window)}"
    missing = [y for y in counted if y not in have]
    if missing:
        return verdict("Unclear", "-", f"the profile gives no turnover for {', '.join(missing)}", threshold=threshold)
    if counted:
        avg = sum(have[y] for y in counted) / len(counted)
        evidence = "; ".join(f"{y}: {inr(have[y])}" for y in counted) + f"; average {inr(avg)}"
        working = (f"average of {len(counted)} year{'s' if len(counted) != 1 else ''} = {inr(avg)} "
                   f"{'>=' if avg >= need else '<'} {inr(need)}")
    else:
        avg, evidence = None, "no completed financial year after incorporation in the window"
        working = f"no completed financial year after incorporation among {', '.join(window)}"
    if rule:
        working = rule + "; " + working
    if "GeM" in row.get("Notes", "") and "verified" in row.get("Notes", "").lower():
        working += "; the bid says GeM checks the turnover against its own data"
    # the financial year the company was incorporated in, if it ended inside the window: "the completed financial
    # years after the date of constitution" may or may not count this first, part year
    part = [y for y in window if young and y not in counted and datetime.date(int(y[:4]) + 1, 3, 31) >= incorporated]
    if part and part[0] in have:
        both = [y for y in window if y in counted or y == part[0]]
        avg2 = sum(have[y] for y in both) / len(both)
        if (avg2 >= need) != (avg is not None and avg >= need):
            working += (f"; counting also {part[0]}, the part year in which the company was incorporated "
                        f"({inr(have[part[0]])}): average of {len(both)} years = {inr(avg2)} "
                        f"{'>=' if avg2 >= need else '<'} {inr(need)}; the clause does not say whether a part "
                        f"year counts")
            v, why = _relax(row, profile, on, "the turnover criterion")
            if v:
                return verdict(v, evidence, working + "; " + why, threshold=threshold,
                               documents=row.get("Documents asked", ""))
            return verdict("Unclear", evidence, working, threshold=threshold)
    if avg is not None and avg >= need:
        return verdict("Met", evidence, working, threshold=threshold, documents=row.get("Documents asked", ""))
    v, why = _relax(row, profile, on, "the turnover criterion")
    if v:
        return verdict(v, evidence, working + "; " + why, threshold=threshold,
                       documents=row.get("Documents asked", ""))
    return verdict("Not met", evidence, working, threshold=threshold)


def check_experience(row, profile, facts):
    try:
        need = int(float(row.get("Threshold", "")))
    except ValueError:
        return verdict("Unclear", "-", "the number of years is not read" + (
            f" (the bid form asks for: {row['Documents asked']})" if row.get("Documents asked") else ""))
    opening = facts["bid_opening"]["value"]
    if opening is None:
        return verdict("Unclear", "-", "the bid opening date is not read")
    on = opening.date()
    window = dates.financial_years(on.isoformat(), need)["years"]
    govt_only = "Central / State Govt" in row.get("Notes", "")
    threshold = f"{need} financial year{'s' if need != 1 else ''}: {', '.join(window)}"
    judged = facts.get("similar")                    # {project index: (judgement, reason)} or None
    covered, unclear, missing, autonomous, undecided = [], [], [], [], []
    for fy in window:
        start, end = datetime.date(int(fy[:4]), 4, 1), datetime.date(int(fy[:4]) + 1, 3, 31)
        hits = []
        for i, p in enumerate(profile["Projects"]):
            s, e = _date(p["Start date"]), _date(p["Completion date"]) or on
            if s and s <= end and e >= start:
                hits.append((i, p))
        sim = lambda i: "similar" if judged is None else judged.get(i, ("unclear", ""))[0]
        govt = [(i, p) for i, p in hits if not govt_only or p["Client type"] in GOVT]
        auto = [(i, p) for i, p in hits if govt_only and p["Client type"] == "Autonomous Body"]
        ok = [p for i, p in govt if sim(i) == "similar"]
        if ok:
            covered.append(f"{fy}: {ok[0]['Client']} ({ok[0]['Client type']})")
        elif [p for i, p in auto if sim(i) == "similar"]:
            p = [p for i, p in auto if sim(i) == "similar"][0]
            unclear.append(f"{fy}: only {p['Client']} (Autonomous Body)")
            autonomous.append(fy)
        elif [p for i, p in govt + auto if sim(i) == "unclear"]:
            p = [p for i, p in govt + auto if sim(i) == "unclear"][0]
            unclear.append(f"{fy}: only {p['Client']}, whose services the model could not judge")
            undecided.append(fy)
        else:
            missing.append(fy)
    clients = "a Central / State Govt Organization / PSU" if govt_only else "any client"
    evidence = "; ".join(covered + unclear) or "no project in these years"
    if judged is None:
        similar_note, how = "", HOW              # said only where it decides the verdict (below)
    else:
        similar_note = "only projects whose services the model judged similar to this bid's are counted"
        how = f"{HOW}; similar services: the model's judgement"
    base = (f"services to {clients} needed in each of the {need} financial year{'s' if need != 1 else ''} "
            f"{window[0]}{' to ' + window[-1] if need > 1 else ''} (up to March before the bid opening, "
            f"{on.isoformat()})" + (f"; {similar_note}" if similar_note else ""))
    if not missing and not unclear:
        if judged is None:                           # every year covered, if the services are similar
            v, why = _relax(row, profile, on, "the experience criterion")
            if v == "Met":
                return verdict(v, evidence, f"{base}; {why}", how=how, threshold=threshold,
                               documents=row.get("Documents asked", ""))
            return verdict("Unclear", evidence, f"{base}; each year has such a project, but whether its services "
                                                 f"are similar to this bid's is not judged without the model",
                           how=how, threshold=threshold)
        return verdict("Met", evidence, base, how=how, threshold=threshold, documents=row.get("Documents asked", ""))
    gap = (f"no project in {', '.join(missing)}" if missing else "") + \
          ("; " if missing and unclear else "") + \
          "; ".join(x for x in (
              f"in {', '.join(autonomous)} only an autonomous body, which the clause does not name among the clients"
              if autonomous else "",
              f"in {', '.join(undecided)} only projects whose services the model could not judge" if undecided else "")
              if x)
    v, why = _relax(row, profile, on, "the experience criterion")
    if v:
        return verdict(v, evidence, f"{base}; {gap}; {why}", how=how, threshold=threshold,
                       documents=row.get("Documents asked", ""))
    return verdict("Unclear" if not missing else "Not met", evidence, f"{base}; {gap}", how=how, threshold=threshold)


def _states_in(text):
    m = re.search(r";\s*states:\s*(.+)$", text or "")
    if m:
        return [s.strip() for s in m.group(1).split(",") if s.strip()]
    low = (text or "").lower()
    return [s for s in company_profile.STATES if re.search(rf"\b{re.escape(s.lower())}\b", low)]


def check_office(row, profile, facts=None):
    want = _states_in(row.get("Requirement as written", ""))
    have = [s.strip() for s in profile["company"].get("Office states", "").split(",") if s.strip()]
    evidence = f"offices in {', '.join(have) or 'no state'}"
    if not want:
        return verdict("Unclear", evidence, "the bid's text names no state")
    hit = [s for s in want if s in have]
    working = f"required in {', '.join(want)}; the company has an office in {', '.join(hit) or 'none of them'}"
    if len(hit) == len(want):
        return verdict("Met", evidence, working, threshold=", ".join(want), documents=row.get("Documents asked", ""))
    if hit:
        return verdict("Unclear", evidence, working + "; whether one state is enough is not stated",
                       threshold=", ".join(want))
    return verdict("Not met", evidence, working, threshold=", ".join(want))


def check_emd(row, profile, facts):
    need = _rupees(row)
    if need is None:
        return verdict("Unclear", "-", "the EMD amount is not read")
    end = facts["bid_end"]["value"]
    on = end.date() if end else datetime.date.today()
    notes = row.get("Notes", "")
    if "exempt: MSE" in notes:
        ok, why = _mse(profile, on)
        if ok:
            return verdict("Met", why, f"exempt from the EMD of {inr(need)}: the bid form exempts MSE service "
                                       f"providers, with the supporting document", threshold=inr(need),
                           documents="the MSE (Udyam) certificate, for the exemption")
        return verdict("Met", why, f"an EMD of {inr(need)} to be submitted with the bid: the bid form's exemption "
                                   f"is for MSE service providers, and the company is not one", threshold=inr(need),
                       documents="the EMD")
    return verdict("Met", "-", f"an EMD of {inr(need)} to be submitted with the bid", threshold=inr(need),
                   documents="the EMD")


def check_similar_work(row, profile, facts):
    """GeM's clause: "similar Services over the last three years i.e. the current financial year and the last
    three financial years (ending month of March prior to the bid opening)": three completed services each
    costing at least 40 % of the estimated cost, or two at 50 %, or one at 80 %. Another similar-work row is
    not checked by code (None)."""
    if "3 services each at least 40%" not in row.get("Notes", ""):
        return None
    opening, value = facts["bid_opening"]["value"], facts.get("estimated_value", {}).get("value")
    if opening is None:
        return verdict("Unclear", "-", "the bid opening date is not read")
    on = opening.date()
    start = datetime.date(dates.financial_year_of(on) - 3, 4, 1)
    window = f"completed from {start.isoformat()} to the bid opening ({on.isoformat()})"
    judged = facts.get("similar")
    sim = lambda i: "similar" if judged is None else judged.get(i, ("unclear", ""))[0]
    done_all = sorted(((float(p["Value (rupees)"]), p, sim(i)) for i, p in enumerate(profile["Projects"])
                       if p["Status"] == "Completed" and _date(p["Completion date"])
                       and start <= _date(p["Completion date"]) <= on), key=lambda x: -x[0])
    done = [(v, p) for v, p, j in done_all if j == "similar"]
    doubt = [(v, p) for v, p, j in done_all if j == "unclear"]
    if judged is None:
        note, how = "whether the services are similar to this bid's: not judged yet", HOW
    else:
        note, how = "only projects the model judged similar are counted", f"{HOW}; similar services: the model's judgement"
    evidence = "; ".join(f"{p['Client']}: {inr(v)}, completed {p['Completion date']}" +
                         ("" if judged is None else f" ({j})") for v, p, j in done_all) or f"no project {window}"
    if value is None:
        return verdict("Unclear", evidence, f"the shares are of the estimated cost, and the bid form states none; "
                                            f"projects {window}")
    tiers = [(3, 0.4), (2, 0.5), (1, 0.8)]
    threshold = "; or ".join(f"{n} at {inr(value * share)} or more ({share:.0%} of {inr(value)})" for n, share in tiers)
    for n, share in tiers:
        enough = [v for v, _p in done if v >= value * share]
        if len(enough) >= n and judged is None:      # enough by value; similarity unknown
            return verdict("Unclear", evidence, f"{len(enough)} project{'s' if len(enough) != 1 else ''} {window} "
                                                f"cost {inr(value * share)} or more ({share:.0%} of the estimated "
                                                f"cost {inr(value)}), {n} needed, but whether their services are "
                                                f"similar to this bid's is not judged without the model", how=how,
                           threshold=threshold)
        if len(enough) >= n:
            return verdict("Met", evidence, f"{len(enough)} project{'s' if len(enough) != 1 else ''} {window} cost "
                                            f"{inr(value * share)} or more ({share:.0%} of the estimated cost "
                                            f"{inr(value)}), {n} needed; {note}", how=how, threshold=threshold,
                           documents=row.get("Documents asked", ""))
    counts = ", ".join(f"{sum(v >= value * share for v, _p in done)} at {share:.0%} ({inr(value * share)})"
                       for n, share in tiers) + f" of the estimated cost {inr(value)}"
    if any(len([v for v, _p in done + doubt if v >= value * share]) >= n for n, share in tiers):
        return verdict("Unclear", evidence, f"projects {window}: {counts} (3, 2 or 1 needed); enough only with "
                                            f"projects whose services the model could not judge", how=how,
                       threshold=threshold)
    if judged is None:
        note = "too few even if every project's services are similar to this bid's"
    return verdict("Not met", evidence, f"projects {window}: {counts} (3, 2 or 1 needed); {note}", how=how,
                   threshold=threshold)


# registrations and certificates the profile can name: (topic, the row's words, the profile's certificate name)
HOLDINGS = [
    ("PAN", r"\bpan\b|permanent account number", r"\bpan\b"),
    ("GST registration", r"\bgst(?:in)?\b|goods and services? tax", r"\bgst\b"),
    ("EPF registration", r"\bepfo?\b|provident fund", r"\bepf\b|provident fund"),
    ("ESI registration", r"\besic?\b|state insurance", r"\besi\b|state insurance"),
    ("PSARA licence", r"(?:psara|private security agenc).{0,80}licen[cs]|licen[cs].{0,80}(?:psara|private security "
                      r"agenc)", r"psara"),          # not "a training institute recognized under PSARA"
    ("MSME (Udyam) registration", r"\bmsme\b|udyam|\bnsic\b", r"\bmsme\b|udyam|\bnsic\b"),
    ("labour licence", r"labou?r licen[cs]e|contract labou?r", r"labou?r licen[cs]e"),
    ("ISO 9001", r"iso\s*9001", r"iso\s*9001"),
    ("shop and establishment registration", r"shop and establishment", r"shop and establishment"),
    ("certificate of registration or incorporation", r"incorporation certificate|registration/incorporation|"
     r"certificate of (?:registration|incorporation)", r"incorporation|partnership deed|registration of the firm"),
]
STATE_BOUND = ("PSARA licence", "labour licence")


def check_holding(row, profile, facts):
    """A registration, licence or certificate the row names and the profile can show; None when the row
    names none of HOLDINGS (judged elsewhere)."""
    text = row.get("Requirement as written", "")
    topics = [(t, rp) for t, rr, rp in HOLDINGS if re.search(rr, text, re.I)]
    if not topics:
        return None
    end = facts["bid_end"]["value"]
    on = end.date() if end else None
    want_states = [s for s in company_profile.STATES if re.search(rf"\b{re.escape(s)}\b", text)]
    place = "named in the row"
    if not want_states and facts.get("consignee_states"):
        want_states, place = list(facts["consignee_states"]), "the consignee's state, from the bid form"
    found, missing, lapsed, unsure = [], [], [], []
    for t, rp in topics:
        held = [c for c in profile["Certificates"] if re.search(rp, c["Name"], re.I)]
        if t.startswith("MSME") and profile["company"].get("MSE category") in ("Micro", "Small", "Medium"):
            held.append({"Name": f"Udyam registration ({profile['company']['MSE category']})", "State": "",
                         "Valid until": profile["company"].get("MSE valid until", "")})
        if t in STATE_BOUND and want_states:
            held = [c for c in held if c["State"] in want_states]
        if not held:
            missing.append(t + (f" for {', '.join(want_states)} ({place})" if t in STATE_BOUND and want_states
                                else ""))
            continue
        valid = [c for c in held if not c["Valid until"] or (on and _date(c["Valid until"]) >= on)]
        if not valid:
            last = max(held, key=lambda c: c["Valid until"])
            shown = last["Name"] + (f" ({last['State']})" if last["State"] else "")
            lapsed.append(f"{shown}: valid until {last['Valid until']}, before the bid end "
                          f"({on.isoformat() if on else '-'})")
        elif t in STATE_BOUND and not want_states:
            unsure.append(f"{t} held for {', '.join(c['State'] or 'no state' for c in valid)}; the row names no state")
        else:
            found.append(valid[0]["Name"] + (f" ({valid[0]['State']}{'; ' + place if place != 'named in the row' else ''})"
                              if valid[0]["State"] else "") +
                         (f", valid until {valid[0]['Valid until']}" if valid[0]["Valid until"] else ""))
    evidence = "; ".join(found + unsure + [x.split(", before the bid end")[0] for x in lapsed]) or "-"
    working = "; ".join(x for x in (
        f"held: {', '.join(found)}" if found else "", f"not in the profile: {', '.join(missing)}" if missing else "",
        "; ".join(lapsed), "; ".join(unsure)) if x)
    if lapsed or [m for m in missing if not m.startswith("MSME")]:
        return verdict("Not met", evidence, working)
    if missing:                       # often asked only of a bidder claiming an MSE benefit (CRPF's list)
        return verdict("Unclear", evidence, working + ": whether a bidder that is not an MSE needs one is not stated")
    if unsure:
        return verdict("Unclear", evidence, working + ": whether it covers the place of work is not stated")
    return verdict("Met", evidence, working, documents=row.get("Documents asked", ""))


# a declaration the profile answers (company_profile.DECLARATIONS): the row's words for it
DECLARED = [("Blacklisted, banned or debarred", r"black[\s—–-]*list|debar|\bbann?ed\b"),
            ("Insolvency, liquidation or receivership", r"insolven|bankrupt|liquidation|receivership|wound up|winding up"),
            ("Criminal case pending", r"criminal"),
            ("From a country sharing a land border with India", r"land border|registered with the competent authority")]
# what a declaration may also say that the profile does not answer: then the rest is the bidder's to declare
_MORE = re.compile(r"litigation|arbitration|defaulter|corrupt|fraud|related to|relation|income tax|labou?r law|"
                   r"transgression|convicted|moral turpitude|public servant|terminated|abide", re.I)
_SAY = {"abide": "abiding by a policy", "relation": "a relation", "related to": "a relation",
        "labor law": "labour laws", "labour law": "labour laws"}
# "liquidation", not "liquidated damages" (CRPF's undertaking on minimum wages, 2026-12-09)


def check_declaration(row, profile, facts=None):
    """A declaration: Not met when the profile's answer contradicts it, Met when the profile answers all of it,
    Declare (for the bidder to sign) otherwise. None for a row of kind "other" with no declaration in it."""
    text = row.get("Requirement as written", "")
    hits = [field for field, rx in DECLARED if re.search(rx, text, re.I)]
    docs = row.get("Documents asked", "") or "the declaration, as the bid words it"
    if not hits:
        if row.get("Kind") == "other":
            return None
        return verdict("Declare", "-", "a declaration the profile does not answer: for the bidder to sign if true",
                       how="needs a declaration", documents=docs)
    answers = {f: profile.get("declarations", {}).get(f, "") for f in hits}
    evidence = "; ".join(f"{f}: {a or 'not answered'}" for f, a in answers.items())
    yes = [f for f, a in answers.items() if a == "Yes"]
    blank = [f for f, a in answers.items() if a not in ("Yes", "No")]
    land = "From a country sharing a land border with India"
    if land in yes:
        yes.remove(land)
        if not yes:
            return verdict("Unclear", evidence, "the company is from a country sharing a land border with India: it may "
                                               "bid only if registered with the Competent Authority, which the profile "
                                               "does not record", how="the profile's declarations")
    if yes:
        return verdict("Not met", evidence, f"the profile answers Yes to: {', '.join(yes)}",
                       how="the profile's declarations")
    if blank:
        return verdict("Unclear", evidence, f"the profile does not answer: {', '.join(blank)}",
                       how="the profile's declarations")
    more = _MORE.findall(text)
    if more:
        return verdict("Declare", evidence, f"the profile answers No to {', '.join(hits)}; the declaration also covers "
                                            f"{', '.join(dict.fromkeys(_SAY.get(m.lower(), m.lower()) for m in more))}: for the bidder to "
                                            f"sign if true", how="needs a declaration", documents=docs)
    return verdict("Met", evidence, f"the profile answers No to: {', '.join(hits)}; sign the declaration as the bid "
                                    f"words it", how="the profile's declarations", documents=docs)


CHECKS = {"turnover": check_turnover, "years of experience": check_experience, "office location": check_office,
          "EMD": check_emd, "similar work": check_similar_work, "registration or licence": check_holding,
          "certificate": check_holding, "declaration": check_declaration,
          "local content or land border": check_declaration, "other": check_declaration}


def consignee_states(rows):
    """The states the bid form names for the consignee's office ("...required in the consignee's State: Yes;
    states: Delhi"): the place of work, for a licence valid in one state."""
    for r in rows:
        if r.get("Kind") == "office location" and "consignee" in r.get("Requirement as written", ""):
            return _states_in(r["Requirement as written"])
    return []


def check(row, profile, facts):
    """The verdict for a row, or None for a kind not checked by code yet."""
    f = CHECKS.get(row.get("Kind"))
    return f(row, profile, facts) if f else None


def main(argv=None) -> int:
    import pymupdf
    import bid_facts
    import catalogue
    import fetch_documents
    import gem_fields
    import survey_reading
    args = list(sys.argv[1:] if argv is None else argv)
    root, out_path, rows_path = "documents", None, None
    for flag in ("--root", "--out", "--rows"):
        if flag in args:
            i = args.index(flag)
            if i + 1 >= len(args):
                print(f"{flag} needs a value.")
                return 2
            root, out_path, rows_path = (args[i + 1] if flag == "--root" else root,
                                         args[i + 1] if flag == "--out" else out_path,
                                         args[i + 1] if flag == "--rows" else rows_path)
            del args[i:i + 2]
    use_model = "--model" in args
    args = [a for a in args if a != "--model"]
    if not rows_path:
        print(__doc__)
        return 2
    dev, held = survey_reading.development_folders(root)
    rows_by_bid = json.load(open(rows_path, encoding="utf-8"))["rows"]
    wanted = [a.replace("/", "-") for a in args] or dev
    if any(f in held for f in wanted):
        print("Held out, not read.")
        return 3
    here = os.path.dirname(os.path.abspath(__file__))
    profiles = {n: company_profile.load(os.path.join(here, "profiles", f"company_{n}.json")) for n in "abc"}
    model = None
    if use_model:
        import llm
        model = llm.text_llm(max_tokens=4000)
    lines = []
    for folder in wanted:
        bid = catalogue.bid_number_of(folder)
        path = os.path.join(root, folder)
        name = fetch_documents.has_bid_pdf(path, bid)
        corr = os.path.join(path, catalogue.CORRIGENDUM_TXT)
        facts = bid_facts.bid_facts(gem_fields.read_gem_fields(pymupdf.open(os.path.join(path, name))), name,
                                    catalogue.read_corrigendum(corr) if os.path.isfile(corr) else None)
        lines.append(bid_facts.line(facts))
        facts["consignee_states"] = consignee_states(rows_by_bid.get(bid, []))
        judged = {}
        if model is not None:
            import similarity
            service = facts["service"]["value"] or ""
            for n, p in profiles.items():
                judged[n] = similarity.judge(service, p["Projects"], model) if service else None
                got = judged[n] or {}
                if n == "a":
                    lines.append(f"  the tender's roles, as the model read them: {'; '.join(got.get('tender_roles', [])) or '-'}")
                lines.append(f"  similar services ({n.upper()}): " + "; ".join(
                    f"{p['Projects'][i]['Description']}: {j} ({r})" for i, (j, r) in sorted(
                        (k, v) for k, v in got.items() if isinstance(k, int))))
        for row in rows_by_bid.get(bid, []):
            got = {n: check(row, p, dict(facts, similar=judged.get(n))) for n, p in profiles.items()}
            if all(v is None for v in got.values()):
                continue
            lines.append(f"  {row['No.']}. {row['Kind']} | {row['Requirement as written'][:110]}")
            for n, v in got.items():
                lines.append(f"      {n.upper()}: {v['Verdict']} | {v['Working']}"
                             + (f" | evidence: {v['Company evidence']}" if v["Company evidence"] != "-" else ""))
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
