r"""
catalogue.py - what is in documents\ : one folder per GeM bid, named from its bid number with '/' as '-'
("GEM-2026-B-8270550" for GEM/2026/B/8270550), holding the bid PDF and the documents it points to (the
buyer's ATC and scope of work) and any corrigenda (DECISIONS.md, D10: these files stay on this laptop).

    python catalogue.py --out catalogue_report.txt      the report in that file (UTF-8), and
                                                        documents\catalogue.json
    python catalogue.py                                 the report on screen

For each folder it reports:
  * every PDF with its size, pages and SHA-256, and which one is the bid (the PDF whose page 1 gives the
    bid number); a bid number that differs from the folder's name is an error;
  * the bid's buyer, item category and bid end date (gem_fields.py);
  * every document the bid points to (gem_text.py): "present" when a file of the link's name is in the
    folder, "MISSING" when not, "no link in the PDF" when the bid's copy has lost its links, and whether
    it is needed (every document except those that cannot hold eligibility conditions: payment terms,
    GeM availability report, the buyer's own approvals, penalties, geological reports, mine plans,
    drawings); a needed document that is missing, or whose presence cannot be checked, is a problem;
  * the other files of the folder; a picture is a problem (a corrigendum's text belongs in corrigendum.txt,
    which is read: "Modified On", "Bid extended to", "Bid Opening Date"); identical files are a note
    (buyers often upload one file into several slots).

The report holds no text of the documents beyond their titles and fields; catalogue.json is written
inside documents\, which .gitignore keeps out of git.
"""
import hashlib
import json
import os
import re
import sys

import pymupdf

import gem_fields
import gem_text

FILES_VERSION = "2026-12-07d"
FOLDER = re.compile(r"^GEM-(\d{4})-B-(\d+)$")
# documents that cannot hold eligibility conditions; every other document a bid points to is needed
# (a "Qualification Criteria" or "Instruction to Bidders" file can hold them)
NOT_NEEDED = re.compile(r"payment terms|availability report|\bGAR\b|undertaking of competent authority|"
                        r"buyer to upload undertaking|gazette notification|CA approval|penalt|geological report|"
                        r"mine plan|drawing",
                        re.I)
GTC_FILE = re.compile(r"\bGTC\b", re.I)       # GeM's own General Terms and Conditions, the same for every bid


def bid_number_of(folder: str):
    m = FOLDER.match(folder)
    return f"GEM/{m.group(1)}/B/{m.group(2)}" if m else None


DOC_EXT = (".pdf", ".doc", ".docx", ".xls", ".xlsx", ".zip", ".rar")
PICTURE_EXT = (".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp")
CORRIGENDUM_TXT = "corrigendum.txt"
_EXTENDED = re.compile(r"Bid extended to\s*:?\s*(\d{4}-\d{2}-\d{2}(?: \d{2}:\d{2}(?::\d{2})?)?)", re.I)
_OPENING = re.compile(r"Bid Opening Date\s*:?\s*(\d{4}-\d{2}-\d{2}(?: \d{2}:\d{2}(?::\d{2})?)?)", re.I)
_MODIFIED = re.compile(r"Modified On\s*:?\s*(\d{4}-\d{2}-\d{2}(?: \d{2}:\d{2}(?::\d{2})?)?)", re.I)


def link_file_name(uri):
    """The file name a link downloads as, when the link ends in one ('.../1779359673.pdf',
    '...fileDownloadPath=.../SOW_x.pdf', '.../BGFORMAT_x.docx'); None for a link with no file name
    ('.../downloadCAApprovalQCBS/1')."""
    if not uri:
        return None
    tail = uri.rstrip("/").rsplit("/", 1)[-1]
    return tail if tail.lower().endswith(DOC_EXT) else None


def read_corrigendum(path: str) -> dict:
    """The text of GeM's "Corrigendum Details" box, copied into corrigendum.txt (see parse_corrigendum)."""
    return parse_corrigendum(open(path, encoding="utf-8-sig", errors="replace").read())


def parse_corrigendum(text: str) -> dict:
    """GeM lists the changes newest first, each as "Modified On ... Bid extended to ... Bid Opening Date ...";
    the change with the latest "Modified On" decides the bid's current end and opening (not its place in the
    text)."""
    changes = []
    for block in re.split(r"(?=Modified On)", text, flags=re.I):
        m = _MODIFIED.search(block)
        if not m:
            continue
        e, o = _EXTENDED.search(block), _OPENING.search(block)
        changes.append({"modified_on": m.group(1), "bid_extended_to": e.group(1) if e else None,
                        "bid_opening": o.group(1) if o else None})
    latest = max(changes, key=lambda c: c["modified_on"]) if changes else None   # ISO text sorts as time
    return {"changes": changes, "current_end": latest and latest["bid_extended_to"],
            "current_opening": latest and latest["bid_opening"], "characters": len(text)}


def describe_pdf(path: str) -> dict:
    data = open(path, "rb").read()
    info = {"file": os.path.basename(path), "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    try:
        doc = pymupdf.open(path)
    except Exception as e:                                   # a damaged or not-PDF file
        info["error"] = f"cannot open: {e}"
        return info
    info["pages"] = doc.page_count
    fields = gem_fields.read_gem_fields(doc)
    info["bid_number"] = fields["bid_number"]
    if fields["bid_number"]:
        keys = {f.key: f.value for f in fields["fields"] if f.key}
        info["organisation"] = keys.get("organisation")
        info["item_category"] = keys.get("item_category")
        info["bid_end"] = keys.get("bid_end")
        text = gem_text.read_gem_text(doc)
        info["refers_to"] = [{"title": e.title, "page": e.page, "link_file": link_file_name(e.uri),
                              "has_link": e.uri is not None,
                              "needed": not NOT_NEEDED.search(e.title)} for e in text["external"]]
    return info


def scan(root: str = "documents") -> dict:
    out = {"files_version": FILES_VERSION, "folders": [], "problems": []}
    for name in sorted(os.listdir(root)):
        path = os.path.join(root, name)
        if not os.path.isdir(path):
            continue
        expected = bid_number_of(name)
        entry = {"folder": name, "bid_number": expected, "pdfs": [], "bid": None, "others": []}
        if expected is None:
            out["problems"].append(f"{name}: the folder's name is not GEM-YYYY-B-NNNNNNN")
        pdfs = sorted(f for f in os.listdir(path) if f.lower().endswith(".pdf"))
        entry["not_pdf"] = sorted(f for f in os.listdir(path)
                                  if not f.lower().endswith(".pdf") and f.lower() != CORRIGENDUM_TXT
                                  and os.path.isfile(os.path.join(path, f)))
        entry["notes"] = []
        corr = os.path.join(path, CORRIGENDUM_TXT)
        entry["corrigendum"] = read_corrigendum(corr) if os.path.isfile(corr) else None
        for f in entry["not_pdf"]:
            if f.lower().endswith(PICTURE_EXT):
                out["problems"].append(f"{name}: {f} is a picture: if it shows a corrigendum, copy the box's text "
                                       f"into {CORRIGENDUM_TXT} in this folder, then move the picture out")
        infos = [describe_pdf(os.path.join(path, f)) for f in pdfs]
        entry["pdfs"] = infos
        bids = [i for i in infos if i.get("bid_number")]
        for i in bids:
            if i["bid_number"] != expected:
                out["problems"].append(f"{name}: {i['file']} is bid {i['bid_number']}, not {expected}")
        mine = [i for i in bids if i["bid_number"] == expected]
        if not mine:
            out["problems"].append(f"{name}: no bid PDF of {expected} in the folder")
        elif len(mine) > 1:
            out["problems"].append(f"{name}: {len(mine)} PDFs give the bid number {expected}")
        bid = mine[0] if mine else None
        entry["bid"] = bid["file"] if bid else None
        present = {i["file"] for i in infos} | set(entry["not_pdf"])
        claimed = set()
        if bid:
            for r in bid["refers_to"]:
                if not r["has_link"]:
                    r["status"] = "no link in the PDF"
                    if r["needed"]:
                        out["problems"].append(f"{name}: needed document with no link in the bid's copy: "
                                               f"{r['title']} (page {r['page']})")
                elif r["link_file"] is None:
                    r["status"] = "the link names no file"
                    if r["needed"]:
                        out["problems"].append(f"{name}: needed document with a link that names no file: "
                                               f"{r['title']} (page {r['page']}); download it into the folder, "
                                               f"where it is listed among the other PDFs")
                elif r["link_file"] in present:
                    r["status"] = "present"
                    claimed.add(r["link_file"])
                else:
                    r["status"] = "MISSING"
                    if r["needed"]:
                        out["problems"].append(f"{name}: needed document missing: {r['title']} "
                                               f"(page {r['page']}, file {r['link_file']})")
        entry["others"] = [i["file"] for i in infos if i is not bid and i["file"] not in claimed]
        for f in entry["others"]:
            if GTC_FILE.search(f):
                out["problems"].append(f"{name}: {f} looks like GeM's General Terms and Conditions, the same for "
                                       f"every bid, not a document of this bid: move it out of the folder")
        same = {}
        for i in infos:
            same.setdefault(i["sha256"], []).append(i["file"])
        for files in same.values():
            if len(files) > 1:              # buyers often upload one file into several slots: a note
                entry["notes"].append(f"identical files (same SHA-256): {', '.join(files)}")
        out["folders"].append(entry)
    # the same file in two bid folders: one of them is very probably in the wrong folder
    where = {}
    for e in out["folders"]:
        for i in e["pdfs"]:
            where.setdefault(i["sha256"], set()).add(e["folder"])
    for sha, folders in where.items():
        if len(folders) > 1:
            names = sorted(f"{e['folder']}\\{i['file']}" for e in out["folders"] for i in e["pdfs"]
                           if i["sha256"] == sha)
            out["problems"].append(f"the same file is in {len(folders)} bid folders: {', '.join(names)}")
    return out


def report(cat: dict) -> str:
    lines = []
    for e in cat["folders"]:
        lines.append("=" * 100)
        lines.append(f"{e['folder']}  (bid {e['bid_number']})")
        for i in e["pdfs"]:
            role = "BID" if i["file"] == e["bid"] else ("referred to" if i["file"] not in e["others"] else "other")
            lines.append(f"  {role:<12} {i['file']}  {i['bytes']:,} bytes, {i.get('pages', '?')} pages, "
                         f"SHA-256 {i['sha256'][:12]}…" + (f"  {i['error']}" if "error" in i else ""))
        bid = next((i for i in e["pdfs"] if i["file"] == e["bid"]), None)
        if bid:
            lines.append(f"  buyer: {bid.get('organisation')} | item: {bid.get('item_category')} | "
                         f"bid end: {bid.get('bid_end')}")
            lines.append(f"  the bid points to {len(bid['refers_to'])} document(s):")
            for r in bid["refers_to"]:
                need = "needed" if r["needed"] else "not needed"
                lines.append(f"    p{r['page']}: {r['title'][:70]} -> {r['status']} ({need})"
                             + (f", file {r['link_file']}" if r["link_file"] else ""))
        if e["others"]:
            lines.append(f"  other PDFs (corrigenda, or to check): {', '.join(e['others'])}")
        if e.get("not_pdf"):
            lines.append(f"  files that are not PDFs: {', '.join(e['not_pdf'])}")
        c = e.get("corrigendum")
        if c:
            lines.append(f"  corrigendum.txt: {len(c['changes'])} change(s); now: bid end {c['current_end'] or '-'}, "
                         f"opening {c['current_opening'] or '-'} (the change of {max((x['modified_on'] for x in c['changes']), default='?')})")
        for n in e.get("notes", []):
            lines.append(f"  note: {n}")
    lines.append("=" * 100)
    lines.append(f"{len(cat['folders'])} folders; problems: {len(cat['problems'])}")
    lines.extend(f"  - {p}" for p in cat["problems"])
    return "\n".join(lines)


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    out_path = None
    if "--out" in args:
        i = args.index("--out")
        if i + 1 >= len(args):
            print("--out needs a file name.")
            return 2
        out_path = args[i + 1]
        del args[i:i + 2]
    root = args[0] if args else "documents"
    if not os.path.isdir(root):
        print(f"No folder {root}")
        return 1
    cat = scan(root)
    with open(os.path.join(root, "catalogue.json"), "w", encoding="utf-8") as f:
        json.dump(cat, f, indent=1, ensure_ascii=False)
    text = report(cat)
    if out_path:                       # written here in UTF-8: a PowerShell pipe would garble "…" and "₹"
        with open(out_path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text + "\n")
        print(f"Wrote {out_path}: {len(cat['folders'])} folders, {len(cat['problems'])} problems")
    else:
        print(text)
    print(f"Wrote {os.path.join(root, 'catalogue.json')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
