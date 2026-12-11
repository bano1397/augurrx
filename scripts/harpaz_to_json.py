"""Convert the Harpaz et al. 2014 time-indexed reference standard (CC0, figshare 1133904) to JSON.

Usage: uv run --with xlrd python scripts/harpaz_to_json.py
"""
import collections
import json
from pathlib import Path

import xlrd

ROOT = Path(__file__).resolve().parent.parent
book = xlrd.open_workbook(ROOT / "data/reference/timeIndexedReferenceStandard.xls")
ref = book.sheet_by_name("Reference Standard")
ev = book.sheet_by_name("Event Definitions")
lab = book.sheet_by_name("Labeling Information ")

defs: dict[str, dict[str, list[str]]] = collections.defaultdict(lambda: {"narrow": [], "broad": []})
cur = None
for r in range(1, ev.nrows):
    cur = ev.cell_value(r, 0) or cur
    defs[cur.strip()][ev.cell_value(r, 2)].append(ev.cell_value(r, 1).strip())

labels = {}
for r in range(1, lab.nrows):
    labels[(lab.cell_value(r, 0).strip().lower(), lab.cell_value(r, 1).strip().lower())] = {
        "label_change_month_2013": int(lab.cell_value(r, 2)),
        "sections": [s for s, c in zip(["boxed_warning", "warnings", "adverse_reactions", "postmarketing"], range(4, 8))
                     if lab.cell_value(r, c)],
    }

dkey = {k.lower(): k for k in defs}
pairs = []
for r in range(1, ref.nrows):
    event, drug, truth = ref.cell_value(r, 0).strip(), ref.cell_value(r, 1).strip(), int(ref.cell_value(r, 2))
    pairs.append({"drug": drug, "event": event, "truth": truth,
                  "pts_narrow": defs[dkey[event.lower()]]["narrow"],
                  "label": labels.get((event.lower(), drug.lower()))})

out = {"source": "Harpaz R. et al. A time-indexed reference standard of adverse drug reactions. Sci Data 1, 140043 (2014). "
                  "Data: figshare collection 1133904, CC0.", "pairs": pairs}
(ROOT / "data/reference/harpaz2014.json").write_text(json.dumps(out, indent=1))
print(len(pairs), "pairs,", sum(p["truth"] for p in pairs), "positives")
