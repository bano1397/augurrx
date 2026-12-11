"""Copy a finished run from the local database to data/runs/<id>.json so it ships with the app.

  uv run python scripts/export_run.py <run_id> [<run_id> ...]
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from augurrx import db  # noqa: E402

out = ROOT / "data" / "runs"
out.mkdir(parents=True, exist_ok=True)
for rid in sys.argv[1:]:
    run = db.load_run(rid)
    if not run:
        print("not found:", rid)
        continue
    if run["status"] not in ("AWAIT_HUMAN", "DONE"):
        print("not finished:", rid, run["status"])
        continue
    for e in run["events"]:
        e.pop("trace", None)
    (out / f"{rid}.json").write_text(json.dumps(run, indent=1, default=str))
    print("exported", rid, run.get("label"), run["status"])
