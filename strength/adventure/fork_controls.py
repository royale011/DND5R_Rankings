"""Optional recovery and timing controls on complete four-person departures."""

from itertools import product

from . import fork_collect as collect
from . import fork_night as night
from . import fork_slots as spells
from . import fork_spend as trial
from . import fork_tables as tables
from .chain_catalog import require
from .ritual_trials import load
from .validation import digest, verify_bundle

a = collect.audit
f = collect.f
CONTROL = ("continue", "pause", "hd", "slot", "both", "night", "keep", "threat")


def load_trials(home, area):
    signatures = {}
    masks = {}
    codes = {}
    results = []
    for experiment, parent, code in (
        ("night", "care", night),
        ("spend", "lamps", trial),
        ("last", "lamps", spells),
    ):
        root = home / experiment
        codes[experiment] = code.binding(home / parent, root)
        for v in codes[experiment].values():
            verify_bundle(root / "programs" / v, v)
        for tag, s, l, *tail in code.tasks(home):
            choice = "night" if experiment == "night" else tail[0]
            basis = tail[-1]
            rows = load(root, tag)
            key = experiment + "-" + tag
            signatures[key] = [len(rows), digest(rows)]
            if rows:
                masks[key] = a.geometry(rows, area)
            for prev, x in zip(basis, rows, strict=True):
                if experiment == "night":
                    night.verify(prev, x)
                else:
                    code.verify(prev, x, choice)
                a.basic(x)
                r = collect.record(x, ("together", "scout", s, l), digest(prev))
                r["control"] = choice
                r["check"] = len(x.get("saving", []))
                r["held"] = sum(t["hold"] for t in x.get("saving", []))
                r["firstHeld"] = next((t["at"] for t in x.get("saving", []) if t["hold"]), None)
                r["entrySlot"] = next(
                    (sum(t["group"][0][3]) for t in x["trace"] if t["type"] == "contact"), None
                )
                r["atWest"] = x["west"]["at"]
                r["onRoad"] = next((e["at"] for e in x["marks"] if e["label"] == "return"), None)
                results.append(r)
    return results, {"programs": codes, "batches": signatures, "geometry": masks}


def pick(continue0, pause, controls, choice):
    if choice == "continue":
        return continue0
    if choice == "night":
        return controls["night"] if continue0["west"] else continue0
    if choice in spells.PLANS:
        return controls[choice] if continue0["west"] and continue0["side"] == "full" else pause
    if choice == "pause":
        return pause
    hd = pause["dice"] and choice in ("hd", "both")
    slot = pause["slot"] and choice in ("slot", "both")
    name = "both" if hd and slot else "hd" if hd else "slot" if slot else "pause"
    return controls[name] if name != "pause" else pause


def panels(main, breaks, results):
    base = {tables.uid(x): x for x in main if x["arm"] == "together" and x["case"] == "scout"}
    after = {tables.uid(x): x for x in breaks if tables.uid(x) in base}
    checks = {}
    for r in results:
        idx = tables.uid(r)
        k = r["control"]
        require(
            k not in checks.setdefault(idx, {})
            and r["basis"] == (base if k == "night" else after)[idx]["trace"],
            "wrong medical comparator",
        )
        checks[idx][k] = r
    found = set()
    combined = []
    contrasts = []
    for level, mode in product((1, 2), f.MODES):
        previous = {}
        for choice in CONTROL:
            pair = {}
            for s in f.SIDES:
                team = {}
                for idx, r in base.items():
                    if (r["level"], r["side"], r["grid"]) != (level, s, mode):
                        continue
                    result = pick(r, after.get(idx, r), checks.get(idx, {}), choice)
                    team.setdefault(r["seed"], []).append(result)
                    if "control" in result:
                        found.add((idx, result["control"]))
                for series in team.values():
                    series.sort(key=lambda v: v["face"])
                    require([r["face"] for r in series] in ([0], [1, 2, 3, 4]), "invalid weights")
                require(len(team) == 64, "unmatched protected stop")
                pair[s] = team
            attr = {"level": level, "grid": mode, "control": choice}
            combined.append(attr | tables.panel(pair))
            previous[choice] = pair
            if choice == "continue":
                continue
            against = "continue" if choice in ("night", "pause") else "pause"
            for s in f.SIDES:
                contrasts.append(
                    attr | {"side": s, "against": against} | tables.transition(previous[against][s], pair[s])
                )
    require(len(found) == len(results), "unused control")
    return combined, contrasts
