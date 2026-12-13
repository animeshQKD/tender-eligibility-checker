"""
gem_text.py - the text of a GeM bid document outside its tables, as passages that can be cited, and the
documents the bid refers to but does not contain.

The English of each line is kept (gem_fields.english_part; DECISIONS.md, D2). The lines are cut into
passages by what Phase 0 showed in two services bids (DECISIONS.md, findings of 2026-12-05):

  * section headings, known by their words ("EMD Detail", "Additional Qualification/Data Required",
    "Buyer Added Bid Specific Terms and Conditions", "Disclaimer", ...);
  * GeM's own numbered clauses after the EMD / ePBG / MII / MSE details ("1. If the bidder is a Micro or
    Small Enterprise ...", up to "8. Past Experience of Similar Services ..."): a number one more than the
    last starts a clause; a list that starts again at 1 after a line ending in ':' or ':-' belongs to the
    clause before it ("1. Three similar completed services ...");
  * in the buyer's added terms, a category heading starts a passage ("Generic", "Service & Support",
    "1. Generic", "6. Buyer Added Bid Specific ATC"); numbered sentences under it stay in it;
  * a passage runs on over a page break until the next one starts.

Each passage has an id "B-p<page>-<n>" (its first page, its number in the document), its section, its
number or heading, its text and the pages it spans. Sections after "Disclaimer" are GeM's standard notices:
kind "notice", kept for citing but never a source of criteria.

external_documents() lists what the bid points to outside itself: "Buyer uploaded ATC document Click here
to view the file", "Scope of Work:1779359673.pdf", "CA approval document link : View file"; attach_links()
gives each the web link that lies on its line, when the PDF still has it (a copy a buyer republished may
have lost its links: CAG's had none).
"""
import re
from dataclasses import dataclass, field

import gem_fields

FILES_VERSION = "2026-12-05a"

SECTIONS = {
    "emd detail": "EMD Detail",
    "epbg detail": "ePBG Detail",
    "mii compliance": "MII Compliance",
    "mse purchase preference": "MSE Purchase Preference",
    "additional qualification/data required": "Additional Qualification/Data Required",
    "technical specifications": "Technical Specifications",
    "additional specification documents": "Additional Specification Documents",
    "consignees/reporting officer and quantity": "Consignees/Reporting Officer and Quantity",
    "buyer added bid specific terms and conditions": "Buyer Added Bid Specific Terms and Conditions",
    "disclaimer": "Disclaimer",
}
DETAIL_SECTIONS = {"EMD Detail", "ePBG Detail", "MII Compliance", "MSE Purchase Preference"}
BID_CLAUSES = "Bid clauses"
BID_HEADER = "Bid header"
BUYER_TERMS = "Buyer Added Bid Specific Terms and Conditions"
NOTICE = "Disclaimer"

# category headings of the buyer's added terms seen so far; a numbered short line in that section is a
# heading too ("7. Buyer Added Bid Specific SLA")
ATC_HEADINGS = {"generic", "service & support", "certificates", "payment", "past project experience",
                "forms of emd and pbg", "buyer added bid specific scope of work(sow)",
                "buyer added bid specific atc", "buyer added bid specific sla", "warranty", "inspection",
                "delivery", "installation", "training"}

_NUMBERED = re.compile(r"^(\d{1,2})\.\s+(\S.*)$")
_CAPS_LABEL = re.compile(r"^([A-Z][A-Z &/()-]{3,50}):")             # "EMD EXEMPTION: ..."
_NUMBERED_HEADING = re.compile(r"^(\d{1,2})\.\s+([A-Z][\w &/()'-]{1,60})$")
_DOC_FILE = re.compile(r"^(?P<title>.+?)\s*:\s*(?P<file>\d{6,}\.pdf)$")
_DOC_CLICK = re.compile(r"^(?P<title>.+?)\s*(?:Click here to view the file\.?|:\s*View [Ff]ile)$")


def _norm(s: str) -> str:
    return " ".join((s or "").split())


def english_lines(page) -> list[tuple]:
    """The page's text outside its tables, line by line (sort=True), as (text, rectangle), with only the
    English of each line: a line with Hindi keeps what follows its last Hindi character
    (gem_fields.english_part); a line left with fewer than two letters (a stray mark of a broken font:
    'L') is dropped."""
    import pymupdf
    tables = [pymupdf.Rect(t.bbox) for t in page.find_tables().tables]
    out = []
    for block in page.get_text("dict", sort=True)["blocks"]:
        if block.get("type") != 0 or any(pymupdf.Rect(block["bbox"]).intersects(t) for t in tables):
            continue
        for line in block["lines"]:
            raw = "".join(span["text"] for span in line["spans"])
            text = gem_fields.english_part(raw) if gem_fields.has_hindi(raw) else _norm(raw)
            if sum(c.isalpha() for c in text) >= 2:
                out.append((text, pymupdf.Rect(line["bbox"])))
    return out


@dataclass
class Passage:
    id: str
    section: str
    title: str                 # "5" for GeM's clause 5, "Generic" for a heading of the buyer's terms
    lines: list = field(default_factory=list)
    pages: list = field(default_factory=list)
    kind: str = "clause"       # clause | heading-only | notice

    @property
    def text(self) -> str:
        return _norm(" ".join(self.lines))

    @property
    def where(self) -> str:
        p = self.pages
        return f"page {p[0]}" if len(set(p)) == 1 else f"pages {p[0]}-{p[-1]}"


def passages_from_lines(lines) -> list[Passage]:
    """lines: (page, text) in reading order, English only. Returns the passages (see module notes)."""
    out: list[Passage] = []
    section = BID_HEADER
    cur = None
    top = 0                    # last top-level clause number in the current section
    sub = 0                    # last number of a list inside the current clause, 0 when none

    def start(page, title, kind="clause"):
        nonlocal cur
        cur = Passage(f"B-p{page}-{len(out) + 1}", section, title, [], [page], kind)
        out.append(cur)

    def add(page, text):
        if cur is None:
            start(page, "")
        cur.lines.append(text)
        if not cur.pages or cur.pages[-1] != page:
            cur.pages.append(page)

    for page, raw in lines:
        text = _norm(raw)
        if not text:
            continue
        low = text.lower()
        if low in SECTIONS:
            if cur is not None and cur.kind == "heading-only" and cur.title == SECTIONS[low] and not cur.lines:
                continue                                    # the same heading printed twice
            section = NOTICE if (section == NOTICE or SECTIONS[low] == NOTICE) else SECTIONS[low]
            top, sub = 0, 0
            start(page, SECTIONS[low], "notice" if section == NOTICE else "heading-only")
            continue
        if section == NOTICE:
            add(page, text)
            continue
        m = _NUMBERED.match(text)
        c = _CAPS_LABEL.match(text)
        if section in DETAIL_SECTIONS and c:                # "EMD EXEMPTION: ..." under the EMD/ePBG details
            start(page, c.group(1))
            add(page, text)
            continue
        if section == BUYER_TERMS:
            h = _NUMBERED_HEADING.match(text)
            title = h.group(2) if h else text
            if title.lower() in ATC_HEADINGS or (h and not text.endswith(".")):
                start(page, title)
                cur.kind = "clause"
                continue
            add(page, text)
            continue
        if m:
            n = int(m.group(1))
            prev = cur.lines[-1] if cur is not None and cur.lines else ""
            if section in DETAIL_SECTIONS and n == 1:
                section, top, sub = BID_CLAUSES, 0, 0
            if sub and n == sub + 1:
                sub = n
                add(page, text)
                continue
            if n == 1 and top and re.search(r":\s*-?\s*$", prev):
                sub = 1
                add(page, text)
                continue
            if n == top + 1 or not top:
                top, sub = n, 0
                start(page, str(n))
                add(page, text)
                continue
        add(page, text)
    for p in out:
        if p.kind == "heading-only" and p.lines:
            p.kind = "clause"
    return out


@dataclass
class ExternalDocument:
    title: str
    file: str | None           # "1779359673.pdf" when the line names it
    page: int
    context: str = ""          # the heading on the line before, if any ("5. Buyer Added Bid Specific Scope Of Work(SOW)")
    uri: str | None = None     # the web link on that line, when the PDF still has it


def external_documents(lines) -> list:
    """lines: (page, text, rectangle or None). The lines that point to a document outside the bid:
    'Scope of Work:1779359673.pdf', 'Buyer uploaded ATC document Click here to view the file.',
    'CA approval document link : View file'. A title that starts in lower case began on the line before
    ('Undertaking of ... Please' / 'download standard format document and upload:1779337693.pdf')."""
    docs, prev = [], ""
    for page, raw, rect in lines:
        text = _norm(raw)
        m = _DOC_FILE.match(text) or _DOC_CLICK.match(text)
        if m:
            title = m.group("title").rstrip(" :")
            low = prev.lower()
            heading = bool(_NUMBERED_HEADING.match(prev)) or low in ATC_HEADINGS or low in SECTIONS
            context = prev if heading else ""
            if title[:1].islower() and prev:
                title, context = f"{prev} {title}", ""
            file = m.groupdict().get("file")
            docs.append((ExternalDocument(title, file, page, context), rect))
        prev = text
    return docs


def attach_links(docs, links) -> list:
    """docs: (ExternalDocument, rectangle) from external_documents(); links: (page, uri, rectangle). A
    document gets the link that lies on its line (same page, rectangles overlapping in height). Returns
    the links no document line took (such as a link in a table cell: "View File")."""
    used = set()
    for d, rect in docs:
        for i, (pg, uri, lr) in enumerate(links):
            if i in used or pg != d.page or rect is None:
                continue
            if lr.y0 < rect.y1 and rect.y0 < lr.y1:
                d.uri = uri
                used.add(i)
                break
    return [(pg, uri) for i, (pg, uri, _) in enumerate(links) if i not in used]


def read_gem_text(doc) -> dict:
    """The passages, the external documents and the links no document line took, of an open PyMuPDF
    document."""
    lines = [(page.number + 1, t, r) for page in doc for t, r in english_lines(page)]
    links = [(page.number + 1, l["uri"], l["from"]) for page in doc for l in page.get_links() if l.get("uri")]
    docs = external_documents(lines)
    other_links = attach_links(docs, links)
    return {"passages": passages_from_lines([(p, t) for p, t, _ in lines]),
            "external": [d for d, _ in docs], "other_links": other_links}
