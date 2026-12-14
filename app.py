"""
app.py - Bid or No-Bid: the Tender Eligibility Checker's web app (DECISIONS.md, Phase 5).

    python app.py        then open the address it prints (http://127.0.0.1:7860)

A GeM bid form (and the buyer's other documents) and a company's profile give the compliance matrix, its
summary and the Excel file. The user's files are read in memory and deleted as soon as the check is done;
nothing is logged. The Excel result waits in Gradio's cache for the download: every 30 minutes, files older than an hour are
deleted, so it is gone within an hour and a half.
The app's own temporary folders (the Excel file before Gradio copies it, the empty profile workbook) are
swept by sweep() on the same schedule. Scanned pages are read by OCR, as in the held-out measurement, when Tesseract's English file is here or can be
fetched (fetch_ocr_data.py). Uploads are limited (MAX_OTHER_FILES, MAX_FILE_MB, MAX_PAGES), so that one check
cannot use up the Space's model quota.
"""
import os
import tempfile

import company_profile
import matrix
import pipeline

FILES_VERSION = "2026-12-13a"
MAX_OTHER_FILES = int(os.getenv("MAX_OTHER_FILES", "10"))     # the buyer's other documents
MAX_FILE_MB = int(os.getenv("MAX_FILE_MB", "20"))             # each file
MAX_PAGES = int(os.getenv("MAX_PAGES", "150"))                # all the PDFs together (a scanned page: ~5 s of OCR)
HERE = os.path.dirname(os.path.abspath(__file__))
INVENTED = {"Invented Company A (established)": "company_a.json",
            "Invented Company B (young, Micro, startup)": "company_b.json",
            "Invented Company C (near misses)": "company_c.json"}
OWN = "My company's profile (workbook or JSON)"
SHOWN = ["No.", "Criterion", "Requirement as written", "Verdict", "Working", "Company evidence", "Clause and page"]
INTRO = """# Bid or No-Bid: Tender Eligibility Checker
Upload a **GeM services bid** (its bid form PDF, and the buyer's other documents if you have them) and a company's
profile. The checker lists the bid's eligibility criteria, checks each against the profile and shows its working.
It reads the tender's own words; it does not give legal advice. Read every row against the tender before bidding.
Your files are read for this check only and deleted afterwards; nothing is stored or logged. With the language
model, the text of the buyer's documents is sent to the model provider (Hugging Face Inference Providers)."""


def _paths(files):
    """Gradio gives a path, a list of paths, or file objects with .name, depending on its version."""
    if not files:
        return []
    files = files if isinstance(files, list) else [files]
    return [f if isinstance(f, str) else getattr(f, "name", str(f)) for f in files]


def _drop(paths):
    for p in paths:
        try:
            os.remove(p)
        except OSError:
            pass


OWN_TEMP = ("matrix-", "profile-", "mcp-")              # the app's own temporary folders (tempfile.mkdtemp)
SWEEP_EVERY, SWEEP_AGE = 1800, 3600                        # as Gradio's delete_cache below: gone within 1.5 h


def sweep(age=SWEEP_AGE, now=None) -> int:
    """Delete the app's own temporary folders older than age seconds; how many. Gradio's delete_cache deletes
    only its cache: the Excel file the app writes, and Gradio then copies into its cache, would otherwise stay
    until the Space restarts (found 2026-12-13)."""
    import shutil
    import time
    now = time.time() if now is None else now
    gone = 0
    root = tempfile.gettempdir()
    for name in os.listdir(root):
        path = os.path.join(root, name)
        if name.startswith(OWN_TEMP) and os.path.isdir(path):
            try:
                if now - os.path.getmtime(path) > age:
                    shutil.rmtree(path, ignore_errors=True)
                    gone += 1
            except OSError:
                pass
    return gone


def _sweep_forever():
    import time
    while True:
        time.sleep(SWEEP_EVERY)
        sweep()


def template():
    """An empty profile workbook, for the user to fill in."""
    path = os.path.join(tempfile.mkdtemp(prefix="profile-"), "company_profile.xlsx")
    company_profile.to_excel({}, path)
    return path


def limits(bid_form, docs) -> str:
    """'' if the uploads are within the limits, else what is too much."""
    files = _paths(bid_form) + _paths(docs)
    if len(_paths(docs)) > MAX_OTHER_FILES:
        return f"At most {MAX_OTHER_FILES} other documents can be checked at once ({len(_paths(docs))} uploaded)."
    big = [os.path.basename(p) for p in files if os.path.getsize(p) > MAX_FILE_MB * 1024 * 1024]
    if big:
        return f"{', '.join(big)}: larger than {MAX_FILE_MB} MB."
    pages = 0
    for p in files:
        if p.lower().endswith(".pdf"):
            try:
                import pymupdf
                with pymupdf.open(p) as d:
                    pages += d.page_count
            except Exception:                               # pipeline.check names a file it cannot read
                pass
    if pages > MAX_PAGES:
        return f"The PDFs have {pages} pages together; at most {MAX_PAGES} can be checked at once."
    return ""


_OCR = []


def ocr_ready() -> bool:
    """Whether scanned pages can be read by OCR: Tesseract's English file here, or fetched once (4 MB)."""
    if not _OCR:
        import ocr
        if not ocr.available():
            try:
                import fetch_ocr_data
                fetch_ocr_data.fetch()
                ocr._FOUND.clear()
            except Exception:                               # no network: no OCR, said in the notes
                pass
        _OCR.append(ocr.available())
    return _OCR[0]


def _model():
    """The language model, or (None, why) when no provider is configured."""
    try:
        import llm
        import llm_criteria
        return llm.text_llm(max_tokens=llm_criteria.MAX_TOKENS), ""
    except Exception as e:                                   # no key on this machine or Space
        return None, f"The language model is not available ({e}); only the bid form's fields were read."


def run(bid_form, docs, corrigendum, profile_choice, profile_file, use_model, model_factory=_model):
    """(summary markdown, matrix rows, Excel path or None, notes markdown). The uploads are deleted before it
    returns, whatever happens."""
    uploads = _paths(bid_form) + _paths(docs) + _paths(profile_file)
    sweep()
    try:
        if not _paths(bid_form):
            return "Upload the GeM bid form (PDF) first.", [], None, ""
        gone = [os.path.basename(p) for p in uploads if not os.path.isfile(p)]
        if gone:                                            # deleted after an earlier check: upload them again
            return (f"{', '.join(gone)}: deleted after the previous check, as every upload is. Upload "
                    f"{'it' if len(gone) == 1 else 'them'} again.", [], None, "")
        if profile_choice == OWN:
            if not _paths(profile_file):
                return "Upload your company's profile, or choose an invented company.", [], None, ""
            try:
                profile = company_profile.load(_paths(profile_file)[0])
            except (company_profile.ProfileError, ValueError, OSError) as e:
                return f"The profile could not be read: {e}.", [], None, ""
            problems = company_profile.check(profile)
            if problems:
                listed = "\n".join(f"- {p}" for p in problems[:30])
                return f"The profile has {len(problems)} problem(s); correct them and try again:\n{listed}", [], None, ""
        else:
            profile = company_profile.load(os.path.join(HERE, "profiles", INVENTED[profile_choice]))
        too_much = limits(bid_form, docs)
        if too_much:
            return too_much, [], None, ""
        model, why = model_factory() if use_model else (None, "The language model was not used: only the bid "
                                                              "form's fields and GeM's standard clauses were read.")
        bid_path = _paths(bid_form)[0]
        try:
            out = pipeline.check(bid_path, _paths(docs), profile, model, corrigendum or "", ocr=ocr_ready())
        except Exception as e:                              # a file that is not a GeM bid form, a damaged PDF,
            hint = (" If the language model box was ticked, the model may be unavailable (its daily limit here, "  # a
                    "or a busy provider): try again later, or untick it." if model is not None else "")       # lost
            return (f"The check stopped ({type(e).__name__}). Is the bid form a GeM bid PDF, and are the other "  # model
                    f"documents PDF or .docx files that open?{hint}", [], None, "")
        if not out["facts"].get("bid_number"):
            return "This PDF does not look like a GeM bid form (no bid number on its first page).", [], None, ""
        folder = tempfile.mkdtemp(prefix="matrix-")
        xlsx = os.path.join(folder, f"matrix_{out['facts']['bid_number'].replace('/', '-')}.xlsx")
        matrix.write_excel(xlsx, out["matrix"], out["summary"], out["facts"], profile["company"]["Name"],
                           out["sources"])
        s = out["summary"]
        summary = (f"## {s['Verdict']}\n**{out['facts']['bid_number']}** for **{profile['company']['Name']}**: "
                   f"{s['Why']}.\n\n" + " · ".join(f"{k}: {v}" for k, v in s["Counts"].items()))
        notes = [why] if why else []
        notes.append("Your uploaded files have been deleted; upload them again for another check.")
        if not ocr_ready():
            notes.append("Scanned pages (pictures of text) were not read: OCR is not set up here.")
        notes += out["notes"]
        for a in out["facts"].get("amended", []):
            notes.append(f"Corrigendum applied: {a}")
        rows = [[r[c] for c in SHOWN] for r in out["matrix"]]
        return summary, rows, xlsx, "\n".join(f"- {n}" for n in notes)
    finally:
        _drop(uploads)


COMPANY_CODES = {"A": list(INVENTED)[0], "B": list(INVENTED)[1], "C": list(INVENTED)[2]}
SUFFIXES = {"application/pdf": ".pdf",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document": ".docx"}


def _fetch(ref: str, folder: str) -> str:
    """A document given to the MCP tool, saved in folder: a data: URL (base64) or an http(s) link, downloaded
    with Gradio's own protection against links to private addresses. ValueError if it is neither."""
    ref = ref.strip()
    if ref.startswith("data:"):
        import base64
        head, _, data = ref.partition(",")
        mime = head[5:].split(";")[0]
        if mime not in SUFFIXES or ";base64" not in head:
            raise ValueError("a data: URL must be base64, of a PDF (application/pdf) or a .docx")
        path = os.path.join(tempfile.mkdtemp(dir=folder), "document" + SUFFIXES[mime])
        with open(path, "wb") as f:
            f.write(base64.b64decode(data))
        return path
    if ref.startswith(("https://", "http://")):
        from gradio import processing_utils
        return processing_utils.ssrf_protected_download(ref, tempfile.mkdtemp(dir=folder))
    raise ValueError("give each document as an https:// link or a data: URL (base64)")


def check_bid(bid_form: str, other_documents: str, corrigendum: str, company: str, profile_json: str,
              use_model: bool, model_factory=_model) -> str:
    """Check the eligibility of an Indian GeM services bid for a company, from the bid's own documents.

    Lists the bid's eligibility criteria and checks each against the company's profile: Met, Not met, Unclear
    (the tender or the profile leaves doubt) or Declare (a declaration to sign if true), with the working, the
    company's evidence and the clause and page it comes from. The summary follows from the verdicts: any Not
    met gives No-bid, otherwise any Unclear gives Bid only after checking, otherwise any Declare gives Bid,
    after signing declarations, otherwise Bid. The same check as this Space's page; the documents are deleted
    after the check. It reads what the tender says; it is not legal advice.

    Args:
        bid_form: the GeM bid form PDF of a services bid (GeM-Bidding-*.pdf), as an https:// link or a data:application/pdf;base64 URL.
        other_documents: the buyer's other documents (ATC, scope of work; PDF or .docx), each an https:// link or a base64 data: URL, separated by spaces; or an empty string.
        corrigendum: the text of GeM's 'Corrigendum Details' box, or an empty string.
        company: "A", "B" or "C" for an invented company, or "own" to use profile_json.
        profile_json: with company "own", the company's profile as JSON, in the form of profiles/company_a.json in the GitHub repository (keys company, declarations, Turnover, Projects, Certificates); otherwise an empty string.
        use_model: true to read the buyer's own words with the language model (slower), false to read only the bid form's fields and GeM's standard clauses.

    Returns:
        JSON with summary (the verdict and why), rows (each with No., Criterion, Requirement as written, Verdict, Working, Company evidence, Clause and page) and notes.
    """
    import json
    import shutil

    def answer(summary, rows=(), notes=()):
        return json.dumps({"summary": summary, "rows": list(rows), "notes": list(notes)}, ensure_ascii=False)

    folder = tempfile.mkdtemp(prefix="mcp-")                # everything of this call, deleted at the end
    try:
        if company not in COMPANY_CODES and company != "own":
            return answer('company must be "A", "B", "C" or "own".')
        refs = (other_documents or "").split()
        if len(refs) > MAX_OTHER_FILES:
            return answer(f"At most {MAX_OTHER_FILES} other documents can be checked at once ({len(refs)} given).")
        try:
            bid_path = _fetch(bid_form or "", folder)
            doc_paths = [_fetch(r, folder) for r in refs]
        except Exception as e:                              # a bad link, a refused address, a failed download
            return answer(f"A document could not be fetched ({type(e).__name__}: {e}).")
        profile_path = None
        if company == "own":
            profile_path = os.path.join(folder, "profile.json")
            with open(profile_path, "w", encoding="utf-8") as f:
                f.write(profile_json or "")
        choice = OWN if company == "own" else COMPANY_CODES[company]
        summary, rows, xlsx, notes = run(bid_path, doc_paths, corrigendum, choice, profile_path, bool(use_model),
                                         model_factory)
        if xlsx:
            shutil.rmtree(os.path.dirname(xlsx), ignore_errors=True)   # the tool returns the rows; no file kept
        return answer(summary.replace("## ", "", 1).replace("**", ""), [dict(zip(SHOWN, r)) for r in rows],
                      [n[2:] for n in notes.splitlines() if n.startswith("- ")])
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def mcp_available() -> bool:
    """Gradio serves the MCP tool only with its mcp extra installed (gradio[mcp]); the page works without."""
    import importlib.util
    return importlib.util.find_spec("mcp") is not None


def build():
    import threading
    import warnings

    import gradio as gr
    # Gradio 5.50 warns that show_api becomes api_visibility in Gradio 6; the app stays on 5.50 (requirements)
    warnings.filterwarnings("ignore", message="The 'show_api' parameter in event listeners", category=DeprecationWarning)
    threading.Thread(target=_sweep_forever, daemon=True).start()
    with gr.Blocks(title="Bid or No-Bid: Tender Eligibility Checker", delete_cache=(1800, 3600)) as demo:
        gr.Markdown(INTRO)
        with gr.Row():
            with gr.Column():
                bid_form = gr.File(label="GeM bid form (PDF)", file_types=[".pdf"])
                docs = gr.File(label="The buyer's other documents (ATC, scope of work...): PDF or .docx, optional",
                               file_count="multiple", file_types=[".pdf", ".docx"])
                corrigendum = gr.Textbox(label="Corrigendum (optional): paste the text of GeM's 'Corrigendum "
                                               "Details' box", lines=3)
            with gr.Column():
                choice = gr.Radio(list(INVENTED) + [OWN], value=list(INVENTED)[0], label="Company")
                profile_file = gr.File(label="Your company's profile (.xlsx or .json)", file_types=[".xlsx", ".json"])
                empty = gr.DownloadButton("Download an empty profile workbook")
                use_model = gr.Checkbox(value=True, label="Read the buyer's own words with the language model "
                                                          "(slower: a few minutes)")
                go = gr.Button("Check eligibility", variant="primary")
        summary = gr.Markdown()
        table = gr.Dataframe(headers=SHOWN, wrap=True, interactive=False, max_height=4000,  # all rows, no inner scroll
                             column_widths=["4%", "9%", "22%", "7%", "28%", "15%", "15%"])
        excel = gr.File(label="The matrix as an Excel file")
        notes = gr.Markdown()
        def check_and_clear(*inputs):
            """run(), then empty the three upload boxes: their files are deleted, so they must not look loaded."""
            return (*run(*inputs), None, None, None)

        go.click(check_and_clear, [bid_form, docs, corrigendum, choice, profile_file, use_model],
                 [summary, table, excel, notes, bid_form, docs, profile_file], show_api=False)
        demo.load(template, None, empty, show_api=False)    # the empty workbook, made when the page opens
        with gr.Row(visible=False):                         # the MCP tool's inputs: not shown on the page
            t_bid = gr.Textbox(label="bid_form")             # links, not gr.File: Gradio's MCP server kept a
            t_docs = gr.Textbox(label="other_documents")     # copy of a base64 file in its cache (2026-12-13)
            t_corr = gr.Textbox(label="corrigendum")
            t_company = gr.Textbox(label="company", value="A")
            t_profile = gr.Textbox(label="profile_json")
            t_model = gr.Checkbox(label="use_model", value=False)
            t_out = gr.Textbox(label="result")
            t_go = gr.Button("check_bid")
        t_go.click(check_bid, [t_bid, t_docs, t_corr, t_company, t_profile, t_model], t_out, api_name="check_bid")
    return demo


if __name__ == "__main__":
    build().launch(mcp_server=mcp_available())
