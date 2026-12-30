"""Keep opportunity counts and paired score denominators distinct."""

import json
from collections import Counter

from . import afterguard_exact as exact
from . import afterguard_policy as policy
from . import sortie_results as previous
from .chain_catalog import require
from .sortie_report import PUBLIC
from .timely_review import REF, identity
from .validation import digest

SEEDS = previous.BATCHES
STATS = previous.RATES
PROFILES = ("prior", "handoff", "actual")
LIMITS = tuple(f"limit{n}" for n in range(1, 5))
EXACT = tuple(f"exact{n}" for n in range(1, 5))
EXTRAS = (
    "arrival",
    "changed",
    "saving",
    "saved",
    "rolls",
    "freed",
    "differentSlots",
    "out",
    "clear",
    "waiting",
    "afterDeath",
    "asleep",
    "returned",
    "missed",
    "newly",
    "lost",
    "unresolved",
    *LIMITS,
    *EXACT,
    *(f"miss{n}" for n in range(1, 5)),
)
SCALE = exact.UNIT


def check(r):
    require(
        r["canWait"]
        and r["care"] >= 0
        and r["watch"]
        and not any(r[k] for k in ("threats", "pending", "dying", "ongoing")),
        "no secure watch",
    )
    require(r["ready"] >= r["clear"] and r["stable"] == len(r["timeline"]), "lost patient")
    slots = set()
    for i, s, d, t, old in r["timeline"]:
        require(
            i not in slots
            and 0 <= s <= r["ready"]
            and t == policy.due(s, d)
            and s + policy.HOUR > r["ready"] + r["care"],
            "invalid or overlapping care",
        )
        slots.add(i)
    require(r["combinations"] == 4 ** sum(i < 4 or i == r["nor"] for i in slots), "recovery combinations")
    require(
        sum(v[-1] for v in r["timeline"]) == r["rolls"] and r["met"] == r["allDice"], "different completion"
    )
    if r["met"]:
        require(
            r["stage"] != "home"
            and r["action"] == r["ready"] + r["waited"] < r["finish"]
            and 0 <= r["speaker"] < 4
            and not r["deaths"] >> r["speaker"] & 1
            and (r["method"] == "own") == (r["speaker"] == r["courier"]),
            "missing speaker",
        )
        if r["waited"]:
            require(
                r["action"] in {x[3] for x in r["timeline"] if x[0] < 4 or x[0] == r["nor"]},
                "wait for an unrelated guard",
            )
    require(
        all(
            r[k] == int(r["met"] and r["finish"] <= r["clear"] + policy.HOUR * h)
            for h, k in enumerate(LIMITS, 1)
        ),
        "unpaid route",
    )
    require(
        [r[k] for k in EXACT] == sorted(r[k] for k in EXACT)
        and 0 <= r["exact1"] <= r["exact4"] <= SCALE * r["met"],
        "nonmonotone deadline",
    )
    for h, k in enumerate(EXACT, 1):
        require(0 <= r[k] + r[f"miss{h}"] <= SCALE * r["met"], "repeated opportunity")


def scan(folder, keys):
    records = json.loads((folder / "sums.json").read_bytes())
    out = {}
    for s, k, m, r in records:
        loc = s, keys[tuple(k)], m
        require(loc not in out, "duplicate checks")
        check(r)
        out[loc] = r
    return out, digest(records)


def paid(r):
    if not r or not r["met"]:
        return Counter()
    u = Counter({k: r[k] for k in (*LIMITS, *EXACT, *(f"miss{n}" for n in range(1, 5)))})
    u.update(
        waiting=int(bool(r["waited"])),
        asleep=int(r["method"] == "asleep"),
        afterDeath=int(r["method"] == "dead"),
        returned=r["keep"],
        missed=int(r["action"] <= r["clear"] + policy.HOUR < r["finish"]),
    )
    return u


def change(a, b, hero):
    team = b.bit_count() - a.bit_count()
    actor = (b >> hero & 1) - (a >> hero & 1)
    return Counter(team=team, personal=actor, others=team - actor)


def record(tables, prior, later, joined, keys):
    rev = {k: j for j, k in enumerate(keys)}
    then, h0 = scan(prior, rev)
    now, h1 = scan(later, rev)
    archive = json.loads((joined / "sums.json").read_bytes())
    totals = {}
    for row in previous.rows(PUBLIC / "batches.csv.gz"):
        if row["sample"] != "roster" or row["plan"] != "wait":
            continue
        k = tuple(row[t] for t in ("identity", "role", "variant"))
        for strategy in PROFILES:
            totals[k, strategy, row["mode"], int(row["batch"])] = Counter({k: int(row[k]) for k in STATS})
    require(len(totals) == len(keys) * 4 * len(PROFILES), "incomplete denominator")
    count = Counter()
    seen = set()
    for s, j, m, hero, safe, dead, met, away, slots, changed, r in archive:
        loc = s, j, m
        k = keys[j]
        require(loc not in seen and s // 10000 in SEEDS, "repeat location")
        seen.add(loc)
        past = then.pop(loc, None)
        observed = now.pop(loc, None)
        if not r["saves"] and not r["out"] and r["end"] == "cleared":
            require(observed is None and past is not None, "unexpected reuse")
            observed = past
        require(
            bool(observed) == (r["end"] == "cleared")
            and (
                not observed
                or (observed["met"], observed["finish"], observed["waited"], observed["deaths"])
                == (r["met"], r["at"], r["rest"], r["dead"])
            ),
            "changed corrected record",
        )
        if observed and r["out"]:
            require("restOnly" in observed and not r["met"], "unclassified visit")
            tables["following"].append({"seed": s, **identity(k), "mode": m, **observed["restOnly"]})
        for label, z in (("handoff", past), ("actual", observed)):
            if z:
                tables["events"].append(
                    {
                        "seed": s,
                        **identity(k),
                        "mode": m,
                        "plan": label,
                        **{
                            t: json.dumps(x, separators=(",", ":")) if type(x) is list else x
                            for t, x in sorted(z.items())
                            if t != "restOnly"
                        },
                    }
                )
        middle = past["met"] if past else 0
        first = totals[k, "prior", m, s // 10000]
        mid = totals[k, "handoff", m, s // 10000]
        end = totals[k, "actual", m, s // 10000]
        for a in (first, mid, end):
            a["arrival"] += 1
        first.update(out=away, clear=int(bool(past)), waiting=int(bool(past and past["rolls"] and met)))
        mid.update(out=away, clear=int(bool(past)), joined=middle - met)
        mid.update(paid(past))
        delta = change(safe, r["team"], hero)
        loss = r["dead"].bit_count() - dead.bit_count()
        delta.update(dead=loss, open=-loss - delta["team"], joined=r["met"] - met)
        end.update(delta)
        end.update(paid(observed))
        end.update(
            changed=changed,
            saving=int(bool(r["saves"])),
            saved=int(bool(r["freed"])),
            rolls=r["saves"],
            freed=r["freed"],
            differentSlots=int(slots != r["slots"]),
            out=r["out"],
            clear=int(bool(observed)),
            newly=int(r["met"] > middle),
            lost=int(r["met"] < middle),
            unresolved=int(r["end"] == "window"),
        )
        count.update(n=1, early=changed, ability=int(bool(r["saves"])), slots=int(slots != r["slots"]))
        if (
            r["team"] != safe
            or r["dead"] != dead
            or met != middle
            or r["met"] != middle
            or changed
            or r["out"] != away
        ):
            tables["changes"].append(
                {
                    "seed": s,
                    **identity(k),
                    "mode": m,
                    "hero": hero,
                    "saves": r["saves"],
                    "succeeded": r["freed"],
                    "prefix": changed,
                    "originalSlots": slots,
                    "currentSlots": r["slots"],
                    "priorSafe": safe,
                    "nowSafe": r["team"],
                    "priorDead": dead,
                    "nowDead": r["dead"],
                    "priorHome": away,
                    "nowHome": r["out"],
                    "priorMet": met,
                    "handoff": middle,
                    "actual": r["met"],
                }
            )
    require(not then and not now and len(archive) == 95936, "incomplete sample")
    for (k, case, m, b), r in sorted(totals.items()):
        require(
            r["team"] + r["open"] + r["dead"] == 1144
            and r["personal"] + r["others"] == r["team"]
            and 0 <= r["joined"] <= r["arrival"] <= 286,
            "missing or duplicate people",
        )
        if case != "prior":
            require(
                0 <= r["limit1"] <= r["limit2"] <= r["limit3"] <= r["limit4"] <= r["joined"],
                "deadline inversion",
            )
        tables["batches"].append(
            {**identity(k), "mode": m, "batch": b, "plan": case, **{a: r[a] for a in (*STATS, *EXTRAS)}}
        )
        if b != SEEDS[0]:
            continue
        z = Counter(r)
        z.update(totals[k, case, m, SEEDS[1]])
        ref = Counter(totals[REF, case, m, b])
        ref.update(totals[REF, case, m, SEEDS[1]])
        tables["roster"].append(
            {
                **identity(k),
                "mode": m,
                "plan": case,
                "n": 572,
                **{a: z[a] for a in (*STATS, *EXTRAS)},
                **{a + "Net": z[a] - ref[a] for a in (*STATS, *LIMITS, *EXACT)},
            }
        )
    tables["history"] = previous.rows(PUBLIC / "history.csv")
    start = len(tables["history"])
    previous.secure_checks.direction(
        tables, "tax-watch", totals, REF, [("prior", "handoff"), ("handoff", "actual")], STATS, SEEDS
    )
    pressure = {}
    for (k, plan, m, b), r in totals.items():
        if plan != "actual":
            continue
        pressure[k, "actual", m, b] = {"joined": SCALE * r["joined"]}
        for p in EXACT:
            pressure[k, p, m, b] = {"joined": r[p]}
    previous.secure_checks.direction(
        tables, "tax-clock", pressure, REF, [("actual", p) for p in EXACT], ("joined",), SEEDS
    )
    new = tables["history"][start:]
    require(
        len(tables["opposite"]) == sum(x["opposite-up"] + x["opposite-down"] for x in new), "missed reversal"
    )
    return {
        "data": [h0, h1, digest(archive)],
        "counts": dict(count),
        "comparisons": sum(x["n"] for x in new),
        "opposite": len(tables["opposite"]),
        "both": sum(r["both"] for r in tables["opposite"]),
    }
