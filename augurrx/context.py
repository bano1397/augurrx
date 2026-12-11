"""Run context shared by the deterministic tools and the agents."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import date

from .cache import Cache, FileCache, MemoryCache
from .ledger import Ledger
from .literature import PubMed
from .openfda import OpenFDA


def default_cache() -> Cache:
    root = os.getenv("AUGURRX_CACHE_DIR")
    if root:
        return FileCache(root)
    if os.getenv("VERCEL"):
        from .db import DBCache  # Postgres-backed cache in production

        return DBCache()
    return FileCache(os.path.join(os.path.dirname(__file__), "..", "data", "cache"))


@dataclass
class RunContext:
    run_id: str
    drugs: list[str]
    as_of: date
    ledger: Ledger
    fda: OpenFDA
    pubmed: PubMed
    blinded: bool = False
    tool_calls: list[dict] = field(default_factory=list)

    @classmethod
    def create(cls, run_id: str, drugs: list[str], as_of: date, cache: Cache | None = None, blinded: bool = False,
               ledger: Ledger | None = None) -> "RunContext":
        cache = cache or default_cache()
        return cls(
            run_id=run_id,
            drugs=[d.strip().lower() for d in drugs],
            as_of=as_of,
            ledger=ledger or Ledger(run_id),
            fda=OpenFDA(cache=cache),
            pubmed=PubMed(cache=cache),
            blinded=blinded,
        )


__all__ = ["RunContext", "MemoryCache"]
