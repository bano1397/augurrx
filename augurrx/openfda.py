"""Thin openFDA client with point-in-time query builders.

Point-in-time rule: every FAERS query is restricted to `receivedate <= as_of`.
The API key (if any) is sent but never stored in URLs we log or cite.
"""
from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from datetime import date
from urllib.parse import urlencode

import httpx

from .cache import Cache, MemoryCache

BASE = "https://api.fda.gov"
FAERS_START = "20040101"

# Generic names that openFDA's harmonised field spells differently.
DRUG_ALIASES = {
    "ursodeoxycholate": "ursodiol",
    "ursodeoxycholic acid": "ursodiol",
    "acetaminophen": "acetaminophen",
    "paracetamol": "acetaminophen",
}


class OpenFDAError(RuntimeError):
    pass


@dataclass
class FDAResponse:
    data: dict
    url: str  # public URL without the api key
    raw: str
    cached: bool
    fetched_at: str | None


def normalise_drug(name: str) -> str:
    n = name.strip().lower()
    return DRUG_ALIASES.get(n, n)


def _quote(v: str) -> str:
    return '"' + v.replace('"', "") + '"'


DRUG_FIELDS = {
    "generic": "patient.drug.openfda.generic_name",  # FDA-harmonised generic name (preferred)
    "substance": "patient.drug.activesubstance.activesubstancename",  # reporter's active substance (fallback)
}


def drug_clause(drugs: list[str], field: str = "generic") -> str:
    parts = [f"{DRUG_FIELDS[field]}:{_quote(normalise_drug(d))}" for d in drugs]
    return "(" + " ".join(parts) + ")"


def event_clause(pts: list[str]) -> str:
    """MedDRA preferred terms. Terms with characters the exact field rejects
    (^ or ') fall back to the tokenised phrase field, which we verified behaves
    the same for those terms."""
    parts = []
    for pt in pts:
        p = pt.strip()
        if p.startswith("~") or "^" in p or "'" in p:
            phrase = p.lstrip("~").replace("^", " ").replace("'", " ").lower()
            parts.append(f"patient.reaction.reactionmeddrapt:{_quote(phrase)}")
        else:
            parts.append(f"patient.reaction.reactionmeddrapt.exact:{_quote(p.upper())}")
    return "(" + " ".join(parts) + ")"


def date_clause(as_of: date) -> str:
    return f"receivedate:[{FAERS_START} TO {as_of:%Y%m%d}]"


class OpenFDA:
    def __init__(
        self,
        api_key: str | None = None,
        cache: Cache | None = None,
        timeout: float = 30.0,
        min_interval: float = 0.26,
        offline: bool = False,
    ) -> None:
        self.api_key = api_key if api_key is not None else os.getenv("OPENFDA_API_KEY") or None
        self.cache = cache or MemoryCache()
        self.http = httpx.Client(timeout=timeout, headers={"User-Agent": "AugurRx/0.1 (hackathon research tool)"})
        self.min_interval = min_interval
        self._last = 0.0
        self.offline = offline  # serve only from cache (demo safety)

    def _get(self, path: str, params: dict) -> FDAResponse:
        public_url = f"{BASE}{path}?{urlencode(params)}"
        hit = self.cache.get(public_url)
        if hit is not None:
            return FDAResponse(hit["data"], public_url, hit["raw"], True, hit.get("_fetched_at"))
        if self.offline:
            raise OpenFDAError(f"offline mode and no cached response for {public_url}")

        q = dict(params)
        if self.api_key:
            q["api_key"] = self.api_key
        delay = 0.5
        for attempt in range(4):
            wait = self.min_interval - (time.monotonic() - self._last)
            if wait > 0:
                time.sleep(wait)
            self._last = time.monotonic()
            try:
                r = self.http.get(f"{BASE}{path}", params=q)
            except httpx.HTTPError as e:
                if attempt == 3:
                    raise OpenFDAError(f"network error: {e}") from e
                time.sleep(delay)
                delay *= 2
                continue
            if r.status_code == 404:  # openFDA's "no matches"
                data = {"meta": {"results": {"total": 0}}, "results": []}
                raw = json.dumps(data)
                break
            if r.status_code in (429, 500, 502, 503, 504):
                if attempt == 3:
                    raise OpenFDAError(f"openFDA HTTP {r.status_code}")
                time.sleep(delay)
                delay *= 2
                continue
            if r.status_code != 200:
                raise OpenFDAError(f"openFDA HTTP {r.status_code}: {r.text[:200]}")
            raw = r.text
            data = r.json()
            break
        self.cache.set(public_url, {"data": data, "raw": raw})
        stored = self.cache.get(public_url) or {}
        return FDAResponse(data, public_url, raw, False, stored.get("_fetched_at"))

    # ---- FAERS ----
    def event_total(self, search: str) -> tuple[int, FDAResponse]:
        resp = self._get("/drug/event.json", {"search": search, "limit": 1})
        return int(resp.data.get("meta", {}).get("results", {}).get("total", 0)), resp

    def event_count(self, search: str, field: str, limit: int = 100) -> tuple[list[tuple[str, int]], FDAResponse]:
        limit = min(limit, 1000 if self.api_key else 100)
        resp = self._get("/drug/event.json", {"search": search, "count": field, "limit": limit})
        return [(r["term"], int(r["count"])) for r in resp.data.get("results", [])], resp

    def event_records(self, search: str, limit: int = 20) -> tuple[list[dict], FDAResponse]:
        resp = self._get("/drug/event.json", {"search": search, "limit": min(limit, 100)})
        return resp.data.get("results", []), resp

    # ---- Drugs@FDA ----
    def drugsfda(self, search: str, limit: int = 10) -> tuple[list[dict], FDAResponse]:
        resp = self._get("/drug/drugsfda.json", {"search": search, "limit": limit})
        return resp.data.get("results", []), resp
