"""
llm_criteria.py - Phase 2, step 3: the eligibility criteria in the buyer's own words (its added terms in the
bid form, its ATC and other documents), read by the model (DECISIONS.md, D6), each checked by code before it
is kept.

  1. sources: the passages that may hold a criterion (CANDIDATE words), from the bid form's buyer sections and
     from the buyer's documents (reader.py for PDFs, the paragraphs of a Word file);
  2. the model fills the criterion form (answers.COLUMNS) for each condition it finds, copying the words;
  3. code keeps a row only if its quoted words are in the passage it names (a "..." may join parts, in order),
     a threshold only if its number is in the quoted words, and a value of a listed field only if listed;
  4. a row that repeats one made by code (form_criteria, text_criteria) adds its place to that row's Notes.

    extract(sources, model, code_rows=()) -> (rows, report)
"""
import json
import re

import answers

FILES_VERSION = "2026-12-08f"
HOW = "model: quote checked by code"
BATCH_CHARS = 8_000
MAX_TOKENS = 12_000          # DeepSeek's reasoning counts against the reply: 4,096 cut replies off (2026-12-08)
SINGLE = {"turnover", "years of experience", "office location", "EMD", "net worth", "solvency"}
CANDIDATE = re.compile(
    r"eligib|qualif|turnover|experience|similar (?:work|service|nature|contract|completed)|net ?worth|blacklist|"
    r"debar|banned|solvency|solvent|insolven|bankrupt|liquidat|registered|registration|licen[cs]e|certificat|"
    r"\bISO\b|PSARA|\bEPF|\bESI|Udyam|start-?up|\boffice\b|presence|approved by|empanel|\bOEM\b|authori[sz]ation|"
    r"\bEMD\b|earnest money|local content|Class-I|land border|must have|should have|shall have", re.I)
BUYER_SECTIONS = ("Buyer Added Bid Specific", "Additional Qualification")
_ELSEWHERE = re.compile(r"(?:specified|mentioned|stated|prescribed|as per)\s+(?:in\s+)?(?:the\s+)?(?:published\s+)?"
                        r"(?:tender document|gem bid|bid document|tender)", re.I)
_STAFF = re.compile(r"\b(?:\d{1,2}(?:th|st|nd)\s*pass|minimum\s*\d{1,2}(?:th|st|nd)\b|graduate\b|driving licen[cs]e|"
                    r"gun licen[cs]e|arms? licen[cs]e|weapon|years? of age|age limit|height)", re.I)
_BIDDER = re.compile(r"\b(?:bidder|firm|agency|service provider|contractor|company|consultant|tenderer)", re.I)
# A topic a bid states once, however many places say it in other words: rows of one topic are one row.
TOPICS = [("land border", re.compile(r"land border|registered with the competent authority", re.I)),
          ("Class-I local supplier", re.compile(r"class[- ]?i\b.{0,20}local|local content", re.I)),
          ("insolvency", re.compile(r"insolven|bankrupt|liquidat|receivership", re.I)),
          ("PSARA licence", re.compile(r"(psara|private security agenc).{0,80}licen[cs]|licen[cs].{0,80}"
                                       r"(psara|private security agenc)", re.I))]
# A registration a bid names in several places ("Valid PAN card", "PAN Number", "PAN Card details"): one row.
# Only for rows of kind "registration or licence" (a declaration that names GST is not the GST registration).
REGISTRATIONS = [("PAN", re.compile(r"\bpan\b|permanent account number", re.I)),
                 ("GST", re.compile(r"\bgst(?:in)?\b|goods and services? tax", re.I)),
                 ("EPF", re.compile(r"\bepfo?\b|provident fund", re.I)),
                 ("ESI", re.compile(r"\besic?\b|state insurance", re.I)),
                 ("MSME", re.compile(r"\bmsme\b|udyam|\bnsic\b", re.I))]
# A row on a punishment (debarred, banned, blacklisted) has no topic: NTPC's debarment for violating the Make in
# India order names local content, but is not the Class-I rule (run 5, 2026-12-08).
_PUNISH = re.compile(r"debar|\bbann?ed\b|black[\s—–-]*list", re.I)
# GeM's standard terms that are not criteria, whatever the model says: duties after the award and the buyer's own.
_AFTER = re.compile(r"toll[- ]?free (?:telephone|number|no)|escalation matrix", re.I)
_FOR_BUYER = re.compile(r"to create custom bid", re.I)
# Not blacklisting: NTPC's "not banned by MoP or DoE" and "not debarred for violating the Make in India order"
# are two criteria (run 4, 2026-12-08).
_LINK_ONLY = re.compile(r"^(?:[^:]{0,120}:\s*\S+\.(?:pdf|docx?|xlsx?)\s*)+$|click here to view the file", re.I)

SYSTEM = f"""You read Indian government tender documents (GeM services bids) and list the ELIGIBILITY CRITERIA:
the conditions a bidder must meet to be allowed to bid or to be technically qualified. Examples: minimum
turnover, years of experience, past similar work (number and value of orders), an office in a place, a
registration or licence (PSARA, labour licence, EPF/ESI, GST, enlistment or approval by an authority), a
certificate (ISO, OEM authorisation), bank solvency, net worth, a declaration (not blacklisted, not
insolvent), local content or land-border rules, EMD.
NOT criteria:
- duties after the award (wages, statutory payments, support numbers, escalation matrices, keeping licences
  valid during the contract, taking no money from the staff), payment terms, penalties, the scope of work;
- consequences and procedures (what happens if an offer is withdrawn or a document is missing, how bids are
  evaluated or opened), conditions on the price quoted, and conditions on the BUYER (its own undertakings or
  approvals); but a minimum technical score a bid must reach to qualify IS a criterion (kind "other");
- the qualifications of the staff to be deployed (education, age, a guard's arms licence, a driver's licence);
- a document that only proves a criterion stated elsewhere (balance sheets or tax returns for turnover, work
  orders or performance certificates for experience): put it in "documents" of that criterion instead;
- how to fill a form, and a sentence that only refers to criteria stated elsewhere ("as per the GeM bid").
A blank form or checklist states a criterion only if it names a requirement not stated elsewhere. An
undertaking or declaration the bidder must submit with the bid (accepting the tender's terms and conditions,
not blacklisted, no relation to the buyer's officers) IS a criterion of kind "declaration". A
registration the bidder must hold (PAN, GST, EPF, ESI, incorporation, Udyam or NSIC, a labour or PSARA
licence) IS a criterion of kind "registration or licence", one row each, even when it is listed as a document
to upload. A rule on the bidder's country (a land border with India and registration with the Competent
Authority; countries that do not let Indian companies bid) is of kind "local content or land border".

Answer with JSON only: {{"criteria": [ ... ]}}, one object per criterion, with these keys:
  "passage": the id of the passage it is in (as given in square brackets)
  "kind": one of {json.dumps(answers.KINDS)}
  "requirement": the words of the passage that state it, COPIED EXACTLY (same spelling, same numbers); you may
                 leave out words in the middle with "..."
  "threshold": the number only (150 for "150 Lakh"), or ""
  "unit": one of {json.dumps(answers.CHOICES["Unit"])} or ""
  "period": e.g. "last 3 financial years", or ""
  "relaxed_for_mse", "relaxed_for_startup": "Yes", "No", "Partial" or "Not stated" (only what the text says)
  "mandatory": "Yes" or "No"
  "documents": what the bidder must upload to show it, or ""
  "notes": anything needed to read it right, or ""
List nothing that is not in the passages. If there is no criterion, answer {{"criteria": []}}."""


def _norm(s: str) -> str:
    s = s.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    s = s.replace("–", "-").replace("—", "-").replace("…", "...")
    return re.sub(r"\s+", " ", s).strip().lower()


def quoted_in(requirement: str, text: str) -> bool:
    """Are the quoted words in the text, the parts around each "..." in order?"""
    hay = _norm(text)
    pos = 0
    parts = [p.strip(" .;,") for p in _norm(requirement).split("...")]
    parts = [p for p in parts if p]
    if not parts:
        return False
    for p in parts:
        i = hay.find(p, pos)
        if i < 0:
            return False
        pos = i + len(p)
    return True


def _digits(s: str) -> str:
    return re.sub(r"[,\s]", "", s)


def _numbers(text: str) -> set:
    return {float(n.replace(",", "")) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text)
            if re.fullmatch(r"[\d,]+(?:\.\d+)?", n)}


def threshold_in(threshold: str, requirement: str) -> bool:
    """Is the threshold one of the numbers written in the quoted words (a whole number, not a part of one)?"""
    t = _digits(threshold)
    if not t:
        return True
    try:
        return float(t) in _numbers(requirement)
    except ValueError:
        return False


# ---------------------------------------------------------------- sources
def source(pid, file_name, page, clause, text, template=False):
    return {"id": pid, "file": file_name, "page": page, "clause": clause, "text": text, "template": template}


def from_bid_form(gem_text_passages, file_name, standard=None) -> list:
    """The bid form's buyer sections, without GeM's standard clauses (text_criteria reads those) and without
    lines that only link a file."""
    import text_criteria
    standard = standard or (text_criteria._SIMILAR, text_criteria._EXPERIENCE, text_criteria._TURNOVER,
                            text_criteria._EMD, text_criteria._OFFICE, text_criteria._STANDING)
    out = []
    for p in gem_text_passages:
        if not any(p.section.startswith(s) for s in BUYER_SECTIONS):
            continue
        t = p.text
        if not t.strip() or _LINK_ONLY.search(t) or any(r.search(t) for r in standard):
            continue
        out.append(source(p.id, file_name, p.pages[0], p.title if p.title[:1].isdigit() else p.section, t))
    return out


def from_reader(document, file_name) -> list:
    return [source(p.id, file_name, p.page, p.ref or p.title, p.text, p.kind == "template")
            for p in document.passages if p.text.strip()]


def from_paragraphs(paragraphs, file_name, prefix="W") -> list:
    return [source(f"{prefix}-{i}", file_name, "", "", t) for i, t in enumerate(paragraphs, 1) if t.strip()]


def candidates(sources) -> list:
    return [s for s in sources if CANDIDATE.search(s["text"])]


def batches(sources, limit=BATCH_CHARS) -> list:
    out, cur, size = [], [], 0
    for s in sources:
        n = len(s["text"]) + 40
        if cur and size + n > limit:
            out.append(cur)
            cur, size = [], 0
        cur.append(s)
        size += n
    if cur:
        out.append(cur)
    return out


def prompt(batch) -> str:
    lines = []
    for s in batch:
        where = f"{s['file']}, page {s['page'] or '-'}" + (f", clause {s['clause']}" if s["clause"] else "")
        lines.append(f"[{s['id']}] ({where}{', a blank form' if s['template'] else ''})\n{s['text']}")
    return "Passages:\n\n" + "\n\n".join(lines)


def parse(reply: str) -> list:
    m = re.search(r"\{.*\}", reply or "", re.S)
    if not m:
        return []
    try:
        data = json.loads(m.group(0))
    except ValueError:
        return []
    items = data.get("criteria", []) if isinstance(data, dict) else []
    return [x for x in items if isinstance(x, dict)]


# ---------------------------------------------------------------- rows
def _pick(value, allowed, default):
    v = str(value or "").strip()
    for a in allowed:
        if v.lower() == a.lower():
            return a
    return default


def to_row(item, src, bid) -> tuple:
    """(row, None) or (None, why it was dropped)."""
    req = str(item.get("requirement") or "").strip()
    if not req or not quoted_in(req, src["text"]):
        return None, "quoted words not in the passage"
    thr = str(item.get("threshold") or "").strip()
    if not thr and _ELSEWHERE.search(req) and not re.search(r"\d", req):
        return None, "only refers to the tender document"
    if _STAFF.search(req) and not _BIDDER.search(req):
        return None, "about the staff, not the bidder"
    if _AFTER.search(req):
        return None, "a duty after the award"
    if _FOR_BUYER.search(req):
        return None, "a condition on the buyer"
    notes = str(item.get("notes") or "").strip()
    if thr and (not re.fullmatch(r"[\d,]+(?:\.\d+)?", thr) or not threshold_in(thr, req)):
        notes = "; ".join(x for x in (notes, f"the model's threshold '{thr}' is not in the quoted words") if x)
        thr = ""
    unit = _pick(item.get("unit"), answers.CHOICES["Unit"], "") if thr else ""
    row = {"Bid number": bid, "Kind": _pick(item.get("kind"), answers.KINDS, "other"),
           "Requirement as written": req, "File": src["file"], "Page": str(src["page"]),
           "Clause or field": src["clause"], "Threshold": thr, "Unit": unit,
           "Period": str(item.get("period") or "").strip(),
           "Relaxed for MSE": _pick(item.get("relaxed_for_mse"), answers.CHOICES["Relaxed for MSE"], "Not stated"),
           "Relaxed for startup": _pick(item.get("relaxed_for_startup"), answers.CHOICES["Relaxed for startup"],
                                        "Not stated"),
           "Mandatory": _pick(item.get("mandatory"), ["Yes", "No"], "Yes"),
           "Documents asked": str(item.get("documents") or "").strip(), "Notes": notes, "How decided": HOW,
           "Source passage": src["id"]}
    return row, None


def _core(text: str) -> str:
    """The words of a requirement without a leading clause number and without punctuation, for comparing
    the copies of one condition (8119822 has its ATC four times, OCR'd differently)."""
    t = _norm(text)
    t = re.sub(r"^(?:\d{1,2}(?:\.\d{1,2}){0,3}\.?|[a-z]\)|\([a-z0-9]+\))\s+", "", t)
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def _alike(a: str, b: str) -> bool:
    import difflib
    ca, cb = _core(a), _core(b)
    if not ca or not cb:
        return False
    if ca == cb or (min(len(ca), len(cb)) >= 20 and (ca in cb or cb in ca)):
        return True
    return difflib.SequenceMatcher(None, ca, cb).ratio() >= 0.85


def topic(row):
    """The one topic of a row (TOPICS; REGISTRATIONS for a registration or licence), or None: none for a row
    on a punishment, none for a row naming two topics."""
    if row["Kind"] not in ("declaration", "local content or land border", "registration or licence", "other"):
        return None
    req = row["Requirement as written"]
    if _PUNISH.search(req):
        return None
    hits = [name for name, rx in TOPICS + (REGISTRATIONS if row["Kind"] == "registration or licence" else [])
            if rx.search(req)]
    return hits[0] if len(hits) == 1 else None


def _same(a, b) -> bool:
    """The same criterion: the same kind and the same threshold and unit; or, for a kind a bid states once
    (SINGLE: turnover, years of experience, office location, EMD, ...), the same kind with one threshold
    missing; or the same words. Two declarations, two licences or two kinds of similar work are not merged
    on their kind alone (IIM's "one order ... network size >=1500 nodes" is not GeM's 40 % clause)."""
    if a["Kind"] != b["Kind"]:
        t = topic(a)
        return bool(t) and t == topic(b)
    if _alike(a["Requirement as written"], b["Requirement as written"]):
        return True
    ta_, tb_ = topic(a), topic(b)
    if ta_ and ta_ == tb_:
        return True
    ta, tb = _digits(a.get("Threshold", "")), _digits(b.get("Threshold", ""))
    if ta and tb:
        ua, ub = a.get("Unit", ""), b.get("Unit", "")          # IIM's "60" and "60 marks": one unit left out
        return float(ta) == float(tb) and (ua == ub or not ua or not ub)
    return a["Kind"] in SINGLE


def merge(code_rows, model_rows) -> list:
    rows = [dict(r) for r in code_rows]
    for m in model_rows:
        place = f"also in {m['File']}" + (f", p{m['Page']}" if m["Page"] else "") + \
                (f", {m['Clause or field']}" if m["Clause or field"] else "")
        twin = next((r for r in rows if _same(r, m)), None)
        if twin is not None:
            own = (twin.get("File"), str(twin.get("Page")), twin.get("Clause or field"))
            if own != (m["File"], str(m["Page"]), m["Clause or field"]) and place not in twin.get("Notes", ""):
                twin["Notes"] = "; ".join(x for x in (twin.get("Notes", ""), place) if x)
        else:
            rows.append(m)
    for i, r in enumerate(rows, 1):
        r["No."] = str(i)
    return rows


def extract(sources, model, code_rows=(), bid=None) -> tuple:
    """model: an object with .invoke(messages) -> a message with .content (llm.text_llm())."""
    from langchain_core.messages import HumanMessage, SystemMessage
    bid = bid or (code_rows[0]["Bid number"] if code_rows else "")
    by_id = {s["id"]: s for s in sources}
    cand = candidates(sources)
    report = {"passages": len(sources), "candidates": len(cand), "calls": 0, "proposed": 0, "kept": 0,
              "dropped": {}}
    report.update({"cut off": 0, "not JSON": 0, "split": 0})
    found = []

    def drop(why):
        report["dropped"][why] = report["dropped"].get(why, 0) + 1

    def run(batch, depth=0):
        reply = model.invoke([SystemMessage(SYSTEM), HumanMessage(prompt(batch))])
        report["calls"] += 1
        content = getattr(reply, "content", reply)
        meta = getattr(reply, "response_metadata", None) or {}
        cut = meta.get("finish_reason") == "length"
        items = parse(content)
        bad = not re.search(r"\{.*\}", content or "", re.S) or (not items and '"criteria"' not in (content or ""))
        if cut or bad:
            report["cut off" if cut else "not JSON"] += 1
            if len(batch) > 1 and depth < 3:          # the reply did not fit: ask again in two halves
                report["split"] += 1
                half = len(batch) // 2
                run(batch[:half], depth + 1)
                run(batch[half:], depth + 1)
                return
        report["proposed"] += len(items)
        ids = {s["id"] for s in batch}
        for item in items:
            pid = str(item.get("passage") or "")
            src = by_id.get(pid) if pid in ids else None
            if src is None:                            # a wrong id: the passage whose words it quotes, if one
                req = str(item.get("requirement") or "")
                hits = [s for s in batch if req and quoted_in(req, s["text"])]
                src = hits[0] if len(hits) == 1 else None
            if src is None:
                drop("names no passage of its batch")
                continue
            row, why = to_row(item, src, bid)
            if row is None:
                drop(why)
                continue
            found.append(row)

    for batch in batches(cand):
        run(batch)
    report["kept"] = len(found)
    return merge(list(code_rows), found), report
