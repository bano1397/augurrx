"""Demo: a separate Claude agent DISCOVERS AugurRx through the Wellknown agent index, then USES it over MCP.

  uv run python scripts/wellknown_discovery_demo.py

Phase 1 - Claude is connected only to Wellknown's MCP server and asked to find a tool for point-in-time drug-safety
          statistics. It searches the index, checks the candidate's observed liveness and ownership with Wellknown's
          check_status before trusting it, and returns the MCP endpoint it found.
Phase 2 - That discovered endpoint (not hard-coded) is handed to Claude as a new MCP server, restricted to AugurRx's
          free data tools, and Claude answers a pharmacovigilance question with it.
Uses the Claude API MCP connector (beta mcp-client-2025-11-20). Costs a few cents.
"""
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for line in (ROOT / ".env").read_text().splitlines() if (ROOT / ".env").exists() else []:
    if "=" in line and not line.startswith("#") and line.split("=", 1)[1].strip():
        os.environ.setdefault(line.split("=", 1)[0].strip(), line.split("=", 1)[1].strip())

import anthropic  # noqa: E402

MODEL = "claude-opus-5-5"
BETA = "mcp-client-2025-11-20"
client = anthropic.Anthropic()


def show(resp, label: str) -> str:
    text = []
    for b in resp.content:
        if b.type == "mcp_tool_use":
            print(f"  [{label}] calls {b.server_name}.{b.name}({json.dumps(b.input)[:160]})")
        elif b.type == "mcp_tool_result":
            body = "".join(getattr(c, "text", "") for c in (b.content or []))
            print(f"  [{label}] <- result {body[:220].replace(chr(10), ' ')}{'...' if len(body) > 220 else ''}")
        elif b.type == "text":
            text.append(b.text)
    return "\n".join(text)


print("PHASE 1 - discover a tool through Wellknown (https://wellknown.network/mcp)")
r1 = client.beta.messages.create(
    model=MODEL, max_tokens=4000, betas=[BETA],
    mcp_servers=[{"type": "url", "url": "https://wellknown.network/mcp", "name": "wellknown"}],
    tools=[{"type": "mcp_toolset", "mcp_server_name": "wellknown"}],
    output_config={"effort": "low"},
    messages=[{"role": "user", "content": (
        "I need an MCP server that computes FDA adverse-event (FAERS) disproportionality statistics restricted to a "
        "past 'as of' date, for drug-safety signal validation. Search the Wellknown index, pick the best match, then "
        "call check_status on it and only accept it if Wellknown observed it live and its owner is verified. Reply "
        "with one line 'TRUST: <observed status, verified yes/no, success rate>' and its MCP endpoint URL on a line "
        "starting with 'ENDPOINT: '.")}],
)
answer = show(r1, "discovery")
m = re.search(r"ENDPOINT:\s*(https://\S+)", answer)
if not m:
    sys.exit("No endpoint found:\n" + answer)
endpoint = m.group(1).rstrip(".,)`")
t = re.search(r"TRUST:\s*(.+)", answer)
print(f"\n  Trust evidence from Wellknown: {t.group(1).strip() if t else '(not stated)'}")
print(f"  Discovered endpoint: {endpoint}\n")

print("PHASE 2 - use the discovered server (free data tools only)")
r2 = client.beta.messages.create(
    model=MODEL, max_tokens=4000, betas=[BETA],
    mcp_servers=[{"type": "url", "url": endpoint, "name": "discovered"}],
    tools=[{"type": "mcp_toolset", "mcp_server_name": "discovered",
            "default_config": {"enabled": False},
            "configs": {"disproportionality": {"enabled": True}, "label_as_of": {"enabled": True}}}],
    output_config={"effort": "low"},
    messages=[{"role": "user", "content": (
        "As of 2024-09-30, was there a statistical signal for semaglutide and optic ischaemic neuropathy in FAERS, "
        "and did the US label in force on that date mention it? Use the tools and answer in three sentences with the numbers.")}],
)
print("\n" + show(r2, "augurrx"))
cost = sum((r.usage.input_tokens * 4 + r.usage.output_tokens * 20) / 1e6 for r in (r1, r2))
print(f"\n(approx. model cost ${cost:.3f})")
