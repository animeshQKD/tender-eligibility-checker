r"""
fetch_documents.py - downloads the bids listed in documents\bids_to_fetch.json, and the documents each bid
points to, into the bid's folder (DECISIONS.md, D10: they stay on this laptop).

    python fetch_documents.py            then: python catalogue.py --out catalogue_report.txt
    python fetch_documents.py --all      every linked file: also the documents step 2 leaves out, the files
                                         linked outside the document lines ("View File" in a table), and
                                         the bid folders not in the list

For each bid:
  1. the bid PDF from its "showbidDocument" link, unless the folder already has a PDF of that bid;
  2. every needed document the bid PDF links to (catalogue.py's rule: all except payment terms, GeM
     availability report, the buyer's approvals, penalties, geological reports, mine plans, drawings),
     unless a file of that name is already in the folder; with --all, every document it links to (the held-out
     answers are read from everything the bid gives, 2026-12-07).

It is polite and honest: one request at a time, PAUSE seconds between requests, a user agent that names
this project, no retries beyond one. GeM's site runs a bot check; when it answers with a web page instead of
the file, nothing is saved and the link is listed at the end for you to open in your browser. The script
never tries to get past such a check.
"""
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

import pymupdf

import catalogue
import gem_fields
import gem_text

FILES_VERSION = "2026-12-07e"
PAUSE = 3.0                    # seconds between requests
TIMEOUT = 60
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) tender-eligibility-checker/0.1 (one-off download for research)"
_CD_NAME = re.compile(r'filename\*?=(?:UTF-8\'\')?"?([^";]+)"?', re.I)
_SAFE = re.compile(r'[<>:"/\\|?*\x00-\x1f]')

_last = [0.0]


def _wait():
    gap = time.monotonic() - _last[0]
    if gap < PAUSE:
        time.sleep(PAUSE - gap)
    _last[0] = time.monotonic()


def get(url: str):
    """(bytes, file name from the server or None, content type). One retry on a network error."""
    for attempt in (1, 2):
        _wait()
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
                cd = r.headers.get("Content-Disposition") or ""
                m = _CD_NAME.search(cd)
                return r.read(), (m.group(1).strip() if m else None), (r.headers.get("Content-Type") or "")
        except OSError:
            if attempt == 2:
                raise
    raise RuntimeError("unreachable")


def is_file_of_kind(data: bytes, name: str) -> bool:
    """A PDF starts with %PDF; Word/Excel (docx, xlsx) and zip files with PK; an old .doc/.xls with the OLE
    signature. A web page (a bot check, an error) starts with '<' after any spaces."""
    low = name.lower()
    if low.endswith(".pdf"):
        return data[:5] == b"%PDF-"
    if low.endswith((".docx", ".xlsx", ".zip")):
        return data[:2] == b"PK"
    if low.endswith((".doc", ".xls")):
        return data[:8] == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
    return not data.lstrip()[:1] == b"<"


def safe_name(name: str) -> str:
    base = name.replace("\\", "/").rsplit("/", 1)[-1]          # a folder in a name never reaches the disk
    return _SAFE.sub("_", base).strip() or "download"


def has_bid_pdf(folder: str, bid: str) -> str | None:
    for f in sorted(os.listdir(folder)):
        if f.lower().endswith(".pdf"):
            try:
                if gem_fields.read_gem_fields(pymupdf.open(os.path.join(folder, f)))["bid_number"] == bid:
                    return f
            except Exception:
                continue
    return None


def save(folder: str, name: str, data: bytes) -> str:
    path = os.path.join(folder, safe_name(name))
    with open(path, "wb") as f:
        f.write(data)
    return path


def common_links(root: str, entries: list, least: int = 3) -> set:
    """Links found outside the document lines of `least` bid forms or more: GeM's own pages, the same for
    every bid (".../bidding/downloadOmppdfile/" asks for a GeM login, 2026-12-07), not a buyer's file."""
    count = {}
    for entry in entries:
        folder = os.path.join(root, entry["folder"])
        name = has_bid_pdf(folder, entry["bid"]) if os.path.isdir(folder) else None
        if not name:
            continue
        uris = {u for _p, u in gem_text.read_gem_text(pymupdf.open(os.path.join(folder, name)))["other_links"]}
        for u in uris:
            count[u] = count.get(u, 0) + 1
    return {u for u, n in count.items() if n >= least}


def fetch_bid(entry: dict, root: str, report: list, by_hand: list, everything: bool = False,
              common: frozenset = frozenset()) -> None:
    folder = os.path.join(root, entry["folder"])
    os.makedirs(folder, exist_ok=True)
    bid = entry["bid"]
    name = has_bid_pdf(folder, bid)
    if name:
        report.append(f"{bid}: bid PDF already here ({name})")
    elif not entry.get("bid_url"):
        by_hand.append(f"{bid}: no bid PDF in its folder and no link to it")
        return
    else:
        data, server_name, _ = get(entry["bid_url"])
        fname = server_name or f"GeM-Bidding-{entry['bid_url'].rstrip('/').rsplit('/', 1)[-1]}.pdf"
        if not is_file_of_kind(data, fname if fname.lower().endswith(".pdf") else fname + ".pdf"):
            by_hand.append(f"{bid}: the bid PDF ({entry['bid_url']}): GeM answered with a web page, not a PDF")
            return
        save(folder, fname, data)
        name = safe_name(fname)
        report.append(f"{bid}: bid PDF saved ({name}, {len(data):,} bytes)")
        if has_bid_pdf(folder, bid) != name:
            report.append(f"{bid}: WARNING: {name} does not give the bid number {bid} on its page 1")
    doc = pymupdf.open(os.path.join(folder, name))
    for e in gem_text.read_gem_text(doc)["external"]:
        if catalogue.NOT_NEEDED.search(e.title) and not everything:
            continue
        if not e.uri:
            report.append(f"{bid}: '{e.title}' has no link in the bid PDF")
            continue
        expected = catalogue.link_file_name(e.uri)
        if expected and os.path.exists(os.path.join(folder, expected)):
            report.append(f"{bid}: '{e.title}' already here ({expected})")
            continue
        try:
            data, server_name, _ = get(e.uri)
        except OSError as err:
            by_hand.append(f"{bid}: '{e.title}' ({e.uri}): {err}")
            continue
        fname = expected or server_name or f"{e.title[:40]}.pdf"
        if not is_file_of_kind(data, fname):
            by_hand.append(f"{bid}: '{e.title}' ({e.uri}): GeM answered with a web page, not the file")
            continue
        here = os.path.join(folder, safe_name(fname))
        if os.path.exists(here) and open(here, "rb").read() == data:
            report.append(f"{bid}: '{e.title}' already here ({safe_name(fname)})")   # a link with no file name
            continue                                                               # is asked again: not saved again
        save(folder, fname, data)
        report.append(f"{bid}: '{e.title}' saved ({safe_name(fname)}, {len(data):,} bytes)")
    if everything:
        links = [(p, u) for p, u in gem_text.read_gem_text(doc)["other_links"] if u not in common]
        _fetch_other_links(bid, folder, links, report, by_hand)


DOC_HOSTS = {"bidplus.gem.gov.in", "fulfilment.gem.gov.in"}      # where buyers' files are served (Phase 0)
_FILE_HINT = re.compile(r"download|upload|file|attach|view", re.I)


def _kind_of(data: bytes) -> str:
    if data[:5] == b"%PDF-":
        return ".pdf"
    if data[:2] == b"PK":
        return ".zip"
    if data[:8] == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1":
        return ".doc"
    return ""


def _fetch_other_links(bid, folder, links, report, by_hand):
    """--all: the files linked from the bid form outside its document lines (a "View File" in a table cell, a
    sheet linked from a field), on the two sites that serve buyers' files; GeM's GTC, other bids' pages, links
    that every bid form has (common_links) and web pages are left."""
    k = 0
    for page, uri in links:
        host = urllib.parse.urlparse(uri).netloc.lower()
        if host not in DOC_HOSTS or catalogue.GTC_FILE.search(uri) or "showbidDocument" in uri:
            continue
        expected = catalogue.link_file_name(uri)
        if not expected and not _FILE_HINT.search(urllib.parse.urlparse(uri).path + urllib.parse.urlparse(uri).query):
            continue
        if expected and os.path.exists(os.path.join(folder, expected)):
            report.append(f"{bid}: a link on page {page} already here ({expected})")
            continue
        try:
            data, server_name, _ = get(uri)
        except OSError as err:
            by_hand.append(f"{bid}: a link on page {page} ({uri}): {err}")
            continue
        kind = _kind_of(data)
        if not kind:
            by_hand.append(f"{bid}: a link on page {page} ({uri}): GeM answered with a web page, not a file")
            continue
        k += 1
        fname = safe_name(expected or server_name or f"linked_p{page}_{k}{kind}")
        path = os.path.join(folder, fname)
        if os.path.exists(path):
            if open(path, "rb").read() == data:
                report.append(f"{bid}: a link on page {page} already here ({fname})")
                continue
            fname = safe_name(f"linked_p{page}_{k}_{fname}")
        save(folder, fname, data)
        report.append(f"{bid}: a link on page {page} saved ({fname}, {len(data):,} bytes)")


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    everything = "--all" in args
    args = [a for a in args if a != "--all"]
    root = args[0] if args else "documents"
    listing = os.path.join(root, "bids_to_fetch.json")
    if not os.path.isfile(listing):
        print(f"No {listing}")
        return 1
    bids = json.load(open(listing, encoding="utf-8"))["bids"]
    if everything:                 # also the bid folders made by hand (their bid PDF is already there)
        listed = {b["folder"] for b in bids}
        bids = bids + [{"bid": catalogue.bid_number_of(f), "folder": f, "bid_url": None}
                       for f in sorted(os.listdir(root))
                       if f not in listed and catalogue.bid_number_of(f) and os.path.isdir(os.path.join(root, f))]
    report, by_hand = [], []
    common = frozenset(common_links(root, bids)) if everything else frozenset()
    for i, entry in enumerate(bids, 1):
        print(f"[{i}/{len(bids)}] {entry['bid']}", flush=True)
        try:
            fetch_bid(entry, root, report, by_hand, everything, common)
        except OSError as err:
            by_hand.append(f"{entry['bid']}: the bid PDF ({entry['bid_url']}): {err}")
        if len(by_hand) >= 3 and not any("saved" in r for r in report):
            by_hand.append("Stopped: the first requests all failed (GeM's bot check, or the network). "
                           "Nothing more was tried.")
            break
    print("\n".join(report))
    print(f"\n{len(by_hand)} to download by hand in your browser:" if by_hand else "\nNothing to download by hand.")
    print("\n".join(f"  - {b}" for b in by_hand))
    return 0


if __name__ == "__main__":
    sys.exit(main())
