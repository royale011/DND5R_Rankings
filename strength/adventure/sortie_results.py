"""Review paired changes; station opportunities are never the scoring denominator."""

import csv
import gzip
import json
from collections import Counter, defaultdict
from itertools import product

from . import patrol_review, secure_checks
from . import sortie_choices as choices
from . import sortie_repeat as repeat
from . import sortie_trials as trials
from .chain_catalog import require
from .grid_policy import MODES, consistent
from .lifeline_grid import feet
from .timely_review import REF, identity
from .validation import digest

ARM = ("old", *trials.PLANS, "concentration")
BATCHES = (762713, 762721)
RATES = ("team", "personal", "others", "dead", "open", "joined")
OBS = (
    *RATES,
    "arrival",
    "out",
    "paid",
    "scroll",
    "slot",
    "arrived",
    "blocked",
    "on",
    "off",
    "similar",
    "mishap",
    "care",
    "hp",
    "clear",
    "leader",
    "taken",
    "encounter",
    "fell",
    "restored",
    "handoff",
    "capable",
    "window",
    "forced",
    "kept",
    "returnClear",
    "wake",
    "returnMet",
    "changed",
)
PAIRS = (
    ("old", "wait"),
    ("wait", "fork"),
    ("wait", "gate"),
    ("wait", "concentration"),
    ("gate", "clearGate"),
    ("gate", "treat"),
    ("treat", "treatClear"),
    ("clearGate", "treatClear"),
)


def rows(path):
    with (
        gzip.open(path, "rt", encoding="utf-8-sig")
        if path.suffix == ".gz"
        else path.open(encoding="utf-8-sig")
    ) as fp:
        return list(csv.DictReader(fp))


def verify(data, mode):
    mark, old, initial, tick, end, inner, foes, arms = data
    original = dict(zip(trials.bank.fight.FIELDS, old, strict=True))
    require(len(mark) == 64 and original["station"] and not original["trip"], "changed site")
    if not arms:
        require(not end and initial["stop"] == "cleared", "discarded combat")
        return
    require(len(inner) == 5 and len(foes) == len(set(foes)) and "wait" in arms, "incomplete defence")
    require(bool(end) == (initial["stop"] == "home") and (not end or end >= tick), "missing arrival turn")
    require(
        set(trials.PLANS).intersection(arms) == (set(trials.PLANS) if initial.get("available") else {"wait"}),
        "missing or unexpected option",
    )
    require(initial["courier"] in range(4), "stone lost")
    for plan, r in arms.items():
        require(
            r["stop"] in ("window", "fallen", "cleared")
            and r["rounds"] >= 0
            and r["tick"] >= tick + r["rounds"]
            and 0 <= r["remaining"] <= 7 - len(foes),
            "reset clock",
        )
        require(
            sum(r[k] for k in ("guards", "guardDying", "guardDead", "guardStable")) == 4
            and sum(bool(r[k]) for k in ("norHP", "norDying", "norStable", "norDead")) == 1,
            "lost guard",
        )
        require(not r["safe"] & r["dead"] and 0 <= r["safe"] | r["dead"] <= 15, "invalid return party")
        require(
            r["courier"] == initial["courier"]
            and (
                not r["met"]
                or r["metNor"]
                and r["deliveredBy"] in range(4)
                and r["safe"] >> r["deliveredBy"] & 1
                and r["stop"] == "cleared"
                and r["norHP"] > 0
                and r["remaining"] == 0
                and (r["back"] or not end)
            ),
            "unproved delivery",
        )
        if r["method"] == "none":
            require(not r["back"] and not r["when"] and not r["travellers"], "free return")
            continue
        pay = r["payer"]
        require(
            end
            and r["travellers"] >> pay & 1
            and not (r["travellers"] & ~initial["passengers"])
            and r["when"] == end + 1 + int(plan in ("treat", "treatClear")),
            "double turn",
        )
        if r["method"] == "scroll":
            require(
                initial["withReader"]
                and pay == initial["reader"]
                and not original["laterScroll"]
                and not r["rank"],
                "borrowed scroll",
            )
        else:
            require(r["method"] == "slot" and initial["casters"] and 7 <= r["rank"] <= 9, "borrowed spell")
        require(
            r["location"] in ("on", "off", "similar") and all(3 <= v <= 30 for v in r["mishaps"]),
            "bad landing",
        )
        if r["location"] == "off":
            require(2 <= r["miles"] <= 24 and 1 <= r["direction"] <= 8, "unmeasured miss")
        if r["back"]:
            sites = list(map(tuple, r["feet"]))
            require(
                len(sites) == len(set(sites)) == r["travellers"].bit_count() and r["location"] == "on",
                "stacked travellers",
            )
            point = tuple(r["target"]) if r["target"] else (0, -28)
            consistent(all(feet(mode, point, t) <= 5 for t in sites), "out-of-range landing")
        require(not r["treatments"] or plan in ("treat", "treatClear"), "undeclared treatment")
        if plan == "fork":
            require(
                not r["target"] and r["waited"] == 1000 and (not r["back"] or r["tick"] >= r["when"] + 1000),
                "omitted walk",
            )
        else:
            require(r["target"] and r["target"][1] < 0 and not r["waited"], "hidden interior")
    if "treat" in arms:
        require(
            len({(arms[k]["location"], tuple(arms[k]["mishaps"])) for k in ("fork", "gate", "treat")}) == 1,
            "changed destination roll",
        )


def change(hero, base, r, end, offsite):
    safe, dead = base[0], base[1]
    delta = Counter()
    before = safe >> hero & 1
    delta.update(
        team=r["safe"].bit_count() - safe.bit_count(),
        dead=r["dead"].bit_count() - dead.bit_count(),
        personal=(r["safe"] >> hero & 1) - before,
        joined=r["met"] - base[4],
    )
    delta["others"] = delta["team"] - delta["personal"]
    delta["open"] = -delta["team"] - delta["dead"]
    delta.update(
        out=int(bool(end)),
        paid=int(r["method"] != "none"),
        scroll=int(r["method"] == "scroll"),
        slot=int(r["method"] == "slot"),
        arrived=r["back"],
        blocked=int(r["blocked"]),
        on=int(r["location"] == "on"),
        off=int(r["location"] == "off"),
        similar=int(r["location"] == "similar"),
        mishap=int(bool(r["mishaps"])),
        care=int(bool(r["treatments"])),
        hp=sum(z[-1] for z in r["treatments"]),
        clear=int(r["stop"] == "cleared"),
        leader=int(bool(r["norHP"])),
        taken=int(r["recovered"] > 0),
        encounter=int(bool(offsite)),
        fell=int(r["stop"] == "fallen"),
        window=int(r["stop"] == "window"),
        wake=int(bool(r["woke"])),
        restored=int(bool(offsite and r["met"])),
        handoff=int(bool(r["metNor"])),
        changed=int(safe != r["safe"] or dead != r["dead"] or base[4] != r["met"]),
        forced=int(bool(r["paidDoor"])),
        kept=r["force"],
        returnClear=int(bool(r["back"] and r["stop"] == "cleared")),
        returnMet=int(bool(r["met"] and end)),
    )
    return delta


def record(tables, totals, study, seed, key, mode, hero, packet):
    verify(packet, mode)
    mark, old, initial, tick, end, room, _foes, arms = packet
    if not arms:
        return
    names = identity(key)
    for plan in ARM[1:]:
        v = arms.get(plan, arms["wait"])
        row = totals[key, plan, mode, seed // 10000]
        row.update(change(hero, old, v, end, not end))
        row["capable"] += int(bool(initial.get("available")))
    for label, item in arms.items():
        if not end and not (item["stop"] != "fallen" or item["dead"] != old[1] or item["safe"] != old[0]):
            continue
        tables["events"].append(
            {
                "sample": study,
                "seed": seed,
                **names,
                "mode": mode,
                "plan": label,
                "travel": int(bool(end)),
                "departure": tick,
                "home": end,
                "norBefore": room[0],
                "beforeDead": old[1],
                "beforeSafe": old[0],
                "reader": initial["reader"],
                "able": initial.get("available", 0),
                "priorScroll": old[16],
                "priorSlot": old[15],
                "origin": mark,
                **{
                    k: (
                        json.dumps(value, separators=(",", ":"))
                        if isinstance(value, (list, tuple))
                        else value
                    )
                    for k, value in item.items()
                },
            }
        )


def groups(tables, study, totals):
    require(totals, "empty roster")
    for (k, arm, m, b), t in totals.items():
        require(
            t["n"] == 286
            and t["team"] + t["dead"] + t["open"] == 1144
            and t["team"] == t["personal"] + t["others"]
            and t["joined"] <= t["arrival"] <= 286
            and t["scroll"] + t["slot"] == t["paid"] == t["on"] + t["off"] + t["similar"]
            and t["arrived"] <= t["on"]
            and t["restored"] + t["returnMet"] == t["joined"] - totals[k, "old", m, b]["joined"],
            "unreconciled denominator",
        )
    for (k, arm, m, b), t in sorted(totals.items()):
        tables["batches"].append(
            {
                "sample": study,
                **identity(k),
                "plan": arm,
                "mode": m,
                "batch": b,
                **{col: t[col] for col in OBS},
            }
        )
        if b != BATCHES[0]:
            continue

        def combined(name, arm=arm, m=m):
            z = totals[name, arm, m, BATCHES[0]].copy()
            z.update(totals[name, arm, m, BATCHES[1]])
            return z

        record_, ref = combined(k), combined(REF)
        require(record_["n"] == ref["n"] == 572, "missing replacement")
        net = {a + "Net": record_[a] - ref[a] for a in RATES}
        tables[study].append(
            {
                **identity(k),
                "plan": arm,
                "mode": m,
                "n": 572,
                **{col: record_[col] for col in OBS},
                **net,
                "teamPP": round(25 * net["teamNet"] / 572, 6),
                "missionPP": round(100 * net["joinedNet"] / 572, 6),
                "lowerPP": round(25 * (net["teamNet"] - ref["open"]) / 572, 6),
                "upperPP": round(25 * (net["teamNet"] + record_["open"]) / 572, 6),
            }
        )
    secure_checks.direction(tables, "return-" + study, totals, REF, PAIRS, RATES, BATCHES)


def full(folder, earlier, keys, tables):
    records = json.loads((folder / "sums.json").read_bytes())
    source = json.loads((earlier / "fort/sums.json").read_bytes())
    require(digest(source) == patrol_review.public()["roster"], "invalid prior roster")
    allowed = {}
    for seed, entries in source:
        for j, m, _, _, cases in entries:
            if not cases[2][4]:
                key = seed, keys[j], m
                require(key not in allowed, "duplicate eligibility")
                allowed[key] = cases[2]
    totals = {}
    by = {(k[0], k[2]): k for k in keys}
    for line in rows(patrol_review.PUBLIC / "batches.csv.gz"):
        if line["arm"] != "opening":
            continue
        for arm in ARM:
            totals[by[line["identity"], line["variant"]], arm, line["mode"], int(line["batch"])] = Counter(
                {k: int(line[k]) for k in ("n", "arrival", *RATES)}
            )
    seats = {s: order.index(0) for s, order, _ in trials.bank.trial.cases("whole")}
    require(len(totals) == 548 * len(ARM) * 4 and len(seats) == 572, "partial coverage")
    for s, k, m, policy, packet in records:
        key = tuple(k)
        require(policy == "hold" and allowed.pop((s, key, m)) == packet[1], "incorrect resumption")
        record(tables, totals, "roster", s, key, m, seats[s], packet)
    require(not allowed, "no outcome")
    groups(tables, "roster", totals)
    return {"raw": digest(records), "n": len(records), "routes": len(keys) - 1}


def pilot(folder, earlier, keys, tables):
    records = json.loads((folder / "sums.json").read_bytes())
    prior = json.loads((earlier / "peek2/sums.json").read_bytes())
    expected = json.loads((patrol_review.PUBLIC / "look/audit.json").read_bytes())["raw"]
    require(digest(prior) == expected, "different look")
    allowed = {
        (s, n, m): r
        for s, items in prior
        for n, m, plan, r, _ in items
        if plan == "inspect" and r["stop"] in ("home", "offsite", "dead", "incapacitated")
    }
    keys = {k[0]: k for k in keys if k[0] in trials.bank.trial.study.CANDIDATES}
    totals = {}
    for line in rows(patrol_review.PUBLIC / "look/look.csv"):
        if line["plan"] != "inspect":
            continue
        for arm in ARM:
            z = Counter({k: int(line[k]) for k in ("n", "arrival", *RATES) if k in line})
            z["open"] = 1144 - z["team"] - z["dead"]
            totals[keys[line["identity"]], arm, line["mode"], int(line["batch"])] = z
    seats = {s: order.index(0) for s, order, _ in trials.bank.trial.cases("whole")}
    require(len(totals) == 15 * len(ARM) * 4, "incomplete class test")
    for s, n, m, policy, packet in records:
        q = allowed.pop((s, n, m))
        require(policy == "inspect" and all(packet[2][k] == v for k, v in q.items()), "wrong pilot")
        record(tables, totals, "pilot", s, keys[n], m, seats[s], packet)
        if not packet[4]:
            continue
        for arm in ("wait", "south", "quiver", "concentration"):
            r = packet[-1][arm]
            tables["defence"].append(
                {
                    "seed": s,
                    "identity": n,
                    "mode": m,
                    "plan": arm,
                    "stop": r["stop"],
                    "nor": r["norHP"],
                    "dead": r["norDead"],
                    "guards": r["guards"],
                    "enemies": r["remaining"],
                    "attacks": r["blows"],
                    "rounds": r["rounds"],
                    "retained": r["force"],
                }
            )
    require(not allowed, "lost sample")
    groups(tables, "pilot", totals)
    return {"raw": digest(records), "n": len(records)}


def fresh(folder, tables):
    source = json.loads((folder / "sums.json").read_bytes())
    registered = {s: (seats.index(0), trio) for s, seats, trio in repeat.schedule()}
    require(len(source) == len(registered) == 573, "incomplete checks")
    stats = defaultdict(Counter)
    plans = (*trials.PLANS, "treatLife", "treatClearLife")
    for s, h, trio, records in source:
        subject, crew = registered.pop(s)
        require(
            h == subject
            and list(crew) == trio
            and len(records) == 16
            and {(n, m) for n, m, *_ in records} == set(product(repeat.SUBJECTS, MODES)),
            "lost subject",
        )
        for n, m, base, arms in records:
            require(bool(arms) == bool(base[15] + base[16]), "missing traveller")
            if s != repeat.ORIGINAL:
                for plan in plans:
                    if plan.endswith("Life") and n != repeat.LIFE:
                        continue
                    c = stats[n, m, plan, s // 10000]
                    c["n"] += 1
                    c["transports"] += bool(arms)
                    c["opportunities"] += "fork" in arms
                    if arms:
                        r = arms.get(plan, arms["wait"])
                        c["paid"] += r["method"] != "none"
                        c["back"] += r["back"]
                        c["met"] += r["met"]
                        c["team"] += r["safe"].bit_count()
                        c["joined"] += r["met"]
                        c["care"] += bool(r["treatments"])
                    else:
                        c["team"] += base[0].bit_count()
                        c["joined"] += base[4]
            if not arms:
                continue
            for plan, r in arms.items():
                if plan not in plans:
                    continue
                require(
                    r["method"] == "none" or not (r["method"] == "scroll" and base[16]),
                    "duplicate second scroll",
                )
                tables["replication"].append(
                    {
                        "seed": s,
                        "sample": "case" if s == repeat.ORIGINAL else "new",
                        "identity": n,
                        "mode": m,
                        "plan": plan,
                        "method": r["method"],
                        "back": r["back"],
                        "mishap": sum(r["mishaps"]),
                        "healing": sum(z[-1] for z in r["treatments"]),
                        "treatment": json.dumps(r["treatments"], separators=(",", ":")),
                        "stop": r["stop"],
                        "norHP": r["norHP"],
                        "team": r["safe"].bit_count(),
                        "met": r["met"],
                        "attended": r["metNor"],
                        "deliveredBy": r["deliveredBy"],
                    }
                )
    require(not registered and all(c["n"] == 286 for c in stats.values()), "incomplete holdout")
    for (n, m, plan, b), c in sorted(stats.items()):
        ref = stats["Ref", m, plan.removesuffix("Life"), b]
        tables["repeat"].append(
            {
                "identity": n,
                "mode": m,
                "plan": plan,
                "batch": b,
                **{
                    key: c[key]
                    for key in (
                        "n",
                        "transports",
                        "opportunities",
                        "paid",
                        "care",
                        "back",
                        "met",
                        "team",
                        "joined",
                    )
                },
                "netTeam": c["team"] - ref["team"],
                "netMission": c["joined"] - ref["joined"],
            }
        )
    # Compare the same arms; do not present the targeted positive case as a third draw.
    direct = {(k, a, m, b): c for (k, m, a, b), c in stats.items() if a in trials.PLANS}
    secure_checks.direction(
        tables,
        "return-new",
        direct,
        "Ref",
        PAIRS[1:3] + PAIRS[4:],
        ("team", "joined"),
        repeat.FRESH,
    )
    return {"raw": digest(source), "seeds": repeat.FRESH, "case": repeat.ORIGINAL}


def disclosure(inputs, earlier, tables):
    speaking, lock = choices.tests(inputs, earlier, tables)
    for study, src, pairs, metrics in (
        (
            "language",
            speaking,
            [("rolled", "fill"), ("rolled", "speaker"), ("fill", "speaker"), ("sole", "everyone")],
            choices.METRICS,
        ),
        ("kit", lock, [("legacy", "pack"), ("pack", "loan"), ("loan", "buy")], ("try1", "try3", "try10")),
    ):
        count = len(tables["opposite"])
        secure_checks.direction(
            tables,
            "return-" + study,
            {(n, plan, m, b): v for (n, m, plan, b), v in src.items() if n != "13"},
            "Ref",
            pairs,
            metrics,
            choices.trial.fresh.SEEDS,
        )
        require(
            tables["history"][-1]["n"] == 14 * len({k[1] for k in src}) * len(pairs) * len(metrics),
            "skipped a preparation comparison",
        )
        for r in tables["opposite"][count:]:
            for z in ("first", "second", "refFirst", "refSecond", "net"):
                r[z] = str(r[z])
    return str(choices.language.chance())
