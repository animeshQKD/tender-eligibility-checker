r"""
try_mcp.py - call the check_bid tool of the app's MCP server, as an AI assistant would, and print the summary
and the verdicts (no text of the tender).

    python try_mcp.py --bid documents\GEM-2026-B-8352250\GeM-Bidding-10256405.pdf --company B
    python try_mcp.py --url https://animeshqkd-tender-eligibility-checker.hf.space/gradio_api/mcp/ \
        --bid ... --docs ATC.pdf ... --company own --profile profiles\company_c.json --model

--url defaults to the app on this computer (python app.py). The documents are sent as base64 data: URLs. It
refuses the held-out bids (DECISIONS.md, D11). Needs the mcp package (pip install "gradio[mcp]>=5,<6").
"""
import argparse
import asyncio
import base64
import json
import os
import sys

MIME = {".pdf": "application/pdf", ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document"}


def data_url(path: str) -> str:
    with open(path, "rb") as f:
        return f"data:{MIME[os.path.splitext(path)[1].lower()]};base64," + base64.b64encode(f.read()).decode()


def held_out(path: str, root: str = "documents") -> bool:
    import pipeline
    folder = os.path.basename(os.path.dirname(os.path.abspath(path)))
    return folder.startswith("GEM-") and pipeline._held_out(folder.replace("-", "/"), root)


def tool_name(tools: list) -> str:
    """The tool's name: check_bid on a computer; on a Space, Gradio puts the Space's name in front of it
    (tender_eligibility_checker_check_bid: found on the first call to the Space, 2026-12-14)."""
    return next((t for t in tools if t == "check_bid" or t.endswith("_check_bid")), "")


async def call(url: str, arguments: dict) -> dict:
    from mcp import ClientSession
    from mcp.client.streamable_http import streamablehttp_client
    async with streamablehttp_client(url, timeout=60, sse_read_timeout=900) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = [t.name for t in (await session.list_tools()).tools]
            print("Tools:", ", ".join(tools))
            name = tool_name(tools)
            if not name:
                raise SystemExit("No check_bid tool at this address.")
            result = await session.call_tool(name, arguments)
            text = "".join(getattr(c, "text", "") for c in result.content)
            return json.loads(text)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", default="http://127.0.0.1:7860/gradio_api/mcp/")
    ap.add_argument("--bid", required=True)
    ap.add_argument("--docs", nargs="*", default=[])
    ap.add_argument("--company", default="A", choices=["A", "B", "C", "own"])
    ap.add_argument("--profile", default="")
    ap.add_argument("--corrigendum", default="")
    ap.add_argument("--model", action="store_true", help="read the buyer's own words with the language model")
    a = ap.parse_args(argv)
    if any(held_out(p) for p in [a.bid] + a.docs):
        print("Refused: a held-out bid (DECISIONS.md, D11).")
        return 1
    profile = open(a.profile, encoding="utf-8").read() if a.company == "own" else ""
    out = asyncio.run(call(a.url, {"bid_form": data_url(a.bid), "other_documents": " ".join(map(data_url, a.docs)),
                                   "corrigendum": a.corrigendum, "company": a.company, "profile_json": profile,
                                   "use_model": a.model}))
    print(out["summary"])
    for r in out["rows"]:
        print(f"  {r['No.']:>3}  {r['Verdict']:<8} {r['Criterion']}")
    for n in out["notes"]:
        print("  note:", n)
    return 0


if __name__ == "__main__":
    sys.exit(main())
