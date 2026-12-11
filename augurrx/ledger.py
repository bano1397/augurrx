"""Append-only, hash-chained evidence ledger.

Every tool call that produces evidence is recorded here. Reports may only cite
evidence ids that exist in the ledger, and the chain lets anyone verify that
nothing was altered after the fact.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _canonical(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), default=str)


@dataclass
class Evidence:
    id: str
    tool: str
    request: dict
    summary: dict  # the structured values agents and reports may cite
    source_url: str
    as_of: str | None  # ISO date the evidence was restricted to
    evidence_date: str | None  # date of the underlying fact (e.g. label/paper date), if any
    response_sha256: str
    fetched_at: str
    cached: bool = False
    prev_hash: str = ""
    hash: str = ""

    def body_for_hash(self) -> str:
        d = asdict(self)
        d.pop("hash")
        return _canonical(d)


@dataclass
class Ledger:
    run_id: str
    items: list[Evidence] = field(default_factory=list)

    def add(
        self,
        tool: str,
        request: dict,
        summary: dict,
        source_url: str,
        raw_response: str,
        as_of: str | None = None,
        evidence_date: str | None = None,
        cached: bool = False,
    ) -> Evidence:
        prev = self.items[-1].hash if self.items else ""
        ev = Evidence(
            id=f"E{len(self.items) + 1}",
            tool=tool,
            request=request,
            summary=summary,
            source_url=source_url,
            as_of=as_of,
            evidence_date=evidence_date,
            response_sha256=sha256_text(raw_response),
            fetched_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
            cached=cached,
            prev_hash=prev,
        )
        ev.hash = sha256_text(ev.body_for_hash())
        self.items.append(ev)
        return ev

    def get(self, evidence_id: str) -> Evidence | None:
        return next((e for e in self.items if e.id == evidence_id), None)

    def verify(self) -> bool:
        prev = ""
        for e in self.items:
            if e.prev_hash != prev or e.hash != sha256_text(e.body_for_hash()):
                return False
            prev = e.hash
        return True

    def to_list(self) -> list[dict]:
        return [asdict(e) for e in self.items]

    @classmethod
    def from_list(cls, run_id: str, rows: list[dict]) -> "Ledger":
        return cls(run_id=run_id, items=[Evidence(**r) for r in rows])
