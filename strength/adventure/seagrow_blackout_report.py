"""Reconstruct paired outcomes by seed. Do not assign a population frequency to either arm."""

import csv
import json
import sys
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path
from statistics import fmean

from strength.adventure import seagrow_blackout as sim
from strength.adventure.departure.routine_runner import load, save
from strength.adventure.field_profiles import require
from strength.adventure.live_pilot import encode, sha
from strength.storage import ROOT

HERE = Path(__file__).parent
ARMS = ("wait", "fuel", "waitFresh", "fuelFresh")
ROLES = ("regular", "translation", "reference")
CODE = ("seagrow_blackout.py", "seagrow_blackout.mjs", "fungi_aftercare.inc", "fungi_aftercare.mjs")
PATHS = {
    "reference": "ac7c66dd3a7206033c25cbaf4717caf484fd9ec0347c7b00dd0d469d2568aaee",
    "regular": "58bdd8a92e8d5401697396a273d8b69d5a0fb84ed2e16793de79aae5486b9657",
    "translation": "1efdf1883e57170abb9f9fdd0765b8f82e3ded65bc03c74462117196edaf799a",
}


def antecedents():
    return {str(f.relative_to(ROOT)): sha(f.read_bytes()) for _, f in sim.sources()}


def validate(z, base):
    require(
        (z["first"], z["prefix"]) == (base["first"], base["prefix"]),
        "different history at first incapacitation",
    )
    require(
        (z["fall"][0] if z["fall"] else None) == (base["fall"][0] if base["fall"] else None),
        "different position in initiative",
    )
    # A second actor can wake three seconds after the previous exchange.
    # As in the driver, only a full round of quiet permits a new order.
    quiet = sum(p["at"] - p["from"] >= 6 for p in z["pauses"])
    require(z["orders"] == (quiet if z["reroll"] else 0), "restart without a quiet period")
    require(
        z["swings"] <= 2 * z["pursuits"]
        and 0 <= z["stableHits"] <= z["hits"] <= z["swings"]
        and z["finishedBySnake"] <= z["hits"]
        and z["mode"] == "fuel"
        or (
            z["mode"] != "fuel"
            and not any(z[k] for k in ("swings", "hits", "stableHits", "pursuits", "finishedBySnake"))
        ),
        "invalid downed-target turn",
    )
    require(
        (not z["firstChase"] and not z["pursuits"])
        or z["first"] is not None
        and z["firstChase"] >= z["first"],
        "pursuit before collapse",
    )
    require(z["firstBite"] is None or z["firstBite"] >= z["firstChase"], "attack before pursuit")
    require(
        len(z["states"]) == 4
        and set(z["states"]) <= set("ADEHSU")
        and z["states"].count("A") == z["home"]
        and all((q == "D") == (p == "D") for q, p in zip(z["states"], z["casualties"])),
        "invalid survival record",
    )
    require(z["cutoff"] == (not z["verified"] or z["clock"] >= 129600), "time window mismatch")
    require(
        z["fieldTime"] <= z["clock"] <= 129600 and z["scheduled"] >= len(z["arrivals"]) + z["cancelled"],
        "invalid duration",
    )
    seen = set()
    for i, episode, start, end in z["arrivals"]:
        require(
            0 <= i < 4
            and episode >= 1
            and (i, episode) not in seen
            and end - start in (3600, 7200, 10800, 14400)
            and 0 <= start < end <= z["fieldTime"],
            "ineligible recovery",
        )
        seen.add((i, episode))
    for pause in z["pauses"]:
        require(
            z["first"] <= pause["from"] < pause["at"]
            and (pause["at"] >= 129600 or any(row[3] == pause["at"] for row in z["arrivals"])),
            "unexpected quiet interval",
        )
    if z["received"] is not None:
        require(
            z["opened"] is not None
            and z["received"] == z["awake"] == 64800
            and z["deliveryStatus"] == "received",
            "unproved gift",
        )
    require(
        z["delivered"] is None
        or z["received"] is not None
        and z["delivered"] > z["received"]
        and z["home"] > 0,
        "missing recipient",
    )
    require(
        not z["home"]
        or z["verified"]
        and (not z["active"] or z["released"] and "fire-snake" not in z["active"]),
        "unresolved pursuit",
    )
    if z["mode"] != "archive" and not z["cutoff"]:
        require("S" not in z["states"] and "U" not in z["states"], "not a completed state")


def expand(record, c):
    require("error" not in record, "execution fault")
    a = record["baseline"]
    o = c["old"]
    require(
        a["mode"] == "archive"
        and not a["reroll"]
        and not a["pauses"]
        and not a["arrivals"]
        and (a["states"], a["casualties"]) == (o["status"], o["endState"])
        and all(
            a[k] == o[k]
            for k in (
                "active",
                "hp",
                "opened",
                "rounds",
                "arrows",
                "refBow",
                "clock",
                "received",
                "delivered",
            )
        )
        and a["charges"] == o["charge"],
        "baseline drift",
    )
    validate(a, a)
    keys = {"index", "baseline"}
    result = {}
    for mode in ("wait", "fuel"):
        if a["first"] is None:
            result[mode] = result[mode + "Fresh"] = a
            continue
        keys.add(mode)
        require(
            mode in record and record[mode]["mode"] == mode and not record[mode]["reroll"],
            "missing paired branch",
        )
        z = result[mode] = record[mode]
        validate(z, a)
        if not z["pauses"]:
            result[mode + "Fresh"] = z
        else:
            k = mode + "Fresh"
            keys.add(k)
            require(
                k in record
                and record[k]["mode"] == mode
                and record[k]["reroll"]
                and record[k]["pauses"][0] == z["pauses"][0],
                "unmatched initiative comparison",
            )
            result[k] = record[k]
            validate(result[k], a)
    require(set(record) == keys, "unexpected treatment")
    for w, f in (("wait", "fuel"), ("waitFresh", "fuelFresh")):
        if not result[f]["pursuits"]:
            require(
                all(result[w][k] == v for k, v in result[f].items() if k != "mode"),
                "policy changed an unexposed path",
            )
    return result


def outcome(x):
    q = x["states"]
    alive = lambda a: a in "AHE"

    def frac(a):
        return sum(map(alive, a)) / len(a)

    return dict(
        gift=float(x["received"] is not None),
        delivered=float(x["delivered"] is not None),
        seat=frac(q[:1]),
        peers=frac(q[1:]),
        life=frac(q),
        allLiving=float(all(map(alive, q))),
        allHome=float(q == "AAAA"),
        returned=q.count("A") / 4,
        dead=float(q == "DDDD"),
        awakened=float(bool(x["arrivals"])),
        cutoff=float(x["cutoff"]),
    )


def tables(spec, results):
    records = spec["records"]
    require(
        len(results) == len(records) and [r["index"] for r in results] == list(range(len(records))),
        "partial roster",
    )
    by = defaultdict(dict)
    turns = []
    for i, c in enumerate(records):
        arms = expand(results[i], c)
        base = results[i]["baseline"]
        for k, x in arms.items():
            context = (c["panel"], k, c["key"])
            case = (c["part"], c["seed"], c["policy"], c["geometry"], c["armor"])
            require(case not in by[context], "duplicate seat")
            by[context][case] = x
        turns.append(
            dict(
                id=i,
                panel=c["panel"],
                role=c["key"],
                original=c["index"],
                part=c["part"],
                seed=c["seed"],
                geometry=c["geometry"],
                policy=c["policy"],
                armor=c["armor"],
                first=base["first"],
                before=base["states"],
                snakeAtCollapse=base["fall"][0][3] if base["fall"] else None,
                previouslyProtected=any(
                    s == "S" and p[0] <= -20 + 1e-7 for p, s in zip(c["old"]["points"], base["states"])
                )
                and "fire-snake" not in base["active"],
                **{
                    k + col: func(x)
                    for k, x in arms.items()
                    for col, func in [
                        ("State", lambda r: r["states"]),
                        ("Gift", lambda r: r["received"]),
                        ("Return", lambda r: r["delivered"]),
                        ("Recontacts", lambda r: len(r["pauses"])),
                        ("Pursuits", lambda r: r["pursuits"]),
                        ("Revived", lambda r: len(r["arrivals"])),
                        ("Roll20", lambda r: r["deathRecoveries"]),
                    ]
                },
            )
        )
    counts = []
    margins = []
    changes = []
    for panel in ["primary", "repeat"]:
        for arm, role in product(ARMS, ROLES):
            for sample in ("both", "first", "second", "near", "deep", "rush", "sweep"):
                xs = by[panel, arm, role]
                subset = [
                    k
                    for k in xs
                    if sample == "both"
                    or (sample == "first" and k[0] == 1)
                    or (sample == "second" and k[0] == 2)
                    or sample in k[2:4]
                ]
                chosen = [xs[k] for k in subset]
                metrics = list(map(outcome, chosen))
                row = dict(
                    panel=panel,
                    arm=arm,
                    role=role,
                    sample=sample,
                    n=len(subset),
                    fell=sum(x["first"] is not None for x in chosen),
                    targeted=sum(bool(x["pursuits"]) for x in chosen),
                    paidAttacks=sum(x["swings"] for x in chosen),
                    criticalHits=sum(x["hits"] for x in chosen),
                    lostStability=sum(x["stableHits"] for x in chosen),
                    directDeaths=sum(x["finishedBySnake"] for x in chosen),
                    wokeInDanger=sum(bool(x["arrivals"]) for x in chosen),
                    gotUpFromSave=sum(bool(x["deathRecoveries"]) for x in chosen),
                    rescuedAfter=sum(bool(x["towed"]) for x in chosen),
                    laterWord=sum(bool(x["postWords"]) for x in chosen),
                    reentered=sum(bool(x["postReentries"]) for x in chosen),
                    giftAfter=sum(x["first"] is not None and x["received"] is not None for x in chosen),
                    gifts=sum(x["received"] is not None for x in chosen),
                    deliveries=sum(x["delivered"] is not None for x in chosen),
                    alive=sum(sum(s in "AHE" for s in x["states"]) for x in chosen),
                    allDead=sum(x["states"] == "DDDD" for x in chosen),
                    intact=sum(x["states"] == "AAAA" for x in chosen),
                    late=sum(x["deliveryStatus"] == "late-receipt-unbound" for x in chosen),
                    unresolved=sum(x["cutoff"] for x in chosen),
                )
                counts.append(row)
                if role == "reference":
                    continue
                ref = by[panel, arm, "reference"]
                paired = [outcome(ref[k[:-1] + (False,)]) for k in subset]
                s = {k[:-1] for k in subset}
                require(
                    2 * len(s) == len(subset) and all((*q, flag) in xs for q in s for flag in [False, True]),
                    "not matched",
                )
                margin = dict(panel=panel, arm=arm, role=role, sample=sample, n=len(subset), uniqueRef=len(s))
                for label in metrics[0]:
                    a = 100 * fmean(r[label] for r in metrics)
                    b = 100 * fmean(r[label] for r in paired)
                    margin.update({label + "Party": a, label + "Ref": b, label + "Gain": a - b})
                require(
                    abs(margin["lifeGain"] - (margin["seatGain"] + 3 * margin["peersGain"]) / 4) < 1e-8,
                    "survival mismatch",
                )
                margin["supplyDayPP"] = margin["giftGain"] * 0.325
                margins.append(margin)
    lookup = {(x["panel"], x["arm"], x["role"], x["sample"]): x for x in margins}
    for (panel, arm, role, sample), a in lookup.items():
        for left, right in [
            ("wait", "fuel"),
            ("waitFresh", "fuelFresh"),
            ("wait", "waitFresh"),
            ("fuel", "fuelFresh"),
        ]:
            if arm != left:
                continue
            b = lookup[panel, right, role, sample]
            for field in ("gift", "life", "peers", "seat", "allHome"):
                p, q, g = [b[field + k] - a[field + k] for k in ("Party", "Ref", "Gain")]
                changes.append(
                    dict(
                        panel=panel,
                        role=role,
                        sample=sample,
                        before=left,
                        after=right,
                        outcome=field,
                        ownChange=p,
                        substituteChange=q,
                        marginChange=g,
                        opposite=p * g < 0 and min(abs(p), abs(g)) > 1e-8,
                    )
                )
    return dict(cases=turns, counts=counts, margins=margins, changes=changes)


def review(dest, raw):
    require(not dest.resolve().is_relative_to(ROOT), "external outputs only")
    dest.mkdir()
    require(
        raw["parents"] == antecedents()
        and raw["rules"] == sim.evidence()
        and not raw["rankEligible"]
        and raw["paths"] == PATHS,
        "different opening or source",
    )
    require(raw["code"] == {n: sha((HERE / n).read_bytes()) for n in CODE}, "input program changed")
    spec = dict(records=sim.inputs())
    results = raw["results"]
    outputs = tables(spec, results)
    for k, rows in outputs.items():
        with (dest / (k + ".csv")).open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
            w.writeheader()
            w.writerows({n: round(v, 9) if type(v) is float else v for n, v in row.items()} for row in rows)
    counts = Counter(k for r in results for k in r if k != "index")
    meta = dict(
        rankEligible=False,
        driver=sha(Path(__file__).read_bytes()),
        data=sha(encode(raw)),
        executions=dict(counts),
        cases=len(results),
        maxRounds=max(z["rounds"] for r in results for k, z in r.items() if k != "index"),
        repeatedSeeds=len({r["seed"] for r in spec["records"] if r["panel"] == "repeat"}),
        reports={p.name: sha(p.read_bytes()) for p in sorted(dest.glob("*.csv"))},
    )
    (dest / "report.json").write_text(json.dumps(meta, indent=2, sort_keys=True) + "\n")
    return meta


def collect(work, dest):
    require(not work.resolve().is_relative_to(ROOT), "external experiment folder only")
    spec = json.loads((work / "openings.json").read_bytes())
    require(spec["records"] == sim.inputs() and spec["paths"] == PATHS, "unmatched openings")
    for name in PATHS.values():
        sim.field_edition.verify(work / name)
    rows = sorted(
        [json.loads(s) for p in work.glob("worker-*.jsonl") for s in p.read_text().splitlines()],
        key=lambda r: r["index"],
    )
    raw = dict(
        results=rows,
        rankEligible=False,
        parents=antecedents(),
        rules=spec["refs"],
        paths=spec["paths"],
        code={n: sha((HERE / n).read_bytes()) for n in CODE},
    )
    meta = review(dest, raw)
    save(dest / "events.json.gz", raw)
    return meta


if __name__ == "__main__":
    root, dest = (Path(n).resolve() for n in sys.argv[1:])
    meta = review(dest, load(root)) if root.is_file() else collect(root, dest)
    print(meta["executions"])
