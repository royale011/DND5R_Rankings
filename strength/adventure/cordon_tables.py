"""Pair by actual seat, grid, assignment and opening. A missing end remains a missing end."""

import gzip
import json
from collections import Counter, defaultdict

from . import cordon_audit as audit
from . import cordon_grants as grants
from . import cordon_mend as hold
from . import cordon_reserve as ready
from . import cordon_resources as replenish
from . import cordon_trials as trial
from . import recontact_watch as previous
from .chain_catalog import require
from .grid_policy import MODES, RangeConflict, choose
from .margin_review import classify
from .outpost_score import bounds
from .validation import digest

GROUPS = ("Cleric", "Ref")
GATES = ("now", "one", "two", "evade", "rear", "partner", "duo")
BATCHES = ("prior", "repeat")
HANDS = tuple(trial.PLANS)
SEATS = audit.IDS
CONTROL = ("plain", "save", "call", "last", "prompt", "delayed", "defer", *replenish.PLANS)


def sample(s):
    n = s // 10000
    require(n in (4831, 4913, 6275, 6391), "unregistered opening")
    return "prior" if n in (4831, 4913) else "repeat"


def support(b):
    r = trial.receipt(b)
    hit = r["volley"]["after"]
    return {
        "volleyHP": sum(a[2] for a in hit),
        "volleyDown": sum(not a[2] for a in hit),
        "mass": sum(a[1] == "mend-party" for a in r["actions"]),
    }


def mask(b):
    if "goal" not in b or "loss" not in trial.receipt(b):
        return previous.point.direct(b)[0]
    g = b["goal"]
    active = b["air"]["crossed"]
    through = active and active["at"] < b["epoch"] + 30
    # A return to an active battleground does not establish a clear exit.
    # Preserve uncertainty where everybody reached a pad but another
    # independent escape has not been ruled out or paid for.
    retreat = "Y" if through else "?" if previous.point.timely(b) else "-"
    return ("Y" if g["disabled"] else "-") + retreat + ("-" if g["mageFree"] else "Y")


def observation(b, code):
    who, s, m, gate = trial.key(b["q"])
    r = trial.receipt(b)
    l = r.get("loss")
    a = b.get("air", {})
    reached = a.get("crossed")
    ended = b.get("goal")
    first = next((x["turn"] for x in a.get("turns", []) if x["moves"]), -1)
    count = Counter()
    if ended:
        health = ended["team"]
        second = health[1]
        count.update(
            entered=1,
            beginHP=sum(p[2] for p in b["begin"]["team"]),
            standing=sum(x[0] > 0 for x in health),
            dead=sum(x[1] for x in health),
            down=sum(not x[0] and not x[1] for x in health),
            allUp=int(all(x[0] for x in health)),
            deadSeat=int(second[1]),
            deadScout=int(health[3][1]),
            deadSouth=sum(x[1] for x in health[:3]),
            lowSeat=int(not second[0] and not second[1]),
            teamHP=sum(x[0] for x in health),
        )
        if a:
            count.update(
                endDead=sum(x[3] for x in a["trace"]),
                endUp=sum(bool(x[2]) for x in a["trace"]),
                endSeatDead=int(a["trace"][1][3]),
                endScoutDead=int(a["trace"][3][3]),
            )
        if l:
            count.update(
                interrupted=1,
                lossDead=sum(p[3] for p in l["team"]),
                lossDown=sum(not p[2] for p in l["team"]),
            )
        actions = Counter(x[3] for x in b["orders"] if x[0] < 5)
        outcomes = {t[0] for t in b["reactions"] if t[2] == "countered"}
        for t, actor, key, act, _, _ in b["orders"]:
            if t >= 5:
                continue
            if act == "relay-north":
                count["wizardTry" if actor == "wizard" else "warlockTry"] += 1
                count["stopped"] += int(key in outcomes)
                if key not in outcomes:
                    count["wizLeft" if actor == "wizard" else "lockLeft"] += 1
            if actor == "warlock" and act == "dispel-pillar":
                count["lockDispel"] += 1
        for e in a.get("turns", ()):
            for u in e["moves"]:
                count[
                    "missiles"
                    if u["spell"] == "Magic Missile"
                    else "fireballs"
                    if u["spell"] == "Fireball"
                    else "rays"
                ] += 1
                count["paidResponse"] += sum(1 for x in u["react"] if x[2])
                count["airDeath"] += sum(x[5] for x in u["hit"] if e["turn"] < 5)
                count["earlyScout"] += int(
                    e["positions"][3] == "11c" and u["id"] == "rogue" and e["turn"] < 5
                )
        count.update(
            tried=int(actions["relay-north"] > 0),
            pillarActions=actions["dispel-pillar"],
            fifth=int(bool(reached and reached["round"] < 5)),
            later=int(bool(reached and reached["round"] == 5)),
            arrival=int(previous.point.timely(b)),
            faced=int(0 <= first < 5),
            magical=int(bool(reached)),
        )
    low, high = bounds(code)
    require(not ended or count["standing"] + count["down"] + count["dead"] == 4, "lost party member")
    return {
        "who": who,
        "seed": s,
        "sample": sample(s),
        "mode": m,
        "gate": gate,
        "witness": outcome_witness(b),
        "mask": code,
        "lossAt": l["at"] - b["epoch"] if l else -1,
        "first": first,
        **support(b),
        **{k: count[k] for k in COUNTS},
        "pillar": int(code[0] == "Y"),
        "escape": int(code[1] == "Y"),
        "suppress": int(code[2] == "Y"),
        "open": int("?" in code),
        "low": low,
        "high": high,
    }


COUNTS = (
    "entered",
    "beginHP",
    "standing",
    "dead",
    "down",
    "allUp",
    "deadSeat",
    "deadScout",
    "deadSouth",
    "lowSeat",
    "teamHP",
    "endDead",
    "endUp",
    "endSeatDead",
    "endScoutDead",
    "interrupted",
    "lossDead",
    "lossDown",
    "wizardTry",
    "warlockTry",
    "wizLeft",
    "lockLeft",
    "stopped",
    "lockDispel",
    "missiles",
    "fireballs",
    "rays",
    "paidResponse",
    "airDeath",
    "earlyScout",
    "tried",
    "pillarActions",
    "fifth",
    "later",
    "arrival",
    "faced",
    "magical",
)
COLUMNS = ("volleyHP", "volleyDown", "mass", *COUNTS, "pillar", "escape", "suppress", "open", "low", "high")


def review(key, record, prior, plan):
    require(trial.key(record["q"]) == key, "changed case")
    if plan == "defer":
        hold.verify(record, prior)
    elif plan in replenish.PLANS:
        grants.verify(record, prior)
    elif plan in ready.PLANS:
        ready.verify(record, prior)
    else:
        trial.verify(record, prior)
    if "goal" in record:
        audit.validate(record)
    return observation(record, mask(record))


def subset(path):
    raw = json.loads(gzip.decompress(path.read_bytes()))
    return raw, digest(raw)


def process(root, work, tables):
    orig = {}
    marks = {}
    for b in trial.inputs(root):
        key = trial.key(b["q"])
        require(key not in orig, "two pre-plans")
        orig[key] = b
    require(len(orig) == 3584, "incomplete cohort")
    active = {k for k, b in orig.items() if "loss" in trial.receipt(b)}
    sample2 = {k for k in orig if k[-1] in ("one", "now")}
    require(len(active) == 1410 and len(sample2) == 1024, "unregistered population")
    known = (
        [(name, active) for name in HANDS]
        + [("prompt", sample2 & active), ("delayed", sample2 & active)]
        + [(n, sample2) for n in ready.PLANS]
        + [("defer", {k for k in sample2 if k[0] == "Cleric"})]
        + [(plan, {k for k in sample2 if plan != "wave" or k[0] == "Ref"}) for plan in replenish.PLANS]
    )
    counts = {}
    grid = {m: {} for m in MODES}
    snapshots = {}
    bridge = {}
    for plan, eligible in known:
        paths = files(work, plan)
        seen = set()
        for path in paths:
            batch, marks[str(path.relative_to(work))] = subset(path)
            for b in batch:
                q = b["q"]
                k = trial.key(q)
                require(k in eligible and k not in seen, "unpaired decision")
                seen.add(k)
                contract(q, plan)
                obs = review(k, b, orig[k], plan)
                if k in active and k in sample2 and plan in ("search", "plain"):
                    # The two actors have different inventories of legal adapters.
                    # Check the actual session projection, not the registry digest.
                    semantic = outcome_witness({x: v for x, v in b.items() if x != "tape"})
                    if plan == "search":
                        bridge[k] = semantic, b["tape"]
                    else:
                        receipt, log = bridge.pop(k)
                        require(
                            semantic == receipt
                            and {**obs, "witness": None} == {**snapshots["search", k], "witness": None},
                            "changed practical outcome",
                        )
                        tables["bridge"].append(
                            {
                                "who": k[0],
                                "seed": k[1],
                                "mode": k[2],
                                "gate": k[3],
                                "sameFacts": semantic,
                                "search": log,
                                "plain": b["tape"],
                            }
                        )
                if plan in HANDS:
                    require(obs["lossAt"] >= 0, "unexplained gain")
                append(tables, snapshots, plan, k, obs)
                eventlog(b, plan, tables)
                if plan in replenish.PLANS or plan == "plain":
                    grants.tally(b, plan, tables)
                error = None
                try:
                    audit.geometry(k[2], k, b)
                except RangeConflict as exc:
                    error = str(exc)
                grid[k[2]][plan, k[0], k[1], k[-1]] = error
        require(seen == eligible, "missing records " + plan)
        counts[plan] = len(seen)
    require(not bridge and len(marks) == 40 and len(tables["bridge"]) == 610, "wrong paths")
    for k, b in orig.items():
        # Exact old grades for the formations for which nothing was
        # interrupted. End-of-round-6 measurements are conditional on
        # an actual replay and are not read from these carried rows.
        if k not in active:
            r = observation(b, mask(b))
            for plan in HANDS:
                append(tables, snapshots, plan, k, r)
            if k in sample2:
                for plan in ("prompt", "delayed"):
                    append(tables, snapshots, plan, k, snapshots["plain", k])
        else:
            prior = previous.judge(b)[0]["turn"]
            v = observation(b, prior)
            tables["before"].append(v)
        if k in sample2 and k[0] == "Ref":
            append(tables, snapshots, "defer", k, snapshots["plain", k])
        if k in sample2 and k[0] == "Cleric":
            append(tables, snapshots, "wave", k, snapshots["plain", k])
    chosen = choose(grid, validate_geometry)
    crosscheck(tables)
    summarize(tables, snapshots)
    return {"files": marks, "counts": counts, "grid": chosen}


def files(work, plan):
    if plan in replenish.PLANS:
        folder = "combined" if plan in ("signal", "funded") else "recovery1"
        return [work / folder / f"{who}-{plan}.json.gz" for who in GROUPS if plan != "wave" or who == "Ref"]
    if plan in HANDS:
        return [work / "march" / f"{who}-{split}-{plan}.json.gz" for who in GROUPS for split in (0, 1)]
    if plan in ("prompt", "delayed"):
        k = "call" if plan == "prompt" else "last"
        return [work / "retreat" / f"{who}-0-{k}.json.gz" for who in GROUPS]
    if plan == "defer":
        return [work / "defer/defer.json.gz"]
    return [work / "reserve" / f"{who}-{plan}.json.gz" for who in GROUPS]


def contract(q, plan):
    air, style = trial.PLANS.get(plan, ("search", "spells"))
    require((q["pursuit"], q["volley"], q["evade"]) == (air, style, True), "unregistered response")
    expected = {"prompt": "call", "delayed": "last", "signal": "call", "funded": "save"}.get(
        plan, "plain" if plan in replenish.PLANS else plan
    )
    require(
        q.get("muster")
        == ("rite" if plan in ("signal", "funded") else plan if plan in replenish.PLANS else None),
        "variant mismatch",
    )
    require(q.get("returnAt") == (None if plan in HANDS else expected), "different signal")


def append(tables, snapshots, plan, k, obs):
    require((plan, k) not in snapshots, "duplicate record")
    snapshots[plan, k] = obs
    tables["cases"].append({"plan": plan, **obs})


def summarize(tables, snapshots):
    aggregate = defaultdict(Counter)
    ledger = defaultdict(Counter)
    for (plan, (who, s, m, gate)), r in sorted(snapshots.items()):
        d = aggregate[m, gate, plan, who, sample(s)]
        d.update({k: r[k] for k in COLUMNS})
        d.update(n=1)
        if plan in HANDS and r["interrupted"]:
            t = ledger[m, gate, plan, who]
            t.update({k: r[k] for k in COLUMNS})
            t.update(n=1)
    for (mode, gate, plan, who), r in sorted(ledger.items()):
        tables["loss"].append(dict(mode=mode, gate=gate, plan=plan, who=who, **r))
    for (mode, gate, plan, who, batch), r in sorted(aggregate.items()):
        ref = aggregate[mode, gate, plan, "Ref", batch]
        require(
            r["n"] == ref["n"] == 64 and r["standing"] + r["down"] + r["dead"] == r["entered"] * 4,
            "lost opening",
        )
        tables["teams"].append(dict(mode=mode, gate=gate, plan=plan, who=who, sample=batch, **r))
        if who == "Cleric":
            tables["paired"].append(
                {
                    "mode": mode,
                    "gate": gate,
                    "plan": plan,
                    "sample": batch,
                    "low": r["low"] - ref["high"],
                    "high": r["high"] - ref["low"],
                    **{
                        x: r[x] - ref[x]
                        for x in (
                            "dead",
                            "allUp",
                            "pillar",
                            "escape",
                            "suppress",
                            "fifth",
                            "later",
                            "mass",
                            "deadSeat",
                            "deadScout",
                        )
                    },
                }
            )
    for mode in MODES:
        for gate in GATES:
            main = [("guard", "search"), ("search", "darts"), ("rays", "search")]
            if gate in ("now", "one"):
                main.extend(
                    [
                        ("plain", "save"),
                        ("plain", "prompt"),
                        ("plain", "delayed"),
                        ("save", "call"),
                        ("save", "last"),
                        ("last", "call"),
                        ("defer", "plain"),
                        ("plain", "rite"),
                        ("plain", "wave"),
                        ("plain", "pray"),
                        ("bare", "pray"),
                        ("rite", "funded"),
                        ("funded", "signal"),
                        ("call", "signal"),
                        ("save", "funded"),
                    ]
                )
            for a, z in main:
                tables["matched"].append(matched(snapshots, mode, gate, a, z))
                # The objective has its own unresolved intervals. Death at
                # the cutoff and number of achieved tasks are exact observations.
                for metric in ("score", "dead", "allUp", "pillar", "escape", "suppress", "fifth", "later"):
                    details = {}
                    for batch in BATCHES:
                        for who in GROUPS:
                            left = aggregate[mode, gate, a, who, batch]
                            right = aggregate[mode, gate, z, who, batch]
                            require(left["n"] == right["n"] == 64, "missing arms")
                            if metric == "score":
                                diff = right["low"] - left["high"], right["high"] - left["low"]
                            else:
                                diff = (right[metric] - left[metric],) * 2
                            details[who, batch] = diff
                    summed = {
                        who: tuple(sum(details[who, b][i] for b in BATCHES) for i in (0, 1)) for who in GROUPS
                    }
                    label = classify(summed["Cleric"], summed["Ref"])
                    own = summed["Cleric"]
                    ref = summed["Ref"]
                    flags = [classify(details["Cleric", b], details["Ref", b]) for b in BATCHES]
                    tables["direction"].append(
                        {
                            "mode": mode,
                            "gate": gate,
                            "old": a,
                            "new": z,
                            "metric": metric,
                            "ownLow": own[0],
                            "ownHigh": own[1],
                            "refLow": ref[0],
                            "refHigh": ref[1],
                            "netLow": own[0] - ref[1],
                            "netHigh": own[1] - ref[0],
                            "label": label,
                            "prior": flags[0],
                            "repeat": flags[1],
                            "both": int(all(z == label for z in flags)),
                        }
                    )


def controls(b):
    # Separate the last available pact slot, the *attempt* against a
    # pillar and the spell actually paid for. No knowledge of future actions.
    orders = b.get("orders", [])
    blocked = {r[0] for r in b.get("reactions", []) if r[2] == "countered"}
    first = next((o[0] for o in orders if o[3] == "relay-north" and o[1] == "wizard"), 5)
    attempts = {o[2] for o in orders if o[0] < first and o[3] == "dispel-pillar" and o[1] == "warlock"}
    paid = {
        a[0] for a in b.get("paid", []) if a[1] == "warlock" and a[4] == "Dispel Magic" and a[2] < first * 6
    }
    require(attempts == paid | (attempts & blocked) and not paid & blocked, "wrong pact spend")
    return {
        "command": first + 1 if first < 5 else 0,
        "lastBefore": int(b["begin"]["team"][2][7][4]) if "goal" in b else 0,
        "pactInterrupted": len(attempts & blocked),
        "pactPaid": len(paid),
    }


def eventlog(b, plan, tables):
    if "goal" not in b:
        return
    who, s, m, gate = trial.key(b["q"])
    t = trial.receipt(b)
    loss = t.get("loss")
    ticket = controls(b)
    if gate in ("now", "one") and plan not in HANDS:
        tables["spending"].append(
            {
                "mode": m,
                "who": who,
                "seed": s,
                "gate": gate,
                "plan": plan,
                **ticket,
                "contact": int(bool(loss)),
                "casters": "/".join(x[3] for x in b["reactions"] if x[2] == "countered"),
                "pactLeft": b["end"][2][7][4],
                "highPriest": b["end"][1][7][8] if who == "Cleric" else "",
                "ninth": b["end"][0][7][8],
                "signal": json.dumps(t.get("decisions", []), separators=(",", ":")),
            }
        )
    if not loss:
        return
    for z in b["air"]["turns"]:
        numbers = Counter()
        for action in z["moves"]:
            numbers[action["spell"]] += 1
            for q, spell, *_ in action["react"]:
                numbers[spell] += 1
        tables["engagement"].append(
            {
                "mode": m,
                "who": who,
                "seed": s,
                "gate": gate,
                "plan": plan,
                "turn": z["turn"] + 1,
                "at": z["turn"] * 6,
                "from": z["path"]["start"],
                "to": z["path"]["place"],
                "cost": z["path"]["cost"],
                "seen": "/".join(z["seen"]),
                "where": "/".join(z["positions"]),
                "fromHP": "/".join(map(str, z["before"])),
                "toHP": "/".join(map(str, z["after"])),
                "deaths": sum(z["dead"]),
                "rayPairs": numbers["Fire Ray"],
                "missiles": numbers["Magic Missile"],
                "balls": numbers["Fireball"],
                "shield": numbers["Shield"],
                "counter": numbers["Counterspell"],
                "dodge": numbers["Uncanny Dodge"],
                "interrupted": sum(bool(a.get("cancelled")) for a in z["moves"]),
            }
        )


def validate_geometry(mode, key, text):
    if text:
        raise RangeConflict(text)


def crosscheck(tables):
    rows = {(r["mode"], r["who"], r["seed"], r["gate"], r["plan"]): r for r in tables["spending"]}
    for (m, k, s, g, p), r in rows.items():
        if p != "prompt" or k != "Ref" or not r["command"]:
            continue
        match = rows[m, "Cleric", s, g, p]
        tables["countered"].append(
            {
                "mode": m,
                "seed": s,
                "gate": g,
                "refRound": r["command"],
                "refPaid": r["pactPaid"],
                "refInterrupted": r["pactInterrupted"],
                "clericPaid": match["pactPaid"],
                "clericInterrupted": match["pactInterrupted"],
                "clericRound": match["command"],
            }
        )


def outcome_witness(record):
    # Only the requested policy label and the prospective decision trace
    # are absent. Retain actual orders, time, positions, fees, dice,
    # inventory, earlier treatment and the entire observed aftermath.
    p = record["prefix"]
    signals = {k: x for k, x in p["response"].items() if k != "decisions"}
    return digest(
        {k: (x if k != "prefix" else {**p, "response": signals}) for k, x in record.items() if k != "q"}
    )


def narrow(a, b):
    if a["witness"] == b["witness"]:
        require(a["mask"] == b["mask"], "identical trajectory, different receipt")
        return 0, 0
    return b["low"] - a["high"], b["high"] - a["low"]


def matched(rows, mode, gate, a, z):
    group = defaultdict(Counter)
    for (policy, key), r in rows.items():
        who, _seed, m, k = key
        if a != policy or m != mode or k != gate:
            continue
        later = rows[z, key]
        lo, hi = narrow(r, later)
        group[who].update(n=1, same=int(r["witness"] == later["witness"]), low=lo, high=hi)
    c, r = group["Cleric"], group["Ref"]
    require(c["n"] == r["n"] == 128, "missing identical case test")
    return {
        "mode": mode,
        "gate": gate,
        "old": a,
        "new": z,
        "sameTeam": c["same"],
        "sameRef": r["same"],
        "teamLow": c["low"],
        "teamHigh": c["high"],
        "refLow": r["low"],
        "refHigh": r["high"],
        "netLow": c["low"] - r["high"],
        "netHigh": c["high"] - r["low"],
        "label": classify((c["low"], c["high"]), (r["low"], r["high"])),
    }
