"""Rebuild individual receipts, teammate and hero comparisons across the two level 13 days."""

import gzip
import json
import sys
from collections import Counter
from fractions import Fraction as F
from pathlib import Path

import rotate13 as driver
from power_grants import check
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest
from strength.adventure.volunteer_confirm import fresh
from strength.adventure.volunteer_crew import METRICS
from strength.adventure.volunteer_trios import DETAIL

from linked13 import LIFE, ROLES, read
from support_trial import PILOT

MASS = 10**12


def observation(data):
    road, end = data
    c = Counter()
    if road is not None:
        a, d = road[:2]
        require(not a & d and (a | d) <= 7, "militia")
        c.update(
            protected=a.bit_count(),
            killed=d.bit_count(),
            roadAction=int(bool(road[5] + road[6])),
        )
        c["militiaOpen"] = 3 - c["protected"] - c["killed"]
    if end is None:
        require(
            road
            and c["roadAction"]
            and (road[3] | road[4]) == 15
            and not road[3] & road[4],
            "not evacuated",
        )
        c.update(
            safe=road[3].bit_count(),
            dead=road[4].bit_count(),
            slots=road[7],
            leftBeforeFort=1,
        )
        c["pass"] = road[3]
        c["loss"] = road[4]
    else:
        status = dict(zip(DETAIL, end[0], strict=True))
        outcome = dict(zip(METRICS, end[1], strict=True))
        require(
            status["task"] <= outcome["delivery"] <= 1
            and not status["confirmed"] & status["loss"]
            and status["safe"] + status["dead"] + status["open"] == 4
            and status["loss"].bit_count() == status["dead"],
            "missing verdict",
        )
        for k in (
            "safe",
            "open",
            "dead",
            "slots",
            "mouth",
            "den",
            "acquired",
            "arrived",
            "clear",
            "reach",
            "paid",
            "portal",
        ):
            c[k] = status[k]
        c["pass"] = status["confirmed"]
        c["loss"] = status["loss"]
        c["delivered"] = outcome["delivery"]
        c["lateReceipt"] = outcome["delivery"] - status["task"]
    c["earned12"] = c["delivered"] * (9 if road else 12) + c["protected"]
    require(0 <= c["earned12"] <= 12, "partial credit")
    return c


def events(v, role, slot, crew, care):
    people = {}
    balance = {}
    wis = {}
    log = Counter()
    danger = set()
    waiting = set()
    reached = set()
    for phase, kind, who, *row in v:
        require(
            kind
            in (
                "begin",
                "fell",
                "up",
                "turn",
                "grant",
                "rest",
                "spark",
                "preserve",
                "muster",
                "spell",
                "rescue",
            ),
            "unrecognized event",
        )
        require(phase in ("road", "fort", "wait", "fork", "giant"), "replayed branch")
        if kind == "begin":
            name = crew[who].split(":")[0].split("/")[0]
            require(
                row[0] == name
                and who not in people
                and type(who) is int
                and who in range(4),
                "wrong actor",
            )
            people[who] = name
        if kind == "fell":
            require(who in people and row[0] > 0, "not a casualty")
            danger.add(who)
            waiting.discard(who)
            log["falls"] += 1
            log[phase + "Falls"] += 1
        if kind == "up" and who in danger:
            require(row[0] > 0, "not revived")
            reached.add(who)
            waiting.add(who)
            log["raised"] += 1
        if kind == "turn" and who in waiting:
            waiting.remove(who)
            log["recoveredTurn"] += 1
        if kind == "grant":
            require(
                care
                and who not in balance
                and people[who] == "Cleric"
                and row[0] == (who == slot and role == LIFE)
                and row[2] == 3,
                "unauthorized",
            )
            balance[who] = 3
            wis[who] = row[1]
        if kind == "rest":
            require(
                who in balance and row == [balance[who], min(balance[who] + 1, 3)],
                "short rest",
            )
            balance[who] = row[1]
            log["recoverChannel"] += int(row[0] < row[1])
        if kind in ("spark", "preserve"):
            before, after, targets, spells = row
            require(
                len(spells) == 9 and all(type(t) is int and t >= 0 for t in spells),
                "illegal spell inventory",
            )
            require(
                who in balance
                and balance[who] == before == after + 1
                and after >= 0
                and targets
                and len(set(q[0] for q in targets)) == len(targets),
                "payment",
            )
            balance[who] = after
            if kind == "preserve":
                require(
                    role == LIFE
                    and who == slot
                    and sum(x[4] for x in targets) <= 65
                    and any(x[1] == 0 for x in targets),
                    "domain",
                )
            else:
                require(
                    len(targets) == 1
                    and targets[0][0] != who
                    and 3 <= targets[0][4] - wis[who] <= 24,
                    "spark",
                )
            log[kind] += 1
            log[kind + "Hero" if who == slot else kind + "Ally"] += 1
            for patient, hp, new, maximum, amount, dist in targets:
                require(
                    isinstance(patient, int)
                    and patient in range(7)
                    and 0 <= dist <= 30
                    and 0 <= hp < new == min(hp + amount, maximum),
                    "false range",
                )
                if kind == "preserve":
                    require(new * 2 <= maximum, "half")
                    log["extraPatients"] += int(hp > 0)
                    log["extraHP"] += (new - hp) * int(hp > 0)
                log[kind + "HP"] += new - hp
        if kind == "muster":
            q, spell, n, ordinary, before, after, cap, x, y, extra, maximum = row
            require(
                n in (1, 2, 3)
                and spell in ("Healing Word", "Cure Wounds")
                and extra == (2 + n if role == LIFE and who == slot else 0)
                and after == min(cap, before + max(1, ordinary + extra))
                and (
                    q == who
                    and y == after
                    or q != who
                    and y == min(maximum, x + extra * int(after > before))
                ),
                "healing ledger",
            )
            if extra:
                log["musterCast"] += 1
                log["musterReal"] += after - min(cap, before + max(1, ordinary))
                if q != who:
                    log["musterSelf"] += y - x
        if kind == "spell":
            q, spell, ordinary, before, after, cap, x, y = row
            require(
                role == LIFE and who == slot and before <= after <= cap, "wrong caster"
            )
            require(
                ordinary > 0
                and after >= min(cap, before + ordinary)
                and (q == who or y >= x),
                "unearned treatment",
            )
            log["spellTargets"] += 1
            log["spellRecovered"] += after - before
            log["spellExtra"] += after - min(cap, before + max(1, ordinary))
            if q != who:
                log["spellSelf"] += y - x
    require(
        set(people) == set(range(4))
        and (not care or set(balance) == {i for i in people if people[i] == "Cleric"}),
        "missing actor",
    )
    log["atRisk"] = bool(danger)
    log["heroDown"] = slot in danger
    log["allyDown"] = bool(danger - {slot})
    log["everUp"] = bool(reached)
    log["anyTurn"] = log["recoveredTurn"] > 0
    log["anySpark"] = log["spark"] > 0
    log["anyPreserve"] = log["preserve"] > 0
    return log


def table(where):
    manifest = read(where / "accepted.json")
    bindings = read(where / "binding.json")
    meta = bindings["meta"]
    cfg = bindings["control"]
    require(
        bindings["seal"] == manifest["seal"] == digest(cfg)
        and cfg["cards"] == digest(meta)
        and not manifest["eligible"],
        "wrong metadata",
    )
    rows = [k for _, _, batch in manifest["jobs"] for k in batch]
    expect = PILOT if manifest["smoke"] else list(range(572))
    require(
        sorted(j for j, sig in rows) == sorted(expect)
        and digest(fresh()) == digest(meta["world"]),
        "incomplete",
    )
    return meta, cfg["arm"], dict(rows), bindings["seal"]


def open_run(path, roster, j):
    meta, mode, proofs, seal = roster
    f = json.loads(gzip.decompress((path / f"{j}.gz").read_bytes()))
    require(proofs[j] == f["proof"] == digest(f["batch"]), "wrong receipt")
    index, case, records, tracks = f["batch"]
    require(
        index == j and case == meta["world"][j] and len(records) == 68, "wrong inputs"
    )
    seed, slot, picks = meta["opening"][j]
    require(seed == case[0] and case[1][slot] == 0, "roster")
    totals = Counter()
    out = {}
    for r, v in zip(records, tracks, strict=True):
        name, b, w, mode_grid, scenario, stamp, answer, tr, payments = r
        k = (name, mode_grid, scenario)
        pick = meta["byRole"][name][b]
        require(
            type(b) is int
            and b >= 0
            and mode_grid in driver.BOTH
            and scenario in ("station", "colossus")
            and name in ROLES
            and (k, b) not in out
            and F(meta["inputs"][pick][3]) * MASS == w
            and bool(answer[0] is None) == (scenario == "colossus"),
            "unpaired card",
        )
        check(name, slot, payments, profile=b, share=w)
        crew = list(picks)
        crew[slot] = pick
        c = observation(answer)
        c.update(events(v, name, slot, crew, mode == "care"))
        c.update(
            heroSafe=int(bool(c.pop("pass") & (1 << slot))),
            heroDead=int(bool(c.pop("loss") & (1 << slot))),
        )
        c["allySafe"] = c["safe"] - c["heroSafe"]
        c["allyDead"] = c["dead"] - c["heroDead"]
        c["deliveredRisk"] = c["delivered"] * int(c["atRisk"])
        for source in ("atRisk", "allyDown", "heroDown"):
            c["earnedWhen" + source] = c["earned12"] * int(c[source])
        totals[k] += w
        out[k, b] = (w, c)
    require(
        len(out) == 68 and len(totals) == 12 and set(totals.values()) == {MASS},
        "partial panel",
    )
    return out


if __name__ == "__main__":
    path = Path(sys.argv[1])
    roster = table(path)
    for j in roster[2]:
        try:
            batch = open_run(path, roster, j)
        except Exception:
            print(j)
            raise
    print("verified", len(roster[2]), roster[1])
