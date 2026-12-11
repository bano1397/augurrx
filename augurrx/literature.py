"""Point-in-time PubMed search via NCBI E-utilities.

A paper counts as available on its *earliest* known date (Entrez date / online
date / issue date). Anything later than as_of is dropped here and again by the
grounding checker (temporal firewall).
"""
from __future__ import annotations

import json
import os
import re
import time
from datetime import date, datetime
from urllib.parse import urlencode

import httpx

from .cache import Cache, MemoryCache
from .ledger import Evidence, Ledger

EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
_MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


def parse_pubmed_date(s: str | None, latest: bool = False) -> date | None:
    """'2024 Aug 1', '2024 Jul 30', '2024 Dec', '2024/07/03 00:00', '2024' -> date.
    A year-only or month-only date gives the earliest plausible day, or with latest=True the last one
    (used by the temporal firewall so '2024' never passes as 1 Jan 2024)."""
    if not s:
        return None
    s = s.strip()
    m = re.match(r"(\d{4})/(\d{2})/(\d{2})", s)
    if m:
        return date(int(m[1]), int(m[2]), int(m[3]))
    m = re.match(r"(\d{4})(?:\s+([A-Za-z]{3}))?(?:\s+(\d{1,2}))?", s)
    if not m:
        return None
    y = int(m[1])
    if latest and not m[2]:
        return date(y, 12, 31)
    mo = _MONTHS.get((m[2] or "jan").lower()[:3], 1)
    if latest and not m[3]:
        import calendar

        return date(y, mo, calendar.monthrange(y, mo)[1])
    d = int(m[3]) if m[3] else 1
    try:
        return date(y, mo, d)
    except ValueError:
        return date(y, mo, 1)


class PubMed:
    def __init__(self, cache: Cache | None = None, api_key: str | None = None) -> None:
        self.cache = cache or MemoryCache()
        self.api_key = api_key if api_key is not None else os.getenv("NCBI_API_KEY") or None
        self.http = httpx.Client(timeout=30, headers={"User-Agent": "AugurRx/0.1"})
        self._last = 0.0

    def _get(self, endpoint: str, params: dict) -> tuple[dict, str, str, bool]:
        public = f"{EUTILS}/{endpoint}?{urlencode(params)}"
        hit = self.cache.get(public)
        if hit is not None:
            return hit["data"], public, hit["raw"], True
        q = dict(params)
        if self.api_key:
            q["api_key"] = self.api_key
        gap = 0.12 if self.api_key else 0.36  # NCBI: 10/s with key, 3/s without
        for attempt in range(4):
            wait = gap - (time.monotonic() - self._last)
            if wait > 0:
                time.sleep(wait)
            self._last = time.monotonic()
            r = self.http.get(f"{EUTILS}/{endpoint}", params=q)
            if r.status_code == 429 or r.status_code >= 500:
                time.sleep(0.5 * 2**attempt)
                continue
            if r.status_code != 200:
                raise RuntimeError(f"PubMed HTTP {r.status_code}")  # no URL: it may contain the API key
            data, raw = r.json(), r.text
            self.cache.set(public, {"data": data, "raw": raw})
            return data, public, raw, False
        raise RuntimeError("PubMed unavailable")

    def search_as_of(self, query: str, as_of: date, max_results: int = 10) -> tuple[list[dict], str, str, bool]:
        es, url, raw1, c1 = self._get("esearch.fcgi", {
            "db": "pubmed", "term": query, "retmode": "json", "retmax": 50,
            "datetype": "edat", "mindate": "1900/01/01", "maxdate": as_of.strftime("%Y/%m/%d"), "sort": "relevance",
        })
        ids = es.get("esearchresult", {}).get("idlist", [])
        total = int(es.get("esearchresult", {}).get("count", 0))
        if not ids:
            return [], url, raw1, c1
        sm, _, raw2, c2 = self._get("esummary.fcgi", {"db": "pubmed", "id": ",".join(ids[:50]), "retmode": "json"})
        res = sm.get("result", {})
        papers = []
        for pmid in res.get("uids", []):
            x = res[pmid]
            dates = [parse_pubmed_date(x.get(k)) for k in ("epubdate", "pubdate", "sortpubdate")]
            dates = [d for d in dates if d]
            earliest = min(dates) if dates else None
            # Temporal firewall: a partial date ("2024", "2024 Dec") counts as its LAST possible day.
            latest_ok = [parse_pubmed_date(x.get(k), latest=True) for k in ("epubdate", "pubdate", "sortpubdate")]
            latest_ok = [d for d in latest_ok if d]
            if (earliest and earliest > as_of) or (latest_ok and min(latest_ok) > as_of):
                continue
            papers.append({
                "pmid": pmid,
                "title": x.get("title", "")[:300],
                "journal": x.get("source"),
                "pubdate": x.get("pubdate"),
                "epubdate": x.get("epubdate"),
                "available_from": earliest.isoformat() if earliest else None,
                "first_author": (x.get("authors") or [{}])[0].get("name"),
                "pubtype": x.get("pubtype", [])[:3],
                "url": f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
            })
            if len(papers) >= max_results:
                break
        return [{"_total": total}] + papers, url, raw1 + raw2, c1 and c2


def literature_as_of(pm: PubMed, ledger: Ledger, query: str, as_of: date, max_results: int = 10) -> Evidence:
    rows, url, raw, cached = pm.search_as_of(query, as_of, max_results)
    total = rows[0]["_total"] if rows and "_total" in rows[0] else 0
    papers = [r for r in rows if "pmid" in r]
    latest = max((p["available_from"] for p in papers if p["available_from"]), default=None)
    return ledger.add(
        tool="literature_as_of",
        request={"query": query, "as_of": as_of.isoformat(), "max_results": max_results},
        summary={"query": query, "as_of": as_of.isoformat(), "total_hits": total, "papers": papers},
        source_url=url,
        raw_response=raw,
        as_of=as_of.isoformat(),
        evidence_date=latest,
        cached=cached,
    )
