"""Match on the opening first. Trace gain, risk and resources without giving a second award."""

from collections import Counter, defaultdict
from fractions import Fraction as F

from . import attempt_resolution as grading
from .corridor_report import csv
from .field_profiles import require
from .validation import digest

PILOT = "warlock"
SCOUT = "rogue"
WIZ = "wizard"
PAIR = {PILOT, SCOUT}


def changes(row, base):
    """An extra passenger is only additional relative to the non-entry plan."""

    def safe(r):
        return {
            t[0]
            for t in r["slots"]
            if t[2] > 0 and not t[3] and t[6] in ("vane", "square", "cove")
        }

    def dead(r):
        return {t[0] for t in r["slots"] if t[3]}

    now = safe(row)
    then = safe(base)
    fallen = dead(row)
    old = dead(base)
    support = row["relief"]
    mission = support["mission"] or {}
    passengers = set(mission.get("passengers", ())) - {WIZ}
    require(passengers <= now and passengers <= PAIR, "unproved evacuation")
    return {
        "extraPassengers": len(passengers - then),
        "alreadyBack": len(passengers & then),
        "scoutGain": len((now - then) & PAIR),
        "scoutLoss": len((then - now) & PAIR),
        "scoutDeaths": len(fallen & PAIR) - len(old & PAIR),
        "rescuerLost": int(WIZ in then - now),
        "rescuerDead": int(WIZ in fallen),
        "fewerDeaths": int(len(fallen) < len(old)),
        "moreDeaths": int(len(fallen) > len(old)),
        "leftAtEntrance": int(WIZ in now),
        "allOutside": int(len(now) == 4),
        "newDelivery": int(row["vane"] is True and base["vane"] is not True),
        "lostDelivery": int(row["vane"] is not True and base["vane"] is True),
        "dead": len(fallen),
        "outside": len(now),
        "priorDead": len(old),
        "priorOutside": len(then),
    }


def before_split(row, base):
    """For the same staffing, keeping an already-paid eye may change
    concentration. It cannot change an attack or a roll before arrival."""

    def normalized(events):
        for event in events:
            if event[2] == "round":
                yield [
                    *event[:4],
                    [([*v[:5], None, v[6]] if v[0] == WIZ else v) for v in event[4]],
                ]
            else:
                yield event

    require(
        all(
            row[k] == base[k]
            for k in ("victims", "roster", "checks", "knowledge", "touch", "seed")
        )
        and row["travel"][0] == base["travel"][0],
        "different approach",
    )
    a = row["battle"]["combat"]
    b = base["battle"]["combat"]
    require(
        a["order"] == b["order"]
        and row["battle"]["started"] == base["battle"]["started"],
        "changed initiative",
    )
    k = next((i for i, e in enumerate(a["tape"]) if e[2] == "split"), len(a["tape"]))
    limit = min(k, len(b["tape"]))
    require(
        list(normalized(a["tape"][:limit])) == list(normalized(b["tape"][:limit])),
        "changed pre-intervention history",
    )
    if k > limit:
        require(
            all(e[2] == "round" for e in a["tape"][limit:k])
            and row["backup"]["order"] in ("overdue", "standard"),
            "reopened settled actions",
        )
    if not row["relief"]["mission"]:
        require(
            len(b["tape"]) == k
            and base["vane"] == row["vane"]
            and row["paid"] == base["paid"]
            and row["slots"] == base["slots"],
            "different outcome without action",
        )


def environment(q):
    return "briefed" if q["world"]["survey"] else "earned"


def coordinates(q):
    w = q["world"]
    return environment(q), q["label"], w["seed"], w["situation"]["backup"]


def compare_guide(row, base):
    require(
        [e[1:] for e in row["checks"]] == [e[1:] for e in base["checks"]],
        "shifted Guide rolls",
    )


def pairing(mode, group, results):
    # Without the Wizard these particular orders have no funded second
    # caster. Reuse the executed reference only for this proven absence.
    cases = []
    deltas = []
    groups = defaultdict(Counter)
    contrasts = defaultdict(list)
    for key, (q, r) in group.items():
        env, block, seed, order, ref = key
        result, fields = results[key]
        base = group[env, block, seed, "stay", ref][1]
        compare_guide(r, base)
        if not ref and order not in ("follow", "stay"):
            before_split(r, base)
        if ref:
            require(
                r["vane"] == base["vane"]
                and not r["backup"]["gone"]
                and not r["relief"]["ledger"]
                and r["travel"] == base["travel"]
                and r["battle"]["combat"] == base["battle"]["combat"]
                and no_reserve_caster(r),
                "invented replacement ability",
            )
        who = "Ref" if ref else "Wizard"
        x = r["backup"]
        m = r["relief"]["mission"] or {}
        b = r["battle"]
        ending = b["ending"] or {}
        actions = Counter(z["key"] for z in r["relief"]["ledger"])
        fees = sum(int(t[3] > 0) for t in r["paid"]) + len(b["shields"])
        party = changes(r, base)
        seen = x["signal"]
        first = x["activated"]
        record = dict(
            grid=mode,
            brief=env,
            block=block,
            seed=seed,
            order=order,
            seat=who,
            state=result.state,
            **fields,
            low=result.attempt[0],
            high=result.attempt[1],
            survivalLow=result.survival[0],
            survivalHigh=result.survival[1],
            departure=first,
            signal=seen,
            decision=m.get("reason"),
            started=m.get("decided"),
            returned=m.get("returned"),
            combatStop=ending.get("at"),
            lastAt=r["worldAt"],
            delivered=int(r["vane"] is True),
            signalSeen=int(seen is not None),
            sent=int(bool(m)),
            back=int("returned" in m),
            denied=int(m.get("state") == "blocked"),
            passengers=max(0, len(m.get("passengers", [])) - 1),
            stabilizations=actions["medicine"],
            transfers=actions["transfer"],
            debits=fees,
            **party,
            trace=digest(r)
        )
        cases.append(record)
        for name in (block, "all"):
            counts = groups[mode, env, name, order, who]
            counts.update(
                n=1, **{s: int(record["disposition"] == s) for s in grading.Outcome}
            )
            counts.update(
                {
                    k: record[k]
                    for k in (
                        "signalSeen",
                        "sent",
                        "back",
                        "denied",
                        "passengers",
                        "debits",
                        "transfers",
                        "stabilizations",
                        *party,
                    )
                }
            )
        if ref:
            continue
        contrast = "follow" if order == "follow" else "stay"
        reference_key = (env, block, seed, contrast, True)
        peer = group[reference_key][1]
        compare_guide(r, peer)
        target, reference = results[reference_key]
        net = grading.contrast(result, target)
        net.update(
            routeLow=fields["routeLow"] - reference["routeHigh"],
            routeHigh=fields["routeHigh"] - reference["routeLow"],
            survivalLow=result.survival[0] - target.survival[1],
            survivalHigh=result.survival[1] - target.survival[0],
            pirateLow=fields["piratesLow"] - reference["piratesHigh"],
            pirateHigh=fields["piratesHigh"] - reference["piratesLow"],
        )
        for name in (block, "all"):
            contrasts[mode, env, name, order].append(net)
        deltas.append(
            dict(
                grid=mode,
                brief=env,
                block=block,
                seed=seed,
                order=order,
                reference=contrast,
                **net
            )
        )
    return cases, deltas, groups, contrasts


def no_reserve_caster(row):
    # The pilot cannot simultaneously be a caster on standby outside.
    return (
        row["roster"] == ["Ref", "Guard", "Bard", "Guide"]
        and not row["ready"]
        and all(not v[4] and not v[5] for v in row["slots"] if v[0] in (WIZ, "cleric"))
    )


def tables(groups, contrasts):
    totals = []
    pairs = []
    for (m, env, panel, plan, who), v in sorted(groups.items()):
        require(
            v["n"] == sum(v[state] for state in grading.Outcome)
            and v["passengers"] == v["extraPassengers"] + v["alreadyBack"],
            "overlapping claims",
        )
        totals.append(dict(grid=m, brief=env, block=panel, order=plan, seat=who, **v))
    for (m, env, panel, plan), rows in sorted(contrasts.items()):
        n = len(rows)
        require(
            n
            == {"replication": 128, "fresh": 64, "confirmation": 64, "all": 256}[panel],
            "partial comparison",
        )
        values = grading.group(rows)
        values.update(
            {k: sum((r[k] for r in rows), F()) / n for k in rows[0] if k not in values}
        )
        pairs.append(dict(grid=m, brief=env, block=panel, order=plan, n=n, **values))
    return {"groups.csv": csv(totals), "net.csv": csv(pairs)}
