"""Refuse mismatched role, payment, history or timing before any public tables are written."""

import csv
import json
import sys
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path

from strength.storage import ROOT

from . import chapter_trials as tab
from . import relay_air as air
from . import relay_all as allrows
from . import relay_focus as focal
from . import relay_profile as profile
from . import relay_repeat as repeat
from . import relay_traits as traits
from . import relay_trials as trials
from . import relay_window as clock
from . import watch_report as prior
from .chain_catalog import read, require
from .fort_trials import SIGNATURE, load
from .live_pilot import sha
from .margin_review import LABELS, classify
from .validation import digest

HERE = Path(__file__).parent
HISTORY = ROOT / "docs/work-notes/lookout-20261219/history.csv"
PINS = HERE / "relay_sources.json"
NAMES = trials.teams.OPTIONS
MEASURES = (
    "trail",
    "allWalk",
    "continued",
    "court",
    "roof",
    "joined",
    "fighterDead",
    "casualties",
    "patrolLoss",
)
PARENTS = {
    "both": "asked",
    "squad": "own",
    "asked": "party",
    "marked": "asked",
    "two": "ordinary",
    "after": "ordinary",
    "diamond": "ordinary",
    "previous": "ordinary",
    "direct": "ordinary",
    "assist": "ordinary",
    "alone": "ordinary",
    "refusal": "ordinary",
    "mountain": "ordinary",
    "treat": "ordinary",
    "own": "ordinary",
}


def verify():
    prior.verify()
    p = json.loads(PINS.read_bytes())
    require(
        p["previous"] == sha(prior.PINS.read_bytes()) and p["history"] == sha(HISTORY.read_bytes()),
        "previous study changed",
    )
    for f, h in p["policy"].items():
        require(sha((ROOT / f).read_bytes()) == h, "recheck " + f)
    require(
        len(p["sources"]) == len({(k, t) for k, t, d in p["sources"]}) == p["count"], "missing references"
    )
    for file, key, h in p["sources"]:
        require(digest(read(file, key)) == h, "reread " + file + key)
    require(
        set(p["runs"]) == {"earlier", "fresh", "clock", "census", "traits", "focus", "repeat", "air"},
        "wrong cohorts",
    )
    return p


def check(r, plan):
    require(all(type(n) is int and n >= 0 for n in r.values()), "incomplete event")
    require(
        1
        >= r["trail"]
        >= r["continued"]
        >= r["court"]
        >= r["roof"]
        >= r["clear"]
        >= r["joined"]
        == r["handed"],
        "unearned outcome",
    )
    require(
        r["trail"]
        == sum(
            r[h]
            for h in (
                "split",
                "continued",
                "unattended",
                "unreachable",
                "noWalker",
                "missingStone",
                "disabled",
            )
        ),
        "unpriced departure",
    )
    require(
        r["continued"] == r["four"] + r["partial"]
        and r["partialJoined"] <= r["partialRoof"] <= r["partialCourt"] <= r["partial"],
        "split identity",
    )
    require(
        r["casualties"] == r["roadDeath"] + r["newDeaths"] <= 4 and r["fighterDead"] <= 1,
        "unreconciled deaths",
    )
    require(r["deployed"] >= r["departed"] + r["patrolLoss"] and r["deployed"] <= 3, "invalid patrol")
    rule = trials.STOCK[plan.supply]
    require(
        r["fightDose"] <= r["roadDose"]
        and r["roadDose"] + r["dose"] + r["stockEnd"] == rule.recovered - rule.spent_before,
        "stock drift",
    )
    require(
        r["diamond"] <= int(rule.sold_topaz and rule.diamond_available)
        and r["diamond"] + r["divine"] == r["Revivify"] + r["Raise Dead"]
        and r["divine"] + r["prayer"] <= 2,
        "duplicated revival",
    )
    if plan.order == "alone":
        require(not r["deployed"], "uninvited patrol")
    if not plan.split:
        require(not r["partial"], "bypassed party constraint")
    if r["trail"]:
        require(not r["roadDying"], "unfinished rescue")
    if not rule.accept:
        require(not r["newLife"], "refusal ignored")


def record_scope(scope, mode, arm, subject, r, base, n, group):
    return {
        "sample": scope,
        "mode": mode,
        "condition": arm,
        "subject": subject,
        "n": n,
        "refN": base["n"],
        **{k: r[k] for k in group},
        **{h + "NetPP": prior.pp(r[h] - base[h] * (n // base["n"]), n) for h in MEASURES},
    }


def groups(data, which, modes, tables):
    wanted = {seed: (seats, trio) for seed, seats, trio in trials.schedule(which)}
    tags = trials.SUBSETS[which]
    counters = defaultdict(Counter)
    aggregate = defaultdict(Counter)
    for seed, seats, trio, blocks in data:
        require(
            seed in wanted and (tuple(seats), tuple(trio)) == wanted.pop(seed) and set(modes) == set(blocks),
            "changed lineup",
        )
        for mode, block in blocks.items():
            baseline = {}
            for name, entry in zip(NAMES, block, strict=True):
                rows = {k: dict(zip(trials.FIELDS, v, strict=True)) for k, v in zip(tags, entry, strict=True)}
                if name == "Ref":
                    baseline = rows
                for tag, r in rows.items():
                    check(r, trials.PLANS[tag])
                    for d in (counters[seed // 10000, mode, tag, name], aggregate[mode, tag, name]):
                        d["n"] += 1
                        d.update(r)
                        d["both"] += r["joined"] and baseline[tag]["joined"]
                        d["onlyHere"] += r["joined"] > baseline[tag]["joined"]
                        d["onlyRef"] += r["joined"] < baseline[tag]["joined"]
                        d["added"] += r["joined"] > rows["ordinary"]["joined"]
                        d["lost"] += r["joined"] < rows["ordinary"]["joined"]
                        d["beforeDeath"] += r["fighterDead"] > baseline[tag]["fighterDead"]
                require(
                    rows["ordinary"]["trail"] == rows["direct"]["trail"]
                    and rows["ordinary"]["four"] == rows["direct"]["continued"],
                    "different ambush",
                )
                if "marked" in tags:
                    require(
                        rows["both"]["trail"] == rows["asked"]["trail"],
                        "different availability before rescue",
                    )
    require(not wanted, "missing seed")
    for (batch, m, tag, cls), r in sorted(counters.items()):
        ref = counters[batch, m, tag, "Ref"]
        require(
            r["n"] == 286
            and r["onlyHere"] + r["both"] == r["joined"]
            and r["onlyRef"] + r["both"] == ref["joined"],
            "lost pair",
        )
        tables["arms"].append(
            {
                "batch": batch,
                **record_scope(
                    which,
                    m,
                    tag,
                    cls,
                    r,
                    ref,
                    r["n"],
                    tuple(trials.FIELDS) + ("both", "onlyHere", "onlyRef", "added", "lost"),
                ),
            }
        )
    for m, tag in product(modes, tags):
        alltested = Counter()
        backup = aggregate[m, tag, "Ref"]
        for cls in NAMES[1:]:
            a = aggregate[m, tag, cls]
            alltested.update(a)
            tables["profiles"].append(
                record_scope(
                    which,
                    m,
                    tag,
                    cls,
                    a,
                    backup,
                    a["n"],
                    MEASURES
                    + (
                        "partial",
                        "partialJoined",
                        "roadDose",
                        "dose",
                        "divine",
                        "prayer",
                        "onlyHere",
                        "onlyRef",
                        "added",
                        "lost",
                    ),
                )
            )
        for role, total in (("tested", alltested), ("reserve", backup)):
            tables["progress"].append(
                record_scope(
                    which, m, tag, role, total, backup, total["n"], (*trials.FIELDS, "added", "lost")
                )
            )
    comparisons = []
    for m, tag in product(modes, tags):
        if m == "alternating" and "square" in modes:
            comparisons.append((("square", tag), (m, tag)))
        if tag != "ordinary":
            previous = PARENTS.get(tag, "ordinary")
            if previous not in tags:
                previous = "ordinary"
            comparisons.append(((m, previous), (m, tag)))
    for start, finish in comparisons:
        for h in MEASURES:
            tally = Counter()
            for cls in NAMES[1:]:
                diffs = [
                    (
                        counters[b, *finish, cls][h] - counters[b, *start, cls][h],
                        counters[b, *finish, "Ref"][h] - counters[b, *start, "Ref"][h],
                    )
                    for b in trials.SETS[which]
                ]
                raw, control = map(sum, zip(*diffs, strict=True))
                kind = classify((raw, raw), (control, control))
                tally[kind] += 1
                if kind.startswith("opposite"):
                    repeat = int(all(classify((x, x), (y, y)) == kind for x, y in diffs))
                    tally["repeated"] += repeat
                    tables["opposite"].append(
                        {
                            "sample": which,
                            "subject": cls,
                            "before": "/".join(start),
                            "after": "/".join(finish),
                            "metric": h,
                            "change": raw,
                            "ref": control,
                            "net": raw - control,
                            "bothBatches": repeat,
                        }
                    )
            tables["directions"].append(
                {
                    "sample": which,
                    "before": "/".join(start),
                    "after": "/".join(finish),
                    "metric": h,
                    **{k: tally[k] for k in LABELS},
                    "bothBatches": tally["repeated"],
                }
            )
    return counters


def clocks(data, before, modes, tables):
    wanted = {j[0] for j in trials.schedule("earlier")}
    combined = defaultdict(Counter)
    for seed, branch in data:
        require(seed in wanted and set(branch) == set(modes), "different opening")
        wanted.remove(seed)
        for mode, roster in branch.items():
            for cls, values in zip(NAMES, roster, strict=True):
                r = dict(zip(clock.FIELDS, values, strict=True))
                require(
                    r["laterExpired"] <= r["deadWithin"]
                    and r["dropPaid"] <= r["dropUsable"] <= r["laterExpired"]
                    and r["paidNow"] <= r["castNow"],
                    "incorrect one-minute window",
                )
                for label in (cls, "tested") if cls != "Ref" else (cls,):
                    total = combined[mode, label]
                    total.update(r)
                    total["n"] += 1
    require(not wanted, "missing clock")
    for (mode, label), total in sorted(combined.items()):
        selected = NAMES[1:] if label == "tested" else (label,)
        for k, h in (
            ("clear", "trail"),
            ("nowFour", "allWalk"),
            ("fromWithin", "Revivify"),
            ("fromLate", "Raise Dead"),
        ):
            require(
                total[k]
                == sum(
                    before[b, mode, "ordinary", cls][h] for b in trials.SETS["earlier"] for cls in selected
                ),
                "clock mismatch",
            )
        tables["timing"].append({"mode": mode, "subject": label, **total})


def examine_census(snapshot, health, inputs, confirmation, modes, tables):
    rows, counts = snapshot
    cards = load(inputs, SIGNATURE)
    profiles = profile.catalogue(health, cards)
    require(len(profiles) == 807 and len(cards) == 548, "unmapped career")
    require([s for s, _ in counts] == [s for s, *_ in trials.schedule("fresh")], "different exposure")
    expected = set(product((k[:3] for k in cards), modes, trials.FRESH))
    require(len(expected) == len(rows), "missing route")
    indexed = {}
    for key, m, b, r in rows:
        k = tuple(key)
        require((k, m, b) in expected and r["n"] == 286, "wrong roster or opening count")
        expected.remove((k, m, b))
        indexed[k, m, b] = r
    require(not expected, "missing subject")
    ref = ("Ref", "replacement", "")
    compress = Counter()
    same = defaultdict(list)
    distribution = defaultdict(Counter)
    for (k, m, b), r in sorted(indexed.items()):
        baseline = indexed[ref, m, b]
        require(
            r["joined"] <= r["roof"] <= r["court"] <= r["continued"] <= r["trail"] <= 286
            and r["four"] + r["partial"] == r["continued"]
            and r["partialJoined"] <= r["partial"]
            and r["patrolLoss"] + r["departed"] <= r["deployed"]
            and r["slotRefund"] <= r["slotDebit"],
            "invalid chain",
        )
        for h in allrows.BINARY:
            subject = r[h + "Bits"]
            backup = baseline[h + "Bits"]
            require(
                0 <= subject < 1 << 286
                and subject.bit_count() == r[h]
                and (subject & ~backup).bit_count() == r[h + "Up"]
                and (backup & ~subject).bit_count() == r[h + "Down"],
                "unmatched opening",
            )
        if k[0] in NAMES and k[1] in ("base", "replacement"):
            chk = confirmation[b, m, "ordinary", k[0]]
            require(all(r[h] == chk[h] for h in allrows.METRICS), "re-attached character drift: " + k[0])
        data = {"identity": k[0], "role": k[1], "variant": k[2], "mode": m, "batch": b}
        tables["ledger"].append({**data, **r})
        compress[k, m] += r["n"]
    for key, mode in sorted(compress):
        require(compress[key, mode] == 572, "duplicate result")
        own = Counter()
        alt = Counter()
        for b in trials.FRESH:
            own.update(indexed[key, mode, b])
            alt.update(indexed[ref, mode, b])
        labels = tuple(
            (h, b, indexed[key, mode, b][h + "Bits"]) for h, b in product(allrows.BINARY, trials.FRESH)
        )
        same[mode, labels].append(key)
        row = {
            "mode": mode,
            "identity": key[0],
            "role": key[1],
            "variant": key[2],
            "n": own["n"],
            **{h: own[h] for h in allrows.METRICS + allrows.STATS},
            **{h + "Net": own[h] - alt[h] for h in allrows.BINARY},
            "joinedRef": alt["joined"],
            "netPP": prior.pp(own["joined"] - alt["joined"], own["n"]),
        }
        tables["routes"].append(row)
        if key != ref:
            summary = distribution[mode, key[1]]
            summary.update(
                count=1,
                empty=int(not own["joined"]),
                emptyCourt=int(not own["court"]),
                emptyRoad=int(not own["trail"]),
                emptyArrival=int(not own["continued"]),
                always=int(own["joined"] == own["n"]),
                bothBatches=int(all(indexed[key, mode, b]["joined"] for b in trials.FRESH)),
                early=int(bool(own["late"])),
                atMostOne=int(own["joined"] <= 1),
                unknown=int(bool(own["window"] + own["trailWindow"])),
            )
            for h in (
                "n",
                "trail",
                "continued",
                "court",
                "roof",
                "joined",
                "partialJoined",
                "Revivify",
                "Raise Dead",
                "prayer",
                "window",
                "late",
            ):
                summary[h] += own[h]
    for (m, series), people in sorted(same.items()):
        if len(people) < 2:
            continue
        for k in people:
            tables["matches"].append(
                {
                    "mode": m,
                    "identity": k[0],
                    "role": k[1],
                    "variant": k[2],
                    "members": len(people),
                    "pattern": digest(series),
                }
            )
    for (mode, role), v in sorted(distribution.items()):
        tables["coverage"].append({"mode": mode, "role": role, **v})
    return {
        "routes": len(cards),
        "distinctProfiles": len(profiles),
        "sourceCards": 4366,
        "reserve": "Ref",
        "openings": len(counts),
        "participants": len(counts) * len(cards) * len(modes),
        "distinct": sum(n for s, n in counts) * len(modes),
    }


def distribution(cards, profiles, raw, modes, tables):
    by_key = {(tuple(k), m, b): d for k, m, b, d in raw[0]}
    identical = defaultdict(list)
    for k, values in cards.items():
        signature = tuple((allrows.unique(h, profiles[profile.key(h)]), w) for h, w in values.items())
        identical[signature].append(k[:3])
    for members in identical.values():
        if len(members) == 1:
            continue
        for m, b in product(modes, trials.FRESH):
            require(
                all(by_key[key, m, b] == by_key[members[0], m, b] for key in members),
                "duplicate path diverged",
            )
        for key in members:
            tables["shared"].append(
                {
                    "identity": key[0],
                    "role": key[1],
                    "variant": key[2],
                    "group": members[0][0],
                    "size": len(members),
                }
            )
    jobs = list(trials.schedule("fresh"))
    for m in modes:
        pool = [k[:3] for k in cards if k[1] != "replacement"]
        wins = Counter()
        exposure = Counter()
        for s, seats, trio in jobs:
            b, j = divmod(s, 10000)
            row = {"mode": m, "batch": b, "seed": s, "teammates": "/".join(trio), "seat": seats.index(0)}
            for h in ("trail", "continued", "court", "roof", "joined"):
                row[h] = sum((by_key[k, m, b][h + "Bits"] >> j) & 1 for k in pool)
                exposure[h] += int(bool(row[h]))
            wins[s] = row["joined"]
            row["ref"] = by_key[("Ref", "replacement", ""), m, b]["joinedBits"] >> j & 1
            tables["openings"].append(row)
        chosen, n = wins.most_common(1)[0]
        removed = Counter()
        for key in pool:
            lost = by_key[key, m, chosen // 10000]["joinedBits"] >> (chosen % 10000) & 1
            total = sum(by_key[key, m, b]["joined"] for b in trials.FRESH)
            removed["sole"] += int(bool(lost and total == 1))
            removed["none"] += int(total == 0)
            removed["single"] += int(total == 1)
            removed["stageBoth"] += int(all(by_key[key, m, b]["joined"] > 0 for b in trials.FRESH))
        tables["concentration"].append(
            {
                "mode": m,
                "seed": chosen,
                "routes": len(pool),
                "total": sum(wins.values()),
                "peak": n,
                **exposure,
                **removed,
            }
        )
    return len(identical)


def controlled(records, modes, rows, tables):
    by_key = {(tuple(k), m, b): d for k, m, b, d in rows}
    wanted = {s for s, _, _ in trials.schedule("fresh")}
    output = defaultdict(Counter)
    for s, cases in records:
        require(
            s in wanted
            and cases.keys()
            == {
                m + "/" + who + "/" + arm
                for m in modes
                for who, arms in traits.OPTIONS.items()
                for arm in arms
            },
            "unmatched action probe",
        )
        wanted.remove(s)
        b, index = divmod(s, 10000)
        for key, obs in cases.items():
            m, who, arm = key.split("/")
            z = dict(zip(traits.STAGES + traits.EFFECTS, obs, strict=True))
            require(
                0 <= z["joined"] <= z["roof"] <= z["court"] <= z["continued"] <= z["trail"] <= 1,
                "unearned feat roll",
            )
            ref = by_key[("Ref", "replacement", ""), m, b]
            if arm == "legacy":
                base = by_key[(who, "base", ""), m, b]
                require(
                    all(z[k] == (base[k + "Bits"] >> index & 1) for k in allrows.BINARY), "different baseline"
                )
            if who == "Rogue":
                require(z["bonus"] == 13 * z["openingHit"] and z["openingHit"] <= z["sneak"], "sneak damage")
            if who == "Barbarian":
                require(
                    z["ended"] <= z["retaliated"] and 3 * z["frenzy"] <= z["bonus"] <= 36 * z["frenzy"],
                    "wrong fury",
                )
            for group in (b, "both"):
                r = output[m, who, arm, group]
                r.update(z)
                r["n"] += 1
                for field in allrows.BINARY:
                    r[field + "Net"] += z[field] - (ref[field + "Bits"] >> index & 1)
    require(not wanted, "missing feat opening")
    for (m, cls, arm, b), v in output.items():
        tables["abilities"].append({"mode": m, "class": cls, "step": arm, "batch": b, **v})


def sensitivity(records, modes, census, tables):
    wanted = {b * 10000 + i for b in focal.BATCHES for i in range(focal.COUNT)}
    observed = {}
    sums = defaultdict(Counter)
    for seed, group in records:
        b, index = divmod(seed, 10000)
        require(
            seed in wanted
            and group.keys()
            == {m + "/" + h for m, h in product(modes, focal.ARMS) if h != "same" or not index},
            "lost reroll",
        )
        wanted.remove(seed)
        for key, values in group.items():
            m, a = key.split("/")
            for cls, raw in zip(NAMES, values, strict=True):
                r = dict(zip(focal.METRICS, raw, strict=True))
                require(
                    1
                    >= r["trail"]
                    >= r["continued"]
                    >= r["court"]
                    >= r["roof"]
                    >= r["joined"]
                    == r["handed"],
                    "invalid focus",
                )
                if a == "same":
                    require(observed.setdefault((m, cls), r) == r, "changed witness")
                    if b != focal.BATCHES[0]:
                        continue
                for who in (cls, "mean") if cls != "Ref" else (cls,):
                    target = sums[m, a, who]
                    target["n"] += 1
                    target.update(r)
    require(not wanted, "missing reroll")
    for k, m, b, r in census:
        if b != focal.CHOSEN // 10000 or k[0] not in NAMES:
            continue
        require(
            all(
                observed[m, k[0]][h] == (r[h + "Bits"] >> (focal.CHOSEN % 10000) & 1)
                for h in ("trail", "continued", "court", "roof", "joined", "fighterDead")
            ),
            "focal trial mismatch",
        )
    for (m, a, cls), r in sorted(sums.items()):
        if a in ("initiative", "fort"):
            source = sums[m, "same", cls]
            require(
                all(r[h] == source[h] * 2 * focal.COUNT for h in ("trail", "continued", "four", "prayer")),
                "later reroll altered a prior event",
            )
        ref = sums[m, a, "Ref"]
        tables["influence"].append(
            {
                "mode": m,
                "condition": a,
                "subject": cls,
                **r,
                "ref": ref["joined"],
                "refN": ref["n"],
                "netPP": prior.pp(r["joined"] - ref["joined"] * (r["n"] // ref["n"]), r["n"]),
            }
        )


def independent(data, modes, tables):
    expected = {r[0]: r[1:] for b in repeat.BATCHES for r in repeat.schedule(b)}
    require(
        len(expected) == 286 * len(repeat.BATCHES)
        and not (set(repeat.BATCHES) & (set(trials.FRESH) | set(focal.BATCHES))),
        "not held out",
    )
    stats = defaultdict(Counter)
    flags = defaultdict(Counter)
    for s, result in data:
        require(s in expected and set(modes) == set(result), "duplicate held-out reroll")
        expected.pop(s)
        for m, entries in result.items():
            row = {
                k: dict(zip(repeat.COUNTS, v, strict=True))
                for k, v in zip(repeat.SUBJECTS, entries, strict=True)
            }
            for k, v in row.items():
                require(
                    1
                    >= v["trail"]
                    >= v["continued"]
                    >= v["court"]
                    >= v["roof"]
                    >= v["joined"]
                    >= v["partialJoined"]
                    >= 0,
                    "unearned day",
                )
                require(0 <= v["fighterDead"] <= v["casualties"] <= 4, "unmatched party")
                for b in (s // 10000, "all"):
                    amount = stats[m, k, b]
                    amount.update(v)
                    amount["n"] += 1
                    for h in ("trail", "continued", "joined", "court", "fighterDead"):
                        amount[h + "Net"] += v[h] - row["Ref"][h]
            for k, other in ((traits.ASSASSIN, "Rogue"), (traits.BERSERKER, "Barbarian")):
                for h in ("trail", "continued", "four", "court", "roof", "joined", "fighterDead", "heroDied"):
                    a, b = row[k][h], row[other][h]
                    for label in (s // 10000, "all"):
                        summary = flags[m, k, h, label]
                        summary.update(
                            n=1,
                            base=b,
                            sub=a,
                            onlyBase=int(b > a),
                            onlySub=int(a > b),
                            both=a * b,
                            neither=(1 - a) * (1 - b),
                        )
    require(not expected, "missing cycle")
    for (m, who, batch), r in stats.items():
        require(r["n"] == (286 * len(repeat.BATCHES) if batch == "all" else 286), "unpaired number")
        others = [stats[m, who, b]["joined"] for b in repeat.BATCHES]
        tables["independent"].append(
            {
                "mode": m,
                "subject": who,
                "batch": batch,
                **r,
                "low": min(others),
                "high": max(others),
                "zeroBatches": others.count(0),
            }
        )
    for (m, k, h, b), v in flags.items():
        require(
            v["base"] == v["onlyBase"] + v["both"]
            and v["sub"] == v["onlySub"] + v["both"]
            and sum(v[t] for t in ("onlyBase", "onlySub", "both", "neither")) == v["n"],
            "lost pairing",
        )
        delta = v["sub"] - v["base"]
        diffs = [flags[m, k, h, n]["sub"] - flags[m, k, h, n]["base"] for n in repeat.BATCHES]
        tables["paired"].append(
            {
                "mode": m,
                "subject": k,
                "metric": h,
                "batch": b,
                **v,
                "delta": delta,
                "changePP": prior.pp(delta, v["n"]),
                "pairedSE": prior.err(delta, v["onlyBase"] + v["onlySub"], v["n"]),
                "higher": sum(x > 0 for x in diffs),
                "lower": sum(x < 0 for x in diffs),
                "equal": diffs.count(0),
            }
        )


def verify_flight(raw, census, folder, modes, tables):
    expected = air.openings(folder)
    active = Counter()
    by_route = defaultdict(Counter)
    for seed, m, rows in raw:
        require((seed, m) in expected and m in modes, "unregistered roof start")
        matches = dict(expected.pop((seed, m)))
        for k, branches in rows:
            key = tuple(k)
            require(matches.pop(key) == branches[0][0] and len(branches) == 3, "lost participant")
            counted = by_route[key, m]
            counted["tested"] += 1
            baseline = branches[0]
            for label, values in zip(("expired", "mage", "knight"), branches, strict=True):
                joined, early, flight, dead, patrol, pending, time = values
                require(
                    0 <= joined <= 1
                    and 0 <= dead <= 4
                    and 0 <= patrol <= 3
                    and flight <= early == int(time < 100)
                    and time == baseline[-1]
                    and (early or values == baseline),
                    "pre-flight event drift",
                )
                counted[label] += joined
                counted[label + "Window"] += pending
                counted[label + "Landed"] += flight
                counted[label + "Dead"] += dead
                counted[label + "Loss"] += patrol
                counted[label + "Gains"] += joined > baseline[0]
                counted[label + "Losses"] += joined < baseline[0]
            counted["early"] += baseline[1]
            counted["earlyWin"] += int(baseline[1] and baseline[0])
            counted["every"] += min(v[0] for v in branches)
            counted["any"] += max(v[0] for v in branches)
            if seed == focal.CHOSEN:
                counted["peak"] += 1
                counted["peakEvery"] += min(v[0] for v in branches)
                counted["peakAny"] += max(v[0] for v in branches)
        require(not matches, "incomplete arrival roster")
    require(not expected, "missing roof replay")
    for k, m, b, v in census:
        active[tuple(k), m, "roof"] += v["roof"]
        active[tuple(k), m, "joined"] += v["joined"]
        active[tuple(k), m, "late"] += v["late"]
    columns = sorted(set().union(*(v.keys() for v in by_route.values())))
    for m in modes:
        z = Counter()
        for k, grid in sorted({(k, r) for k, r, h in active if r == m}):
            v = by_route[k, grid]
            require(
                v["tested"] == active[k, m, "roof"]
                and v["expired"] == active[k, m, "joined"]
                and v["earlyWin"] == active[k, m, "late"],
                "roof totals changed",
            )
            if k[1] != "replacement":
                z.update(v)
            tables["arrivals"].append(
                {"mode": m, "identity": k[0], "role": k[1], "variant": k[2], **{h: v[h] for h in columns}}
            )
        tables["air"].append({"mode": m, **{h: z[h] for h in columns}})


def extend_history(rows):
    with HISTORY.open(encoding="utf-8-sig") as stream:
        result = list(csv.DictReader(stream))
    for name in trials.SETS:
        nums = {k: sum(r[k] for r in rows if r["sample"] == name) for k in LABELS}
        result.append({"scope": "relay-" + name, "n": sum(nums.values()), **nums})
    return result


def build(args):
    *inputs, health, earlier, fresh, clock_path, wide, trait_path, focus_path, holdout, roof_path, out = args
    require(len(inputs) == 8 and not out.resolve().is_relative_to(ROOT.resolve()), "external work area")
    specs = verify()

    def raw(name, path):
        value = json.loads((path / ("whole.json" if name == "census" else "sums.json")).read_bytes())
        require(digest(value) == specs["runs"][name], "changed contacts " + name)
        return value

    modes, decision = trials.day.fields()
    tables = defaultdict(list)
    old = groups(raw("earlier", earlier), "earlier", modes, tables)
    current = groups(raw("fresh", fresh), "fresh", modes, tables)
    clocks(raw("clock", clock_path), old, modes, tables)
    whole = raw("census", wide)
    totals = examine_census(whole, health, inputs, current, modes, tables)
    cards = load(inputs, SIGNATURE)
    totals["hands"] = distribution(cards, profile.catalogue(health, cards), whole, modes, tables)
    controlled(raw("traits", trait_path), modes, whole[0], tables)
    sensitivity(raw("focus", focus_path), modes, whole[0], tables)
    independent(raw("repeat", holdout), modes, tables)
    verify_flight(raw("air", roof_path), whole[0], wide, modes, tables)
    tables["history"] = extend_history(tables["directions"])
    out.mkdir()
    records = [
        tab.save(
            out,
            name,
            rows,
            compress=name in ("arms", "ledger", "matches", "opposite", "directions", "arrivals"),
        )
        for name, rows in sorted(tables.items())
    ]
    metadata = {
        "eligible": False,
        "level": 13,
        "selection": decision,
        "full": totals,
        "groups": trials.SETS,
        "arms": trials.SUBSETS,
        "receipts": records,
        "sources": sha(PINS.read_bytes()),
        "health": profile.SIGNATURE,
        "programs": {f: sha((HERE / f).read_bytes()) for f in specs["files"]},
    }
    (out / "audit.json").write_text(
        json.dumps(metadata, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8"
    )
    return [r[:2] for r in records]


if __name__ == "__main__":
    print(build(list(map(Path, sys.argv[1:]))))
