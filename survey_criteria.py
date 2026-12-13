r"""
survey_criteria.py - the criteria code reads from the development bids' bid forms (form_criteria.py and
text_criteria.py), one
line per criterion, for checking by eye (DECISIONS.md, D9: every change compared across all documents).
Development bids only, as survey_reading.py: a held-out folder is refused (D7).

    python survey_criteria.py --out survey_criteria.txt
    python survey_criteria.py --model --out survey_model.txt     also the buyer's own words, read by the model
                                                                 (llm_criteria.py; needs .env; costs a little)
    ... --rows documents\rows_development.json                  also every row, for score.py
"""
import os
import sys

import pymupdf

import catalogue
import fetch_documents
import form_criteria
import gem_fields
import gem_text
import survey_reading
import text_criteria

FILES_VERSION = "2026-12-08d"


def buyer_sources(root, folder, bid_form_name, gem_passages, ocr) -> tuple:
    """(sources, notes) for a bid folder: pipeline.buyer_sources on its files (corrigendum.txt left out)."""
    import pipeline
    folder_path = os.path.join(root, folder)
    paths = [os.path.join(folder_path, f) for f in os.listdir(folder_path) if f != bid_form_name]
    return pipeline.buyer_sources(bid_form_name, gem_passages, paths, ocr,
                                  skip={survey_reading.sha(os.path.join(folder_path, bid_form_name))})


def bid_lines(root, folder, model=None, ocr=False, keep=None) -> list:
    bid = catalogue.bid_number_of(folder)
    name = fetch_documents.has_bid_pdf(os.path.join(root, folder), bid)
    if not name:
        return [f"{bid}: no bid form PDF in its folder"]
    doc = pymupdf.open(os.path.join(root, folder, name))
    r = gem_fields.read_gem_fields(doc)
    rows = form_criteria.criteria_from_fields(r["bid_number"], r["fields"], name)
    gem_passages = gem_text.read_gem_text(doc)["passages"]
    rows = text_criteria.add_standard_clauses(rows, gem_passages, name, r["bid_number"],
                                              [pg.get_text() for pg in doc])
    extra = []
    if model is not None:
        import llm_criteria
        sources, notes = buyer_sources(root, folder, name, gem_passages, ocr)
        rows, rep = llm_criteria.extract(sources, model, rows, r["bid_number"])
        dropped = ", ".join(f"{n} {why}" for why, n in rep["dropped"].items()) or "none"
        extra = [f"  model: {rep['passages']} passages, {rep['candidates']} sent in {rep['calls']} calls "
                 f"({rep['cut off']} replies cut off, {rep['not JSON']} not JSON, {rep['split']} batches split); "
                 f"{rep['proposed']} proposed, {rep['kept']} kept; dropped: {dropped}"] + [f"  {n}" for n in notes]
    if keep is not None:
        keep[bid] = rows
    out = [f"{bid} ({name}): {len(rows)} {'criterion' if len(rows) == 1 else 'criteria'} from the bid form's "
           f"fields and GeM's standard clauses" + (" and the model" if model is not None else "")] + extra
    for x in rows:
        where = ", ".join(w for w in (x["Clause or field"] if x["File"] == name else x["File"],
                                      x["Clause or field"] if x["File"] != name else "",
                                      f"p{x['Page']}" if x["Page"] else "") if w)
        out.append(f"  {x['No.']}. {x['Kind']} | {x['Requirement as written']} | {where} | {x['How decided']} | "
                   f"threshold "
                   f"{x['Threshold'] or '-'} {x['Unit']} {x['Period']} | MSE {x['Relaxed for MSE']} | startup "
                   f"{x['Relaxed for startup']} | documents {x['Documents asked'] or '-'}"
                   + (f" | {x['Notes']}" if x['Notes'] else ""))
    return out


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    out_path, root = None, "documents"
    rows_path = None
    for flag in ("--out", "--root", "--rows"):
        if flag in args:
            i = args.index(flag)
            if i + 1 >= len(args):
                print(f"{flag} needs a value.")
                return 2
            if flag == "--out":
                out_path = args[i + 1]
            elif flag == "--rows":
                rows_path = args[i + 1]
            else:
                root = args[i + 1]
            del args[i:i + 2]
    use_model = "--model" in args
    args = [a for a in args if a != "--model"]
    if not os.path.isfile(os.path.join(root, "sets.json")):
        print(f"No {os.path.join(root, 'sets.json')}: run python split_sets.py first.")
        return 1
    dev, held = survey_reading.development_folders(root)
    wanted = [a.replace("/", "-") for a in args] or dev
    refused = [f for f in wanted if f in held]
    if refused:
        print(f"Held out, not read: {', '.join(refused)}")
        return 3
    model, ocr = None, False
    if use_model:
        import llm
        import ocr as ocr_module
        import llm_criteria
        model, ocr = llm.text_llm(max_tokens=llm_criteria.MAX_TOKENS), ocr_module.available()
    lines, keep = [], {}
    for i, folder in enumerate(wanted, 1):
        print(f"[{i}/{len(wanted)}] {folder}", flush=True)
        lines += bid_lines(root, folder, model, ocr, keep)
    if rows_path:
        import json
        with open(rows_path, "w", encoding="utf-8") as f:
            json.dump({"model": use_model, "rows": keep}, f, ensure_ascii=False, indent=1)
        print(f"Wrote {rows_path}")
    if use_model:
        u = llm.USAGE
        lines.append(f"model calls by provider: {u['by_provider']}; tokens in {u['input_tokens']:,}, "
                     f"out {u['output_tokens']:,}")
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
