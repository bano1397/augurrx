"""Point-in-time US label check using Drugs@FDA dated label PDFs.

DailyMed only serves the current label, so we use openFDA's Drugs@FDA index,
which lists every approved label PDF with its action date, and pick the latest
label dated on or before `as_of`.
"""
from __future__ import annotations

import io
import re
from datetime import date, datetime

import httpx
from pypdf import PdfReader

from .ledger import Evidence, Ledger, sha256_text
from .openfda import OpenFDA, _quote, normalise_drug


def _d(s: str) -> date:
    return datetime.strptime(s, "%Y%m%d").date()


def label_history(fda: OpenFDA, drug: str) -> list[dict]:
    """All dated label PDFs for every application of the drug, oldest first."""
    name = normalise_drug(drug).upper()
    seen, out = set(), []
    for search in (f"openfda.generic_name:{_quote(name)}", f"products.active_ingredients.name:{_quote(name)}"):
        apps, _ = fda.drugsfda(search, limit=20)
        for app in apps:
            appno = app.get("application_number")
            brands = sorted({p.get("brand_name") for p in app.get("products", []) if p.get("brand_name")})
            forms = sorted({p.get("dosage_form") for p in app.get("products", []) if p.get("dosage_form")})
            for sub in app.get("submissions", []) or []:
                for doc in sub.get("application_docs", []) or []:
                    if doc.get("type") != "Label" or not doc.get("date") or not doc.get("url"):
                        continue
                    url = doc["url"].replace("http://", "https://")
                    if url in seen:
                        continue
                    seen.add(url)
                    out.append({"application": appno, "brands": brands, "forms": forms, "date": doc["date"], "url": url})
    out.sort(key=lambda x: x["date"])
    return out


def _pdf_text(fda: OpenFDA, url: str) -> tuple[str, bool]:
    key = "pdftext:" + url
    hit = fda.cache.get(key)
    if hit is not None:
        return hit["text"], True
    if not url.startswith("https://www.accessdata.fda.gov/"):
        raise ValueError("label URL outside accessdata.fda.gov refused")
    r = httpx.get(url, timeout=60, follow_redirects=False, headers={"User-Agent": "Mozilla/5.0 AugurRx"})
    r.raise_for_status()
    if len(r.content) > 25_000_000:
        raise ValueError("label PDF too large")
    reader = PdfReader(io.BytesIO(r.content))
    text = " ".join((p.extract_text() or "") for p in reader.pages)
    # de-hyphenate line breaks ("neu-\nropathy") and normalise whitespace
    text = re.sub(r"-\s*\n\s*", "-", text)
    text = re.sub(r"\s+", " ", text)
    fda.cache.set(key, {"text": text})
    return text, False


def _snippets(text: str, term: str, width: int = 140, max_hits: int = 3) -> list[str]:
    low, t = text.lower(), term.lower()
    if t not in low:  # tolerate hyphenation / spacing differences from PDF extraction
        norm = lambda x: re.sub(r"[\s\-]+", "", x)  # noqa: E731
        if norm(t) and norm(t) in norm(low):
            return [f"(matched ignoring hyphens/spaces) ...{term}..."]
    out, start = [], 0
    while len(out) < max_hits:
        i = low.find(t, start)
        if i < 0:
            break
        out.append(text[max(0, i - width): i + len(t) + width].strip())
        start = i + len(t)
    return out


def label_as_of(fda: OpenFDA, ledger: Ledger, drug: str, terms: list[str], as_of: date) -> Evidence:
    """Find the latest label on/before as_of for each application and search it for the terms."""
    hist = label_history(fda, drug)
    by_app: dict[str, dict] = {}
    for h in hist:
        if _d(h["date"]) <= as_of:
            by_app[h["application"]] = h  # sorted ascending -> last wins
    labels, raw_parts, all_cached = [], [], True
    for appno, h in sorted(by_app.items()):
        text, cached = _pdf_text(fda, h["url"])
        all_cached = all_cached and cached
        raw_parts.append(sha256_text(text))
        hits = {t: _snippets(text, t) for t in terms}
        labels.append({
            "application": appno,
            "brands": h["brands"],
            "forms": h["forms"],
            "label_date": f'{h["date"][:4]}-{h["date"][4:6]}-{h["date"][6:]}',
            "url": h["url"],
            "matches": {t: s for t, s in hits.items() if s},
            "boxed_warning_present": "warning:" in text[:6000].lower() or "boxed warning" in text[:6000].lower(),
        })
    mentioned = any(lbl["matches"] for lbl in labels)
    latest = max((lbl["label_date"] for lbl in labels), default=None)
    return ledger.add(
        tool="label_as_of",
        request={"drug": drug, "terms": terms, "as_of": as_of.isoformat()},
        summary={
            "drug": drug,
            "as_of": as_of.isoformat(),
            "terms": terms,
            "labels_checked": labels,
            "labels_found": len(labels),
            "mentioned_in_any_label": mentioned,
            "note": "No US label dated on/before as_of was found." if not labels else "",
        },
        source_url=labels[0]["url"] if labels else "https://api.fda.gov/drug/drugsfda.json",
        raw_response="\n".join(raw_parts) or "none",
        as_of=as_of.isoformat(),
        evidence_date=latest,
        cached=all_cached,
    )
