"""Raw events, matched teams and fixed-path estimates. This is NOT a new ranking."""

import csv
import json
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path
from statistics import median

from ..storage import ROOT
from . import choice_people, choice_probe, secure_checks
from . import choice_report as previous
from . import choice_review as review
from .chain_catalog import read, require
from .chapter_trials import save
from .live_pilot import sha
from .reclaim_compare import orders, retries, summarize
from .reclaim_move import boards
from .reclaim_packs import proofs
from .reclaim_trials import FIELDS, PLANS
from .relay_rescue import Moment
from .validation import digest

HERE = Path(__file__).parent
PINS = HERE / "reclaim_sources.json"
PRIOR = ROOT / "docs/work-notes/choices-20261219"
MAIN = ("continue", "carry", "safe", "divine", "stone", "restOnly", "restDivine", "restStone")
SIGNALS = (
    "delivered",
    "returned",
    "acquired",
    "selfSafe",
    "otherSafe",
    "outside",
    "selfDead",
    "otherDead",
    "dead",
    "unresolved",
    "passed",
    "totalSlots",
)
COMPARE = (
    ("continue", "carry"),
    ("carry", "safe"),
    ("safe", "divine"),
    ("safe", "stone"),
    ("divine", "stone"),
    ("stone", "large"),
    ("noHour", "hour"),
    ("extract", "stone"),
    ("stone", "reserve"),
    ("safe", "restOnly"),
    ("divine", "restDivine"),
    ("restOnly", "restDivine"),
    ("restDivine", "restStone"),
    ("stone", "restStone"),
    ("restStone", "restLarge"),
    ("healers", "prayer"),
    ("stone", "healers"),
    ("prayer", "restStone"),
    ("exhausted", "restStone"),
    ("closedBook", "restStone"),
    ("low", "restStone"),
)
MASKS = (
    "before",
    "cached",
    "home",
    "near",
    "passed",
    "dead",
    "restored",
    "outside",
    "stays",
    "resters",
    "regenDeath",
    "regenOutside",
    "pendingAfter",
    "wait",
)
PATHS = ("Ref", *review.names)


def preparations():
    from .chapter_hands import EXTRA, full_vocabulary, options, patch

    out = {}
    with full_vocabulary() as stack, patch.dict(stack[2].inputs.SKILLS, EXTRA):
        for name in (
            "Artificer",
            "Barbarian",
            "Bard",
            "Cleric",
            "Druid",
            "Fighter",
            "Monk",
            "Paladin",
            "Ranger",
            "Rogue",
            "Sorcerer",
            "Warlock",
            "Wizard",
        ):
            records = options(name, 13, 0, 0)
            out[name] = [
                sorted(
                    set(o["known"])
                    & {"Revivify", "Raise Dead", "Resurrection", "Prayer of Healing", "Gentle Repose"}
                )
                for _, (o,) in records
            ]
    require(
        len(out["Cleric"]) == 8
        and all("Raise Dead" in v for v in out["Cleric"])
        and sum("Revivify" in v for v in out["Cleric"]) == 4,
        "different access at L13",
    )
    return out


def verify():
    previous.verify()
    pins = json.loads(PINS.read_bytes())
    for name, value in pins["files"].items():
        require(sha((ROOT / name).read_bytes()) == value, "changed " + name)
    require(pins["prepared"] == preparations(), "changed menus")
    require(len(pins["objects"]) == len({(f, k) for f, k, h in pins["objects"]}), "duplicate rule")
    for f, k, h in pins["objects"]:
        require(digest(read(f, k)) == h, "recheck " + f + k)
    require(set(pins["runs"]) == {"rounds", "mirror", "pilot"}, "missing panel")
    return pins


def metrics(values, hero):
    x = dict(zip(FIELDS, values, strict=True))
    require(
        all(0 <= x[k] < 16 for k in MASKS)
        and 0 <= x["returned"] <= x["delivered"] <= x["atDoor"] <= x["acquired"] <= x["engine"] <= 1
        and not x["dead"] & x["outside"]
        and not x["passed"] & ~x["outside"]
        and x["delivered"] == int(bool(x["passed"]))
        and x["returned"] == int(x["passed"] == 15)
        and x["cached"] & ~x["before"] == 0
        and x["cached"] & ~x["dead"] == 0
        and x["near"] & ~x["cached"] == 0
        and x["home"] & ~x["near"] == 0
        and not (x["home"] and (not x["delivered"] or x["arrived"]))
        and x["restored"] & ~x["before"] == 0
        and not x["cached"] & x["restored"]
        and x["divine"] + x["prayer"] <= 1
        and x["spentStone"] <= 1
        and x["restored"].bit_count() == x["quick"] + x["long"] == x["divine"] + x["spentStone"]
        and x["regenDeath"] == x["dead"] & x["restored"]
        and x["regenOutside"] == x["passed"] & x["restored"]
        and x["pendingAfter"] == x["restored"] & ~(x["dead"] | x["passed"])
        and x["dice"] <= 13 * x["resters"].bit_count()
        and not (x["prayer"] and x["rest"]),
        "broken event",
    )
    for field, tag in (("outside", "Safe"), ("dead", "Dead"), ("passed", "Delivered")):
        a = int(bool(x[field] & (1 << hero)))
        x["self" + tag] = a
        x["other" + tag] = x[field].bit_count() - a
    x.update(
        affected=int(x["before"] != 0),
        hands=int(0 < x["before"] < 15),
        allHandled=int(bool(x["before"]) and x["before"] == x["cached"] | x["restored"]),
        partyUp=int(x["outside"] == 15),
        revivedSafe=(x["outside"] & x["restored"]).bit_count(),
        cachedWithDelivery=x["cached"].bit_count() * x["delivered"],
        regained=int(bool(x["restored"])),
        atLeastOne=int(bool(x["home"])),
    )
    for field in MASKS:
        x[field] = x[field].bit_count()
    x["unresolved"] = 4 - x["outside"] - x["dead"]
    require(x["unresolved"] >= 0 and x["pending"] == 4 - x["passed"] - x["dead"], "wrong denominator")
    return x


def witness(seed, k, mode, detail, observed, names, tables):
    if "clock" not in detail:
        require(not observed["continue"]["before"], "no death clock")
        return
    tick, slot, clear, turn, deaths = detail["clock"]
    lost = {i: Moment(r, j) for i, r, j, h in deaths}
    require(len(lost) == len(deaths) == observed["continue"]["before"], "unrecorded death")
    common = {"seed": seed, "path": k, "mode": mode}
    for i, r, j, cause in deaths:
        tables["clock"].append(
            dict(
                **common,
                seat=i,
                member=names[i],
                death=r,
                index=j,
                cause=cause,
                clear=clear,
                finalTurn=turn,
                pause=tick,
                last=slot,
            )
        )
    for policy in ("carry", "divine", "stone", "large", "spent", "hour"):
        acts, removed, home, transfers = detail[policy]
        v = observed[policy]
        require(
            len(acts) == v["restored"]
            and len(removed) == v["cached"]
            and len(home) == v["home"]
            and len(transfers) == v["handover"]
            and sum(a[2] for a in removed) == v["haul"],
            "no payment proof",
        )
        for r, j, i, target, spell, rank, l, t in acts:
            require(
                Moment(l, t) == lost[target]
                and i != target
                and Moment(r, j) > Moment(tick, slot)
                and (spell == "Revivify") == lost[target].timely(Moment(r, j))
                and spell in ("Revivify", "Raise Dead")
                and (
                    (rank == 0 and names[i] == "Cleric") or (rank >= 3 if spell == "Revivify" else rank >= 5)
                ),
                "ineligible revival",
            )
            tables["casts"].append(
                dict(
                    **common,
                    plan=policy,
                    caster=i,
                    member=names[i],
                    who=target,
                    method=spell,
                    slot=rank,
                    when=r,
                    position=j,
                    lost=l,
                    index=t,
                )
            )
        if policy == "carry":
            for i, p, cost, checks, pack, split, weights, limit, location in removed:
                require(
                    i in lost
                    and p not in lost
                    and max(weights) <= 2 * limit
                    and location[0] < -30
                    and location[2] == 0,
                    "bad load",
                )
                tables["belay"].append(
                    dict(
                        **common,
                        who=i,
                        bearer=p,
                        member=names[p],
                        rounds=cost,
                        knots=checks,
                        staged=pack,
                        split=split,
                        peak100=max(weights),
                        lift100=limit * 2,
                        caveX=location[0],
                        brought=int(any(z[0] == i for z in home)),
                    )
                )


def aggregate(raw, group, cases, plans, modes, tables, split, retry):
    tally = defaultdict(Counter)
    changes = defaultdict(Counter)
    trips = defaultdict(list)
    packs = defaultdict(Counter)
    indices = {key: FIELDS.index(key) for key in ("cached", "delivered", "arrived", "passed", "home")}
    require(len(cases) == len(raw), "lost opening")
    batches = sorted({s // 10000 for s, _, _ in cases})
    require(
        len(batches) % 2 == 0
        and len(batches) * 286 == len(raw)
        and len({s for s, _, _ in cases}) == len(raw),
        "panels",
    )
    for (seed, seats, trio), (s, rows) in zip(sorted(cases), raw, strict=True):
        require(
            s == seed
            and len(rows) == len(PATHS) * len(modes)
            and {(k, m) for k, m, w, z in rows} == {(k, m) for k in PATHS for m in modes},
            "unpaired",
        )
        panel = seed // 10000
        hero = seats.index(0)
        for k, m, data, detail in rows:
            names = tuple(trio[t - 1] if t else k.split("/")[0] for t in seats)
            stats = {}
            for policy, raw_value in zip(PLANS, data, strict=True):
                v = metrics(raw_value, hero)
                stats[policy] = v
                tally[k, policy, m, panel].update(v)
                if v["haul"]:
                    trips[policy, m].append(v["haul"])
                if policy in MAIN and v["cached"]:
                    row = {key: raw_value[index] for key, index in indices.items()}
                    plan = proofs(names, row)
                    if plan:
                        counts = packs[policy, m, k]
                        counts.update(eligible=v["cached"], walks=1, asPacked=v["home"])
                        counts.update({label: len(path[0]) for label, path in plan.items()})
            for arm, fields in detail.get("changes", {}).items():
                tables["timing"].append(
                    {
                        "seed": s,
                        "path": k,
                        "mode": m,
                        "control": arm,
                        "different": "|".join(fields),
                        "haul": stats[arm]["haul"],
                        "original": stats["continue"]["delivered"],
                        "delivered": stats[arm]["delivered"],
                    }
                )
            for field in ("delivered", "returned", "passed", "outside", "dead", "totalSlots", "acquired"):
                require(stats["carry"][field] == stats["continue"][field], "carry altered task")
            witness(s, k, m, detail, stats, names, tables)
            # Count gains and losses in the same trials, including the
            # initial failure to reach this checkpoint.
            for a, b in COMPARE:
                r = changes[k, m, a, b]
                left, right = stats[a], stats[b]
                diff = right["delivered"] - left["delivered"]
                r["gain"] += int(diff > 0)
                r["loss"] += int(diff < 0)
                r["moreOut"] += int(right["outside"] > left["outside"])
                r["lessOut"] += int(right["outside"] < left["outside"])
                r["moreDead"] += int(right["dead"] > left["dead"])
                r["lessDead"] += int(right["dead"] < left["dead"])
                if diff < 0:
                    stage = next(
                        (field for field in ("engine", "acquired", "atDoor") if not right[field]), "gate"
                    )
                    r["lossAt" + stage] += 1
                if left["restored"] or right["restored"]:
                    r["lossAfterRevival"] += int(diff < 0)
    for j in range(0, len(batches), 2):
        secure_checks.direction(
            tables, "reclaim-" + str(batches[j]), tally, "Ref", COMPARE, SIGNALS, batches[j : j + 2]
        )
    for (name, m, a, b), c in sorted(changes.items()):
        ref = changes["Ref", m, a, b]
        tables["changes"].append(
            dict(
                sample=group,
                path=name,
                mode=m,
                base=a,
                plan=b,
                n=len(raw),
                **{
                    field: c[field]
                    for field in (
                        "gain",
                        "loss",
                        "moreOut",
                        "lessOut",
                        "moreDead",
                        "lessDead",
                        "lossAtengine",
                        "lossAtacquired",
                        "lossAtatDoor",
                        "lossAtgate",
                        "lossAfterRevival",
                    )
                },
                refGains=ref["gain"],
                refLosses=ref["loss"],
                net=c["gain"] - c["loss"] - ref["gain"] + ref["loss"],
            )
        )
    for (policy, m, k), v in sorted(packs.items()):
        tables["packs"].append(dict(sample=group, path=k, mode=m, plan=policy, **v))
    for (policy, m), v in sorted(trips.items()):
        tables["trips"].append(
            {
                "sample": group,
                "mode": m,
                "plan": policy,
                "trips": len(v),
                "minimum": min(v),
                "middle": median(v),
                "maximum": max(v),
            }
        )
    for m in modes:
        for policy in PLANS:
            all_jobs = {}
            for k in PATHS:
                values = Counter()
                for b in batches:
                    v = tally[k, policy, m, b]
                    values.update(v)
                    tables["panels"].append(
                        dict(sample=group, path=k, mode=m, plan=policy, batch=b, n=286, **v)
                    )
                tables["paths"].append(dict(sample=group, path=k, mode=m, plan=policy, n=len(raw), **values))
                all_jobs[k] = values
            for signal in SIGNALS:
                for cls, schedule in plans.items():
                    ref = all_jobs["Ref"][signal]
                    size = {
                        "otherSafe": 3,
                        "otherDead": 3,
                        "outside": 4,
                        "dead": 4,
                        "unresolved": 4,
                        "passed": 4,
                    }.get(signal, 1)
                    scale = F(1 if signal == "totalSlots" else 100, size * len(raw))
                    result = schedule.describe(
                        {k: (all_jobs[k][signal] - ref) * scale for k in schedule.paths}
                    )
                    tables["estimates"].append(
                        {
                            "sample": group,
                            "mode": m,
                            "plan": policy,
                            "metric": signal,
                            "identity": cls,
                            "n": len(raw),
                            "ref": float(ref * scale),
                            "mean": float(result.point + ref * scale),
                            "net": float(result.point),
                            "low": float(result.low),
                            "high": float(result.high),
                            "numerator": result.point.numerator,
                            "denominator": result.point.denominator,
                        }
                    )
    prior = summarize(split, cases, tally, group, tables, plans)
    return retries(retry, split, cases, tally, group, tables, plans, prior)


def generate(prior, folder, out):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()), "new external path required"
    )
    pins = verify()
    previous.validate(prior, previous.verify())
    tables = defaultdict(list)
    with (PRIOR / "history.csv").open(encoding="utf-8-sig") as fp:
        tables["history"].extend(csv.DictReader(fp))
    plans = review.schedules(prior / "books", tables)
    modes, decision = boards()
    main = choice_people.cases("all") + choice_people.cases("fresh")
    later = choice_probe.cases()
    samples = {"rounds": main, "mirror": later}
    require(not {r[0] for r in main} & {r[0] for r in later}, "repeated seed")
    pilot = json.loads((folder / "pilot" / "sums.json").read_bytes())
    require(
        digest(pilot) == pins["runs"]["pilot"]
        and [s for s, r in pilot] == [s for s, *_ in sorted(choice_people.cases("check"))],
        "different replay",
    )
    split, retry = (json.loads((folder / tag / "sums.json").read_bytes()) for tag in ("split", "retry"))
    for name, log in (("split", split), ("retry", retry)):
        require(
            digest(log) == pins[name] and len(log) == len({tuple(item[:3]) for item in log}),
            "unpaired " + name,
        )
    assignments = json.loads((folder / "duty" / "sums.json").read_bytes())
    require(
        digest(assignments) == pins["orders"] and len(assignments) == len(main) + len(later),
        "different assignment",
    )
    for k, sample in samples.items():
        raw = json.loads((folder / k / "sums.json").read_bytes())
        require(digest(raw) == pins["runs"][k], "different replay " + k)
        if k == "rounds":
            require([r for r in raw if r[0] in dict(pilot)] == pilot, "shard-dependent outcome")
        adjusted = aggregate(raw, k, sample, plans, tuple(sorted(modes)), tables, split, retry)
        seeds = {r[0] for r in sample}
        orders(
            [r for r in assignments if r[0] in seeds],
            sample,
            k,
            plans,
            tuple(sorted(modes)),
            PATHS,
            adjusted,
            tables,
        )
        del raw
    added = [r for r in tables["history"] if r["scope"].startswith("secure-reclaim-")]
    require(
        sum(r["opposite-up"] + r["opposite-down"] for r in added) == len(tables["opposite"]),
        "reversal mismatch",
    )
    out.mkdir()
    files = []
    for label, records in sorted(tables.items()):
        require(records and all(row.keys() == records[0].keys() for row in records), "data gap " + label)
        files.append(
            save(out, label, records, compress=label not in ("weights", "trips", "history", "packs"))
        )
    result = {
        "schema": 1,
        "formal": False,
        "weightChange": False,
        "sources": sha(PINS.read_bytes()),
        "files": files,
        "maps": decision,
        "names": PATHS,
        "plans": list(PLANS),
        "comparisons": COMPARE,
        "openings": {k: len(v) for k, v in samples.items()},
        "priorChecks": len(pilot),
        "split": len(split),
        "failed": len(retry),
        "reversalChecks": sum(r["n"] for r in added),
        "opposite": len(tables["opposite"]),
        "both": sum(r["both"] for r in tables["opposite"]),
        "code": {p.name: sha(p.read_bytes()) for p in sorted(HERE.glob("reclaim_*.py"))},
    }
    (out / "audit.json").write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
    print(result["opposite"], result["both"], len(files))


if __name__ == "__main__":
    generate(*map(Path, sys.argv[1:]))
