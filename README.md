# Bid or No-Bid: Tender Eligibility Checker

**Try it:** [huggingface.co/spaces/animeshQKD/tender-eligibility-checker](https://huggingface.co/spaces/animeshQKD/tender-eligibility-checker),
a free Hugging Face Space.

Upload an Indian **GeM services bid** (its bid form PDF, and the buyer's other documents if you have them)
and a company's profile. The checker lists the bid's eligibility criteria, checks each one against the
profile, shows its working and the clause and page it comes from, and sums up: **No-bid**, **Bid only after
checking**, **Bid, after signing the declarations**, or **Bid**. The result can be downloaded as an Excel
compliance matrix.

> It reads what the tender says. It is not legal advice: read every row against the tender before bidding.

## What it does

* **Reads the bid.** The GeM bid form's fields (turnover, years of experience, EMD, MSE and startup
  relaxations, documents asked, office in the consignee's state, dates, estimated value) and GeM's standard
  clauses are read by code (PyMuPDF). The buyer's own words (ATC, scope of work, the bid form's buyer
  sections; PDF or .docx) are read by a language model, which proposes criteria; code then drops what is not
  an eligibility criterion (duties after the award, requirements on the staff, conditions on the buyer) and
  merges copies.
  Scanned pages are read by OCR (Tesseract, through PyMuPDF). The latest change in GeM's corrigendum box,
  pasted as text, replaces the bid's dates.
* **Checks each criterion by code** against the profile, and says how: average turnover over the financial
  years the clause counts (from the bid's own dates; a young company's completed years only), government work
  in each year, completed similar work against the bid's estimated value (GeM's 3 x 40 % / 2 x 50 % /
  1 x 80 %), an office in the consignee's state, the EMD and its exemption, registrations and licences (PAN,
  GST, EPF, ESI, PSARA, Udyam, labour licence, ISO 9001 and others) with their validity at the bid end, and
  the declarations. Relaxations for Micro and Small Enterprises and startups are applied only as the bid
  form grants them.
* **Verdicts:** Met, Not met, Unclear (the tender or the profile leaves real doubt: say why), Declare (a
  declaration the profile does not answer, to sign if true). Whether a past project's services are similar
  to the bid's is judged by the model (similar, not similar or unclear) and only counted by code; without the
  model, such a criterion is Unclear unless it fails even with every project counted.
* **The summary follows from the verdicts by a fixed rule:** any Not met gives No-bid; otherwise any
  Unclear gives Bid only after checking; otherwise any Declare gives Bid, after signing; otherwise Bid.
* **The Excel file** has five sheets: Summary, Matrix (every column, coloured by verdict), Documents
  checklist, Key dates, and Sources (each file's SHA-256, the corrigenda applied, the checker's version).
* **Company profiles:** three invented companies are built in (`profiles/`, described in
  `profiles/README.md`); your own can be uploaded as a workbook (an empty one can be downloaded in the app;
  `python company_profile.py --template FILE` writes one too) or as JSON. Its problems are listed, by sheet,
  row and field, before any check.
* **Your documents:** the files are read for the check and deleted at once; the Excel result waits in the
  app's cache for your download and is deleted within two hours. Nothing is logged. With the language model,
  the text of the buyer's documents is sent to the model provider (Hugging Face Inference Providers).

## Use it from an AI assistant (MCP)

The Space is also an MCP server: `https://animeshqkd-tender-eligibility-checker.hf.space/gradio_api/mcp/`
(streamable HTTP). It has one tool, `check_bid` (on the Space Gradio lists it with the Space's name in front:
`tender_eligibility_checker_check_bid`), with the arguments `bid_form` (an https link or a base64
`data:application/pdf` URL), `other_documents` (such links or URLs, separated by spaces, or empty),
`corrigendum`, `company` (`A`, `B`, `C`, or `own` with `profile_json`, a profile in the form of
`profiles/company_a.json`) and `use_model`. It returns JSON: the summary, the rows (as on the page) and the
notes. The documents are downloaded into a temporary folder that is deleted when the check ends, and no
Excel file is kept. `try_mcp.py` calls the tool as an assistant would:

```
python try_mcp.py --url https://animeshqkd-tender-eligibility-checker.hf.space/gradio_api/mcp/ --bid GeM-Bidding-NNN.pdf --company B
```

The tool was added on 2026-12-13, after the measurement. It runs the same code as the page (`app.run`, then
`pipeline.check`), so the measurement covers its verdicts; its own handling of the documents was tried on one
development bid, on the author's computer and on the Space.

## What it does not do, and where it can be wrong

* **GeM services bids only.** Goods bids, other portals and works tenders are not handled.
* **It misses criteria.** On bids it had never seen it found 65 % of the criteria (below), and two bids
  gave only 7 and 3 rows. A criterion that is not listed is not checked: read the tender.
* **Some kinds of criteria are listed but not checked** (Unclear, "no check covers this kind of criterion
  yet"): OEM authorisation, net worth, solvency certificates, audited balance sheets and tax returns, and similar-work
  clauses written by the buyer rather than GeM's own.
* **It errs towards Unclear.** The commonest error measured was a criterion that is not met shown as
  Unclear. That is the safe direction, but it leaves work for you.
* **Run to run, the model's reading varies:** the same bid can give a few rows more or fewer.
* **OCR misreads** words and numbers in poor scans, and it reads English only.
* **The profile is all it knows about the company.** A fact the profile does not hold makes the
  criterion Unclear, never Met.

## How well it works: one measurement on 12 held-out bids (2026-12-12)

20 public GeM services bids were collected; 8 were used to build the checker (the development bids) and
12 were held out and never looked at while building it. For the 12, the right criteria (176) were written
and frozen by a separate Claude session and reviewed by another; then the right verdict of each criterion
for each of the three invented companies (528) was written, reviewed and frozen the same way. The Claude
that built the checker saw only counts. `measure.py` then ran the checker once, with the language model,
on the 12 bids (118 model calls, all to DeepSeek-V4-Flash).

| What | Result |
|---|---|
| Criteria found (recall) | 115 of 176 (65 %); per bid from 2 of 16 to 11 of 12 |
| Rows that are criteria (precision) | 118 of 194 (61 %) |
| On the criteria found, as the answer: threshold; unit; MSE relaxation; startup relaxation | 26 of 28; 26 of 28; 95 of 115; 94 of 115 |
| Verdicts right, on the criteria found (3 companies) | 269 of 345 (78 %): A 92, B 86, C 91 of 115 |
| "False Met": Met where the right verdict is not | 13 of 345 (3.8 %): the right verdict was Not met 1, Unclear 6, Declare 6 |
| Not met shown as Unclear | 33 |
| Bid summaries right (12 bids x 3 companies) | 29 of 36 (81 %); every No-bid it gave (27) was right; 6 No-bids given as Bid only after checking; 1 Bid where the right summary was Bid only after checking |

What these numbers do not show:

* **One run.** The model's reading varies from run to run, and so would these numbers.
* **No right summary among the 36 was Bid**, so the measurement does not show how often the checker rightly
  says Bid.
* **The right answers are judgement calls about one time in nine:** a third session redrafted 3 of the bids
  without seeing the frozen verdicts and agreed with 139 of 156 (89 %).
* **It generalises worse than the development bids showed:** there, the same extraction found 84 of 89
  criteria (94 %), with 68 % precision. Nothing was changed after the measurement, so these numbers describe
  the published version; a change after it would be unmeasured until new held-out bids are measured.
* The real bids are not published (DECISIONS.md, D10), so the measurement cannot be rerun from this
  repository; `measure.py`, `score.py`, `answers.py` and `verdicts.py` show exactly how it was done.

## Run it on your computer

Python 3.11 (developed in a conda environment; any virtual environment works):

```
pip install -r requirements-dev.txt     # gradio[mcp]: the page and the MCP tool
python -m pytest -q                 # 478 tests; they need no keys and no network
python app.py                       # then open http://127.0.0.1:7860 (MCP: /gradio_api/mcp/)
```

For the language model, put `HF_TOKEN=...` (a Hugging Face token with Inference Providers access) and
`USE_HF=1` in a file named `.env` next to `app.py`. Without it the app reads only the bid form's fields and
GeM's standard clauses, and says so. For OCR, `python fetch_ocr_data.py` downloads Tesseract's English file
(4 MB) into `tessdata/`; the app also fetches it on first use.

Command-line tools (each one that reads a bid refuses the held-out bids, which only `measure.py` reads):
`company_profile.py` (profile workbook and JSON), `pipeline.py` (one bid, one profile, an Excel file),
`survey_criteria.py` and `score.py` (extraction on the development bids, scored), `try_mcp.py` (the MCP tool).

## How it was built

Written by Dr. Animesh Sinha Roy, who set the rules, ran every test,
model run and measurement on his own computer, checked the screens, and published it. `DECISIONS.md` is the
full record, with dates: every decision, every run and its numbers, and every error found and fixed.

The phases:

0. **Reading GeM documents** (PyMuPDF; OCR for scans): what a bid form, an ATC and a corrigendum hold.
1. **Right answers** for all 20 bids: the development ones written and checked in the open, the held-out
   ones written, reviewed and frozen by separate sessions (`answers.py`, D11).
2. **Criterion extraction** (`form_criteria.py`, `text_criteria.py`, `llm_criteria.py`), scored on the
   development bids only (`score.py`): six runs (the third found 80 of 89 criteria at 57 % precision, the
   sixth 84 of 89 at 68 %), then frozen.
3. **The profile and the checks** (`company_profile.py`, `bid_facts.py`, `matching.py`, `similarity.py`).
4. **The matrix and the Excel file** (`matrix.py`).
5. **The app** (`app.py`, `pipeline.py`), tested in the browser on the development bids.
6. **The measurement** (`verdicts.py`, `measure.py`), once, above.
7. **The Space** (`deploy_space.py`) and this README.

The model chain (`llm.py`, from the author's earlier project Understand Your Health Insurance):
DeepSeek-V4-Flash through Hugging Face Inference Providers (deepinfra), gpt-oss-120b as its backup, Groq's
free tier if configured; temperature 0. On the Space a daily cap limits model calls, and paid models are
refused.

## License

AGPL-3.0 (PyMuPDF, which reads the PDFs, is AGPL-3.0). See `LICENSE`.
