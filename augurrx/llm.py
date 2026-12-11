"""Claude agent loop: custom tools (manual loop), strict schemas, structured final output.

Model: Claude Opus 5.5 with adaptive thinking (always on for this model) and an explicit
effort level. Server-side refusal fallbacks are enabled ("default" routing).
"""
from __future__ import annotations

import json
import os
import re
import time
from dataclasses import dataclass, field
from typing import Callable

import anthropic

MODEL = os.getenv("AUGURRX_MODEL", "claude-opus-5-5")
PRICE_IN, PRICE_OUT, PRICE_CACHE_READ = 4.00, 20.00, 0.20  # USD per 1M tokens (Opus 5.5)
FALLBACK_BETA = "server-side-fallback-2026-07-01"

_client: anthropic.Anthropic | None = None


def client() -> anthropic.Anthropic:
    global _client
    if _client is None:
        _client = anthropic.Anthropic(timeout=110.0, max_retries=1)  # a step must end well before Vercel's 300 s
    return _client


class AgentError(RuntimeError):
    pass


@dataclass
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0
    calls: int = 0
    seconds: float = 0.0

    def add(self, u) -> None:
        self.calls += 1
        self.input_tokens += getattr(u, "input_tokens", 0) or 0
        self.output_tokens += getattr(u, "output_tokens", 0) or 0
        self.cache_read_tokens += getattr(u, "cache_read_input_tokens", 0) or 0
        self.cache_write_tokens += getattr(u, "cache_creation_input_tokens", 0) or 0

    @property
    def cost_usd(self) -> float:
        return round(
            (self.input_tokens + 1.25 * self.cache_write_tokens) * PRICE_IN / 1e6
            + self.cache_read_tokens * PRICE_CACHE_READ / 1e6
            + self.output_tokens * PRICE_OUT / 1e6,
            4,
        )

    def to_dict(self) -> dict:
        return {**self.__dict__, "cost_usd": self.cost_usd, "model": MODEL}


@dataclass
class AgentResult:
    output: dict
    usage: Usage
    tool_calls: list[dict] = field(default_factory=list)
    model: str = MODEL


TOOL_TIME_BUDGET_S = 160


def run_agent(
    *,
    name: str,
    system: str,
    user: str,
    schema: dict,
    tools: list[dict] | None = None,
    tool_handler: Callable[[str, dict], str] | None = None,
    effort: str = "medium",
    max_tool_rounds: int = 8,
    on_event: Callable[[dict], None] | None = None,
) -> AgentResult:
    """Run one agent to completion and return its schema-validated JSON output."""
    emit = on_event or (lambda e: None)
    messages: list = [{"role": "user", "content": user}]
    usage = Usage()
    calls: list[dict] = []
    t0 = time.monotonic()
    rounds = 0
    final_nudge_sent = False
    while True:
        kwargs = dict(
            model=MODEL,
            max_tokens=16000,
            system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
            messages=messages,
            output_config={"effort": effort, "format": {"type": "json_schema", "schema": schema}},
            betas=[FALLBACK_BETA],
            fallbacks="default",
        )
        if tools:
            kwargs["tools"] = tools
            # Finish within one serverless request (Vercel maxDuration 300 s; one call may take ~110 s).
            if rounds >= max_tool_rounds or time.monotonic() - t0 > TOOL_TIME_BUDGET_S:
                kwargs["tool_choice"] = {"type": "none"}
        try:
            resp = client().beta.messages.create(**kwargs)
        except anthropic.APIStatusError as e:
            raise AgentError(f"{name}: Claude API error {e.status_code}: {e.message}") from e
        except anthropic.APIConnectionError as e:
            raise AgentError(f"{name}: network error reaching Claude") from e
        usage.add(resp.usage)

        if resp.stop_reason == "refusal":
            raise AgentError(f"{name}: model declined ({getattr(resp.stop_details, 'category', None)})")
        if resp.stop_reason == "max_tokens":
            raise AgentError(f"{name}: output hit max_tokens")

        messages.append({"role": "assistant", "content": resp.content})
        tool_uses = [b for b in resp.content if b.type == "tool_use"]
        if resp.stop_reason == "tool_use" and tool_uses and tool_handler:
            rounds += 1
            results = []
            for tu in tool_uses:
                emit({"type": "tool_call", "agent": name, "tool": tu.name, "args": tu.input})
                try:
                    out = tool_handler(tu.name, tu.input)
                    results.append({"type": "tool_result", "tool_use_id": tu.id, "content": out})
                    m = re.match(r'\{"evidence_id": "(E\d+)"', out)
                    ev_id = m.group(1) if m else None
                    calls.append({"tool": tu.name, "args": tu.input, "evidence_id": ev_id})
                    emit({"type": "tool_result", "agent": name, "tool": tu.name, "evidence_id": ev_id})
                except Exception as e:  # tool failure is reported to the model, never hidden
                    results.append({"type": "tool_result", "tool_use_id": tu.id, "is_error": True,
                                    "content": f"Tool failed: {type(e).__name__}: {str(e)[:300]}"})
                    calls.append({"tool": tu.name, "args": tu.input, "error": str(e)[:300]})
                    emit({"type": "tool_error", "agent": name, "tool": tu.name, "error": str(e)[:200]})
            messages.append({"role": "user", "content": results})
            continue

        text = "".join(b.text for b in resp.content if b.type == "text").strip()
        if not text:
            if final_nudge_sent:
                raise AgentError(f"{name}: no final answer")
            final_nudge_sent = True
            messages.append({"role": "user", "content": "Give your final answer now as JSON matching the schema."})
            continue
        try:
            data = json.loads(text)
        except json.JSONDecodeError as e:
            raise AgentError(f"{name}: final output was not valid JSON") from e
        usage.seconds = round(time.monotonic() - t0, 1)
        emit({"type": "agent_done", "agent": name, "usage": usage.to_dict()})
        return AgentResult(output=data, usage=usage, tool_calls=calls, model=getattr(resp, "model", MODEL))
