# Decisions: Bid or No-Bid, Tender Eligibility Checker (project 5)

Taken on 2026-12-04, in the first session. Each later change is added here with its date.

## D1. Name
"Bid or No-Bid: Tender Eligibility Checker". GitHub repo and Hugging Face Space: `tender-eligibility-checker`.

## D2. Scope of version 1
* Portal: GeM (Government e-Marketplace) bid documents first. CPPP tenders (free-form) in a later phase.
* Kind: services bids first (manpower, facility management, IT services). Goods bids, whose eligibility
  turns on matching technical specifications, are left out.
* Language: the English text of each document. GeM bid documents print each label in Hindi and English;
  the reader takes the English. A page with no English text is reported as "not read", never skipped
  silently. No translation of the output. (Why the English text is there in a central government tender:
  Official Languages Act, 1963, section 3(3); cite it from the Department of Official Language's own copy,
  with its date, before the README states it.)

## D3. Company profile
One schema in two forms: an Excel template (sheets Company, Turnover, Projects, Certificates) for users,
and JSON for tests and the MCP tool.
* Company: name, constitution, incorporation date, MSE category and valid-until date, startup recognition
  and its date.
* Turnover and net worth by financial year.
* Projects: client, client type, description, value, start date, completion date, status, completion
  certificate (yes/no).
* Certificates: name, valid-until date.
* Changed 2026-12-09 (Animesh's choice): a fifth sheet, Declarations, answers Yes or No to four
  declarations a bid often asks for: blacklisted, banned or debarred; insolvency, liquidation or
  receivership; a criminal case pending; from a country sharing a land border with India.
* Changed 2026-12-09, when written in code (company_profile.py): Certificates also take a state (a PSARA or
  labour licence is valid in one state; KV asks for one in Tamil Nadu); projects take a client type from a list
  (Central Government, State Government, PSU, Autonomous Body, Private, Other); the constitution and the
  MSE category come from lists; amounts are in rupees, dates YYYY-MM-DD, financial years 2024-25.
* Office states; staff count.
No identification numbers at all. The app ships three invented profiles. A profile a user uploads is
handled like a user's document: never stored or logged.

## D4. Output
* Compliance matrix columns: No.; Criterion; Requirement as written (quoted); Clause and page; Threshold
  (computed); Company evidence; Working; Verdict (Met / Not met / Unclear); How decided (checked in code /
  the model's judgement / needs a declaration); Documents to upload; Amended by (corrigendum).
* A fourth verdict, Declare (2026-12-09, Animesh's choice): a declaration the profile does not answer (or
  answers only in part), for the bidder to sign if true. A declaration the profile answers is Met (all No)
  or Not met (a Yes); the land-border one answered Yes is Unclear (registration with the Competent
  Authority is not in the profile). The summary lists the declarations to sign: "Bid, after signing N
  declarations".
* The summary verdict is set by code, never by the model: any "Not met" on a mandatory criterion gives
  "No-bid"; any "Unclear" gives "Bid only after checking ...".
* Excel file: sheets Summary, Matrix, Documents checklist, Key dates, Sources (file SHA-256s, corrigenda
  applied, version).
* The app states what the tender says (for example its own clause on the MSE exemption from EMD), never
  the law; a rule stated in the app or the README needs an official, dated source.

## D5. Reuse
Files are copied from project 4 and adapted; no shared package for now (it would mean re-testing and
redeploying project 4's live Space; to reconsider after project 5 is published). traceground stays at 0.2.0.
Source: github.com/animeshQKD/understand-your-health-insurance, commit
d3f3114e6f064ad0c34d1c20c27298f5fbfdf09f (2026-12-03).

| File | From project 4 |
|---|---|
| `calculator.py`, `money.py`, `tests/test_calculator.py`, `pyproject.toml` | unchanged |
| `units.py` | changed: reads "90 (Days)" (GeM's unit in brackets) |
| `dates.py` | changed: the waiting-period tool replaced by the tender tools (financial years, a window of years back from a date, the end of the previous month, a day in a window, days after a date, days left); also reads "14-Mar-2026" |
| `tests/test_units.py` | project 4's tests, plus GeM's durations |
| `tests/test_dates.py`, `tests/test_money.py` | new (the date-reading test is project 4's) |
| `.gitignore` | project 4's, comments changed for tenders |
| `requirements.txt` | project 4's PyMuPDF, numpy, pillow, langchain and python-dotenv lines; openpyxl added |
| `reader.py`, `ocr.py`, `fetch_ocr_data.py`, `tests/test_reader.py`, `tests/policy_factory.py`, `tests/test_ocr.py` | unchanged (2026-12-05): a buyer's own documents (ATC, scope of work) are laid out like ordinary tender documents, and project 4's reader reads them as they are |
| `probe_pdf.py`, `tests/test_probe.py` | new (Phase 0) |
| `gem_fields.py`, `tests/test_gem_fields.py` | new (Phase 1): GeM's labelled fields from its tables |
| `catalogue.py`, `tests/test_catalogue.py` | new (Phase 0, 2026-12-06): the bid folders, their files and what each bid points to |
| `survey_reading.py`, `tests/test_survey_reading.py` | new (Phase 1, 2026-12-07): how the development bids' own documents read and where their eligibility conditions are; refuses held-out folders |
| `split_sets.py`, `tests/test_split_sets.py` | new (2026-12-07): the fixed split of the new bids; writes documents\\sets.json |
| `fetch_documents.py`, `tests/test_fetch_documents.py` | new (Phase 0, 2026-12-07): downloads the listed bids and their needed documents on the laptop, politely, never past GeM's bot check |
| `gem_text.py`, `tests/test_gem_text.py`, `tests/test_source.py` | new (Phase 1): the text outside the tables as cited passages; the documents a bid refers to; every file compiles without warnings |
| `answers.py`, `tests/test_answers.py` | new (2026-12-07): the held-out answer form, its check and its freezing (D11) |
| `verdicts.py`, `tests/test_verdicts.py` | new (2026-12-11): the held-out verdict form (one row per frozen answer and invented company), its check and its freezing (D7, D11) |
| `measure.py`, `tests/test_measure.py` | new (Phase 6, 2026-12-12): the held-out bids run once (extraction with the model, the checks for the 3 companies) and scored against the frozen answers and verdicts, numbers only |
| `deploy_space.py`, `tests/test_deploy_space.py` | new (Phase 7, 2026-12-12): the Space upload (a whitelist), its card and settings; adapted from project 4 |
| `README.md`, `LICENSE` | new (Phase 7, 2026-12-12): the repository README with the measurement; AGPL-3.0 text |
| `try_mcp.py` | new (2026-12-13): calls the MCP tool as an assistant would; refuses the held-out bids |
| `form_criteria.py`, `text_criteria.py`, `survey_criteria.py` and their tests | new (Phase 2, 2026-12-08): the criteria from the bid form's fields and GeM's standard clauses; the survey of them |
| `llm.py`, `check_llms.py`, `hf_models.py`, `tests/test_llm_offline.py` | copied 2026-12-08: unchanged but for leaving out project 4's per-user web session (llm.py) and its translation test |
| `llm_criteria.py`, `tests/test_llm_criteria.py` | new (Phase 2, 2026-12-08): the buyer's own words read by the model, each row checked by code |
| `company_profile.py`, `tests/test_company_profile.py` | new (Phase 3, 2026-12-09): the company profile (D3) as a workbook and as JSON, its template and its check |
| `profiles/` (3 JSON files, README.md), `tests/test_profiles.py` | new (Phase 3, 2026-12-09): the three invented profiles (D7) and the facts stated about them |
| `bid_facts.py`, `tests/test_bid_facts.py` | new (Phase 3, 2026-12-09): a bid's date, end and opening (as the latest corrigendum leaves them) and estimated value, with where each was read |
| `matching.py`, `tests/test_matching.py` | new (Phase 3, 2026-12-09): turnover, years of experience, office location, EMD, GeM's similar-services clause, named registrations and declarations checked against a profile by code, with the working; 2026-12-11: unjudged similarity gives Unclear, not Met; a young company's part year of incorporation is read both ways |
| `similarity.py`, `tests/test_similarity.py` | new (Phase 3, 2026-12-09): the model judges whether each project's services are similar to the bid's (item category); code counts only those |
| `matrix.py`, `tests/test_matrix.py` | new (Phase 4, 2026-12-09): the compliance matrix, its summary and the Excel file (Summary, Matrix, Documents checklist, Key dates, Sources) |
| `pipeline.py`, `tests/test_pipeline.py` | new (Phase 5, 2026-12-09): one tender's files (paths, not the documents folder) and one profile to the matrix: what the app runs; survey_criteria.py now reads a bid's other files through it |
| `app.py`, `tests/test_app.py` | new (Phase 5, 2026-12-09): the Gradio app; `requirements.txt` adds gradio>=5,<6; `pyproject.toml` (from project 4) ignores one Gradio deprecation warning |

Not used: `translate.py`, `ui_text.*`, `glossary.json`, the question and translation `.json` files,
`documents.json`, `app.py` and the README (written new).

## D6. Models
Project 4's chain unchanged: `deepseek-ai/DeepSeek-V4-Flash-0731:deepinfra`, then
`openai/gpt-oss-120b:deepinfra` (Hugging Face router), then Groq `openai/gpt-oss-120b` and
`openai/gpt-oss-20b`. Gemini off (company profiles are confidential business data). The paid OpenAI key
for development only. Code reads GeM's labelled fields; the model extracts only from free text (the
buyer's additional terms and conditions, corrigenda). Prices and providers' data terms are checked again
before the release.

## D7. Measuring
* About 20 GeM services bids, at least 6 of them with corrigenda: 8 for development (free to fix on),
  12 held out.
* The held-out answers are written by Animesh before any run on them, then frozen (date and SHA-256 of the
  answer file).
* 3 invented profiles: one that meets everything, one that relies on the MSE or startup exemption, one
  with near-misses (a project just outside the window of years, a value just under the share asked).
* Reported as counts: criterion recall and precision, thresholds exactly right, verdicts right, and the
  number of "false Met" verdicts on its own line.
* How the bids are kept and split (2026-12-06): one folder per bid in `documents\`, named from its bid
  number with '/' as '-' (`GEM-2026-B-8270550`; Windows cannot have '/' in a folder name), holding the bid
  PDF, the documents it points to (ATC, scope of work) and any corrigenda; `catalogue.py` checks each
  folder against the bid number printed in its PDF and lists what is missing. IIM Indore
  (GEM/2026/B/7559918) and CAG (GEM/2026/B/7268408) are development bids (studied closely in Phase 0);
  ICMR (GEM/2026/B/7885661, goods) is a reading test only. Of 18 new services bids, a fixed random rule
  picks 6 for development and 12 held out, before any of them is probed; a held-out bid is not probed,
  run through extraction or used for a fix until its right answers are written and frozen (catalogue.py
  reads every bid, but only to check its folder: bid number, files, documents it points to).

## D8. Folder, environment, license
Folder `C:\Users\anime\OneDrive\Desktop\Tender Eligibility Checker`; conda environment `tender-check`
(Python 3.11). License AGPL-3.0 (because of PyMuPDF); openpyxl (MIT) for the Excel file.

## D9. Phases
0 survey: the portals' terms (read by hand in the browser: gem.gov.in and eprocure.gov.in refuse
automated fetching), choosing the documents (none with a "must not be shared" notice), the reading of
bilingual pages (PyMuPDF and the doubled letters of bold text); 1 reading tenders (every reader change
compared across all documents); 2 criterion extraction; 3 profile matching and the tools; 4 the matrix,
the summary and the Excel file; 5 the app (and the optional MCP tool, on listed tenders and a profile
JSON); 6 measuring on the held-out bids; 7 the private Space, then publishing (GitHub, Space, post).

## D10. Real tender documents are not published (2026-12-05)
GeM's website Copyright Policy (gem.gov.in/websitePolicies, read 2026-12-05) does not allow its contents
to be reproduced, partly or fully, without GeM's written permission in advance; CAG's own policy
(cag.gov.in/en/page-copyright, last updated 14/10/2020) allows reproduction with acknowledgement but not of
material that is a third party's copyright, and a GeM bid document is a form GeM generates. So:
* Real bids are kept only on Animesh's laptop (`documents\`, excluded from git), for development and
  measuring. No Hugging Face dataset of bids, private or public; the Space never downloads a real bid.
* Results files that quote real bids stay private (excluded from git); what is published about the
  measuring is counts and bid numbers.
* The public app reads only a bid the user uploads, within that user's session, and deletes it after
  reading (project 4's pattern).
* The demo uses synthetic GeM-style bids made by this project's code, with an invented buyer, labelled as
  invented.
* Optional: asking GeM ("Raise a Ticket") for written permission to show a few real bids; nothing depends
  on it.
This replaces, for project 5, the handoff's rule that third-party PDFs live in a private dataset the Space
downloads.

## D11. The criterion form and the held-out answers (2026-12-07)
* One form for a criterion, for both the held-out answers and extraction's output, so that they compare row by
  row: bid number, No., Kind (turnover, years of experience, similar work, office location, registration or
  licence, certificate, solvency, net worth, declaration, local content or land border, EMD, other),
  requirement as written, file, page, clause or field, threshold, unit, period, relaxed for MSE, relaxed for
  startup, mandatory, documents asked, notes. answers.py makes the Excel form, checks it and freezes it.
* D7 changed at Animesh's choice: the held-out answers are drafted by a separate agent (a fresh Claude
  session with no part in building extraction), not by Animesh, and checked by Animesh before freezing. The
  Claude that builds extraction does not see them: it sees only row counts and the SHA-256, and answers.py
  prints problems by sheet row and column, never a row's text. The file stays in documents\ (D10). The
  README will say who drafted the answers and who checked them.
* Phase 1 closed the same day. Open reader faults, to be fixed when extraction meets them: NTPC's GCC cover
  under ITB 34.0 and clause numbers repeated across its parts; CRPF's annexure titles; on 8119822's scans a
  stray "2 Hence ..." (two of its four copies), affidavit lines read as clauses, a seal read as words; the
  poor scan of 8239114.

## Findings of Phase 0 (each with its date)

* 2026-12-04, first probe of three GeM bids (CAG GEM/2026/B/7268408, IIM Indore GEM/2026/B/7559918, ICMR
  GEM/2026/B/7885661), PyMuPDF 2.2:
  * The English text reads cleanly, with no doubled words. The Hindi text is not usable: in the CAG and
    ICMR files many Hindi glyphs come out as private-use characters (U+E001, U+E03F, ...) and words are
    doubled; in the IIM Indore file stray marks (">", "&", "!") stand in for some Hindi letters. This
    confirms D2: the reader uses the English text only.
  * Plain text (sort=True) splits a label over two lines with the value on the first ("Minimum Average
    Annual Turnover of the   50 Lakh (s)" / "bidder (For 3 Years)") and can put Hindi fragments inside an
    English label; the next probe looks at the table cells instead.
  * The ICMR bid is for goods (RT-PCR kits), so it is a reading test only, outside D2's services scope.
  * PyMuPDF 2.2 (the newest; project 4's Space pins 2.1) is one wheel of about 63 MB on Windows and needs
    onnxruntime, networkx, numpy, pyyaml, psutil and tabulate; its license is still AGPL-3.0 or Artifex's
    commercial license. Which version to pin is decided before the Space is built.
* 2026-12-04, second probe (the same three files, downloaded again under their own names; SHA-256s
  unchanged):
  * The tables read cleanly: find_tables() gives GeM's "Bid Details", "EMD Detail" and "ePBG Detail" as
    two-column tables of label and value, so these fields are read by code (gem_fields.py), not by the
    model. Of the Hindi in each label only its English part is kept.
  * In the IIM Indore file stray digits stand in for Hindi letters ("(3 वष2 का)"): text checks must never
    look for numbers in the Hindi.
  * Some labels are cut over several table rows (CAG page 3: "MSE Purchase Preference"; "Duration of ePBG"
    / "required (Months)."); gem_fields.fields_from_rows() joins them.
  * Fields seen beyond the first probe: "Turnover eligibility criteria: GeM verified turnover" (ICMR),
    "Estimated Bid Value in INR (Inclusive of all taxes)" (IIM Indore only), "Past Performance: 50 %"
    (ICMR only), ePBG percentage and months, MSE purchase preference.
* 2026-12-04, third probe (gem_fields.py on the three bids: 35, 32 and 53 fields; every value checked
  against the cells the second probe printed):
  * An eligibility condition can sit outside "Bid Details": CAG's specification table (page 5) asks for
    the service provider's office in the consignee's state (Kerala). gem_fields.py reads it
    (office_presence_required, office_presence_states).
  * A value cell can hold Hindi ("मूल्य/ Values"): its English part is kept.
  * The rule for joining rows was too loose: an English-only row after a heading was joined to it
    ("Additional Details Title for Optional Allowances 1 Designation"); tightened, with a test.
  * The same label can appear in two tables (CAG: "Advisory Bank" under EMD and under ePBG).
* 2026-12-05, the English text of the two services bids (probe --text):
  * Eligibility conditions come from six places: (a) the "Bid Details" fields (gem_fields.py); (b) GeM's
    standard numbered clauses, the same words in both bids (turnover over the last three years ending
    31 March of the previous financial year, with a rule for a bidder less than three years old; years of
    experience ending in the March before bid opening, for Central / State Government or PSU clients;
    similar services: three of 40%, two of 50% or one of 80% of the estimated cost; MSE and startup
    relaxations; EMD exemption only for MSE manufacturers and service providers); (c) "Additional
    Qualification/Data Required", a template the buyer fills in (CAG: "at least X No. projects with
    contract value not less than (Rs) yy ... in last N financial years: 5 Number of Projects with contract
    value not less than 15 Lakh", where N is not given); (d) the buyer's added terms and conditions, under
    headings such as "Generic", "Service & Support", "Past Project Experience" (CAG: an office in the
    consignee's state; financial standing, with an undertaking); (e) documents the buyer uploaded
    separately ("Buyer uploaded ATC document Click here to view the file"), which are not in the bid PDF;
    (f) corrigenda.
  * So the app must say when a bid refers to a separate ATC document it has not read, and never present
    its matrix as complete in that case.
  * GeM's standard text is itself unclear in one place: "over the last three years i.e. the current
    financial year and the last three financial years (ending month of March prior to the bid opening)".
    The app shows such a clause as written and marks the verdict "Unclear" where the reading changes it.
  * A clause can run over a page break (CAG clause 5, pages 3 to 4).
  * Where a line mixes Hindi and English words, English words between Hindi ones are lost by
    english_part (GeM's bilingual closing paragraph); none of the eligibility clauses seen is written so.
* 2026-12-05, links and passages (probe --text with gem_text.py; the passages also checked in Claude's
  workspace on the lines of the earlier probe_text.txt, which stays private):
  * The IIM Indore PDF has 10 web links (bidplus.gem.gov.in, fulfilment.gem.gov.in, admin.gem.gov.in):
    the buyer's uploaded documents (scope of work, payment terms, ATC), the CA approval, the GTC in force
    on the bid date. The CAG PDF has none, though its text says "Click here to view the file": the copy
    CAG republished lost its links. So a buyer's ATC document cannot always be reached from the bid PDF.
  * The consignee tables name government officers with their telephone numbers: such details never go
    into tests, fixtures, logs or commits.
  * The two bids cut into 25 and 32 passages: GeM's clauses 1 to 8 (CAG's clause 5 over pages 3-4), each
    of the buyer's terms under its heading, and the notices from "Disclaimer" on.
* 2026-12-05, the buyer's ATC document of the IIM Indore bid (downloaded by Animesh from the bid's link
  "Buyer uploaded ATC document": it opened with no sign-in; 26 pages, 785,193 bytes, SHA-256
  35f43fccfd6efc209ed27bf9540203d99c73595cec39aacd69d50d8aa73e24fa):
  * It holds most of the bid's eligibility criteria, which the bid PDF does not: section 2 "ELIGIBILITY
    CRITERIA" (a) to (g) (pages 11-12) and the marking table (Table D, page 13), whose attributes 1 to 3
    are mandatory. So the buyer's ATC document is a required input wherever the bid refers to one.
  * It differs from the bid's GeM clause 8: similar work "during last seven years" (ATC 2(f)) against
    "over the last three years i.e. the current financial year and the last three financial years" (GeM
    clause 8), with the same 80% / 50% / 40% shares. The app shows both, cites both and does not decide
    which prevails.
  * Its turnover form (Annexure VII, page 25) asks for 2025-26, 2024-25 and 2023-24, the years
    dates.financial_years() gives for the bid opening date 11 June 2026.
  * Its estimated cost (Rs. 1,84,08,000, page 3) and EMD (Rs. 5,50,000, Annexure II) match the bid's fields
    (18408000 and 550000).
  * Project 4's reader.py reads it unchanged with PyMuPDF 2.2: 51 passages; section 2 as clause 2 over
    pages 11-12 (cut at the page into two passages), Table D as a table.
* 2026-12-07, collecting the first new bids (catalogue.py):
  * GeM's "View Corrigendum/Representation" box shows "No details available" for a bid with no corrigendum
    (HAL GEM/2026/B/8352832, KVS GEM/2026/B/8352250); for a bid with one it shows the details on the page,
    not a document to download (BMRCL GEM/2026/B/8022385; BCCL GEM/2026/B/8218205, set aside): the app
    will need a corrigendum's text, typed or pasted, where GeM gives no PDF.
  * A bid's links can lead to identical files (BMRCL: three links, one 2-page file; HAL: three links, one
    2,860-byte page; BCCL: four links and its "TENDER DOCUMENT.pdf", one 330-page file); and a file can land
    in the wrong folder. catalogue.py now reports identical files, the same file in two folders, GeM's GTC
    (the same for every bid) and files that are not PDFs.
* 2026-12-07, the first corrigendum (BMRCL GEM/2026/B/8022385, GeM's "Corrigendum Details" box): modified
  on 2026-11-20 16:15:06, "Bid extended to 2027-01-20 09:00:00", "Bid Opening Date: 2027-01-21 09:00:00".
  The bid PDF still says 21-11-2026 09:00:00: a reading of the PDF alone gives a wrong deadline, so the
  corrigendum's text is an input (kept as corrigendum.txt in the bid's folder) and its dates replace the
  bid's. A buyer's "ATC document" can be a Word file (BMRCL's is a bank-guarantee format), and one file
  is often uploaded into several slots (IIM Indore: one 26-page file in five; HAL: three slots hold a
  one-line "please refer" page).
* 2026-12-07, the 15 further new bids (chosen by Claude in the desktop app's browser, at Animesh's request,
  from GeM's public list: Service bids, open, sorted by bid end date latest first; typical services from
  different buyers: manpower, security, cleaning, cab hire, photocopier maintenance, facility management,
  nursing staff, IT agency, housekeeping, laundry, pest control, HVAC operation, a feasibility-study
  consultancy): GEM/2026/B/8035522, 8119822, 8142674, 8161865, 8239114, 8273674, 8279637, 8285498, 8294654,
  8331477, 8336420, 8343945, 8346883, 8347957, 8348405. Their folders, bids_to_fetch.json and the four
  corrigendum.txt files (8035522, 8239114, 8279637, 8294654: the box's text as the page gave it) were
  written by Claude into documents\. The shell on the laptop cannot reach gem.gov.in (its proxy answers
  403), so the files are downloaded by fetch_documents.py run by Animesh, or by hand.
  * With BMRCL this makes 5 bids with a corrigendum among the 18 new ones, one short of D7's 6: of ten more
    typical bids checked, one had a corrigendum (8280470, the same buyer and service as 8279637). Every
    corrigendum seen only moves dates.
  * GeM lists a bid's changes newest first (8035522: 2026-11-20 above 2026-10-07; 8294654: an automatic
    extension, then a manual one three minutes later). The change with the latest "Modified On" decides
    the bid's current end and opening.
* 2026-12-07, the split (split_sets.py; rule: sort the 18 new bids by SHA-256("tec-split-2026-12-07:" + bid
  number), the first 6 are development), decided before any of the 18 was probed:
  * development (8): GEM/2026/B/7268408 (CAG), 7559918 (IIM Indore), 8239114, 8294654, 8022385, 8142674,
    8352250, 8119822;
  * held out (12): GEM/2026/B/8279637, 8161865, 8352832, 8336420, 8346883, 8343945, 8347957, 8285498,
    8035522, 8331477, 8273674, 8348405;
  * reading test only: GEM/2026/B/7885661 (ICMR, goods).
  Corrigenda: 3 development bids (8239114, 8294654, 8022385) and 2 held-out bids (8279637, 8035522).
  Inputs seen in the collection: ATC documents as old Word (.doc: 8273674) and Word (.docx: 8022385) files,
  and a 6.4 MB file of 5 pages that is probably scanned (8331477): the reader will need .doc/.docx and OCR.
* 2026-12-07, Phase 0 done: the portals' terms (D10), 21 bid folders (catalogue.py: only CAG's two lost
  links remain), the split (split_sets.py). Phase 1 starts on the 8 development bids (survey_reading.py).
* 2026-12-07, Phase 1, first survey of the development bids' own documents (survey_reading.py, run without
  OCR because fetch_ocr_data.py needed the requests package, which this project does not install; it now
  uses Python's urllib, and survey_reading.py stops when --ocr is asked for and OCR is not set up):
  * scans (no text layer): every document of 8119822 (5 files, 79 pages), the one document of 8239114
    (6 pages), one page each in IIM (7559918) and 8022385, 15 of NTPC's 137 pages (8294654), the last page of
    KV's ATC (8352250). The survey is repeated with OCR before any conclusion about them.
  * reader faults found on text pages, to fix before Phase 2:
    1. CRPF (8142674): the ATC skips clause 7 (6 is followed by 8) and has two clauses 14; the reader stops
       counting after 6, so clauses 8 to 22 (among them 14, an office in Delhi) are inside clause 6's
       passage. Fixed the same day: a number one past the next, or the same number again, opens a clause
       when its title is a short label and a colon ("8. Performance Security: ..."); CRPF now reads 8 to 22
       and both 14s, and the other text documents read into the same passages as before.
    2. NTPC: page headers printed as tables ("BIDDING DOCUMENT NO.: CS-8029 -714-9 | ... | Page 21 of 25")
       are read as passages (6 of the 56 passages found by the eligibility words).
       Fixed the same day: a table wholly in the top or bottom 15 % of the page with the same shape (digits
       aside) on 3 pages or more is a running header or footer and is dropped (NTPC: 31 and 30 pages).
    3. NTPC: contents pages (pp 8-9, 39) are read as clauses; and clause numbers start again in each part
       (ITB, GCC, forms, terms of reference), so a number alone does not name one clause; the GCC's cover
       and contents (pp 38-39) are put under ITB clause 34.0.
       Contents fixed the same day: a table is a table of contents when 60 % or more of its rows of a clause
       number and a title come again later as the start of a line (and its continuation at the top of the
       next page, with the same columns); it gives no headings, it is under no clause, and "Annexure-C: ..."
       lines on its page are not sections. NTPC's text pages now read into 391 passages (546 before); the
       other development documents into the same passages as before. Still open: the GCC's cover (p 38)
       stays under ITB 34.0, the line "TABLE OF CONTENTS" goes with the passage before it, and clause
       numbers repeat across the parts.
    4. CRPF: an annexure's title is carried onto the next pages (Annexure IX on pp 19 and 21; p 19 is a
       checklist), and titles of blank-form pages are lost (p 16, Annexure VIII, similar work).
  * not reader faults: NTPC p 129 reads "Systems incIneligibility for participation in re-tenderluding": the
    document's own text is so (one black span, 11 pt). KV's ATC contains the whole Integrity Pact that is
    also its separate file SLA_..., so the same passages come twice from different files.
  * where the conditions are: in IIM's ATC (section 2, Annexures VI, VII) and CRPF's ATC (clause 5); KV's
    ATC 14.5 says eligibility is governed by the GeM bid itself; NTPC's 137 pages have no "qualifying
    requirement", "turnover" or "similar work" in their text layer.
* 2026-12-07, the survey again with OCR (tessdata as fetched; Tesseract's "Image too small to scale" lines
  on the screen are its own notes on specks, not errors). Every scanned page was read except NTPC p 127 and
  KV's ATC p 32, which are blank (ink on 0.06 % and 0 % of the page).
  * 8119822 (scans, 79 pages): its conditions are in four copies of one ATC (1791347636, ATC_..., and inside
    1791352924 and the SOC), and a fifth, shorter version (1795759920, 2 pages: one document fewer in 1.x,
    and clause 6 "The firm should be duly registered with ..." where the others have "The vendor shall
    demonstrate its credibility ..."). No corrigendum: which version holds is not stated; the checker shows
    both. OCR faults: a seal read as words and joined to clause 9 ("... HO Delhi Asea"); Roman numbers
    read with l for I ("Annexure -VIIl"); a stray "2 Hence, ..." on p 7 of 1791352924 taken as clause 2, so
    its clauses 2 to 9 on p 11 stay inside 1.12; numbered lines of the affidavits (3, 4, 5) taken as clauses.
  * 8239114 (scan, 6 pages): poorly read ("Make Snditype", "Machifi@t#02"); clauses 3 and 6 lost.
  * NTPC's 14 scanned pages are Annexure F, the Government's order on bidders from countries sharing a land
    border (its paragraphs 15 to 21 are read as clauses).
* 2026-12-07, where each development bid states its eligibility (gem_fields.py on the 8 bid forms, and the
  survey): CAG 7268408: turnover 50 lakh, 3 years, MSE and startup relaxed; IIM 7559918: 55 lakh, 7 years,
  relaxed, and its ATC section 2; 8119822: 100 lakh, 2 years, "GeM verified turnover", relaxed, and its ATC;
  CRPF 8142674: 150 lakh, 5 years, "GeM verified turnover", only turnover relaxed, and its ATC clause 5;
  KV 8352250: 50 lakh, 3 years, relaxed, verified by the buyer; its ATC 14.5 defers to the bid form.
  8239114, 8294654 (NTPC) and 8022385 have no turnover or experience field and no relaxation; their
  conditions are only documents asked for ("OEM Authorization Certificate", "Additional Doc 1 (Requested in
  ATC)") and, for NTPC, its own clauses (Class-I local supplier, land border, insolvency, enlistment).
  * a trap for Phase 2: the bid forms of manpower services also carry "Experience: 0 to 3 Years" (and "3 to 7
    Years") per post in the service's specification: the staff's experience, not the bidder's.
* 2026-12-07, the held-out answers drafted (D11) by a separate agent, written to documents\answers_held_out.xlsx
  on the laptop: 171 rows (8035522 12, 8161865 22, 8273674 15, 8279637 11, 8285498 15, 8331477 9, 8336420 8,
  8343945 25, 8346883 6, 8347957 13, 8348405 16, 8352832 19); answers.py --check found no problem. Not frozen:
  the agent found 10 linked files missing from the held-out folders (fetch_documents.py had left out the kinds
  catalogue.py calls not needed) and, in 8161865, "Qualification Methodology Document" links with no file
  name; 8273674's .doc scope was read only in part. fetch_documents.py --all now downloads every linked file;
  the agent then completes the rows of the bids concerned, Animesh checks the file, and only then is it frozen.
* 2026-12-07, fetch_documents.py --all on the laptop saved 9 files: 6 in held-out bids (8161865, 8285498,
  8336420 two, 8346883, 8347957 "Payment Terms") and 3 in development bids (8119822 two, 8142674), and listed
  nothing to download by hand. Still missing: 1796215628.xlsx, 1796293433.xlsx, IP_9fd6e1a8-..._CPDDEL_CDIG02.pdf,
  1795156363.xlsx, 1796295853.xlsx and 8161865's "Qualification Methodology Document" links. Not tried,
  because their links are not on a document line of the bid form (a "View File" in a table cell, a sheet
  linked from a field) and 8352832's folder was not in the download list. --all now also tries such links on
  bidplus.gem.gov.in and fulfilment.gem.gov.in, and the bid folders not in the list.
* 2026-12-07, the second --all run stopped after three bids: each bid form's page 4 links to
  bidplus.gem.gov.in/bidding/downloadOmppdfile/, which answers with GeM's login page (Animesh's screenshot),
  and three such answers in a row read as GeM's bot check. A link found on 3 bid forms or more is now taken
  as GeM's own page and not fetched.
* 2026-12-07, the third --all run read all 21 folders and listed nothing to download by hand. It saved the 5
  missing files (1795156363.xlsx in 8273674, 1796215628.xlsx in 8343945, 1796293433.xlsx and IP_..._CPDDEL_CDIG02.pdf
  in 8347957, 1796295853.xlsx in 8348405) and six files from 8161865's "View File" links (2,010,782 bytes each),
  and one more document in the development bid 8022385 (1791197888.pdf). It also saved again two files that were
  there (the "CA approval document link" of 8161865 and of 7559918: links with no file name are asked each time);
  such a file is now not saved again when it is the same. The answer-drafting agent completes the rows of the
  bids concerned.
* 2026-12-07, the drafting agent completed the answers with the new files: 173 rows (8273674 16, 8347957 14, the
  others as before); --check found no problem; SHA-256 dba4754fe1e4007006d73d395872592cf09d98841e874f88b416428466272c4a,
  confirmed on the laptop by Animesh (certutil). D11 changed at Animesh's request: the check before freezing is
  done by a second, independent agent (a fresh session that did not draft them), not by Animesh; it records
  each change in a "Review" sheet of the file. The README will say: drafted by one Claude agent, checked by
  another, neither of them the Claude that built extraction.
* 2026-12-08, the held-out answers frozen. The reviewing agent found the laptop file saved by Excel at 22:52 IST
  (SHA-256 06956a0e...; Animesh had opened it) and locked, so it reviewed that version and wrote
  answers_held_out_reviewed.xlsx: 4 rows corrected (8343945 1, 8347957 2, 8035522 1), 3 added (8352832, 8343945,
  8348405 one each), none removed or merged; 176 rows; a "Review" sheet lists each change. Animesh kept the
  earlier file as answers_held_out_draft.xlsx, renamed the reviewed one to answers_held_out.xlsx, checked its
  SHA-256 with certutil and froze it: documents\answers_frozen.json, SHA-256
  a8062ed561fb45723c8650b5a8a9bc3733afd0c6989ded4108933d8071e06dea, 2026-12-08, 176 rows (8035522 12, 8161865 22,
  8273674 16, 8279637 11, 8285498 15, 8331477 9, 8336420 8, 8343945 26, 8346883 6, 8347957 14, 8348405 17,
  8352832 20). The held-out bids may now be run through extraction only for measuring (Phase 6), never for a fix.

## Phase 2 (criterion extraction), findings each with its date
* 2026-12-08, step 1, the criteria the bid form states in its labelled fields, by code (form_criteria.py):
  minimum average turnover, years of experience, past similar services (Yes), office in the consignee's
  state (both wordings: "the Service Provider's office" and "Service Provider registered office"), EMD
  amount, OEM's turnover, and "OEM Authorization Certificate" among the documents asked; the relaxations
  from "MSE/Startup Relaxation for Years of Experience and Turnover", or from "... for Turnover" alone (then
  the experience rows say "Not stated", 8142674). On the 8 development bid forms: 5, 4, 1, 0, 2, 6, 5, 5
  criteria (7268408, 7559918, 8239114, 8294654, 8022385, 8142674, 8352250, 8119822). The staff's own
  fields ("Experience: 0 to 3 Years", "Age Limit", "Gender") give none. The values of past similar services
  and the EMD exemptions are in the bid form's text (GeM's standard clause "Past Experience of Similar
  Services: The bidder must have successfully executed/completed similar Services over the last three years
  ...", in all 5 bids that ask it; "EMD EXEMPTION" in 6 of the 8, among them all 5 with an EMD amount):
  step 2 reads them.
* 2026-12-08, step 2, GeM's standard clauses in the bid form's text, by code (text_criteria.py): "Past
  Experience of Similar Services" (its 3 x 40 % / 2 x 50 % / 1 x 80 % of the estimated cost and its period;
  the clause replaces the field's bare "Yes" as the row's text and place), "Years of Past Experience
  required" (period; clients: Central / State Govt / PSU), the turnover clause (period, documents, a young
  bidder), "EMD EXEMPTION" (MSE service providers exempt; startups not named, so "Not stated"), "AVAILABILITY
  OF OFFICE OF SERVICE PROVIDER" and "Bidder financial standing" (a declaration). On the 8 development bid
  forms: 6, 5, 1, 0, 2, 6, 5, 5 criteria (7268408, 7559918, 8239114, 8294654, 8022385, 8142674, 8352250,
  8119822). Left for the model: the buyer's own words, e.g. CAG's "Additional Qualification/Data Required"
  (number of projects and their value) and NTPC's "approved by South East Central Railways".
* 2026-12-08, Animesh's survey_criteria.txt agreed with mine: 30 criteria. Two turnover clauses had not been
  read: GeM's wording when GeM verifies the turnover itself ("during the last three financial years ... shall
  be validated by the system based on the financial data available on the GeM portal ... No separate
  documentary evidence is required", 8119822 and 8142674). Read now: the period, "none: GeM validates it" as
  the documents, the two-of-three-years rule. The bid clauses that relax "Experience Criteria" and "Bidder
  Turnover" for MSEs and startups agree with the relaxation fields in all 5 bids that have them; CRPF
  (8142674) has only the turnover ones, so its experience rows stay "Not stated".
* 2026-12-08, step 3 built (llm_criteria.py), not yet run on a real bid: passages of the bid form's buyer
  sections (not GeM's standard clauses, not lines that only link a file) and of every distinct buyer document
  (reader.py; a .docx by its paragraphs; .doc and spreadsheets not read) that hold one of the CANDIDATE words
  go to the model in batches of about 12,000 characters; it fills the criterion form with the words copied.
  Code keeps a row only if its quoted words are in the passage it names (parts around "..." in order, quotes and
  dashes normalised), keeps a threshold only if it is one of the whole numbers in the quoted words, replaces
  an unlisted value by the form's default, and merges a row of the same kind and threshold as a code row
  into that row's Notes. survey_criteria.py --model runs it on the development bids and reports passages,
  calls, rows proposed, kept and dropped (by reason), the providers and the tokens.
* 2026-12-08, the first run of step 3 on the development bids (Animesh's laptop; HF DeepSeek-V4-Flash, 36
  calls, 115,105 tokens in and 106,947 out): 30 rows proposed, 23 kept (3 dropped: quoted words not in their
  passage; 4: naming a passage outside their batch), 13 of them new rows, 10 merged into code rows. Too few: CAG's 7 candidate passages gave 0
  proposals, CRPF's 48 gave 1, though its ATC states registration, solvency, EPF/ESI, a labour licence and an
  office in Delhi. About 2,970 tokens out per call against a limit of 4,096 that also holds DeepSeek's
  reasoning: replies were most likely cut off, and an unreadable reply had counted as "no criterion". Also
  wrong: rows merged on their kind alone (IIM's "one order ... network size >=1500 nodes" went into GeM's 40 %
  clause as a note; IIM's own declarations into "Bidder financial standing"), the same place noted twice, and
  "shall deposit the EMD ... in the amount and manner specified in the tender document" kept as a criterion.
  Changed: replies up to 12,000 tokens, batches of 8,000 characters, a reply cut off (finish_reason "length") or
  not JSON is counted and its batch asked again in two halves (3 levels at most); a wrong passage id is mended
  when the quoted words are in exactly one passage of the batch; merging needs the same words, or the same
  threshold and unit, or, for a kind stated once per bid (turnover, years of experience, office location, EMD,
  net worth, solvency), one threshold missing; a sentence that only refers to the tender document is dropped.
* 2026-12-08, the second run of step 3 (55 calls, 128,111 tokens in and 223,674 out, about 4,070 out per call:
  above the old limit of 4,096 on average, which supports the cut-off explanation; 2 replies were cut off even
  at 12,000, both in CRPF, and their batches were split): 232 rows proposed, 204 kept (24 dropped for quoted
  words not in their passage, 2 naming no passage of their batch, 2 only referring to the tender document).
  Recall is up (CAG's 5 projects of 15 lakh, IIM's 1,500-node order and its office in Madhya Pradesh, CRPF's
  solvency, EPF/ESI and labour licence, KV's PSARA licence for Tamil Nadu, NTPC's approval by SECR), precision
  down: the same condition from several places or copies became several rows (8119822's ATC is there 4 times:
  e.g. 5 rows for its GST registration), a row merged with its own copy noted its own place, and some rows are
  not criteria (CAG's toll-free number, IIM's "Undertaking of Competent Authority ... to create Custom Bid", a
  buyer's undertaking; 8119822's minimum service charge of 3.85 %, a price condition; "Rs 100/- Stamp Paper"
  read as an EMD of 100 rupees). Changed: copies of one condition (the same words without a leading clause
  number, one inside the other, or 85 % alike) of the same kind are one row; a row does not note its own place.
  The other faults are judged against the development answers, which a separate agent now drafts from the
  documents alone (documents\answers_development.xlsx), so that step 3 can be scored.
* 2026-12-08, the development answers: drafted by a separate agent from the documents alone (not seeing
  extraction's output), documents\answers_development.xlsx, 89 rows (7268408 9, 7559918 16, 8239114 3, 8294654 8,
  8022385 4, 8142674 20, 8352250 15, 8119822 14). Its choices, kept: GeM's land-border clause (GTC 26) is a row in
  every bid; "MII Compliance: Yes" alone is not; the similar-services clause is not relaxed (the relaxation
  fields name experience and turnover only); each document a list asks for is its own row. Its doubtful points
  are its Notes (conflicts between the bid form and the ATC in 7559918, 8022385, 8142674 and 8119822).
* 2026-12-08, score.py: an answer is found by a row of the same kind whose words overlap (3 words or more, half
  of one in the other), or, for a kind a bid states once, by any row of that kind; a row that finds only answers
  found already is a repeat. The threshold is compared only for turnover, years of experience, EMD, net worth and
  solvency (a criterion with alternatives has none). Fixed before any score was seen. With --held-out: the frozen
  file only, numbers only. Code alone (fields and GeM's clauses) on the development bids: recall 40/89 (45 %),
  precision 39/39; it now also reads GeM's land-border clause, KV's EMD amount (on a page without ruled lines,
  so the table finder missed it), and leaves the similar-services relaxation "Not stated".
* 2026-12-08, the first score of step 3 on the development bids (Animesh's run, 51 calls, 48 answered by
  DeepSeek-V4-Flash and 3 by the backup gpt-oss-120b after rate limits; 257 rows proposed, 219 kept): recall 80/89 (90 %), precision 95/166 (57 %), 22 repeats, 4 found with
  another kind; agreement: threshold 17/18, unit 17/18, MSE 76/80, startup 77/80. Code alone had found 40/89.
  The 71 rows that state no answer: the staff's qualifications (KV: "Minimum 10th pass", "valid gun license",
  "Valid driving license"), documents that only prove a criterion (KV's "Audited Balance Sheets - Last 3 Years",
  "Work Orders and Experience Certificates"; CRPF's "Performance report"), duties after award (CAG's toll-free
  number and escalation matrix), consequences (NTPC's ineligibility for re-tender after a withdrawal), the
  buyer's own undertaking (IIM), a price condition (8119822's service charge of at least 3.85 %), and many
  rewordings of one rule (NTPC states the land-border rule and the blacklisting declarations in 5 places each).
  Changed: the prompt names these kinds of non-criteria and says a land-border rule is of kind "local content or
  land border"; code drops a row about the staff (education, age, arms or driving licence, with no word for the
  bidder); rows of one topic (land border, Class-I local supplier, insolvency, blacklisting) in a bid are one row
  whatever their words. The scorer, before any held-out score: a short row whose every word is in the answer
  finds it ("PAN Card" for "b. Valid PAN card.", which had needed 3 common words).
* 2026-12-08, run 4 (zip32's rules; 55 calls, all DeepSeek-V4-Flash; 171 rows proposed, 142 kept): recall
  75/89 (84 %), precision 79/103 (77 %), 10 repeats, 4 found with another kind; agreement: threshold 17/18,
  unit 17/18, MSE 71/75, startup 72/75. Precision rose from 57 % but 5 answers were lost: KV's GST and
  "Registration/Incorporation Certificate" (the prompt's new rule on documents and checklists made the model
  skip the registrations to upload), IIM's "Total Minimum Qualifying Marks for Technical Score: 60" (the new
  rule on how bids are evaluated), NTPC's debarment for violating the Make in India order (most likely merged
  into the "not banned by MoP" row by the blacklisting topic), and 8119822's head office in Delhi (no rule
  changed there: the replies vary between runs even at temperature 0, so a change of one answer in one bid
  proves nothing).
  Changed: the prompt says a registration the bidder must hold (PAN, GST, EPF, ESI, incorporation, Udyam or
  NSIC, a labour or PSARA licence) is a criterion even when listed as a document to upload, that a minimum
  technical score to qualify is a criterion, and that a rule on the bidder's country (land border; countries
  that bar Indian companies) is of kind "local content or land border". Blacklisting is no longer a topic;
  "registered with the Competent Authority" now marks the land-border topic; a PSARA licence is a topic (rows
  naming it with "licence"). Code: the bid form's "Experience Criteria" document with no years field gives a
  years-of-experience row (8239114). The scorer rounds percentages half up (it printed 5/8 as 62 % and 14/16
  as 88 %).
  Not changed: rows the development answers may lack (IIM's office in Madhya Pradesh, shop and establishment
  registration, "No consortium allowed"): the answers are kept as drafted and reviewed (D11).
* 2026-12-08, run 5 (zip33's rules; 53 calls, all DeepSeek-V4-Flash; 212 rows proposed, 173 kept): recall
  81/89 (91 %), precision 90/123 (73 %), 16 repeats, 1 found with another kind; agreement: threshold 17/18,
  unit 17/18, MSE 77/81, startup 78/81. KV's registrations, IIM's qualifying score and 8239114's experience are
  found again. Missed: NTPC's Make in India debarment again (now merged into the Class-I row: it names local
  content), IIM's terminated firms (found, with kind "declaration" for the answer's "other", in runs 3 to 5),
  the undertaking accepting the tender's terms in 8119822 and KV (missed in every run), and 3 that earlier runs
  found (IIM's Annexure VIII count of projects, CRPF's "not under liquidation" and its no-relation certificate;
  CRPF had 20 rows dropped, 18 for quoted words not in the passage). The rows that state no answer are mostly
  one registration in other words ("PAN Number" for "Valid PAN card"), GeM's support terms (toll-free number,
  escalation matrix), the buyer's undertaking for a custom bid, and duties after award.
  Changed: a registration (PAN, GST, EPF, ESI, MSME/Udyam/NSIC) named in several rows of kind "registration or
  licence" is one row; a row on a punishment (debarred, banned, blacklisted) has no topic; code drops GeM's
  toll-free number and escalation matrix ("a duty after the award") and "to create Custom Bid" ("a condition on
  the buyer"); one threshold with and without its unit is one row; the prompt says the undertaking accepting the
  tender's terms is a criterion of kind "declaration" and taking no money from the staff is a duty after award.
* 2026-12-09, run 6 (zip34's rules; 51 calls, all DeepSeek-V4-Flash; 211 rows proposed, 195 kept): recall
  84/89 (94 %), precision 94/139 (68 %), 17 repeats, 2 found with another kind; agreement: threshold 17/18,
  unit 17/18, MSE 79/84, startup 80/84. NTPC's Make in India debarment, GeM's support terms, the buyer's
  custom-bid undertaking and IIM's two "60 marks" rows were handled as intended. Of the 5 answers missed, 2 are
  stated by a row with the same words and another kind (IIM's terminated firms, NTPC's insolvency rule, both
  "declaration" against "other"), 1 is a row that names PAN and GST together (CRPF's GST answer), 1 was folded
  into the blacklisting row (CRPF's "not under liquidation"), and 1 was missed in every run (8119822's tender
  acceptance undertaking). Precision fell from 73 % as the model gave more declarations; most rows that state
  no answer are restatements in other words, CRPF's checklist (9 repeats), the affidavit's clauses split into
  rows (8119822), duties during the contract, and rows the answers may lack (IIM's office in Madhya Pradesh,
  shop and establishment registration, "No consortium").
  Over runs 3 to 6 on 8 bids: recall 80, 75, 81, 84 of 89; precision 57 %, 77 %, 73 %, 68 %. A run differs
  from the one before by a few answers even with no rule changed, so more rules would fit these 8 bids more
  than tenders. Extraction is left as it is (llm_criteria FILES_VERSION 2026-12-08f) and Phase 2 is closed;
  it is measured once, on the held-out bids, in Phase 6. For the app, a missed criterion is worse than an extra
  row: an extra row costs the reader a look, a missed one can make "Bid" wrong.

## Phase 3 (profile matching and the tools), findings each with its date

* 2026-12-09: the profile in code (company_profile.py): a workbook (Company, Turnover, Projects, Certificates,
  with lists for every choice) and JSON, the same profile both ways; --check names the sheet, row and field of
  each problem, never a value.
* 2026-12-09: the three invented profiles (D7), written before any verdict is drafted for them
  (profiles/README.md; every fact stated there is checked by tests/test_profiles.py): A, established
  (Medium enterprise, so no MSE exemption; average turnover 22.76 crore; 7 projects; offices in 12 states);
  B, young (incorporated 1 August 2024, Micro, DPIIT startup since 20 November 2024, average turnover 49 lakh
  over its two years), relying on the relaxations; C, near misses (no MSE registration; average turnover
  49.5 lakh over 2023-24 to 2025-26; first project 15 June 2021; a project completed 25 March 2023; a fifth
  project of 14.9 lakh; negative net worth in 2024-25; its Tamil Nadu PSARA licence valid until 31 October
  2026). Built from the development bids' thresholds only; the held-out bids were not looked at. The workbook's
  Lists sheet (the drop-downs' values) is now hidden.
* 2026-12-09: the workbook's layout, from Animesh's screenshot of company_c.xlsx: the Client column was too
  narrow for the clients' names and "Completion certificate" for its title (widened to 42 and 24); amounts
  are written as numbers with thousands separators (1,600,000) and dates as date cells (YYYY-MM-DD). Indian
  grouping (16,00,000) was tried and dropped: a spreadsheet can give it only with conditional sections, and
  LibreOffice showed -120000 in such a section as "120,000", without its minus sign.
* 2026-12-09: Animesh's screenshots of company_c.xlsx show the amounts as 16,00,000 and -1,20,000: Excel
  writes the "#,##0" format with the digit grouping of Windows' regional settings (Indian on his laptop), so
  the Indian grouping comes without conditional sections; I had said it would show 1,600,000.
* 2026-12-09: matching starts from the bid's own dates (bid_facts.py): the bid end and opening date-times
  from the bid form, replaced by the latest change in corrigendum.txt (catalogue.read_corrigendum: the change
  with the latest "Modified On", not the first in the text), and the estimated value. Every window of years
  is counted from these; which date a criterion counts from is set by its own words.
* 2026-12-09, bid_facts.txt on the 8 development bids, checked against each bid form's text and
  corrigendum.txt: every date right; but 2 estimated values were missed. 8119822's and 8352250's label came
  out as "/ Estimated Bid Value ..." (their Hindi on the row before), so it matched no key; and 8119822's
  value came out of the table as "463701871 ." for the page's 4637018.71 (a hundred times too much, had it
  been read). Fixed in gem_fields.py: a label loses a leading "/" and stray marks; an amount (estimated value,
  EMD) is taken from the page's text when it has the same digits as the table's. Compared on all 8 bids'
  fields (483): these 2 changed, nothing else. bid_facts.py showed 4637018.71 as 4,637,019: it now keeps
  the paise. 4 of the 8 bid forms state no estimated value (CAG, 8022385, NTPC, CRPF): a share of it ("not
  less than 40% of the estimated cost") cannot then be checked from the bid form.
* 2026-12-09, bid_facts.txt again after the fix: 8119822 4,637,018.71 and 8352250 4,500,000, as their bid
  forms print them.
* 2026-12-09: the first checks in code (matching.py): turnover, years of experience, office location, EMD.
  Each rule is the bid form's own clause (GeM's standard text, as in the 8 development bids): the average
  over "the last three years, ending on 31st March of the previous financial year", the years counted from
  the bid opening date; for a bidder "less than 3-year-old", "the completed financial years after the date of
  constitution" only; experience as government work "during each of the Financial year" up to "the month of
  March prior to the bid opening"; the relaxations "If the bidder is a Micro or Small Enterprise (MSE) as per
  latest orders issued by Ministry of MSME" and "a DPIIT registered Startup", where the bid form grants them
  ("Partial" gives Unclear). Not decided by code, so not Met or Not met: a year covered only by an
  autonomous body ("Central / State Govt Organization / PSU" does not say), part of several office states,
  bid end and opening dates in different financial years. Whether the services are similar is not judged yet.
  Correction to the profiles: under the "completed financial years after the date of constitution" rule,
  Company B's turnover counts as 60 lakh (2025-26 alone), not the 49 lakh average of its two years, and
  Company C's first project (15 June 2021) gives it government work in each of 2021-22 to 2025-26;
  profiles/README.md says so now.
* 2026-12-09, matching.txt from Animesh's laptop: the same 102 lines as the trial run here.
* 2026-12-09: two more checks in code. GeM's similar-services clause: completed projects from 1 April of
  the financial year three before the bid opening's ("the current financial year and the last three
  financial years") to the bid opening, three at 40 %, two at 50 % or one at 80 % of the estimated value;
  Unclear when the bid form states no estimated value (4 of the 8). A registration or licence the row names
  (PAN, GST, EPF, ESI, PSARA licence, labour licence, ISO 9001, shop and establishment, MSME/Udyam): held,
  and valid on the bid end date; a PSARA or labour licence for the state the row names, else for the
  consignee's state from the bid form, else Unclear; an MSME registration the company lacks is Unclear
  (CRPF lists it among the documents, perhaps only for a bidder claiming an MSE benefit). Other similar-work
  rows, other certificates and the declarations are not checked by code yet.
* 2026-12-09, matching.txt from Animesh's laptop: the same 210 lines as the run here (111 Met, 25 Not met,
  11 Unclear).
* 2026-12-09: declarations (D3 and D4 changed, above). A row of kind declaration, local content or land
  border, or other, is matched to the profile's four answers by its words; a declaration that also covers
  something the profile does not answer (litigation, arbitration, a relation to an officer, labour laws,
  abiding by a policy ...) is Declare. On the development rows: 183 Met, 25 Not met, 11 Unclear, 87 Declare
  (102 rows, 3 profiles). "Liquidated damages" is not liquidation.
* 2026-12-09, matching.txt from Animesh's laptop: the same 422 lines as the run here; the Declarations
  sheet as intended (screenshot).
* 2026-12-09: whether a project's services are similar to the bid's (similarity.py). The model gets the bid
  form's item category (and its similar category) and each project's description, numbered, never the
  client, value or dates; it answers similar, not similar or unclear for each, with a reason. Code counts only
  the projects judged similar for years of experience and for GeM's similar-services clause; a year, or a
  tier of the clause, reached only through "unclear" projects is Unclear; a project with no answer is
  "unclear". The project descriptions of a profile are sent to the model provider (DeepSeek-V4-Flash through
  Hugging Face's router, D6); nothing is kept.
* 2026-12-09, the first run with the model's judgements (matching_model.txt, 24 calls, 120 judgements): right
  where the kinds differ plainly (IIM's IT facility management: only Company A's IT project; NTPC's
  feasibility study, 8022385's gearbox overhaul and 8239114's photocopier maintenance: no project of any
  company). But where GeM's category is broad (manpower outsourcing, facility management) the same kind of
  project was judged differently for different companies on the same bid: on CRPF (unskilled manpower)
  "security guards" was similar for Company B and not similar for A and C, and housekeeping similar for B,
  not similar for A and C; on 8119822 (para-legal and MTS staff) housekeeping was similar for A and C, not
  similar for B. A "not similar" removes a project, so these turned Met into Not met (CAG and CRPF experience
  for Company A). Changed: the rubric names the roles of GeM's common categories, and asks for "unclear" when
  the kinds overlap only in part or the description is broad, and when in doubt (a wrong "not similar" can make
  a company drop a tender it could bid for); the survey prints each judgement's reason; a year not decided says
  why (only an autonomous body, or only projects the model could not judge).
* 2026-12-09, the second run with the model (zip44's rubric): consistent where it was not on CRPF's
  housekeeping (similar for all three companies) and on KV; the verdicts that changed read better (CRPF and
  8119822: Company A's housekeeping and sweepers count). Still inconsistent: on 8119822 (para-legal and MTS
  staff) housekeeping was similar for A, unclear for B, not similar for C; on CRPF security guards were not
  similar for A and B, unclear for C. The judgement of one project shifts with the other projects in the same
  call. Changed: the model first lists the tender's roles, then judges each project "on its own description
  against the tender's roles, never against the other projects"; a description that occurs twice in a profile
  is sent once and gets one judgement; the survey prints the roles the model read.
* 2026-12-09, the third run with the model (zip45): the same kind of project now gets the same judgement for
  the three companies on 7 of the 8 bids; still not on CRPF's security guards (not similar for A and B,
  unclear for C), where both keep the project out of the count. Left as it is: the matrix shows each
  judgement with its reason, and Phase 6 measures the verdicts. The model's list of the tender's roles was
  read on 3 bids only: it gave them as one string on the others (now read too).

## Phase 4 (the matrix and the Excel file), findings each with its date

* 2026-12-09: matrix.py builds D4's matrix from the criteria and the checks, and the summary by code: any Not
  met gives No-bid, else any Unclear gives "Bid only after checking", else declarations give "Bid, after
  signing N declarations", else Bid. A criterion no check covers is Unclear ("not checked": read it). The
  Excel file has D4's five sheets; Sources lists the SHA-256 of the bid's files that rows cite, the corrigenda
  applied and the checker's version. On KV (8352250) without the model: A "Bid only after checking" (10 rows
  no check covers, 3 declarations), B and C No-bid; of the 10, most are rows Phase 2 should not have kept
  (balance sheets, income tax returns, a table of past contracts).
* 2026-12-09, Animesh's screenshots of matrix_kv_a.xlsx (with the model): the summary as in the trial
  here (Met 13, Not met 0, Unclear 10, Declare 3 of 26 rows). Faults: Excel did not make a row tall enough for
  its longest cell (row 3's Company evidence and row 8's Documents to upload were cut), and the "No." title was
  cut by its filter button. Fixed: each Matrix row gets a height from its longest cell (about 0.8 characters per
  unit of width, 15 points a line, at most 409); the column is 7 wide. "Registration/Incorporation
  Certificate" is now checked against the profile's certificate of incorporation (or registered partnership
  deed): Met for A, B and C on KV, so 9 rows remain that no check covers.
* 2026-12-09, Animesh's screenshots of matrix_kv_a.xlsx after zip47: every row tall enough; the sheets as
  intended (Documents checklist 11 documents, Key dates 3 dates and no corrigendum, Sources 3 files with their
  SHA-256). Small faults: the evidence named the topic ("certificate of registration or incorporation") where
  the profile's own name of the certificate is meant; a single row number in "For rows" was text (Excel's
  green mark). Both fixed. The first Remove-Item failed because Excel still had the file open.

## Phase 5 (the app), findings each with its date

* 2026-12-09: pipeline.py runs one tender (the bid form, the buyer's other files as paths, a corrigendum
  pasted as text) and one profile through extraction, the checks and the matrix; a held-out bid is refused.
  On KV with the saved rows it gives the same summary as matrix.py; with code alone (no model) 7 rows: 6 Met,
  1 Unclear (OEM authorisation). catalogue.parse_corrigendum reads the corrigendum's text (the app takes it
  pasted).
* 2026-12-09, pipeline.py on KV with the model (Animesh's laptop): a fresh extraction gave 20 rows (run 6:
  26): Met 13, Unclear 5, Declare 2. Gone: balance sheets, income tax returns, the OSH-code licence, the
  "copies of applicable licences" and the wages undertaking (rows that state no answer); also gone: ESIC
  registration, which KV's answers have (e. Valid ESI registration certificate). The run-to-run variation of
  Phase 2 again; pipeline.py now prints the extraction's counts as the survey does.
* 2026-12-09: app.py, a Gradio page: the bid form (PDF), the buyer's other documents (PDF or .docx), a pasted
  corrigendum, a company (one of the three invented ones, or the user's workbook or JSON, checked first; an
  empty workbook to download), and whether to use the model. It shows the summary, the matrix and the Excel
  file. The uploads are deleted when the check ends, whatever happens; Gradio's cache (the Excel file for the
  download) is emptied of files older than two hours, every hour; nothing is logged. Without a model key it
  reads the bid form's fields and GeM's standard clauses only, and says so.
* 2026-12-11, Animesh's screenshots of the app (KV, Company B, no model): No-bid, 7 rows (Met 5, Not met 1,
  Unclear 1, Declare 0), as in the trial here; 450 tests passed on his laptop. Faults found:
  - Without the model, the experience and similar-services checks treated every project as similar, so A
    and C got Met while the working said similarity was "not judged yet". Now a criterion that is met only if
    the services are similar is Unclear without the model; one that is not met even if every project is
    similar stays Not met. On KV without the model: A "Bid only after checking" (rows 2, 3, 6), B No-bid
    (row 3), C No-bid (rows 1, 3, 4). The 2026-12-09 entry's "7 rows: 6 Met, 1 Unclear" for A is superseded.
  - B's turnover: "the completed financial years after the date of constitution" may or may not count
    2024-25, the year B was incorporated in (1 August 2024): 60 lakh (2025-26 alone) or a 49 lakh average.
    The 2026-12-09 correction took the first reading as certain; it is not. When the two readings give
    different verdicts the row is Unclear, unless a relaxation applies (on KV the bid form relaxes the
    turnover criterion for an MSE, so B is Met by the relaxation). profiles/README.md says so.
  - The similar-services working gave counts without the amounts; it now gives each share in rupees and the
    estimated cost (on KV 40 % = 18 lakh of 45 lakh). The requirement text stays cut at "costing no ..."
    (the extraction's clip, left as frozen in Phase 2).
  - The experience working did not name the years; it now says "each of the 3 financial years 2023-24 to
    2025-26".
  - The app's table showed 3 rows in a box with its own scroll bars; it now shows every row, with column
    widths that fit the page.
* 2026-12-11, Animesh's app tests: an unfilled workbook gives "The profile has 10 problem(s)" with the 10
  empty fields, as intended. The second test failed with "The bid form could not be read
  (FileNotFoundError)": the first check had deleted the bid form, as every upload is, but the page still
  showed it as loaded, and the second check was given its deleted path (my instruction to keep it was wrong).
  Fixed: after each check the app empties its three upload boxes and says the files were deleted; a path that
  no longer exists is named and asked for again; any other failure says "The check stopped (its error)"
  instead of blaming the bid form.
* 2026-12-11, the app on KV with the model, Company C as an uploaded workbook (my_profile_c.xlsx, written by
  company_profile.py from company_c.json) and the buyer's four other files: No-bid, 22 rows (Met 10, Not met
  4, Unclear 7, Declare 1); not met: turnover (₹49,50,000 average), similar work (no completed project of
  ₹18,00,000 or more), office (Tamil Nadu), PSARA licence (Tamil Nadu, valid until 2026-10-31, before the bid
  end 2027-01-18). ESIC registration was found this time. The upload boxes were empty afterwards. The Excel
  file's five sheets agree with the page; the bid form's SHA-256 matches. Faults: the lapsed licence's row
  showed "-" as company evidence (now "PSARA licence (Tamil Nadu): valid until 2026-10-31"). Not fixable here:
  Gradio drops characters such as "@" from uploaded file names (an ATC named "..._buyer@<office>.pdf"
  is cited as "..._buyer<office>.pdf"); the Sources sheet's SHA-256 identifies the file. Still Unclear because no check covers
  them: OEM authorisation, two other similar-work rows, balance sheets, income tax returns, the PSARA training
  tie-up and legal status.

## Phase 6 (measuring on the held-out bids), findings each with its date

* 2026-12-11: the right verdicts for the held-out bids (D7's "verdicts right" and "false Met"). verdicts.py
  writes a form from the frozen criterion answers (only if answers_held_out.xlsx is the frozen file): one row
  per answer and invented company (176 x 3 = 528), with Verdict (Met, Not met, Unclear, Declare) and Why to
  fill; its Read me gives the verdict rules, judged from the tender and the profile only. A bid's summary is
  not written: it follows from the rows by the checker's rule. As for the criterion answers (D11): drafted by
  one fresh agent, checked by a second, frozen (verdicts_frozen.json); the Claude that builds the checker sees
  only counts and the SHA-256, and --check names sheet rows, never their text. The profiles were written
  before any verdict (2026-12-09); the checker's rules changed on 2026-12-11 (unjudged similarity, a young
  company's part year) before the form existed.
* 2026-12-12: the verdict form (528 rows) drafted by a fresh agent: it read all 61 files of the 12 held-out
  bids (scans by OCR; two Gujarati scans from page images; the .doc through LibreOffice); --check found no
  problem; counts A Met 91, Not met 18, Unclear 43, Declare 24; B 77, 42, 33, 24; C 68, 43, 41, 24; SHA-256
  1a8ff573...2fa8. Writing it to the laptop needs a copy in the session's outputs folder, which the agent's
  instructions forbade and the session's check refused to the agent; Animesh approved the copy, made by the
  building Claude without opening the file, and the laptop copy's SHA-256 matched. Then a second fresh agent
  reviewed all 528 rows against the tenders (Marathi and Gujarati OCR data fetched for two bids' scans):
  1 verdict changed, logged in a "Review" sheet; counts A 90, 18, 44, 24; B and C unchanged; --check no
  problem; written to documents\verdicts_held_out_reviewed.xlsx, SHA-256
  8255e919a4a8d1535f0329619766a4509ab71b814e43727aeebb566a6a58bf50, laptop copy matched; every copy in the
  session deleted.
* 2026-12-12, a blind spot-check of the reviewed verdicts (1 change in 528 looked too few: the review may have
  been steered by the draft). A third fresh agent drafted 3 bids picked by a fixed random rule
  (random.Random(20261212).sample: 8285498, 8348405, 8352832; 52 criteria, 156 verdict rows) without seeing
  the verdicts, fixed its draft (SHA-256 d7de480c...), and only then compared: 139 of 156 agree (89 %; A 46 of
  52, B 45, C 48). Of the 17 that differ it judged the file right in 16 and changed 1 (a Company B row, Not met
  to Unclear, by the counts); that judgement was made after seeing the file, so it may lean toward the file.
  Verdicts on these bids are judgement calls about one time in nine; the README will report this agreement
  beside the checker's scores. File: verdicts_held_out_spotchecked.xlsx, SHA-256
  d680e787912bb9997edf848ed0c645adc440e0ab444c4babb8deb65f4c00ee71; counts A 90, 18, 44, 24; B 77, 41, 34, 24;
  C 68, 43, 41, 24; --check no problem.
* 2026-12-12: the verdicts frozen by Animesh: verdicts_held_out.xlsx (the spot-checked file, renamed; the draft
  kept as verdicts_held_out_draft.xlsx, the review as verdicts_held_out_reviewed.xlsx), SHA-256 d680e787...ee71
  confirmed with certutil, --check no problem, documents\verdicts_frozen.json written.
* 2026-12-12: measure.py, written before any held-out run: --run reads the 12 held-out bids once (refuses
  unless answers_frozen.json and verdicts_frozen.json match their files, and refuses if its output exists),
  extracts with the model, judges similarity per company and builds the matrix; --score prints and writes only
  counts. What is scored, fixed now: criteria as score.py; verdicts on the answers found (the row that finds
  each answer best), per company, with "false Met" (Met where the right verdict is not) on its own line and the
  answers not found whose right verdict is Not met; summaries for the 36 bid-company pairs, with "false Bid"
  (Bid or Bid after signing where the right summary is No-bid or Bid only after checking). One run: extraction
  varies from run to run (Phase 2), and the README will say so. score.py's score_bid now also returns each
  answer's best row (its printed numbers are unchanged).
* 2026-12-12, THE HELD-OUT MEASUREMENT (one run, Animesh's laptop; measure.py --run then --score). Measured
  files: llm_criteria 2026-12-08f, form_criteria 2026-12-08c, text_criteria 2026-12-08c, gem_fields 2026-12-09a,
  gem_text 2026-12-05a, bid_facts 2026-12-09c, matching 2026-12-11b, similarity 2026-12-09d, matrix 2026-12-09b,
  pipeline 2026-12-09a (as changed in zip49), company_profile 2026-12-09d, score 2026-12-12a, measure 2026-12-12a.
  118 model calls (all DeepSeek-V4-Flash via deepinfra), tokens in 223,472, out 270,987.
  - Criteria: recall 115/176 (65 %), precision 118/194 (61 %), repeats 7, found with another kind 5. Per bid,
    recall from 2/16 and 3/11 (two bids where extraction gave only 7 and 3 rows; why is not looked into, D11) to
    11/12. Agreement on the
    answers found: threshold 26/28, unit 26/28, MSE relaxation 95/115, startup relaxation 94/115.
    On the development bids (run 6) recall was 84/89 (94 %) and precision 68 %: extraction was tuned on 8 bids
    and generalises worse than they showed.
  - Verdicts, on the 115 answers found x 3 companies: right 269/345 (78 %; A 92, B 86, C 91 of 115). False
    Met 13 (3.8 %): the right verdict Not met 1, Unclear 6, Declare 6. The commonest error is the safe one: Not
    met given as Unclear (A 5, B 13, C 15); Met given as Unclear 17; false Not met 5 (right Met) and 5 (right
    Unclear). Answers not found: 61 per company, of which Not met A 4, B 8, C 8.
  - Summaries, 36 bid-company pairs: right 29/36 (81 %). The right summary is No-bid for 33 pairs and Bid only
    after checking for 3; none is Bid, so the set does not test how often the checker rightly says Bid. The
    checker said No-bid 27 times, each rightly; 6 No-bids it gave as Bid only after checking; 1 false Bid (the
    right summary Bid only after checking).
  - The verdict answers themselves: a blind redraft of 3 bids agreed on 89 % (above).
  - Rule kept (D7, D11): nothing is changed on the strength of these failures. The published version is the
    measured one; a change after this is described as unmeasured. Tesseract printed "Image too small to scale"
    and "Line cannot be recognized" for tiny image fragments while two bids' scans were read (its own messages,
    not errors of the run).

## Phase 7 (the Space and publishing), findings each with its date

* 2026-12-12: Animesh chose to publish exactly the measured version. Changes made for the public app only, none
  to what was measured (extraction, the checks, the matrix): app.py reads scanned pages by OCR as the
  measurement did (it had not: the app passed ocr=False), fetching Tesseract's English file on first use if it
  is missing; uploads are limited (10 other documents, 20 MB a file, 150 PDF pages together; Space variables
  MAX_OTHER_FILES, MAX_FILE_MB, MAX_PAGES) so that one check cannot use up the daily model quota; a check that
  stops with the model ticked says the model may be unavailable; the cache sweep is now every 30 minutes for
  files over an hour old (it was hourly for files over two hours, which kept a file up to three hours, not
  "within two hours"). deploy_space.py (from project 4): a whitelist of the 21 modules the app imports (a test
  follows the imports), the three invented profiles and LICENSE; a key scan; secrets HF_TOKEN and GROQ_API_KEY
  only; DAILY_HF_CALLS 150. README.md gives the measurement with what it does not show. The record no longer
  names a buyer's account in a file name. Tests: 471 here.
* 2026-12-12, first upload refused: the Hub's YAML check rejected the card ("bad indentation of a mapping
  entry (1:21)"): the title "Bid or No-Bid: Tender Eligibility Checker" has ": " in it and was not quoted. My
  test had looked for strings in the card instead of parsing it. Fixed: title and short_description are
  quoted; deploy_space.py parses the header as YAML before any upload (card_yaml) and the test parses it too.
  create_repo had already run, so the empty private Space exists; no file, secret or variable was set. The
  token type printed "unknown" (whoami gives no role for this token): now not printed when unknown.
* 2026-12-12: deployed as the private Space animeshQKD/tender-eligibility-checker (27 files; secrets HF_TOKEN,
  GROQ_API_KEY; the variables above). On the Space: KV bid form, Company B, no model: No-bid, 7 rows (Met 5,
  Not met 1 (row 3), Unclear 1 (row 6)), row 1 giving both readings of the part year and Met by the MSE
  relaxation, as on the laptop. KV with its four other files, Company C as a workbook, with the model: No-bid,
  24 rows (Met 8, Not met 4: turnover, similar work, office, PSARA; Unclear 7; Declare 5); no "not read: OCR
  is not set up" note, so OCR is set up there; ESIC registration missed again, as in the first pipeline run with
  the model (run-to-run variance). Logs: start-up and two slow model replies, no error. Gradio runs with SSR on (its default on
  Spaces).
* 2026-12-13: before the first commit, `git add --dry-run .` listed 79 files, the same set as the project here:
  no PDF, workbook, .env, documents/ or tessdata; a scan of all 79 found no key, e-mail address, phone number
  or personal name (but the author's). README.md said 471 tests; zip58 had made them 472: corrected.
* 2026-12-13: PUBLISHED. Pushed the measured version from Animesh's computer to github.com/animeshQKD/
  tender-eligibility-checker (commit 8cf9bcc, 79 files), filled in its About box (description, the Space as
  website, 9 topics) and made it public; redeployed the Space with the GitHub link on its card (no change to
  the app's files but the card) and made it public. Both open in a browser that is not logged in. The Hub
  offers Gradio 6.33.0: not taken, since the Space runs the Gradio (5.50.0) that the tests and the browser
  checks used.
* 2026-12-13, the MCP tool (Phase 5's optional item, added after publication at Animesh's request). app.py
  gains check_bid, served by Gradio's MCP server (launch(mcp_server=True) when the mcp package is there;
  requirements now gradio[mcp]): the same run() as the page, documents as https links or base64 data: URLs,
  answer in JSON. The page's own events are hidden from the API, so the tool is the only endpoint. Tried here
  through an MCP client (mcp 1.10.1, the version Gradio 5.50 pins; the workspace's mcp 2.3 made Gradio fail
  with "'Server' object has no attribute 'call_tool'"): KV bid form, Company B: No-bid, 7 rows as on the page;
  Company C given as JSON: No-bid, rows 1, 3, 4 not met. Two faults found on the way:
  - With gr.File inputs, Gradio's MCP server saved a base64 file into its cache and handed the app a copy:
    the app deleted the copy, the first stayed (until the cache sweep). Now the tool takes text: the app
    decodes or downloads (Gradio's ssrf_protected_download) into its own folder and deletes the folder.
  - Published since 2026-12-12: the Excel file the page writes stayed in /tmp/matrix-* until the Space
    restarted, since Gradio deletes only its own cache copy; the card's "deleted within two hours" was not
    true of that first copy (it is not served to anyone). Now sweep() deletes the app's own folders over an
    hour old, every 30 minutes and at each check. Corrected on the Space with this deployment.
  Not measured: the tool runs the measured code; its handling of documents was tried on one development bid.
* 2026-12-14: the first call to the Space's tool failed: on a Space, Gradio puts the Space's name in front of
  each tool's name (tender_eligibility_checker_check_bid), and try_mcp.py asked for check_bid (the Space's log:
  "Tool 'check_bid' not listed"). On Animesh's computer the name is check_bid, and the call there gave the
  page's 7 rows. Fixed: try_mcp.py takes the tool whose name ends in check_bid; the card and README give both
  names. Gradio's three "show_api becomes api_visibility in Gradio 6" warnings, printed at every start, are
  silenced in build(): the app stays on Gradio 5.50.
* 2026-12-14: redeployed; the Space's tool answered try_mcp.py ("Tools: tender_eligibility_checker_check_bid";
  KV bid form, Company B, no model: No-bid, the page's 7 rows). Its logs: start-up and the MCP server only,
  no warning, and no line for the call.
