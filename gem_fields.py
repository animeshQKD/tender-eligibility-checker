"""
gem_fields.py - the labelled fields of a GeM bid document ("Bid Details", "EMD Detail", "ePBG Detail",
"MSE Purchase Preference"), read by code from the PDF's tables, with no model.

A GeM bid document prints these as tables of two columns: a label in Hindi and English
("बिड संख्या/Bid Number") and its value ("02-03-2026 17:00:00"). The Hindi text cannot be trusted (in
some files its glyphs come out as private-use characters, in others stray marks and digits stand in for
letters: "(3 वष2 का)"), so only the English part of each label is kept (DECISIONS.md, D2).

PyMuPDF's find_tables() sometimes cuts one label into several rows: the Hindi on one or two rows, the
English on the next, the value beside any of them; or the end of an English label alone on a row
("required (Months)."). fields_from_rows() joins such rows back into one field:
  * a row with Hindi starts a new field once the field being built already has its English;
  * a row with no Hindi joins the field being built only if that field has no English yet (its Hindi was
    on the rows before), or if that field has its value and this row has none (the end of its label,
    "required (Months)."); otherwise it starts a new field;
  * an empty row is skipped.

Each field keeps its page and table, so the matrix can cite where it was read, and the rows as PyMuPDF
gave them, so a join can be checked. A field with no value ("Bid Details") is a heading, and so is a
table's own heading row (HEADING_ROWS: "Specification | Values"). A value with Hindi keeps its English.

The bid number and date are not in a table: they are read from page 1's text ("Bid Number:
GEM/2026/B/7268408", "Dated: 20-02-2026").

FIELDS maps the English labels seen so far (Phase 0, three bids) to short keys; a label not in it is
kept with key None, so a new label is seen, never dropped.
"""
import re
from dataclasses import dataclass, field

FILES_VERSION = "2026-12-09a"

_HINDI = re.compile(r"[\u0900-\u097f\u200c\u200d\ue000-\uf8ff]")
_LEAD_JUNK = " /|:;,.-'\"!&%?>)"

# English label (lower case, spaces collapsed) -> key. Matched on the start of the label.
FIELDS = {
    "bid end date/time": "bid_end",
    "bid opening date/time": "bid_opening",
    "bid offer validity (from end date)": "bid_validity",
    "ministry/state name": "ministry",
    "department name": "department",
    "organisation name": "organisation",
    "office name": "office",
    "contact details of grievance redressal": "grievance_contact",
    "total quantity": "quantity",
    "item category": "item_category",
    "similar category": "similar_category",
    "searched strings used in gemarpts": "gemarpts_searched",
    "searched result generated in gemarpts": "gemarpts_result",
    "relevant categories selected for notification": "notified_categories",
    "contract period": "contract_period",
    "minimum average annual turnover of the bidder": "min_avg_turnover",
    "oem average turnover": "oem_avg_turnover",
    "years of past experience required": "years_experience",
    "past experience of similar services required": "similar_experience_required",
    "turnover eligibility criteria": "turnover_criteria",
    "mse relaxation for years of experience and turnover": "mse_relaxation",
    "startup relaxation for years of experience and turnover": "startup_relaxation",
    "document required from seller": "documents_required",
    "do you want to show documents uploaded by bidders": "show_documents",
    "minimum number of bids required to disable automatic bid extension": "auto_extension_min_bids",
    "number of days for which bid would be auto-extended": "auto_extension_days",
    "number of auto extension count": "auto_extension_count",
    "past performance": "past_performance",
    "bid to ra enabled": "reverse_auction",
    "type of bid": "bid_type",
    "time allowed for technical clarifications": "clarification_time",
    "inspection required": "inspection",
    "estimated bid value": "estimated_value",
    "evaluation method": "evaluation_method",
    "financial document indicating price breakup required": "price_breakup_required",
    "arbitration clause": "arbitration",
    "mediation clause": "mediation",
    "advisory bank": "advisory_bank",
    "emd amount": "emd_amount",
    "epbg percentage": "epbg_percent",
    "duration of epbg required": "epbg_months",
    "mse purchase preference": "mse_purchase_preference",
    "purchase preference to mse oems available upto price within": "mse_price_margin",
    "maximum percentage of bid quantity for mse purchase preference": "mse_max_quantity_percent",
    # in a services bid's specification tables (CAG, page 5): an eligibility condition, not a detail
    "is the geographical presence of the service provider's office required": "office_presence_required",
    # the same question with "registered office" (8119822, 8352250; 2026-12-08)
    "is geographical presence of the service provider registered office is required": "office_presence_required",
    "mse relaxation for turnover": "mse_relaxation_turnover",          # only turnover relaxed (8142674)
    "startup relaxation for turnover": "startup_relaxation_turnover",
    "status of annual maintenance service provider": "amc_provider_status",
    "name of states/ ut for geographical presence": "office_presence_states",
}

# a table's own heading row, label and value: kept as a heading (no value)
HEADING_ROWS = {("specification", "values")}


def _norm(s: str) -> str:
    return " ".join((s or "").split())


def has_hindi(text: str) -> bool:
    return bool(_HINDI.search(text or ""))


def english_part(cell: str) -> str:
    """The English of a label such as 'बिड संख्या/Bid Number': what follows the last Hindi (or
    private-use) character, without the '/' that joins the two and the stray marks before it:
    'ईपीबीजी प्रतिशत (%)/ePBG Percentage(%)' -> 'ePBG Percentage(%)'. A cell with no Hindi is returned
    as it is."""
    text = _norm(cell)
    last = max((m.end() for m in _HINDI.finditer(text)), default=-1)
    if last < 0:
        return text
    rest = text[last:]
    # ' (%)/ePBG ...', ') /Minimum ...', '/Bid ...', and one or two stray letters a broken font left in
    # place of Hindi: 'b /Beneficiary', 'i/Buyer Added ...'
    rest = re.sub(r"^(?:[^A-Za-z]*?|[^A-Za-z]*[A-Za-z]{1,2}\s*)/", "", rest, count=1)
    return rest.lstrip(_LEAD_JUNK).strip()


def key_of(label: str):
    low = _norm(label).lower()
    for start, key in FIELDS.items():
        if low.startswith(start):
            return key
    return None


@dataclass
class Field:
    label: str                     # the English label
    value: str
    page: int                      # 1-based
    table: int                     # 1-based, on that page
    rows: list = field(default_factory=list)    # the table's rows (1-based) the field was read from
    key: str | None = None
    cells: list = field(default_factory=list)   # those rows as PyMuPDF gave them, for checking a join

    @property
    def where(self) -> str:
        r = f"row {self.rows[0]}" if len(self.rows) == 1 else f"rows {self.rows[0]}-{self.rows[-1]}"
        return f"page {self.page}, table {self.table}, {r}"


def fields_from_rows(rows, page: int = 1, table: int = 1) -> list[Field]:
    """Join the rows of one two-column table into fields (see the module's notes)."""
    out: list[Field] = []
    cur = None                     # [english parts, value, row numbers, saw hindi]

    def flush():
        if cur is not None:
            label, value = _norm(" ".join(cur[0])).lstrip(_LEAD_JUNK).strip(), cur[1]   # "/ Estimated ..." when
            # the Hindi was on the row before (8119822, 8352250; 2026-12-09)
            if (label.lower(), value.lower()) in HEADING_ROWS:
                value = ""
            if label or value:
                out.append(Field(label, value, page, table, cur[2], key_of(label) if value else None, cur[4]))

    for i, row in enumerate(rows, 1):
        cells = [_norm(c) for c in (list(row) + ["", ""])[:2]]
        label_cell, value = cells
        if not label_cell and not value:
            continue
        hindi = has_hindi(label_cell)
        eng = english_part(label_cell)
        value = english_part(value)              # a value with Hindi ('मूल्य/ Values'): its English only
        if cur is None:
            starts_new = True
        else:
            has_english = bool(_norm(" ".join(cur[0])))
            if hindi:
                starts_new = has_english
            else:                                # joins only a field with no English yet, or the end of a
                starts_new = has_english and not (cur[1] and not value)   # label whose value is already read
        if starts_new:
            flush()
            cur = [[], "", [], False, []]
        if eng:
            cur[0].append(eng)
        if value:
            cur[1] = _norm(f"{cur[1]} {value}")
        cur[2].append(i)
        cur[3] = cur[3] or hindi
        cur[4].append(cells)
    flush()
    return out


_BID_NUMBER = re.compile(r"Bid Number:\s*(GEM/\d{4}/[A-Z]/\d+)")
_DATED = re.compile(r"Dated:\s*(\d{2}-\d{2}-\d{4})")


# Fields read from the page's text when no table holds them: KV's bid form (8352250) has its EMD amount at the
# top of page 3 without ruled lines, so the table finder sees no table there (2026-12-08). Table 0 = from text.
_UNRULED = [("emd_amount", "EMD Amount", re.compile(r"/EMD Amount\s*\n\s*([0-9][0-9,]*(?:\.[0-9]+)?)\s*\n"))]


# Amounts whose table cell can lose its decimal point: 8119822's "4637018.71" came out of the table as
# "463701871 ." (2026-12-09), a hundred times too much. The page's text keeps it right.
AMOUNT_KEYS = ("estimated_value", "emd_amount")


def _digits(s):
    return re.sub(r"\D", "", s or "")


def _mend_amounts(fields, doc):
    """An amount from a table is replaced by the number after its label in the page's text, when the two
    have the same digits (so only the decimal point or stray marks differ)."""
    for f in fields:
        if f.key not in AMOUNT_KEYS or not f.table or not 1 <= f.page <= doc.page_count:
            continue
        text = " ".join(doc[f.page - 1].get_text().split())
        words = [re.escape(w) for w in f.label.split()]
        m = re.search(r"\s*".join(words) + r"\s*:?\s*([0-9][0-9,]*(?:\.[0-9]+)?)", text)
        if m and _digits(m.group(1)) == _digits(f.value) and m.group(1) != f.value:
            f.value = m.group(1)


def read_gem_fields(doc) -> dict:
    """All the table fields of an open PyMuPDF document, and its bid number and date."""
    fields: list[Field] = []
    for page in doc:
        for t, table in enumerate(page.find_tables().tables, 1):
            if table.col_count != 2:
                continue
            fields.extend(fields_from_rows(table.extract(), page.number + 1, t))
    keys = {f.key for f in fields}
    for page in doc:                       # a field the table finder missed (no ruled table on its page)
        text = page.get_text()
        for key, label, pattern in _UNRULED:
            if key in keys:
                continue
            m = pattern.search(text)
            if m:
                fields.append(Field(label, m.group(1).strip(), page.number + 1, 0, key=key))
                keys.add(key)
    _mend_amounts(fields, doc)
    first = doc[0].get_text("text", sort=True) if doc.page_count else ""
    m, d = _BID_NUMBER.search(first), _DATED.search(first)
    return {"bid_number": m.group(1) if m else None, "dated": d.group(1) if d else None, "fields": fields}
