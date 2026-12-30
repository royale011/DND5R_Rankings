"""Reconstruct each payment independently. No point award for an unfinished chapter."""

import gzip
import json
import os
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path

from history_forms import BASE

from strength.adventure import chapter_endings, grid_policy
from strength.adventure.chain_catalog import require
from strength.adventure.local_mix import published
from strength.adventure.validation import digest, encode
from strength.storage import ROOT
from tools.adventure_exact.crown import audit

root = Path(os.environ["PHASE"])


def read(p):
    return json.loads(p.read_bytes())


def handoff(end, guest, grid):
    (
        boss,
        rounds,
        release,
        bearer,
        signed,
        log,
        left,
        surge,
        rerolls,
        luck,
        tokens,
        quake,
        final,
        curse,
        bless,
        party,
    ) = end
    require(0 <= boss <= 500 and 1 <= rounds <= 15 and (boss == 0) == release, "health")
    require(
        0 <= surge <= 2
        and 0 <= rerolls <= 3
        and 0 <= tokens <= 3
        and 5 == len(party)
        and all(0 <= hp <= cap for hp, cap, *_ in party),
        "resources",
    )
    if signed:
        require(
            type(bearer) is int
            and 0 <= bearer < 5
            and curse is None
            and len(log) == 5
            and log[:2] == [["release"], ["take", bearer]]
            and log[3:] == [["accept", "Bolvar"], ["place", bearer, "Bolvar"]],
            "transfer missing",
        )
        p = party[bearer]
        require(release and p[0] > 0 and not p[2] and not p[6], "no bearer")
        posts = [[-5, 0], [0, 10], [10, 5], [5, -5], [-5, 10]]
        occupied = posts + [[0, 0], [5, 5], [5, 0], [0, 5]]
        _, path, steps = log[2]
        require(
            path[0] == posts[bearer]
            and path[-1] == [0, -15]
            and all(q not in occupied and max(map(abs, q)) <= 15 for q in path[1:]),
            "departure",
        )
        distance = sum(
            abs(a - c) + abs(b - d) for (a, b), (c, d) in zip(path, path[1:])
        )
        grid_policy.consistent(
            distance == 5 * (len(path) - 1)
            and all(
                abs(a - c) + abs(b - d) == 5 for (a, b), (c, d) in zip(path, path[1:])
            ),
            grid + " handoff",
        )
        speed = guest[bearer] - 5 * p[4]
        require(speed * (steps - 1) < distance <= speed * steps, "carry speed")
    else:
        require(
            log == ([["release"]] if release else []) and bearer is None,
            "fake transfer",
        )
    accepted = chapter_endings.throne(
        arthas_dead=release,
        bolvar_safe=release,
        successor_sworn=signed,
        crowned="Bolvar" if signed else None,
        closed=False,
    )["ended"]
    require((accepted is True) == signed, "goal")
    return int(signed)


def actor(row, p, policy):
    reserve = policy == "control"
    account = Counter()
    cost = 0
    balance = p["slots"].copy()
    channel = p["channel"]
    cooldown = int(policy == "cooling")
    choices = {}
    for step, pick, urgent, hits, loss, left in row["decisions"]:
        require(step not in choices and not reserve, "spurious actor")
        choices[step] = pick
    grants = {(n, r): (l, b) for n, r, l, _, b, *_ in p["grants"]}
    active = {}
    spent = set()
    for t, name, route, target, cancel, rank, before, after, grant in row["ledger"]:
        if t:
            require(
                t in choices
                and t not in spent
                and (
                    choices[t].get("name"),
                    choices[t]["via"],
                    choices[t].get("target"),
                )
                == (name, route, target),
                "different choice",
            )
            spent.add(t)
        else:
            require(
                route == "slot" and name in ("Aid", "Death Ward") and not cancel,
                "preparation",
            )

        def current(rank, channel, cooldown):
            return [balance[rank - 1] if rank else None, channel, cooldown]

        require(
            not reserve and current(rank, channel, cooldown) == before, "wrong account"
        )
        if route == "channel":
            require(
                channel > 0
                and not rank
                and not cancel
                and name in ("Preserve Life", "Divine Spark")
                and (name == "Divine Spark" or name in p["features"]),
                "wrong pool",
            )
            channel -= 1
        else:
            require(
                grants.get((name, route)) == (rank, grant),
                "wrong spell or printed source",
            )
            if route == "slot":
                require(
                    name in p["prepared"] and balance[rank - 1] > 0, "no unpaid slot"
                )
                if not cancel:
                    balance[rank - 1] -= 1
            else:
                require(
                    route in ("grand", "intervention")
                    and cooldown == 0
                    and not row["cooldownFaces"]
                    if route == "intervention"
                    else route == "grand" and policy == "ready" and not cooldown,
                    "history",
                )
                if route == "grand":
                    require(
                        len(row["cooldownFaces"]) == 2
                        and all(1 <= n <= 4 for n in row["cooldownFaces"]),
                        "Wish cost",
                    )
                    cooldown = sum(row["cooldownFaces"])
                else:
                    cooldown = 1
                cost += 1
        require(current(rank, channel, cooldown) == after, "wrong payment")
        account[route] += 1
        account["veto/" + route] += int(cancel)
        if not cancel:
            active[t] = (name, route, rank)
    require(
        spent == {t for t, v in choices.items() if v["via"] != "hold"} and cost <= 1,
        "missing or duplicate action",
    )
    require(
        row["cooldown"] == cooldown
        and row["channel"] == channel
        and row["end"][6] == balance,
        "expired balance",
    )
    require(bool(row["cooldownFaces"]) == bool(account["grand"]), "free roll")
    pool = Counter()
    fort = Counter()
    selfs = set()
    trigger = set()
    for t, name, j, *vals in row["effects"]:
        cast, method, lv = active[t]
        if name == "Power Word Fortify":
            require(cast == name and len(vals) == 1 and vals[0] > 0, "extra temp")
            fort[t] += vals[0]
            continue
        before, cap, n, extra, gain, real = vals
        require(
            gain == min(cap - before, n + extra)
            and real == gain - min(n, cap - before),
            "overheal",
        )
        if name == "Blessed Healer":
            require(
                t not in selfs
                and name in p["features"]
                and j == 4
                and n == 2 + lv
                and method == "slot",
                "extra self",
            )
            selfs.add(t)
            account["selfHp"] += gain
        else:
            require(
                name == cast
                and extra
                == (
                    lv + 2
                    if method == "slot" and "Disciple of Life" in p["features"]
                    else 0
                ),
                "unfunded disciple",
            )
            if (
                method == "slot"
                and "Blessed Healer" in p["features"]
                and j != 4
                and gain
            ):
                trigger.add(t)
            if name == "Preserve Life":
                require(2 * (before + gain) <= cap, "over half")
            if name == "Heal":
                require(n == 70, "heal changed")
            if (
                name in ("Mass Cure Wounds", "Healing Word", "Divine Spark")
                and "Supreme Healing" in p["features"]
            ):
                require(
                    n
                    == {"Mass Cure Wounds": 40, "Healing Word": 8, "Divine Spark": 32}[
                        name
                    ]
                    + p["prime"],
                    "failed maximization",
                )
            if name in ("Mass Heal", "Preserve Life"):
                pool[t, name] += n
            account["discipleHp"] += real
        account["hp"] += gain
    require(
        trigger == selfs
        and all(v == 120 for v in fort.values())
        and all(
            n <= dict(**{"Preserve Life": 100, "Mass Heal": 700})[s]
            for (k, s), n in pool.items()
        ),
        "wrong shared effect",
    )
    account["saved"] = int(not reserve and not cost and policy != "cooling")
    account["temp"] = row["tempAbsorbed"]
    return account


def collect(tag):
    roster = read(root / "permissions.json")
    doc = read(root / "hands.json")
    original = read(ROOT / "docs/work-notes/exact-20261228/crown.json")
    bases = []
    validation = {g: {} for g in grid_policy.MODES}
    count = 0
    outputs = defaultdict(Counter)
    cases = []
    witness = []
    oldweights = [published(v["weight"]) for v in doc["Cleric"]] + [F(1)]
    modes = ("ready", "cooling", "ordinary")
    for j in range(572):
        z = json.loads(gzip.decompress((root / tag / (str(j) + ".gz")).read_bytes()))
        seed = z["seed"]
        require(
            z["i"] == j and seed == (58222001 if j < 286 else 60077001) + j % 286,
            "wrong seed",
        )
        speeds = [
            doc["Fighter"][0]["profile"]["speed"],
            doc["Barbarian"][int(seed % 8 == 0)]["profile"]["speed"],
            doc["Rogue"][0]["profile"]["speed"],
            30,
        ]
        require(
            set(v[0] for v in z["result"]) == set(grid_policy.MODES)
            and len(z["result"]) == 2,
            "grid",
        )
        for mode, old, adjusted, runs in z["result"]:
            validation[mode][j] = z["boards"][mode]
            bases.append([seed, mode, old])
            for row in (old, adjusted):
                require(len(row) == 19, "missing control")
            sums = defaultdict(Counter)
            for prev, v in [("old4", old), ("old3", adjusted)]:
                for idx, (end, _, _) in enumerate(v):
                    who = BASE if idx < 18 else "Ref"
                    sums[who, prev]["delivered"] += int(end[4]) * oldweights[idx]
            for (identity, options), card in zip(runs, roster["cards"], strict=True):
                name = card["name"]
                require(card["id"] == identity, "mismatched identity")
                portions = F(card["portion"])
                require(
                    tuple(a for a, b in options)
                    == (("control",) if name == "Ref" else modes),
                    "cleared state",
                )
                runsByMode = {}
                for variant, r in options:
                    p = card["cooling" if variant == "cooling" else "ready"]
                    trace = actor(r, p, variant)
                    if "records" in r:
                        require(len(r["records"]) == r["n"], "trace length")
                        witness.append([mode, name, identity, variant, r["sequence"]])
                    trace["delivered"] = handoff(r["end"], speeds + [p["speed"]], mode)
                    trace["confirmedDead"] = sum(
                        int(a[2]) for k, a in enumerate(r["end"][-1]) if k != 3
                    )
                    trace["standing"] = sum(
                        int(a[0] > 0 and not a[2])
                        for k, a in enumerate(r["end"][-1])
                        if k != 3
                    )
                    trace["mass"] = 1
                    runsByMode[variant] = trace
                    for k, v in trace.items():
                        sums[name, variant][k] += portions * v
                    count += 1
                if name != "Ref":
                    for key in ("ready", "cooling"):
                        diff = (
                            runsByMode[key]["delivered"]
                            - runsByMode["cooling" if key == "ready" else "ready"][
                                "delivered"
                            ]
                        )
                        sums[name, key]["onlyHere"] += int(diff > 0) * portions
                    for rule, ref in [
                        ("ordinary", "ordinary"),
                        ("grand", "ready"),
                        ("cooling", "cooling"),
                    ]:
                        for k, v in runsByMode[ref].items():
                            sums[name, "oldMix"][k] += (
                                F(card["source"][rule]["oldWeight"]) * v
                            )
            for (name, variant), c in sums.items():
                if variant not in ("old4", "old3"):
                    require(c["mass"] == 1, "weight")
                for wave in ("all", str(1 + j // 286)):
                    outputs[mode, wave, name, variant].update(c)
            cases.append([seed, mode, digest(runs)])
    require(
        digest(sorted(bases)) == original["measure"][0]["complete"],
        "different old trajectories",
    )
    geometry = grid_policy.choose(validation, audit)
    table = [
        dict(
            grid=g,
            batch=batch,
            role=r,
            opening=opening,
            n=572 if batch == "all" else 286,
            counts={k: str(v) for k, v in sorted(metric.items())},
        )
        for (g, batch, r, opening), metric in sorted(outputs.items())
    ]
    out = dict(
        previous=digest(sorted(bases)),
        geometry=geometry,
        witness=witness,
        results=digest(cases),
        cases=count,
        tables=table,
        rankEligible=False,
    )
    (root / (tag + "-audit.json")).write_bytes(encode(out))
    print(count, geometry, digest(out))
    for x in table:
        if x["grid"] == "square" and x["batch"] == "all":
            u = x["counts"]
            print(
                x["role"],
                x["opening"],
                *(
                    round(float(F(u.get(k, "0"))), 3)
                    for k in (
                        "delivered",
                        "intervention",
                        "grand",
                        "channel",
                        "onlyHere",
                        "saved",
                        "confirmedDead",
                    )
                ),
            )


if __name__ == "__main__":
    collect(sys.argv[1])
