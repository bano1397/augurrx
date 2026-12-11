"""Storage: Postgres (Neon) in production via DATABASE_URL, SQLite locally."""
from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime, timedelta, timezone

from sqlalchemy import Column, DateTime, Integer, MetaData, String, Table, Text, create_engine, select, update
from sqlalchemy.engine import Engine

_meta = MetaData()
runs = Table(
    "runs", _meta,
    Column("id", String(32), primary_key=True),
    Column("data", Text, nullable=False),
    Column("status", String(24)),
    Column("label", String(200)),
    Column("busy_until", DateTime(timezone=True)),
    Column("created_at", DateTime(timezone=True)),
    Column("updated_at", DateTime(timezone=True)),
)
cache_t = Table(
    "cache", _meta,
    Column("key", String(64), primary_key=True),
    Column("full_key", Text),
    Column("value", Text, nullable=False),
    Column("fetched_at", String(40)),
)
limits = Table(
    "rate_limits", _meta,
    Column("bucket", String(120), primary_key=True),
    Column("count", Integer, nullable=False),
)

_engine: Engine | None = None
MAX_CACHE_VALUE_BYTES = 3_000_000


def _url() -> str:
    url = os.getenv("DATABASE_URL") or os.getenv("POSTGRES_URL") or ""
    if url.startswith("postgres://"):
        url = "postgresql+psycopg://" + url[len("postgres://"):]
    elif url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://"):]
    if url:
        return url
    base = tempfile.gettempdir() if os.getenv("VERCEL") else os.path.join(os.path.dirname(__file__), "..", "data")
    os.makedirs(base, exist_ok=True)
    return "sqlite:///" + os.path.abspath(os.path.join(base, "augurrx.sqlite"))


def engine() -> Engine:
    global _engine
    if _engine is None:
        _engine = create_engine(_url(), pool_pre_ping=True)
        _meta.create_all(_engine)
    return _engine


def _now() -> datetime:
    return datetime.now(timezone.utc)


def save_run(run: dict) -> None:
    data = json.dumps(run, default=str)
    with engine().begin() as c:
        exists = c.execute(select(runs.c.id).where(runs.c.id == run["id"])).first()
        vals = {"data": data, "status": run["status"], "label": run.get("label"), "updated_at": _now()}
        if exists:
            c.execute(update(runs).where(runs.c.id == run["id"]).values(**vals))
        else:
            c.execute(runs.insert().values(id=run["id"], created_at=_now(), busy_until=None, **vals))


def load_run(run_id: str) -> dict | None:
    with engine().begin() as c:
        row = c.execute(select(runs.c.data).where(runs.c.id == run_id)).first()
    return json.loads(row[0]) if row else None


def list_runs(limit: int = 20, hide_labels: frozenset[str] = frozenset()) -> list[dict]:
    """Public list of real live investigations only: no saved sample runs, no visitors' replay copies
    (their decisions would spoil the reveal), no re-runs of the sample cases, nothing unfinished or failed."""
    with engine().begin() as c:
        rows = c.execute(select(runs.c.id, runs.c.status, runs.c.label, runs.c.data, runs.c.updated_at)
                         .where(runs.c.status.in_(["AWAIT_HUMAN", "DONE"]))
                         .order_by(runs.c.updated_at.desc()).limit(200)).all()
    out = []
    for r in rows:
        if len(out) >= limit:
            break
        d = json.loads(r.data)
        if d.get("seed") or d.get("replay_of") or not d.get("candidates") or r.label in hide_labels:
            continue
        out.append({"id": r.id, "status": r.status, "label": r.label, "drugs": d["drugs"], "as_of": d["as_of"],
                    "verdicts": [c.get("verdict", {}).get("final_verdict") for c in d.get("candidates", [])],
                    "updated_at": str(r.updated_at)})
    return out


def seed_from_dir(path: str) -> int:
    """Import saved real runs (data/runs/*.json) that are not yet in the database."""
    import glob

    n = 0
    for f in sorted(glob.glob(os.path.join(path, "*.json"))):
        with open(f) as fh:
            run = json.load(fh)
        with engine().begin() as c:
            if c.execute(select(runs.c.id).where(runs.c.id == run["id"])).first():
                continue
        run["seed"] = True
        try:
            save_run(run)
            n += 1
        except Exception:  # another cold start inserted it first
            pass
    return n


def latest_finished_run(label: str, original_only: bool = False) -> str | None:
    with engine().begin() as c:
        rows = c.execute(select(runs.c.id, runs.c.data).where(runs.c.label == label)
                         .where(runs.c.status.in_(["AWAIT_HUMAN", "DONE"]))
                         .order_by(runs.c.created_at.desc()).limit(50)).all()
    for r in rows:
        d = json.loads(r.data)
        if original_only and (d.get("replay_of") or not d.get("seed")):
            continue
        if d.get("candidates") and all(c.get("grounding", {}).get("passed") for c in d["candidates"]):
            return r.id
    return None


def spend_today_usd() -> float:
    """Sum of model cost of runs updated today (UTC). Replays and saved sample runs carry costs paid
    earlier, so skip them."""
    start = _now().replace(hour=0, minute=0, second=0, microsecond=0)
    total = 0.0
    with engine().begin() as c:
        rows = c.execute(select(runs.c.data).where(runs.c.updated_at >= start)).all()
    for r in rows:
        d = json.loads(r[0])
        if not d.get("replay_of") and not d.get("seed"):
            total += float(d.get("usage", {}).get("cost_usd", 0) or 0)
    return total


def try_lock(run_id: str, seconds: int = 330) -> bool:
    """Atomically mark a run busy so two browser polls never advance it twice."""
    now = _now()
    with engine().begin() as c:
        res = c.execute(update(runs).where(runs.c.id == run_id)
                        .where((runs.c.busy_until.is_(None)) | (runs.c.busy_until < now))
                        .values(busy_until=now + timedelta(seconds=seconds)))
        return res.rowcount == 1


def unlock(run_id: str) -> None:
    with engine().begin() as c:
        c.execute(update(runs).where(runs.c.id == run_id).values(busy_until=None))


def hit_rate_limit(bucket: str, max_count: int) -> bool:
    """Atomically count this hit; return True if the bucket is now over its limit."""
    eng = engine()
    if eng.dialect.name == "postgresql":
        from sqlalchemy.dialects.postgresql import insert as dialect_insert
    else:
        from sqlalchemy.dialects.sqlite import insert as dialect_insert
    stmt = dialect_insert(limits).values(bucket=bucket, count=1)
    stmt = stmt.on_conflict_do_update(index_elements=["bucket"], set_={"count": limits.c.count + 1})
    with eng.begin() as c:
        c.execute(stmt)
        count = c.execute(select(limits.c.count).where(limits.c.bucket == bucket)).scalar_one()
    return count > max_count


class DBCache:
    """Response cache stored in the database (survives serverless cold starts)."""

    def get(self, key: str) -> dict | None:
        import hashlib

        h = hashlib.sha256(key.encode()).hexdigest()
        with engine().begin() as c:
            row = c.execute(select(cache_t.c.value, cache_t.c.fetched_at).where(cache_t.c.key == h)).first()
        if not row:
            return None
        v = json.loads(row[0])
        v["_fetched_at"] = row[1]
        return v

    def set(self, key: str, value: dict) -> None:
        import hashlib

        h = hashlib.sha256(key.encode()).hexdigest()
        fetched = value.get("_fetched_at") or _now().isoformat(timespec="seconds")
        blob = json.dumps(value)
        if len(blob) > MAX_CACHE_VALUE_BYTES:
            return  # don't let one huge response (or a flood of them) fill the database
        with engine().begin() as c:
            if c.execute(select(cache_t.c.key).where(cache_t.c.key == h)).first():
                return
            c.execute(cache_t.insert().values(key=h, full_key=key[:2000], value=blob, fetched_at=fetched))
