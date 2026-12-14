"""
deploy_space.py - publish the web app (app.py) as a Hugging Face Space. Adapted from Understand Your Health
Insurance's deploy_space.py (2026-12-02), which deployed that Space.

    python deploy_space.py --repo YOUR_NAME/tender-eligibility-checker --dry-run
    python deploy_space.py --repo YOUR_NAME/tender-eligibility-checker --private --settings   # first upload
    python deploy_space.py --repo YOUR_NAME/tender-eligibility-checker                        # later uploads

Safety:
  * Only the files in APP_FILES and DATA_FILES are uploaded (a whitelist). .env, documents/ (the real bids and
    everything written from them: D10), the held-out answers and verdicts, tessdata/ and the tests can never
    reach the Space.
  * Every uploaded file is scanned for API keys first; if one is found, nothing is uploaded.
  * --settings sends keys from your local .env to the Space as SECRETS (encrypted, not visible to visitors):
    HF_TOKEN, and GROQ_API_KEY if it is there. OPENAI_API_KEY and GOOGLE_API_KEY are never sent: the public app
    uses free or low-priced models only, and llm.py refuses paid and Gemini models on a Space anyway.
  * The Space card (its README.md) and requirements.txt are generated from THIS Python environment, so the
    Space runs the same Gradio, Python and package versions that passed the tests here.

Uploading needs a Hugging Face token with WRITE access: run `hf auth login` once (or set HF_DEPLOY_TOKEN).
The inference token (HF_TOKEN) is NEVER used for uploading (project 4's deploy_space.py says why).
"""
import argparse
import os
import re
import shutil
import sys
import tempfile
from importlib import metadata

APP_FILES = ["app.py", "answers.py", "bid_facts.py", "catalogue.py", "company_profile.py", "dates.py",
             "fetch_documents.py", "fetch_ocr_data.py", "form_criteria.py", "gem_fields.py", "gem_text.py", "llm.py",
             "llm_criteria.py", "matching.py", "matrix.py", "ocr.py", "pipeline.py", "reader.py", "similarity.py",
             "survey_reading.py", "text_criteria.py"]
DATA_FILES = ["profiles/company_a.json", "profiles/company_b.json", "profiles/company_c.json", "LICENSE"]

# packages the app imports, pinned to the versions tested here (gradio itself comes from the Space's
# sdk_version). NOT pinned: pydantic (gradio's extras limit it; project 2, 2026-11-16).
PACKAGES = ["pymupdf", "numpy", "pillow", "openpyxl", "langchain-core", "langchain-openai", "langchain-groq",
            "python-dotenv"]
UNPINNED = ["pydantic"]
SPACE_EXTRAS = ['gradio[oauth,mcp]=={gradio}', "uvicorn>=0.14.0", "websockets>=10.4", "spaces"]

SECRET_KEYS = ["HF_TOKEN", "GROQ_API_KEY"]
NEVER_SENT = ["OPENAI_API_KEY", "GOOGLE_API_KEY"]
VARIABLES = {                                     # public settings (not secret)
    "USE_HF": "1",
    "HF_MODEL": None,                             # None: copied from your .env if set there
    "HF_FALLBACK_MODEL": None,
    "GROQ_MODEL": None,
    "GROQ_FALLBACK_MODEL": None,
    "PROVIDER_ORDER": "hf,hf_backup,groq,groq_backup",
    "DAILY_HF_CALLS": "150",                      # llm.py: Hugging Face credits are money
    "MAX_OTHER_FILES": "10",                      # app.py
    "MAX_FILE_MB": "20",
    "MAX_PAGES": "150",
    "PYTHONUNBUFFERED": "1",                      # print() reaches the Space's logs at once
}

KEY_PATTERNS = [r"(?<![A-Za-z0-9])hf_[A-Za-z0-9]{30,}", r"(?<![A-Za-z0-9])sk-[A-Za-z0-9_-]{20,}",
                r"(?<![A-Za-z0-9])gsk_[A-Za-z0-9]{20,}", r"(?<![A-Za-z0-9])AIza[0-9A-Za-z_-]{30,}"]
SPACE_HOST = "animeshqkd-tender-eligibility-checker.hf.space"     # the Space's own address (lower case)
SHORT_DESCRIPTION = "Check a GeM services bid's eligibility against your company"   # at most 60 characters
TAGS = ["tender", "procurement", "gem", "india", "eligibility", "compliance", "pdf", "excel", "agent"]


def find_keys(paths: list) -> list:
    """Files that contain something that looks like an API key."""
    bad = []
    for p in paths:
        with open(p, encoding="utf-8", errors="ignore") as f:
            text = f.read()
        if any(re.search(k, text) for k in KEY_PATTERNS):
            bad.append(p)
    return bad


def requirements() -> str:
    lines = []
    for pkg in PACKAGES:
        try:
            lines.append(f"{pkg}=={metadata.version(pkg)}")
        except metadata.PackageNotFoundError:
            lines.append(pkg)
    return "\n".join(lines + UNPINNED) + "\n"


def check_install(req_file: str):
    """None if pip can resolve the Space's install (nothing is installed), else pip's explanation."""
    import subprocess
    import gradio
    cmd = [sys.executable, "-m", "pip", "install", "--dry-run", "--ignore-installed", "--disable-pip-version-check",
           "-r", req_file] + [x.format(gradio=gradio.__version__) for x in SPACE_EXTRAS]
    try:
        out = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=900)
    except (OSError, subprocess.TimeoutExpired) as e:
        return f"could not run pip: {e}"
    if out.returncode == 0:
        return None
    lines = [x for x in (out.stdout or "").splitlines() if x.strip()]
    start = next((i for i, x in enumerate(lines) if x.startswith("ERROR")), max(0, len(lines) - 25))
    return "\n".join(lines[start:start + 30])


def model_ids(env: dict) -> list:
    """The Hub ids of the models the Space uses (without ':provider'): the Space is then listed on their pages."""
    import llm
    out = []
    for k, default in (("HF_MODEL", llm.DEFAULT_HF_MODEL), ("HF_FALLBACK_MODEL", llm.DEFAULT_HF_FALLBACK)):
        m = (env.get(k) or default or "").split(":")[0].strip()
        if m.count("/") == 1 and m not in out:
            out.append(m)
    return out


def readme(title: str, env: dict = None, github: str = "") -> str:
    """The Space card. Every sentence in it must be true of the version being deployed."""
    import gradio
    env = env or {}
    py = f"{sys.version_info.major}.{sys.version_info.minor}"
    yaml_list = lambda key, xs: (f"{key}:\n" + "".join(f"  - {x}\n" for x in xs)) if xs else ""   # noqa: E731
    groq = " (and Groq's free tier if those fail)" if env.get("GROQ_API_KEY") else ""
    return f"""---
title: "{title}"
emoji: 📑
colorFrom: indigo
colorTo: green
sdk: gradio
sdk_version: {gradio.__version__}
python_version: "{py}"
app_file: app.py
pinned: true
license: agpl-3.0
short_description: "{SHORT_DESCRIPTION}"
{yaml_list("tags", TAGS)}{yaml_list("models", model_ids(env))}---

# {title}

*Upload an Indian GeM services bid and a company's profile. The checker lists the bid's eligibility
criteria, checks each against the profile, shows its working and the clause it comes from, and sums up:
No-bid, Bid only after checking, Bid after signing the declarations, or Bid.*

**What it reads.** The GeM bid form (PDF), and optionally the buyer's other documents (ATC, scope of work:
PDF or .docx) and the text of GeM's corrigendum box. The bid form's fields and GeM's standard clauses are
read by code; the buyer's own words are read by a language model, which proposes criteria that code then
filters. Scanned pages are read by OCR (Tesseract).

**How it decides.** Each criterion gets Met, Not met, Unclear or Declare from code, against the profile:
turnover averages and the financial years they cover, years of government work, completed similar work
against the bid's estimated value, offices in the consignee's state, EMD and its exemption, registrations
and licences with their validity, and the declarations. The bid form's relaxations for Micro and Small
Enterprises and startups are applied as the bid grants them. Whether a past project's services are similar
to the bid's is judged by the model (similar, not similar or unclear) and only counted by code; without the
model, such a criterion is Unclear unless it fails even with every project counted. The summary follows from the verdicts by a fixed rule.

**Measured once, on 12 held-out GeM bids** never used to build it (2026-12-12), against answers written
and frozen beforehand: it found 115 of the 176 criteria (65 %); on the criteria found, 269 of 345 verdicts
for three invented companies were right (78 %), and 13 (3.8 %) said Met where the right verdict was not;
29 of the 36 bid summaries were right. The right answers are themselves judgement calls about one time in
nine.{" The README on GitHub (linked below) gives the details and the limits." if github else ""}

**Companies.** Three invented companies are built in; your own profile can be uploaded as a workbook (an
empty one can be downloaded here) or as JSON. Its problems are listed before any check.

**For AI assistants (MCP).** This Space is also an MCP server, at
https://{SPACE_HOST}/gradio_api/mcp/, with one tool, `check_bid` (listed as
`tender_eligibility_checker_check_bid`): the same check as the page, for documents given as https links or
base64 data: URLs. It returns the summary and the rows as JSON and keeps no file.

**Your documents.** Your files are read for the check and deleted at once; the Excel result waits for your
download and is deleted within two hours. Nothing is logged. With the language model, the text of the
buyer's documents is sent to Hugging Face Inference Providers{groq}.

**Limits of this free app:** {VARIABLES['MAX_OTHER_FILES']} other documents per check, {VARIABLES['MAX_FILE_MB']}
MB per file, {VARIABLES['MAX_PAGES']} PDF pages together, and a daily cap on model calls.

**It reads what the tender says; it is not legal advice.** Read every row against the tender before bidding.

Built by Dr. Animesh Sinha Roy.{chr(10) + chr(10) + "**Source code, tests and the measurement:** " + github if github else ""}
"""


def card_yaml(card: str) -> dict:
    """The card's YAML header, parsed as the Hub parses it; ValueError if it is not valid YAML (a title with
    ': ' in it must be quoted: the first upload of 2026-12-12 was refused for that)."""
    import yaml
    if not card.startswith("---\n") or "\n---\n" not in card[4:]:
        raise ValueError("the card has no YAML header between --- lines")
    try:
        meta = yaml.safe_load(card[4:card.index("\n---\n", 4)])
    except yaml.YAMLError as e:
        raise ValueError(f"the card's YAML header is not valid: {e}") from None
    if not isinstance(meta, dict):
        raise ValueError("the card's YAML header is not a mapping")
    return meta


def stage(folder: str, title: str, env: dict = None, github: str = "") -> list:
    missing = [p for p in APP_FILES + DATA_FILES if not os.path.isfile(p)]
    if missing:
        raise SystemExit(f"Missing file(s): {', '.join(missing)}. Run this script in the project folder.")
    for p in APP_FILES + DATA_FILES:
        os.makedirs(os.path.join(folder, os.path.dirname(p)), exist_ok=True)
        shutil.copy(p, os.path.join(folder, p))
    card = readme(title, env, github)
    card_yaml(card)                                   # stop here, before any upload, if the Hub would refuse it
    with open(os.path.join(folder, "README.md"), "w", encoding="utf-8") as f:
        f.write(card)
    with open(os.path.join(folder, "requirements.txt"), "w", encoding="utf-8") as f:
        f.write(requirements())
    return sorted(os.path.relpath(os.path.join(r, n), folder).replace("\\", "/")
                  for r, _, names in os.walk(folder) for n in names)


def local_env() -> dict:
    from dotenv import dotenv_values
    return {k: v for k, v in dotenv_values(".env").items() if v} if os.path.isfile(".env") else {}


def deploy_token():
    """(token, where from): HF_DEPLOY_TOKEN, else the `hf auth login` token; HF_TOKEN is ignored here."""
    if os.getenv("HF_DEPLOY_TOKEN"):
        return os.environ["HF_DEPLOY_TOKEN"], "HF_DEPLOY_TOKEN"
    from huggingface_hub import get_token
    hidden = {k: os.environ.pop(k) for k in ("HF_TOKEN", "HUGGING_FACE_HUB_TOKEN") if k in os.environ}
    try:
        return get_token(), "hf auth login"
    finally:
        os.environ.update(hidden)


NOT_ALLOWED = ("Hugging Face refused the upload (403): the token from {src} cannot write to {repo}.\n"
               "Create a token of type Write (huggingface.co -> Settings -> Access Tokens), run\n"
               "`hf auth login`, choose 'paste a token', paste it at the hidden prompt, and run this again.")


def settings(env: dict) -> tuple:
    """(secrets, variables) for the Space. The secrets never include NEVER_SENT."""
    secrets = {k: env[k] for k in SECRET_KEYS if env.get(k) and k not in NEVER_SENT}
    variables = {k: (v if v is not None else env.get(k)) for k, v in VARIABLES.items()}
    return secrets, {k: v for k, v in variables.items() if v}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", required=True, help="Space id, e.g. YOUR_NAME/tender-eligibility-checker")
    ap.add_argument("--title", default="Bid or No-Bid: Tender Eligibility Checker")
    ap.add_argument("--private", action="store_true", help="create the Space as private (first deploy)")
    ap.add_argument("--settings", action="store_true", help="also set the Space secrets and variables from .env")
    ap.add_argument("--dry-run", action="store_true", help="show what would be uploaded and set; change nothing")
    ap.add_argument("--github", default="", help="URL of the GitHub repository, linked from the Space card")
    ap.add_argument("--no-check", action="store_true", help="skip the pip check of the Space's install")
    a = ap.parse_args(argv)

    folder = tempfile.mkdtemp(prefix="tec_space_")
    try:
        env = local_env()
        files = stage(folder, a.title, env, a.github)
        bad = find_keys([os.path.join(folder, f) for f in files])
        if bad:
            raise SystemExit("STOP: these files contain something that looks like an API key; nothing was "
                             f"uploaded: {', '.join(os.path.relpath(b, folder) for b in bad)}")
        print(f"Files for {a.repo} ({len(files)}):")
        for f in files:
            print("  ", f)
        print("\nrequirements.txt:\n" + "".join("   " + x + "\n" for x in requirements().splitlines()))
        if not a.no_check:
            print("Checking that the Space can install these packages (pip resolves them, installs nothing; "
                  "1-3 min) ...")
            problem = check_install(os.path.join(folder, "requirements.txt"))
            if problem:
                raise SystemExit("STOP: the Space's build would fail; nothing was uploaded. pip says:\n" + problem)
            print("   OK: the Space's install resolves.\n")
        print("Space card (README.md) header:")
        with open(os.path.join(folder, "README.md"), encoding="utf-8") as f:
            print("".join("   " + x for x in f.read().split("\n---\n")[0].splitlines(True)) + "\n")
        secrets, variables = settings(env)
        if a.settings:
            print("Space secrets (values hidden):", ", ".join(secrets) or "none found in .env")
            print("Space variables:", ", ".join(f"{k}={v}" for k, v in variables.items()))
            for k in NEVER_SENT:
                if k in env:
                    print(f"{k} is NOT sent.")
        if a.dry_run:
            print("\nDry run: nothing was uploaded.")
            return 0

        from huggingface_hub import HfApi
        from huggingface_hub.errors import HfHubHTTPError
        token, src = deploy_token()
        if not token:
            raise SystemExit("No Hugging Face login found; nothing was uploaded. Run `hf auth login` "
                             "with a Write token (choose 'paste a token').")
        api = HfApi(token=token)
        me = api.whoami()
        role = me.get("auth", {}).get("accessToken", {}).get("role")
        print(f"Uploading as {me.get('name')} (token from {src}" + (f", type: {role})." if role else ")."))
        owner = a.repo.split("/")[0]
        if me.get("name") != owner and owner not in [o.get("name") for o in me.get("orgs", [])]:
            raise SystemExit(f"STOP: you are logged in as {me.get('name')}, but the Space belongs to {owner}; "
                             "nothing was uploaded.")
        try:
            api.create_repo(a.repo, repo_type="space", space_sdk="gradio", private=a.private, exist_ok=True)
            api.upload_folder(folder_path=folder, repo_id=a.repo, repo_type="space",
                              commit_message="Deploy Bid or No-Bid: Tender Eligibility Checker",
                              delete_patterns=["*.py", "*.json"])   # files removed from the whitelist go too
            if a.settings:
                for k, v in secrets.items():
                    api.add_space_secret(a.repo, k, v)
                for k, v in variables.items():
                    api.add_space_variable(a.repo, k, v)
        except HfHubHTTPError as e:
            if getattr(e.response, "status_code", None) == 403:
                raise SystemExit(NOT_ALLOWED.format(src=src, repo=a.repo)) from None
            raise
        print(f"\nDone: https://huggingface.co/spaces/{a.repo} (it builds for a few minutes).")
        return 0
    finally:
        shutil.rmtree(folder, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
