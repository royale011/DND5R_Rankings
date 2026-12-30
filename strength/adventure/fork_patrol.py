"""Compare the same party disposition with and without a midnight check."""

from itertools import product

from . import fork_audit as audit
from . import fork_tables as table
from . import fork_watch as w
from .chain_catalog import require
from .ritual_trials import load
from .validation import digest, verify_bundle


def collect(home, area):
    out = home / "patrol"
    codes = w.binding(home, out)
    for code in codes.values():
        verify_bundle(out / "programs" / code, code)
    batches = {}
    masks = {}
    events = []
    for tag, side, l, plan, _, original in w.tasks(home):
        rows = load(out, tag)
        key = "watch-" + tag
        batches[key] = [len(rows), digest(rows)]
        if rows:
            masks[key] = audit.geometry(rows, area)
        for x, y in zip(original, rows, strict=True):
            w.inspect(x, y)
            audit.basic(y)
            q = y["q"]
            step = y["inspection"]
            kind = "split" if plan == "split" else "together"
            entry = table.collect.record(y, (kind, "scout", side, l), digest(x))
            require(entry["grid"] == q["grid"] and not entry["alone"], "guard cannot alert the driver")
            events.append(
                entry
                | {
                    "start": step["start"],
                    "reportAt": step["told"],
                    "repeated": int(step["prior"]),
                    "previous": int(x["delivered"]),
                    "before": audit.status(x),
                }
            )
    return events, {"programs": codes, "batches": batches, "geometry": masks}


def results(primary, controls, events):
    changes = {table.uid(x): x for x in events}
    require(len(changes) == len(events), "double count")
    night = {table.uid(x): x for x in controls if x["control"] == "night"}
    used = set()
    overview = []
    for plan, l, grid in product(("split", "night"), (1, 2), w.f.MODES):
        base, patrol = {}, {}
        for s in w.f.SIDES:
            x, y = {}, {}
            for r in primary:
                if (r["level"], r["side"], r["grid"], r["case"]) != (l, s, grid, "scout"):
                    continue
                route = table.alternate(r["regular"], "split" if plan == "split" else "together")
                if route != r["arm"]:
                    continue
                k = table.uid(r)
                old = night.get(k, r) if plan == "night" else r
                new = old
                if old["west"] and (route == "split" or plan == "night"):
                    new = changes[k]
                    require(
                        new["basis"] == old["trace"]
                        and new["previous"] == old["hostage"]
                        and new["before"] == old["life"],
                        "other risk",
                    )
                    used.add(k)
                x.setdefault(r["seed"], []).append(old)
                y.setdefault(r["seed"], []).append(new)
            for team in (x, y):
                require(len(team) == 64, "unmatched")
                for trials in team.values():
                    trials.sort(key=lambda z: z["face"])
                    require([p["face"] for p in trials] in ([0], [1, 2, 3, 4]), "incomplete watch")
            base[s] = x
            patrol[s] = y
        extras = {}
        for s in w.f.SIDES:
            t = table.transition(base[s], patrol[s])
            extras[s + "Gain"] = t["hostageGain"]
            extras[s + "Loss"] = t["hostageLoss"]
        overview.append(
            {
                "plan": plan,
                "level": l,
                "grid": grid,
                **extras,
                **{"old_" + k: v for k, v in table.panel(base).items()},
                **table.panel(patrol),
            }
        )
    require(used == set(changes), "extra announcement")
    return overview
