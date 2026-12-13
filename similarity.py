"""
similarity.py - whether each of a company's past projects provided services SIMILAR to a tender's: the one
part of the experience and similar-work criteria that code cannot decide (DECISIONS.md, Phase 3).

The model sees the tender's service (the bid form's item category, as GeM prints it) and each project's
description, numbered; never the client's name, the value or the dates, which code checks. It answers
"similar", "not similar" or "unclear", with a reason of a few words, for each project. A project it gives no
answer for, or an answer outside the three, is "unclear": code never guesses a judgement.
"""
import json
import re

FILES_VERSION = "2026-12-09d"
JUDGEMENTS = ("similar", "not similar", "unclear")
SYSTEM = """You compare the services an Indian government tender (GeM) buys with the services a company provided in
its past projects. First see what work and which roles the tender's service names (GeM's category, such as
"Security Manpower Service", "Manpower Outsourcing Services - Unskilled", "Facility Management Service", "Annual
Maintenance Service", "Hiring of Consultants", and the posts after it). Then judge each project's KIND of work:
- "similar": the project supplied the same kind of service or the same roles: security guards for a security
  service; sweepers, cleaners or housekeeping staff for unskilled manpower or housekeeping; office staff such as
  data entry operators or office assistants for office manpower; IT facility management for IT facility management;
- "not similar": clearly another kind of work, with no role in common (IT network maintenance for security guards;
  security guards for a feasibility study; any manpower for the repair of a machine);
- "unclear": the kinds overlap only in part, or the description is broad ("facility management", "manpower") or
  too short to tell whether it included the tender's roles.
When in doubt between "similar" and "not similar", answer "unclear": a wrong "not similar" can make a company drop a
tender it could bid for. Do not judge the value, the dates or the client: they are checked elsewhere.
Judge each project on its own description against the tender's roles, never against the other projects: the same
description must get the same judgement whatever else the company did.
Answer with JSON only: {"tender_roles": ["the work and roles the tender's service names"], "projects": [{"n": 1,
"judgement": "similar", "reason": "a few words"}, ...]}: first the tender's roles, then one object per project, in
the order given."""


def prompt(service, descriptions) -> str:
    lines = [f"The tender's service: {service}", "", "The company's past projects:"]
    lines += [f"{i}. {d}" for i, d in enumerate(descriptions, 1)]
    return "\n".join(lines)


def roles(content) -> list:
    """The tender's roles as the model listed them (shown with its judgements), or []."""
    m = re.search(r"\{.*\}", content or "", re.S)
    try:
        got = json.loads(m.group(0)).get("tender_roles", []) if m else []
    except (json.JSONDecodeError, AttributeError):
        return []
    if isinstance(got, str):                     # one role, or several in one string
        got = [got] if got.strip() else []
    return [str(r) for r in got][:12] if isinstance(got, list) else []


def parse(content, count) -> list:
    """[(judgement, reason)] for projects 1..count; "unclear" where the reply gives none."""
    out = [("unclear", "the model gave no judgement for this project")] * count
    m = re.search(r"\{.*\}", content or "", re.S)
    try:
        items = json.loads(m.group(0)).get("projects", []) if m else []
    except (json.JSONDecodeError, AttributeError):
        items = []
    for it in items if isinstance(items, list) else []:
        try:
            n = int(it.get("n"))
        except (TypeError, ValueError, AttributeError):
            continue
        j = str(it.get("judgement", "")).strip().lower()
        if 1 <= n <= count and j in JUDGEMENTS:
            out[n - 1] = (j, str(it.get("reason", "")).strip()[:200])
    return out


def judge(service, projects, model) -> dict:
    """{project index in the profile: (judgement, reason)}, and "tender_roles": the roles the model read in the
    tender's service; model: an object with .invoke(messages) (llm.py)."""
    if not projects:
        return {}
    from langchain_core.messages import HumanMessage, SystemMessage
    descriptions = list(dict.fromkeys(p["Description"] for p in projects))     # each description judged once
    try:
        reply = model.invoke([SystemMessage(SYSTEM), HumanMessage(prompt(service, descriptions))])
        content = getattr(reply, "content", reply)
    except Exception as e:                                 # no provider answered: every project unclear
        return {i: ("unclear", f"the model could not be reached ({type(e).__name__})") for i in range(len(projects))}
    by_description = dict(zip(descriptions, parse(content, len(descriptions))))
    judged = {i: by_description[p["Description"]] for i, p in enumerate(projects)}
    judged["tender_roles"] = roles(content)
    return judged
