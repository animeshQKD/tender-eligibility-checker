r"""
probe_pdf.py - Phase 0: how PyMuPDF reads a tender PDF, before any reader is written.

    python probe_pdf.py --out probe_output.txt documents\*.pdf

(The script expands the * itself and writes the file in UTF-8 itself: piping its output through
PowerShell re-encodes it, which garbled every Hindi letter of the first run.)

For each PDF it writes:
  * the file's SHA-256 and size, the page count and the PyMuPDF version;
  * per page: characters, the share of letters in Devanagari (Hindi), and how many characters are in
    Unicode's private-use area: glyphs the PDF's font gives no real character for, so text that cannot
    be read as letters at all;
  * every line that speaks of copying or sharing the document ("copyright", "reproduced", "must not be
    shared"), so a document with such a notice can be left out (DECISIONS.md, D9);
  * the bid number and date, and every labelled field gem_fields.py reads from the tables (label, value,
    where it was read), in full; a label gem_fields.FIELDS does not know yet is marked NEW LABEL, and for
    it and for every field joined from several rows, the rows as PyMuPDF gave them.

With --text it also writes the English text outside the tables as gem_text.py cuts it into passages
(GeM's standard clauses and the buyer's additional terms, where the other eligibility conditions are), the
documents the bid refers to but does not contain, with their web links, the links on no such line, and the
rows of every table that is not of two columns (gem_fields reads only those).

    python probe_pdf.py --text --out probe_text.txt documents\GeM-Bidding-9351453.pdf

A PDF with no GeM bid number on page 1 (a buyer's own ATC or scope-of-work document) is read with
project 4's reader.py instead, and its passages are written in full.

It writes nothing else and keeps nothing.
"""
import glob
import hashlib
import io
import os
import re
import sys

import pymupdf

import gem_fields
import gem_text
import reader

_NOTICE = re.compile(r"copyright|reproduc|not be (?:shared|copied)", re.I)   # not "confidential", "property of":
                                                                        # a contractor's duties used those words
_PRIVATE = re.compile(r"[\ue000-\uf8ff]")


def devanagari_share(text: str) -> float:
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return 0.0
    return sum("ऀ" <= c <= "ॿ" for c in letters) / len(letters)


def private_count(text: str) -> int:
    return len(_PRIVATE.findall(text))


def probe(path: str, out, text: bool = False) -> None:
    data = open(path, "rb").read()
    w = lambda s="": print(s, file=out)
    w("=" * 100)
    w(f"FILE {os.path.basename(path)}")
    w(f"  SHA-256 {hashlib.sha256(data).hexdigest()}  size {len(data):,} bytes  PyMuPDF {pymupdf.__version__}")
    doc = pymupdf.open(path)
    w(f"  pages {doc.page_count}")
    notices = []
    for page in doc:
        text = page.get_text("text", sort=True)
        w(f"  page {page.number + 1:>3}: {len(text):>6} characters, Devanagari {devanagari_share(text):4.0%} "
          f"of letters, private-use characters {private_count(text):>4}")
        for line in text.splitlines():
            if _NOTICE.search(line):
                notices.append((page.number + 1, line.strip()))
    w(f"  lines about copying or sharing: {len(notices)}")
    for n, line in notices:
        w(f"    p{n}: {line[:160]}")
    r = gem_fields.read_gem_fields(doc)
    if r["bid_number"] is None:                       # not a GeM bid form: a buyer's own document (ATC, SOW)
        rd = reader.read(path, "A", os.path.basename(path))
        w(f"  no GeM bid number on page 1: read by reader.py (project 4) as a buyer's document; "
          f"{len(rd.passages)} passages, running lines {rd.running_lines}, warnings {rd.warnings}")
        for p in rd.passages:
            pages = f"page {p.page}" if p.last_page == p.page else f"pages {p.page}-{p.last_page}"
            w(f"  [{p.id}] {p.kind}, ref '{p.ref}', title '{p.title}', {pages}")
            w(f"    | {p.text}")
        return
    w(f"  bid number {r['bid_number']}, dated {r['dated']}; {len(r['fields'])} fields read from tables:")
    for f in r["fields"]:
        tag = f.key or ("(heading)" if not f.value else "NEW LABEL")
        w(f"    {tag:<28} {f.label} = {f.value}   [{f.where}]")
        if len(f.rows) > 1 or tag == "NEW LABEL":         # show the rows a join or a new label came from
            for n, cells in zip(f.rows, f.cells):
                w(f"        row {n}: {' | '.join(cells)}")
    if text:
        rt = gem_text.read_gem_text(doc)
        w(f"  --- passages of the text outside the tables: {len(rt['passages'])} ---")
        for p in rt["passages"]:
            w(f"  [{p.id}] {p.kind}, section '{p.section}', title '{p.title}', {p.where}")
            for line in p.lines:
                w(f"    | {line}")
        w(f"  --- documents the bid refers to: {len(rt['external'])} ---")
        for e in rt["external"]:
            w(f"    p{e.page}: {e.title} | file {e.file} | context '{e.context}' | link {e.uri}")
        w(f"  --- other links (on no such line): {len(rt['other_links'])} ---")
        for n, uri in rt["other_links"]:
            w(f"    p{n}: {uri}")
        for page in doc:
            for t, table in enumerate(page.find_tables().tables, 1):
                if table.col_count == 2:
                    continue
                rows = table.extract()
                w(f"  --- page {page.number + 1}, table {t}: {len(rows)} rows x {table.col_count} columns "
                  f"(English part of each cell) ---")
                for r, row in enumerate(rows, 1):
                    cells = [gem_fields.english_part(c or "") for c in row]
                    w(f"    row {r}: {' | '.join(cells)}")



def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    text = "--text" in args
    args = [a for a in args if a != "--text"]
    out_path = None
    if "--out" in args:
        i = args.index("--out")
        if i + 1 >= len(args):
            print("--out needs a file name.")
            return 2
        out_path = args[i + 1]
        del args[i:i + 2]
    paths = []
    for a in args:
        paths.extend(sorted(glob.glob(a)) if any(ch in a for ch in "*?[") else [a])
    if not paths:
        print(__doc__)
        return 2
    for p in paths:
        if not os.path.isfile(p):
            print(f"Not a file: {p}")
            return 1
    buf = io.StringIO()
    for p in paths:
        probe(p, buf, text)
    if out_path:
        with open(out_path, "w", encoding="utf-8", newline="\n") as f:
            f.write(buf.getvalue())
        print(f"Wrote {out_path} ({len(paths)} PDF{'s' if len(paths) != 1 else ''}).")
    else:
        sys.stdout.write(buf.getvalue())
    return 0


if __name__ == "__main__":
    sys.exit(main())
