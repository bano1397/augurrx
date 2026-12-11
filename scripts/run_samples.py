"""Run the three sample cases with the current code and save them to data/runs/ (shipped with the app).

  uv run python scripts/run_samples.py        # calls Claude (~$0.35 per case)
"""
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
for line in (ROOT / ".env").read_text().splitlines() if (ROOT / ".env").exists() else []:
    if "=" in line and not line.startswith("#") and line.split("=", 1)[1].strip():
        os.environ.setdefault(line.split("=", 1)[0].strip(), line.split("=", 1)[1].strip())

from augurrx import pipeline  # noqa: E402
from augurrx.cache import FileCache  # noqa: E402
from augurrx.samples import SAMPLES  # noqa: E402

CACHE = FileCache(ROOT / "data/cache")
OUT = ROOT / "data/runs"


def one(s: dict) -> str:
    run = pipeline.new_run(s["drugs"], date.fromisoformat(s["as_of"]), s["focus_pts"], screen=False, label=s["id"])
    while run["status"] in ("SCREEN", "INVESTIGATE"):
        run = pipeline.advance(run, cache=CACHE)
    run["seed"] = True
    for e in run["events"]:
        e.pop("trace", None)
    (OUT / f'{run["id"]}.json').write_text(json.dumps(run, indent=1, default=str))
    c = run["candidates"][0] if run["candidates"] else {}
    return (f'{s["id"]}: {run["status"]} {c.get("verdict")} grounding={c.get("grounding", {}).get("passed")} '
            f'cost=${run["usage"]["cost_usd"]} id={run["id"]} err={run.get("error")}')


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        for line in pool.map(one, SAMPLES):
            print(line, flush=True)
