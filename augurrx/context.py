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
    pts: list[str] = field(default_factory=list)  # event terms of the current candidate (for blinding)
    _mask_terms: list[str] | None = None

    # ---- blinded mode: hide drug, brand and event names from the AI ----
    def mask_terms(self) -> list[str]:
        if self._mask_terms is None:
            from .labels import label_history

            terms = set(self.drugs)
            try:
                for h in label_history(self.fda, self.drugs[0]):
                    terms.update(b for b in h["brands"] if b)
            except Exception:
                pass
            terms.update(self.pts)
            self._mask_terms = sorted({t for t in terms if t and len(t) > 2}, key=len, reverse=True)
        return self._mask_terms

    def mask(self, text: str) -> str:
        if not self.blinded:
            return text
        import re

        drugs_l = {d.lower() for d in self.drugs}
        for t in self.mask_terms():
            tok = "DRUG_A" if (t.lower() in drugs_l or t.upper() == t and t.lower() not in {p.lower() for p in self.pts}) else "EVENT_X"
            if t.lower() in {p.lower() for p in self.pts}:
                tok = "EVENT_X"
            text = re.sub(re.escape(t), tok, text, flags=re.I)
        return text

    def unmask_args(self, args: dict) -> dict:
        if not self.blinded:
            return args
        out = dict(args)
        if "pts" in out:
            pts = [p for p in out["pts"] if isinstance(p, str)]
            out["pts"] = self.pts if any("EVENT_X" in p.upper() for p in pts) or not pts else pts
        if "terms" in out:
            terms = [t for t in out["terms"] if isinstance(t, str) and "EVENT_X" not in t.upper() and "DRUG_A" not in t.upper()]
            out["terms"] = list(dict.fromkeys(self.pts + terms))
        return out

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
