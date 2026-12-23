"""Close the local town episode and its stress controls without changing ranking weights."""

from collections import Counter, defaultdict
from fractions import Fraction as F

from . import grid_policy as grid
from . import raiders_report as prior
from . import raiders_tables as original
from . import town_clock, town_heat, town_watch
from .chain_catalog import require
from .margin_review import LABELS, classify
from .town_handoff import FOLK, HEROES
from .validation import encode

ARMS = tuple(t for t in prior.NAMES if t != "previous")


def identity(r):
    return r["grid"], int(r["seed"]), r["side"], r["trial"]


def close(row, s, last, mode):
    # Keep the old observation intact. The action ledger, property and dice
    # already belong to one deployment, including when the priest was replaced.
    require(
        (last is not None) == town_watch.eligible(row)
        and bool(s["alive"]) == bool(row["standing"])
        and int(row["at"]) == s["now"],
        "wrong handoff",
    )
    who = row["partyStatus"]
    final = list(who)
    positions = [list(v[1:3]) for v in s["loc"]]
    vitals = [v[2] for v in s["end"]]
    require(len(who) == len(s["end"]) == 4, "invalid party")
    for k, (member, loc) in enumerate(zip(s["end"], s["loc"], strict=True)):
        require(
            member[0] == loc[0] == HEROES[k]
            and member[3] == (who[k] == "D")
            and ((who[k] not in "AH") or (loc[3] == "south-safe" and not s["alive"])),
            "unreconciled initial state",
        )
    start = {
        "seed": int(row["seed"]),
        "grid": row["grid"],
        "part": row["part"],
        "side": row["side"],
        "trial": row["trial"],
        "weather": mode,
    }
    log = []
    weather = ()
    if last:
        log, weather = town_clock.continue_scene(s, last, int(row["seed"]), mode)
    data = Counter()
    left = []
    wake = []
    timing = []
    folk = {r[0]: r for r in s["arriving"]}
    require(
        set(folk) == set(FOLK)
        and sum(t[1] is not None for t in folk.values()) == int(row["arrived"]),
        "lost receipt",
    )
    eligible = 0
    for action in log:
        town_clock.certify(action)
        patient = action["who"]
        result = action["result"]
        crew = patient in HEROES
        place = HEROES.index(patient) if crew else None
        role = "crew" if crew else "resident"
        if action["contact"] is not None:
            require(
                mode != "local"
                and action["contact"] < action["due"]
                and action["ready"] is None
                and action["exit"] is None,
                "reactivated old timer",
            )
            data[role + "Hit"] += 1
        require(
            not (action["slots"] or action["hitDice"] or action["items"]),
            "invented restoration or payment",
        )
        if crew:
            require(
                who[place] in "SH" and action["outside"] == (who[place] == "H"),
                "unknown starting zone",
            )
            if who[place] == "S":
                eligible += 1
            vitals[place] = action["hpAfter"]
            positions[place] = list(action["to"])
            if result == "sheltered":
                require(
                    who[place] == "H" and action["hpAfter"] == 1, "not delivered asleep"
                )
                final[place] = "A"
            if result == "dead":
                require(
                    who[place] == "S" and action["damage"][-1][-1], "unverified death"
                )
                final[place] = "D"
            elif result == "exited":
                require(who[place] == "S", "duplicate rescue")
                final[place] = "A"
                left.append(action["exit"])
            if action["ready"] is not None:
                wake.append(action["ready"])
                data["scheduledSeconds"] += action["ready"] - action["at"]
                data["afterSeconds"] += action["ready"] - s["now"]
                if result == "sheltered":
                    data["wakeInSafety"] += 1
                if result == "exited":
                    data["exitSeconds"] += action["exit"] - action["ready"]
                    data["feet"] += 5 * len(action["steps"])
        else:
            before = folk[patient]
            require(
                not before[4] and before[1] is None and before[2] == "town",
                "already delivered",
            )
            data["laterResidents"] += int(result == "exited")
            data["lostResidents"] += int(result == "dead")
        timing.append(
            start
            | {
                "actor": patient,
                "result": result,
                "since": action["at"],
                "hours": action["hours"],
                "due": action["due"],
                "ready": action["ready"],
                "depart": action["begin"],
                "arrival": action["exit"],
                "stood": action["stand"],
                "walk": len(action["steps"]) * 5,
                "atRisk": action["contact"],
                "guardCount": len(action["guards"]),
                "record": encode(action).decode(),
            }
        )
    if last:
        require(eligible == int(row["clearStable"]), "lost stable crew")
    status = "".join(final)
    safe = sum(c in "AH" for c in final)
    dead = status.count("D")
    alone = int(final[1] in "AH")
    reached = int(row["arrived"]) + data["laterResidents"]
    added = data["laterResidents"] + data["lostResidents"]
    active = any(h[2] > 0 and not h[3] for h in s["end"])
    firstReady = s["now"] if active else min(wake, default=None)
    require(
        safe == int(row["safe"]) + len(left)
        and dead >= int(row["dead"])
        and safe + dead <= 4
        and reached <= 8
        and added <= int(row["residentOpen"]),
        "transfer counted twice",
    )
    lo, hi = original.score(
        row | {"arrived": reached, "arrivalOpen": int(row["arrivalOpen"]) - added}
    )
    require(
        hi >= lo >= original.score(row)[0] and hi <= original.score(row)[1],
        "changed paid goal or deadline",
    )
    healing = [a for a in s["care"] if a["action"] in ("Healing Word", "Cure Wounds")]
    receipt = dict(
        immediate=int(row["safe"]),
        escapedLate=len(left),
        survivors=safe,
        deaths=dead,
        unresolved=4 - safe - dead,
        lostLater=dead - int(row["dead"]),
        selfSafe=alone,
        alliesSafe=safe - alone,
        selfNow=int(row["selfSafe"]),
        alliesNow=int(row["othersSafe"]),
        woke=len(wake),
        full=int(safe == 4),
        allDead=int(dead == 4),
        allDown=int(not active),
        regained=int(not active and bool(wake)),
        immediateAll=int(int(row["safe"]) == 4),
        freshDanger=int(bool(s["alive"])),
        booked=s["used"],
        healSpell=len(healing),
        healedHP=sum(m["restored"] for m in healing),
        careChecks=sum(t["action"] == "aid-check" for t in s["care"]),
        lifts=sum(t["action"] == "aid-lift" for t in s["care"]),
        timelyResidents=int(row["arrived"]),
        reached=reached,
        atSafety=int(row["residentAlive"]) + data["laterResidents"],
        residentDeaths=int(row["residentDeaths"]) + data["lostResidents"],
        residentOpen=int(row["residentOpen"]) - added,
        kept=int(row["kept"]),
        message=int(row["message"]),
        low=lo,
        high=hi,
        **{
            name: data[name]
            for name in (
                "crewHit",
                "residentHit",
                "scheduledSeconds",
                "afterSeconds",
                "exitSeconds",
                "wakeInSafety",
                "feet",
                "laterResidents",
                "lostResidents",
            )
        },
    )
    require(
        receipt["atSafety"] + receipt["residentDeaths"] + receipt["residentOpen"] == 8,
        "residents lost",
    )
    evidence = {
        "initial": who,
        "final": status,
        "at": s["now"],
        "positions": encode(positions).decode(),
        "vitals": encode(vitals).decode(),
        "firstReady": firstReady,
        "lastArrival": max(left, default=None),
        "slots": encode([v[7] for v in s["end"]]).decode(),
        "history": row["actionStamp"],
        "wind": encode(weather).decode(),
    }
    return start | receipt | evidence, timing


KEYS = [
    "seed",
    "grid",
    "part",
    "side",
    "trial",
    "weather",
    "initial",
    "final",
    "at",
    "positions",
    "vitals",
    "firstReady",
    "lastArrival",
    "slots",
    "history",
    "wind",
]
METRICS = (
    "immediate",
    "survivors",
    "selfSafe",
    "alliesSafe",
    "deaths",
    "reached",
    "task",
)


def totals(rows, rulers=grid.MODES):
    names = [k for k in rows[0] if k not in KEYS]
    groups = defaultdict(Counter)
    seen = set()
    per_case = defaultdict(dict)
    for r in rows:
        k = identity(r) + (r["weather"],)
        g, seed, side, arm, weather = k
        require(
            k not in seen
            and g in rulers
            and side in ("party", "ref")
            and arm in ARMS
            and weather in town_heat.MODES
            and r["part"] in ("A", "B")
            and 1 <= seed - {"A": 35122200, "B": 36122200}[r["part"]] <= 24,
            "unexpected denominator",
        )
        seen.add(k)
        values = {p: int(r[p]) for p in names}
        require(
            min(values.values()) >= 0
            and values["survivors"] + values["deaths"] + values["unresolved"] == 4
            and values["survivors"]
            == values["selfSafe"] + values["alliesSafe"]
            == values["immediate"] + values["escapedLate"]
            and values["atSafety"] + values["residentDeaths"] + values["residentOpen"]
            == 8
            and values["reached"] <= 8
            and values["high"] <= 800,
            "bad local result",
        )
        for p in (r["part"], "all"):
            d = groups[g, p, arm, weather, side]
            d["n"] += 1
            d.update(values)
        per_case[g, seed, arm, weather][side] = values
    require(
        len(seen) == 96 * len(rulers) * len(ARMS) * len(town_heat.MODES),
        "incomplete study",
    )
    summaries = []
    for (g, p, t, w, s), d in sorted(groups.items()):
        require(d["n"] == (48 if p == "all" else 24), "missing openings")
        summaries.append(
            dict(
                grid=g,
                part=p,
                trial=t,
                weather=w,
                side=s,
                **d,
                lowMean=F(d["low"], 8 * d["n"]),
                highMean=F(d["high"], 8 * d["n"]),
            )
        )
    pairs = []
    for (g, seed, arm, w), v in sorted(per_case.items()):
        a, b = v["party"], v["ref"]
        pairs.append(
            dict(
                grid=g,
                seed=seed,
                trial=arm,
                weather=w,
                low=F(a["low"] - b["high"], 8),
                high=F(a["high"] - b["low"], 8),
                **{
                    k: a[k] - b[k]
                    for k in (
                        "immediate",
                        "survivors",
                        "deaths",
                        "unresolved",
                        "selfSafe",
                        "alliesSafe",
                        "reached",
                        "healedHP",
                    )
                },
            )
        )
    return groups, summaries, pairs


def compare(groups, rulers=grid.MODES):
    hist = defaultdict(Counter)
    rows = []

    def read(bucket, k):
        if k == "task":
            return F(bucket["low"], 8), F(bucket["high"], 8)
        return (bucket[k], bucket[k])

    def sub(a, b):
        return a[0] - b[1], a[1] - b[0]

    tests = [
        (a, "local", b, "local") for a, b in original.PAIRS if "previous" not in (a, b)
    ]
    tests.extend((a, w, a, "local") for a in ARMS for w in town_heat.MODES[1:])
    require({k[0] for k in groups} == set(rulers), "unverified grid comparison")
    for g in rulers:
        for p in ("all", "A", "B"):
            for a, w, b, z in tests:
                for name in METRICS:
                    lhs, rhs, prev, other = [
                        read(groups[g, p, t, fire, s], name)
                        for t, fire in ((a, w), (b, z))
                        for s in ("party", "ref")
                    ]
                    ours, theirs = sub(lhs, prev), sub(rhs, other)
                    kind = classify(ours, theirs)
                    effect = sub(ours, theirs)
                    if p != "all":
                        hist[a, w, b, z, name][kind] += 1
                    rows.append(
                        {
                            "grid": g,
                            "part": p,
                            "trial": a,
                            "weather": w,
                            "base": b,
                            "against": z,
                            "metric": name,
                            "teamLo": ours[0],
                            "teamHi": ours[1],
                            "refLo": theirs[0],
                            "refHi": theirs[1],
                            "changeLo": effect[0],
                            "changeHi": effect[1],
                            "direction": kind,
                        }
                    )
    history = prior.rows("history")
    for (a, w, b, z, m), c in sorted(hist.items()):
        history.append(
            {
                "scope": f"last/{a}:{w}/{b}:{z}/{m}",
                "n": sum(c.values()),
                **{k: c[k] for k in LABELS},
            }
        )
    return rows, history
