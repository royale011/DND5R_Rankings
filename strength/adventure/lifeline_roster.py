"""Keep the original 572 openings. Every conditional recommendation is charged to that same opening."""

import gzip
import json
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path

from . import grid_policy as grid
from . import lifeline_bank as bank
from . import lifeline_counts as results
from .chain_catalog import require
from .live_pilot import sha
from .timely_review import identity, opening
from .validation import digest

FIELDS = (
    "safe",
    "dead",
    "patrol",
    "patrolDead",
    "trip",
    "actor",
    "present",
    "round",
    "cast",
    "scroll",
    "start",
    "released",
    "station",
    "joined",
    "slots",
    "multi",
    "laterHome",
    "laterSlot",
    "laterScroll",
    "saves",
    "afterDeath",
    "signal",
    "blocked",
    "backups",
    "aidAvailable",
    "handoff",
)
INDEX = [bank.COLUMNS.index(t) for t in FIELDS]


def verify_hand(item, m):
    raw, notes = item
    blob = bytes.fromhex(raw)
    span = len(bank.COLUMNS)
    require(len(blob) == span * len(bank.PLANS), "truncated trace")
    rows = {}
    compact = bytearray()
    errors = []
    for k, plan in enumerate(bank.PLANS):
        v = blob[span * k : span * (k + 1)]
        z = Counter(dict(zip(bank.COLUMNS, v, strict=True)))
        rows[plan] = z
        try:
            results.receipt(z, notes.get(plan, {}), m, plan)
        except grid.RangeConflict as err:
            errors.append(str(err))
        compact.extend(v[j] for j in INDEX)
    require(rows["ready"]["signal"] or rows["ready"] == rows["respond"], "changed before signal")
    require(rows["stand"]["capable"] or all(v == rows["stand"] for v in rows.values()), "unsupported source")
    return rows, compact, errors


def measure(path, case, keys, checks, sums, ledger):
    s, order, _trio = case
    blob = json.loads(gzip.decompress(path.read_bytes()))
    seed, hero, rows, calls = blob
    require(s == seed and order.index(0) == hero and len(rows) == 2 * len(keys), "mismatched cohort")
    cached = {}
    errors = {m: [] for m in grid.MODES}
    for pos, ((k, m), row) in enumerate(zip(product(keys, sorted(grid.MODES)), rows, strict=True)):
        if type(row) == int:
            require(row in cached and (pos - row) % 2 == 0, "unknown seat")
            result = cached[row]
        else:
            result = cached[pos] = verify_hand(row, m)
        values, record, faults = result
        errors[m].extend(faults)
        ledger[k, m, seed // 10000].extend(record)
        results.record(sums, k, m, seed // 10000, hero, values)
    for mode in grid.MODES:
        checks[mode][seed] = errors[mode][:1]
    require(len(cached) <= calls <= 4 * len(cached), "wrong execution count")
    return {
        "seed": seed,
        "subjects": len(keys),
        "calculated": len(cached),
        "runs": calls,
        "sha256": digest(blob),
        "strict": int(seed in bank.trial.base.SAMPLE),
    }


def report(folder, keys, tables):
    checks = {m: {} for m in grid.MODES}
    totals = defaultdict(Counter)
    ledger = defaultdict(bytearray)
    cases = sorted(bank.trial.cases("whole"))
    require(len(keys) == 548 and len(set(keys)) == 548 and len(cases) == 572, "cohort changed")
    require(
        {p.name for p in folder.glob("*.json.gz")} == {f"{s}.json.gz" for s, _, _ in cases},
        "incomplete cohort",
    )
    src = json.loads((folder / "inputs.json").read_bytes())
    here = Path(bank.__file__).parent
    require(src and all(digest((here / n).read_text()) == h for n, h in src.items()), "replay version drift")
    for case in cases:
        seed = case[0]
        row = measure(folder / f"{seed}.json.gz", case, keys, checks, totals, ledger)
        tables["registry"].append(row)
        opening(tables, "whole", *case)
    ruling = grid.choose(checks, lambda m, k, z: grid.consistent(not z, str(z)))
    require(sum(r["strict"] for r in tables["registry"]) == 6, "unshared controls")
    batches = sorted({s // 10000 for s, _, _ in cases})
    signatures = defaultdict(bytearray)
    for (k, mode, b), data in sorted(ledger.items()):
        require(len(data) == 286 * len(bank.PLANS) * len(FIELDS), "lost participants")
        signatures[k].extend(data)
        tables["seats"].append({**identity(k), "mode": mode, "batch": b, "data": data.hex()})
    clusters = defaultdict(list)
    for k, values in signatures.items():
        clusters[sha(values)].append(k)
    for mark, crew in sorted(clusters.items()):
        if len(crew) > 1:
            for k in crew:
                tables["shared"].append({**identity(k), "count": len(crew), "series": mark})
    results.emit(tables, "whole", totals, results.BANK_PAIRS, batches)
    return {
        "ruler": ruling,
        "inputs": digest(tables["registry"]),
        "runs": sum(v["runs"] for v in tables["registry"]),
        "strictRuns": 6 * 548 * 2 * len(bank.PLANS),
        "subjects": len(keys) - 1,
        "patterns": len(clusters),
        "identical": len(tables["shared"]),
        "fields": FIELDS,
        "plans": bank.PLANS,
    }
