"""A matched sensitivity check limited to the decision to Ready, with unchanged first evidence."""

import csv
import json
import sys
from collections import Counter, defaultdict
from itertools import pairwise
from pathlib import Path

from strength.storage import ROOT

from . import closing_distance as engine
from . import lifeline_counts as counts
from . import lifeline_grid as geometry
from . import lifeline_report as parent
from .chain_catalog import require
from .chapter_trials import save
from .fort_map import cells
from .fort_units import DANCER
from .grid_policy import RangeConflict, choose, consistent
from .live_pilot import sha
from .secure_checks import direction
from .validation import digest
from .watch_trail import TRACK

HERE = Path(__file__).parent
PLANS = engine.PLANS
RAW = "e9b6139d04a888b45ed6b7677a389b8d59708c7642ec78a852ee4edc8640a53f"


def track(mode, alert):
    turn, actor, spot, pending, options, _refused = alert
    require(
        turn >= 1 and actor in range(4) and pending and all(x[-1] for x in pending), "no waiting opportunity"
    )
    for foe, seen, reach, distance, path, ahead in options:
        width = 1 if foe == DANCER else 2
        consistent(all(set(cells(tuple(x), width)) <= TRACK for x in path), "off map")
        end = tuple(path[-1])
        consistent(geometry.range_ok(mode, spot, end, width, reach), "no sight on arrival")
        parity = 0
        for a, b in pairwise(path):
            parity += int(a[0] != b[0] and a[1] != b[1])
        geometry.move(mode, path, 0, max(seen, 30), distance, parity % 2 if mode == "alternating" else 0)


def report(archive, source, output):
    require(not output.exists() and not output.resolve().is_relative_to(ROOT), "use an external folder")
    inputs = parent.public()
    fresh = json.loads((source / "sums.json").read_bytes())
    raw = json.loads((archive / "sums.json").read_bytes())
    require(digest(raw) == RAW and digest(fresh) == inputs["confirmation"]["runs"], "unmatched trial")
    tables = defaultdict(list)
    full = defaultdict(Counter)
    cases = defaultdict(Counter)
    keys = {m: {} for m in ("square", "alternating")}
    with (parent.PUBLIC / "history.csv").open(encoding="utf-8-sig") as f:
        tables["history"].extend(csv.DictReader(f))
    for (s, hero, rows), (seed, observed) in zip(fresh, raw, strict=True):
        require(seed == s, "wrong seed")
        data = {(name, m): values for name, m, values in observed}
        require(len(data) == len(observed), "duplicated contact")
        for name, m, outcomes, notes in rows:
            prior = dict(zip((*engine.check.experiment.FIELDS, "area"), outcomes[8], strict=True))
            options = data.pop((name, m), None)
            require(bool(options) == bool(prior["start"]), "missed a reservation")
            if options:
                require(outcomes[8][:-1] == options[0][0] and notes["hold"] == options[0][1], "changed claim")
            for i, tag in enumerate(PLANS):
                z = prior
                fault = None
                if options:
                    fields, note, alerts, hit = options[i]
                    z = Counter(dict(zip(engine.check.experiment.FIELDS, fields, strict=True)))
                    require(alerts[0][:-1] == options[0][2][0][:-1], "different prior sight")
                    try:
                        counts.receipt(z, note, m, "ready")
                        for alert in alerts:
                            track(m, alert)
                    except RangeConflict as e:
                        fault = str(e)
                    primary = alerts[0]
                    a = note["first"]
                    require(a[0:8] == options[0][1]["first"][0:8], "changed location before decision")
                    forecast = [item[0] for item in a[8][9][0][4]]
                    unknown = int(bool(hit) and hit[1] not in forecast)
                    tables["traces"].append(
                        {
                            "seed": s,
                            "mode": m,
                            "identity": name,
                            "plan": tag,
                            "actor": primary[1],
                            "turn": primary[0],
                            "immediate": int(primary[-1]),
                            "lost": z["broken"],
                            "hit": hit[1] if hit else "",
                            "outside": unknown,
                            "sameGuard": z["present"],
                            "rendezvous": z["released"],
                            "safe": z["safe"],
                            "patrol": z["patrol"],
                            "trajectory": json.dumps(alerts, separators=(",", ":")),
                        }
                    )
                    if name != "Ref" and "/" not in name:
                        cases[m, tag].update(
                            n=1,
                            changed=int(primary[-1]),
                            held=z["released"],
                            lost=z["broken"],
                            outside=unknown,
                            team=z["safe"].bit_count(),
                            militia=z["patrol"].bit_count(),
                            dead=z["dead"].bit_count(),
                            join=z["joined"],
                        )
                keys[m][seed, name, tag] = fault
                for key in (name, "13") if name != "Ref" and "/" not in name else (name,):
                    full[key, tag, m, seed // 10000].update(
                        n=1,
                        safe=z["safe"].bit_count(),
                        dead=z["dead"].bit_count(),
                        patrol=z["patrol"].bit_count(),
                        joined=z["joined"],
                        held=z["released"],
                        lost=z["broken"],
                    )
        require(not data, "unexpected alert")
    decision = choose(keys, lambda m, k, v: consistent(not v, v or ""))
    a, b = engine.check.SEEDS
    for (name, plan, m, batch), u in sorted(full.items()):
        if batch != a:
            continue
        z = u.copy()
        z.update(full[name, plan, m, b])
        scale = 13 if name == "13" else 1
        require(z["n"] == 572 * scale, "incomplete population")
        net = {
            k + "Net": z[k] - scale * sum(full["Ref", plan, m, s][k] for s in (a, b))
            for k in ("safe", "dead", "patrol", "joined")
        }
        tables["cohort"].append({"identity": name, "mode": m, "plan": plan, **z, **net})
    for (m, plan), v in sorted(cases.items()):
        tables["contact"].append({"mode": m, "plan": plan, **v})
    direction(
        tables,
        "lifeline-approach",
        {k: v for k, v in full.items() if k[0] != "13"},
        "Ref",
        [("still", z) for z in PLANS[1:]],
        ("safe", "dead", "patrol", "joined"),
        (a, b),
    )
    output.mkdir()
    details = [save(output, k, tables[k], compress=k == "traces") for k in sorted(tables) if tables[k]]
    receipt = {
        "ruling": decision,
        "rankEligible": False,
        "trial": RAW,
        "prior": sha((parent.PUBLIC / "audit.json").read_bytes()),
        "code": {k: sha((HERE / k).read_bytes()) for k in ("closing_distance.py", "closing_report.py")},
        "tables": details,
        "comparisons": tables["history"][-1]["n"],
        "reversals": len(tables["opposite"]),
        "both": sum(r["both"] for r in tables["opposite"]),
    }
    (output / "audit.json").write_text(json.dumps(receipt, sort_keys=True, indent=2) + "\n")
    print(decision, receipt["comparisons"], receipt["reversals"], receipt["both"])


if __name__ == "__main__":
    report(*map(Path, sys.argv[1:]))
