"""Two editions and three cut points. Neither a projected suffix nor a count of opportunities is a score."""

import gzip
import json
from collections import Counter, defaultdict
from pathlib import Path

from . import grid_policy
from . import recontact_trials as trial
from . import recontact_watch as scene
from .chain_catalog import require
from .outpost_score import bounds
from .sortie_report import PUBLIC
from .sortie_results import rows
from .validation import digest

ARCHIVE = PUBLIC.parent / "relief-20261219"


def previous():
    info = json.loads((ARCHIVE / "audit.json").read_bytes())
    from .live_pilot import sha

    name = "shopTurns.csv.gz"
    table = ARCHIVE / name
    require(next(h for f, n, h in info["files"] if f == name) == sha(table.read_bytes()), "previous signals")
    return {(r["sample"], r["who"], int(r["seed"]), r["mode"], r["plan"]): r for r in rows(table)}


def match(a, b):
    x, y = (r["prefix"] for r in (a, b))
    require(x["alert"]["open"] - y["alert"]["open"] == 6, "not the closing action")
    ra, rb = x["response"], y["response"]
    require(
        ra["volley"]["log"] == rb["volley"]["log"] and ra["volley"]["after"] == rb["volley"]["after"],
        "altered first exposure",
    )
    if "goal" not in a or "goal" not in b:
        return x["reason"] == y["reason"]
    # Verify the reunion with the same independently scheduled task. No
    # wholesale reuse merely because the HP snapshots happen to agree.
    return all(
        a[k] == b[k]
        for k in (
            "epoch",
            "begin",
            "orders",
            "paid",
            "checks",
            "effects",
            "goal",
            "withdrawal",
            "sites",
            "end",
        )
    )


def report(folder, tables):
    expected = previous()
    stats = defaultdict(Counter)
    checks = {k: {} for k in grid_policy.MODES}
    raw = {}
    for who in trial.entry.outer.SUBJECTS:
        for batch in ("prior", "repeat"):
            file = f"{who}-{batch}.json.gz"
            records = json.loads(gzip.decompress((Path(folder) / file).read_bytes()))
            expected_inputs = list(trial.questions(who, batch))
            require(
                [b["q"] for b in records]
                == [q for split in (False, True) for q in expected_inputs if ("arrangement" in q) == split],
                "unregistered group",
            )
            raw[file] = digest(records)
            for a, b in zip(records[::2], records[1::2], strict=True):
                q = a["q"]
                mode = q["grid"]
                plan = q.get("arrangement", "evade" if q["openCover"] else "together")
                seed = q["seed"]
                before = expected.pop((batch, who, seed, mode, plan))
                equal = match(a, b)
                for r in (a, b):
                    scene.validate(r)
                    h = r["q"]["hand"]
                    p = r["prefix"]
                    key = (batch, who, seed, plan, h)
                    require(key not in checks[mode], "duplicate workshop")
                    checks[mode][key] = r
                    masks, t = scene.judge(r)
                    if h == "legacy":
                        require(
                            masks["old"] == before["mask"]
                            and (
                                t[0] == int(before["lostAt"])
                                if before["lostAt"]
                                else t[0] == -1 and p["reason"] == before["outcome"]
                            ),
                            "moved old boundary",
                        )
                    volley = p["response"]["volley"]["log"]
                    event = {
                        "sample": batch,
                        "who": who,
                        "seed": seed,
                        "mode": mode,
                        "plan": plan,
                        "hand": h,
                        "opened": p["alert"]["open"],
                        "same": int(equal),
                        "spent": sum(int(x["slotSpent"]) for x in volley),
                        "loss": t[0],
                        "turnAt": t[1],
                        "doorAt": t[2],
                        "orders": t[3],
                        **masks,
                    }
                    tables["contact"].append(event)
                    for cut, mask in masks.items():
                        low, high = bounds(mask)
                        stats[batch, mode, who, plan, h, cut].update(
                            n=1,
                            loss=int(t[0] >= 0),
                            changed=int(not equal),
                            pillar=int(mask[0] == "Y"),
                            exit=int(mask[1] == "Y"),
                            defeat=int(mask[2] == "Y"),
                            low=low,
                            high=high,
                        )
    require(not expected, "lost 4D cases")
    for (batch, m, who, plan, h, cut), r in sorted(stats.items()):
        ref = stats[batch, m, "Ref", plan, h, cut]
        require(r["n"] == ref["n"] == 64, "missing paired opening")
        tables["workshop"].append(
            {
                "sample": batch,
                "mode": m,
                "who": who,
                "plan": plan,
                "hand": h,
                "cut": cut,
                **r,
                "netLow": r["low"] - ref["high"] if who != "Ref" else 0,
                "netHigh": r["high"] - ref["low"] if who != "Ref" else 0,
            }
        )
    return {"raw": raw, "grid": grid_policy.choose(checks, scene.check_lane)}
