r"""
survey_reading.py - Phase 1: how the buyers' own documents of the DEVELOPMENT bids read, and where their
eligibility conditions are. Held-out bids are never read (DECISIONS.md, D7): the list of development bids
comes from documents\sets.json, and a held-out folder is refused even when named.

    python survey_reading.py --out survey_reading.txt            all development bids
    python survey_reading.py --out s.txt GEM-2026-B-8239114      one of them
    add --ocr to read scanned pages by OCR (needs Tesseract's English file: python fetch_ocr_data.py)

For each bid folder: the bid PDF is left to gem_fields.py and gem_text.py (it is GeM's form); every other
file is read once (identical files, same SHA-256, are named and skipped):
  * a PDF by project 4's reader.py: pages, pages with no text (scans), pages read by OCR, passages, clause
    numbers found, blank-form pages, the reader's warnings;
  * a Word .docx from its own XML (no package needed): paragraphs and characters;
  * an old Word .doc, a spreadsheet: named, not read;
and, for each file read, its outline (clause numbers and titles) and every passage (or paragraph) that speaks
of eligibility (ELIGIBILITY: eligibility, pre-qualification, turnover, similar work, net worth, blacklisting,
years of experience...): its id, clause number, title, page and first words. The output holds text of the documents: it stays private, like them.
"""
import hashlib
import json
import os
import re
import sys
import zipfile

import gem_fields
import ocr as ocr_module
import reader

FILES_VERSION = "2026-12-07b"
ELIGIBILITY = re.compile(r"eligib|pre-?qualif|qualifying criteria|qualification criteria|turnover|"
                         r"similar (?:work|service|nature|contract|completed)|net ?worth|blacklist|debar|solvency|"
                         r"years? of (?:past )?experience|experience of (?:at least|minimum)|annual financial", re.I)
SHOWN = 220                      # first characters of a passage shown


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def docx_paragraphs(path) -> list[str]:
    """The paragraphs of a .docx, from word/document.xml (tables' cells are paragraphs too)."""
    with zipfile.ZipFile(path) as z:
        xml = z.read("word/document.xml").decode("utf-8", "replace")
    out = []
    for p in re.findall(r"<w:p[ >].*?</w:p>", xml, flags=re.S):
        text = "".join(re.findall(r"<w:t[^>]*>(.*?)</w:t>", p, flags=re.S))
        text = (text.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
                .replace("&quot;", '"').replace("&apos;", "'"))
        if text.strip():
            out.append(" ".join(text.split()))
    return out


def development_folders(root):
    sets = json.load(open(os.path.join(root, "sets.json"), encoding="utf-8"))
    dev = [b.replace("/", "-") for b in sets["development"]]
    held = {b.replace("/", "-") for b in sets["held_out"]}
    return dev, held


def survey_pdf(path, w, ocr):
    d = reader.read(path, "A", os.path.basename(path), ocr=ocr)
    refs = sorted({p.ref for p in d.passages if p.ref}, key=lambda r: [int(x) if x.isdigit() else x
                                                                      for x in re.split(r"[.\-]", r)])
    w(f"    pages {d.pages}; passages {len(d.passages)}; clause numbers {len(refs)}"
      + (f" ({', '.join(refs[:25])}{' …' if len(refs) > 25 else ''})" if refs else ""))
    w(f"    pages with no text {d.pages_without_text or 'none'}; read by OCR {d.ocr_pages or 'none'}; "
      f"blank-form pages {d.template_pages or 'none'}")
    for warn in d.warnings:
        w(f"    reader warning: {warn}")
    outline, last = [], None
    for p in d.passages:                               # one line per clause or annexure, in order
        key = (p.ref, p.title)
        if key != last:
            name = f"{p.ref + ' ' if p.ref else ''}{p.title[:40]}" or "(before any clause)"
            outline.append(f"{name} (p{p.page})")
            last = key
    w(f"    outline: {' | '.join(outline)}")
    hits = [p for p in d.passages if ELIGIBILITY.search(f"{p.title} {p.text}")]
    w(f"    passages that speak of eligibility: {len(hits)}")
    for p in hits:
        pages = f"p{p.page}" if p.last_page == p.page else f"p{p.page}-{p.last_page}"
        w(f"      [{p.id}] ref '{p.ref}' {pages} {p.kind} '{p.title[:50]}': {' '.join(p.text.split())[:SHOWN]}")
    return d


def survey_folder(root, folder, w, ocr):
    path = os.path.join(root, folder)
    w("=" * 100)
    w(folder)
    seen = {}
    for f in sorted(os.listdir(path)):
        full = os.path.join(path, f)
        if not os.path.isfile(full) or f.lower() == "corrigendum.txt":
            continue
        h = sha(full)
        if h in seen:
            w(f"  {f}: the same file as {seen[h]} (not read again)")
            continue
        seen[h] = f
        low = f.lower()
        if low.endswith(".pdf"):
            import pymupdf
            try:
                is_bid = gem_fields.read_gem_fields(pymupdf.open(full))["bid_number"] is not None
            except Exception as e:
                w(f"  {f}: cannot open ({e})")
                continue
            if is_bid:
                w(f"  {f}: GeM's bid form (read by gem_fields.py and gem_text.py, not here)")
                continue
            w(f"  {f}: {os.path.getsize(full):,} bytes")
            try:
                survey_pdf(full, w, ocr)
            except Exception as e:                       # one bad file must not stop the survey
                w(f"    reader failed: {type(e).__name__}: {e}")
        elif low.endswith(".docx"):
            paras = docx_paragraphs(full)
            w(f"  {f}: Word file, {len(paras)} paragraphs, {sum(map(len, paras)):,} characters")
            hits = [p for p in paras if ELIGIBILITY.search(p)]
            w(f"    paragraphs that speak of eligibility: {len(hits)}")
            for p in hits:
                w(f"      {p[:SHOWN]}")
        elif low.endswith(".doc"):
            w(f"  {f}: old Word .doc file: not read (it needs converting first)")
        elif low.endswith((".xls", ".xlsx")):
            w(f"  {f}: spreadsheet: not read")
        else:
            w(f"  {f}: not read")


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    ocr = "--ocr" in args
    args = [a for a in args if a != "--ocr"]
    out_path, root = None, "documents"
    if "--out" in args:
        i = args.index("--out")
        if i + 1 >= len(args):
            print("--out needs a file name.")
            return 2
        out_path = args[i + 1]
        del args[i:i + 2]
    if "--root" in args:
        i = args.index("--root")
        root = args[i + 1]
        del args[i:i + 2]
    if ocr and not ocr_module.available():
        print("--ocr was asked for, but OCR is not set up (no tessdata\\eng.traineddata): "
              "run  python fetch_ocr_data.py  first.")
        return 1
    if not os.path.isfile(os.path.join(root, "sets.json")):
        print(f"No {os.path.join(root, 'sets.json')}: run python split_sets.py first.")
        return 1
    dev, held = development_folders(root)
    wanted = [a.replace("/", "-") for a in args] or dev
    refused = [f for f in wanted if f in held]
    if refused:
        print(f"Held out, not read: {', '.join(refused)}")
        return 3
    unknown = [f for f in wanted if f not in dev]
    if unknown:
        print(f"Not a development bid: {', '.join(unknown)}")
        return 3
    lines = []
    w = lines.append
    for i, folder in enumerate(wanted, 1):
        print(f"[{i}/{len(wanted)}] {folder}", flush=True)
        survey_folder(root, folder, w, ocr)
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
