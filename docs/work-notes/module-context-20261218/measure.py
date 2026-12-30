"""Reproduce the conditional comparisons, without writing grades or fitting preferences."""

from collections import defaultdict, Counter
from itertools import combinations, product
import csv, gzip, json, sys
from math import fsum, isclose
from statistics import mean
from pathlib import Path
from strength.storage import ROOT
from strength.contracts import LEVELS
from strength.adventure.career_wizard import validate_history
from strength.adventure.career_replay import SEEDS
from module_runs import SEEDS as SECOND

N = ROOT / "docs/work-notes"
C = N / "career-options-20261218"
W = N / "wizard-options-20261218"
teams = ("mixed", "bard")
days = "ABCDE"


def eq(a, b):
    if not isclose(a, b, rel_tol=1e-10, abs_tol=1e-8):
        raise ValueError((a, b))


def table(file):
    with (gzip.open if file.suffix == ".gz" else open)(file, "rt", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def write(file, rows):
    with file.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def by_tier(l):
    (t,) = [t for t, (lo, hi) in enumerate(LEVELS, 1) if lo <= l <= hi]
    return t


def span(t):
    lo, hi = LEVELS[t - 1]
    return range(lo, hi + 1)


def minus(a, b):
    return [x - y for x, y in zip(a, b, strict=True)]


def effect(v, p):
    return 0.1 * fsum((q - 0.25) * d for q, d in zip(p, v, strict=True))


def bounds(v, cap):
    # Linear diagnostic only. Same prior by task on both sides of the comparison.
    if cap == 1:
        p = (1, 0.25, 0, 0, 0)
    elif cap == 0.5:
        p = (0.5, 0.5, 0.25, 0, 0)
    else:
        raise ValueError(cap)
    return effect(sorted(v), p), effect(sorted(v, reverse=True), p)


def flip(a, b):
    return int(abs(a) > 1e-8 and abs(b) > 1e-8 and (a > 0) != (b > 0))


def wizard(out):
    cards = json.loads((N / "tier-adventure-days/cards.json").read_bytes())["cards"]
    assert len(cards) == 20 and len({(x["tier"], x["book"]) for x in cards}) == 20
    premise = {x["tier"]: days.index(x["id"]) for x in cards if x["book"] == "kftgv"}
    assert premise == {1: 2, 2: 1}
    hist = table(W / "histories.csv.gz")
    for x in hist:
        for k in ("level", "index", "id", "featAt"):
            x[k] = int(x[k])
        x["share"] = float(x["share"])
    timeline = validate_history(hist)
    with gzip.open(W / "observations.json.gz") as f:
        obs = {x["index"]: x for x in json.load(f) if not x["added"]}
    assert len(timeline) == 2000 and len(obs) == 1180
    grouped = defaultdict(list)
    weight = Counter()
    for x in timeline:
        n = x["opening"]
        r = obs[n]
        assert (r["identity"], r["level"]) == (x["identity"], x["level"]) and len(r["values"]) == 88
        grouped[x["identity"], x["level"], x["sheet"]].append((x["share"], r["values"]))
        weight[n] += x["share"]
    assert weight.keys() == obs.keys()
    for n, w in weight.items():
        eq(w, obs[n]["share"])
    per = {}
    study = []
    comparisons = []
    local = []
    for (who, l, sheet), series in grouped.items():
        mass = fsum(w for w, x in series)
        eq(mass, {"混合卡": 0.75, "侦察卡": 0.25}[sheet])
        per[who, l, sheet] = [100 * fsum(w * v[i] for w, v in series) / mass for i in range(20)]
    ids = sorted({k[0] for k in grouped})
    for who, l in product(ids, range(1, 21)):
        dif = minus(per[who, l, "侦察卡"], per[who, l, "混合卡"])
        for d, c in enumerate(days):
            mix, bd = [mean(dif[4 * d + 2 * j : 4 * d + 2 * j + 2]) for j in range(2)]
            local.append(
                dict(
                    identity=who,
                    level=l,
                    day=str(by_tier(l)) + c,
                    mixed=mix,
                    bard=bd,
                    delta=mean((mix, bd)),
                )
            )
    lookup = {}
    for x in table(W / "stages.csv"):
        t = int(x["tier"])
        team = x["team"]
        batch = int(x["batch"])
        who = x["identity"]
        side = [j for j, z in enumerate(teams) if team in ("both", z)]
        b = [i for i in range(2) if batch in (0, i + 1)]

        def curve(sheet):
            return [
                mean(per[who, l, sheet][4 * d + 2 * j + i] for l in span(t) for j in side for i in b)
                for d in range(5)
            ]

        v = minus(curve("侦察卡"), curve("混合卡"))
        anchor = float(x["weighted"])
        eq(anchor, 0.75 * float(x["mixed"]) + 0.25 * float(x["scout"]))
        slow, shigh = bounds(v, 0.5)
        lo, hi = bounds(v, 1)
        r = dict(
            identity=who,
            tier=t,
            team=team,
            batch=batch,
            base72=anchor,
            **dict(zip(days, v)),
            boundedLow=slow,
            boundedHigh=shigh,
            low=lo,
            high=hi
        )
        # Hold the other 22% fixed. full72 also changes its prior by 5pp.
        if t in premise:
            target = premise[t]
            at = lambda p, q: effect(v, [p if d == target else q for d in range(5)])
            r.update(
                sameMass=at(0.5, 0.1875),
                tilt=at(0.5, 0.25),
                uniform=at(0.30, 0.30),
                full72=at(0.5, 0.25) + 0.05 * (float(x["scout"]) - float(x["mixed"]) - 0.5 * mean(v)),
                extreme=at(1, 0.25),
                extremeSame=at(1, 0.0625),
            )
            eq(r["tilt"] - r["uniform"], 0.8 * r["sameMass"])
        else:
            r.update(dict.fromkeys(["sameMass", "tilt", "uniform", "full72", "extreme", "extremeSame"], 0))
        study.append(r)
        lookup[t, team, batch, who] = r
    for t in range(1, 5):
        for team, batch in [("both", 0), ("mixed", 0), ("bard", 0), ("both", 1), ("both", 2)]:
            for a, b in combinations(ids, 2):
                x, y = [lookup[t, team, batch, u] for u in (a, b)]
                gap = x["base72"] - y["base72"]
                v = [x[c] - y[c] for c in days]
                row = dict(tier=t, team=team, batch=batch, a=a, b=b, gap=gap)
                for k in ("sameMass", "tilt", "full72", "uniform", "extreme", "extremeSame"):
                    row[k] = gap + x[k] - y[k]
                    row[k + "Flip"] = flip(gap, row[k])
                for cap, k in ((0.5, "bounded"), (1, "any")):
                    lo, hi = bounds(v, cap)
                    row[k + "Lo"] = gap + lo
                    row[k + "Hi"] = gap + hi
                    row[k + "CanFlip"] = flip(gap, gap + lo) + flip(gap, gap + hi)
                comparisons.append(row)
    assert len(study) == 180 and len(comparisons) == 720
    write(out / "wizard.csv", study)
    write(out / "pairs.csv", comparisons)
    write(out / "levels.csv", local)


def fixed(out):
    rows = table(C / "paired.csv.gz")
    groups = defaultdict(list)
    for r in rows:
        eq(mean(float(r[d]) for d in days), float(r["day"]))
        groups[by_tier(int(r["level"])), r["name"]].append(r)
    gear = []
    for t in range(1, 5):

        def get(key):
            values = groups[t, key]
            assert len(values) == 4 * len(span(t))
            return [mean(float(r[k]) for r in values) for k in days]

        for name in ["archer", "hybrid", "single", "twin"]:
            a, b, c = [get(name + "/support" + suffix) for suffix in ("", "/spare", "/stocked")]
            for label, v in [("40-20", minus(b, a)), ("60-40", minus(c, b))]:
                gear.append(
                    dict(
                        tier=t,
                        name=name,
                        contrast=label,
                        **dict(zip(days, v)),
                        day=mean(v),
                        weighted=0.5 * mean(v)
                    )
                )
        for role in ("single", "twin"):
            v = minus(get(role + "/support/spare"), get("archer/support/spare"))
            gear.append(
                dict(
                    tier=t,
                    name=role,
                    contrast="vs-archer",
                    **dict(zip(days, v)),
                    day=mean(v),
                    weighted=0.5 * mean(v)
                )
            )
    write(out / "arms.csv", gear)
    cross = []
    fixed = table(C / "all.csv")
    for r in table(out / "wizard.csv"):
        if int(r["tier"]) > 2:
            continue
        matched = [q for q in fixed if all(r[k] == q[k] for k in ("tier", "team", "batch"))]
        assert len(matched) == 10
        for q in matched:
            gap = float(r["base72"]) - float(q["value"])
            row = dict(
                tier=r["tier"],
                team=r["team"],
                batch=r["batch"],
                wizard=r["identity"],
                route=q["identity"],
                variant=q["variant"],
                gap=gap,
            )
            for k in ("sameMass", "tilt", "full72", "uniform", "extreme", "extremeSame"):
                row[k] = gap + float(r[k])
                row[k + "Flip"] = flip(gap, row[k])
            cross.append(row)
    write(out / "routes.csv", cross)


def spells(work, out):
    with gzip.open(work / "panel.json.gz") as f:
        rows = json.load(f)
    assert len(rows) == 7680
    conditions = (
        ("Bard", "low_coverage", "control_shared_support"),
        ("Cleric", "omit Spirit Guardians", "omit Command"),
        ("Druid", "omit Healing Word", "Cure Wounds"),
        ("Ranger", "omit Cure Wounds", "Aid"),
        ("Cleric", "Silence", "Enhance Ability"),
        ("Druid", "Pass without Trace", "Cure Wounds"),
        ("Ranger", "Pass without Trace", "Aid"),
    )
    index = {}
    refs = {}
    check = defaultdict(list)
    payments = Counter()
    for r in rows:
        key = r["cls"], r["choice"], r["l"], r["task"], r["team"], r["seed"]
        assert (
            key not in index
            and r["seed"] in SEEDS + SECOND
            and 0 <= r["own"] <= 1 + 1e-7
            and r["sample"] == (256 if r["seed"] in SEEDS else 512)
            and r["task"] // 5 + 1 == by_tier(r["l"])
        )
        index[key] = r
        assert refs.setdefault(key[2:], r["ref"]) == r["ref"]
        eq(r["net"], 100 * (r["own"] - r["ref"]))
        if r["cls"] == "Bard" and r["seed"] in SEEDS:
            check[(r["choice"], r["l"], r["team"], SEEDS.index(r["seed"]) + 1)].append(r["net"])
        for name, n in r["paid"].items():
            payments[r["cls"], r["choice"], name] += n
    assert len(check) == 128 and len(refs) == 640
    for z in table(C / "bard-levels.csv"):
        if z["mode"] != "hour" or int(z["level"]) < 5 or z["path"] == "adept_at8_coverage":
            continue
        eq(mean(check.pop((z["path"], int(z["level"]), z["team"], int(z["batch"])))), float(z["day"]))
    assert not check
    result = []
    for cls, left, right in conditions:
        for name, seeds in (("first", SEEDS), ("next", SECOND)):
            for t in range(2, 5):
                for side in ("both", *teams):
                    ls = span(t)

                    def value(l, d, team, seed):
                        a, b = [index[cls, c, l, 5 * (t - 1) + d, team, seed] for c in (left, right)]
                        if cls == "Bard" and l < 10:
                            assert a["own"] == b["own"] and a["paid"] == b["paid"]
                        if left == "Silence":
                            assert a["own"] == b["own"] and a["paid"] == b["paid"]
                        return a["net"] - b["net"]

                    path = lambda l, d: mean(
                        value(l, d, m, s) for m in teams if side in ("both", m) for s in seeds
                    )
                    for lev in (0, *ls):
                        v = [mean(path(l, d) for l in ls if not lev or l == lev) for d in range(5)]
                        # Illustrative: best variant per task versus best fixed variant, after seeing results.
                        bonus = mean(max(x, 0) for x in v) - max(mean(v), 0)
                        result.append(
                            dict(
                                cls=cls,
                                left=left,
                                right=right,
                                set=name,
                                tier=t,
                                level=lev,
                                team=side,
                                **dict(zip(days, v)),
                                day=mean(v),
                                oraclePP=bonus
                            )
                        )
    write(out / "spells.csv", result)
    write(
        out / "costs.csv",
        [dict(cls=k, choice=v, spell=s, uses=c) for (k, v, s), c in sorted(payments.items())],
    )
    return refs


def books(work, out, refs):
    from book_runs import MISSILE, LANG

    with gzip.open(work / "books.json.gz") as f:
        raw = json.load(f)
    with gzip.open(work / "focus.json.gz") as f:
        absent = json.load(f)
    with gzip.open(W / "observations.json.gz") as f:
        old = {x["index"]: x for x in json.load(f) if not x["added"] and x["level"] <= 10}
    controls = {(r["index"], r["label"]): r for r in absent}
    assert len(controls) == len(absent) and all(r["replayed"] for r in absent)
    assert {k for k in old} == {r["index"] for r in raw if r["label"] == "original"}
    assert {k for k in old if old[k]["level"] >= 5} == {r["index"] for r in absent}
    ids = sorted({x["who"] for x in raw})
    seen = set()
    ledger = defaultdict(list)
    for r in raw:
        k = r["index"]
        l = r["l"]
        who = r["who"]
        label = r["label"]
        assert (k, label) not in seen
        seen.add((k, label))
        assert (old[k]["identity"], old[k]["level"], old[k]["share"]) == (who, l, r["share"])
        if label == "original":
            assert old[k]["values"][:20] == [x["own"] for x in r["results"][:20]]
        else:
            assert r["sheet"] == "侦察卡"
        data = r["results"]
        if l >= 5:
            blind = controls[k, label]["results"]
        assert len(data) == 40
        for i, v in enumerate(data):
            d = i % 20 // 4
            team = teams[i % 4 // 2]
            seed = (SEEDS + SECOND)[i % 2 + 2 * (i // 20)]
            assert (v["team"], v["seed"], v["task"]) == (team, seed, 5 * (by_tier(l) - 1) + d)
            j = l, v["task"], team, seed
            assert refs.setdefault(j, v["ref"]) == v["ref"]
            no = v
            if l >= 5 and d == 1:
                no = blind[i // 20 * 4 + i % 4]
                assert no["ref"] == v["ref"] and no["seed"] == seed and no["team"] == team
                assert "Clairvoyance/slot" not in no["paid"]
                if not v["paid"].get("Clairvoyance/slot"):
                    assert no == v
            name = "mixedBook" if r["sheet"] == "混合卡" else "scout" if label == "original" else label
            uses = v["paid"].get("Clairvoyance/slot", 0) / v["samples"]
            ledger[who, l, d, name, team, seed].append(
                (
                    r["share"],
                    100 * (v["own"] - v["ref"]),
                    100 * (no["own"] - v["ref"]),
                    uses,
                    v["paid"].get(MISSILE + "/slot", 0) / v["samples"],
                    v["paid"].get(LANG + "/slot", 0) / v["samples"],
                )
            )
    assert len(ids) == 9 and len(refs) == 800
    result = []
    for who in ids:
        for l in range(1, 11):
            for d, c in enumerate(days):
                for side in ("both", *teams):
                    for samples, seeds in [("first", SEEDS), ("next", SECOND)]:
                        key = dict(identity=who, level=l, day=str(by_tier(l)) + c, team=side, set=samples)

                        def score(label, n):
                            rows = []
                            for team in teams:
                                if side not in (team, "both"):
                                    continue
                                for seed in seeds:
                                    values = ledger[who, l, d, label, team, seed]
                                    mass = fsum(v[0] for v in values)
                                    eq(mass, 0.75 if label == "mixedBook" else 0.25)
                                    rows.append(fsum(v[0] * v[n] for v in values) / mass)
                            return mean(rows)

                        a, b, m = (score(q, 1) for q in ("mixedBook", "scout", MISSILE))
                        gap = b - a
                        row = dict(
                            **key,
                            mixed=a,
                            scout=b,
                            missile=m,
                            before=gap,
                            after=m - a,
                            gain=m - b,
                            missilePaid=score(MISSILE, 4),
                            langPaid=score("scout", 5)
                        )
                        if l >= 5 and d == 1:
                            for nm, label in [
                                ("mixed", "mixedBook"),
                                ("scout", "scout"),
                                ("missile", MISSILE),
                            ]:
                                row[nm + "NoFocus"] = score(label, 2)
                                row[nm + "FocusPaid"] = score(label, 3)
                        else:
                            for nm in ("mixed", "scout", "missile"):
                                row[nm + "NoFocus"] = row[nm + "FocusPaid"] = ""
                        result.append(row)
    write(out / "one.csv", result)
    base = {(r["identity"], r["level"], r["day"]): r for r in table(out / "levels.csv")}
    for r in result:
        if r["set"] == "first":
            key = (r["identity"], str(r["level"]), r["day"])
            eq(r["before"], float(base[key]["delta" if r["team"] == "both" else r["team"]]))
    index = {(r["identity"], r["level"], r["day"], r["team"], r["set"]): r for r in result}
    recalibrated = []
    for x in table(out / "wizard.csv"):
        t = int(x["tier"])
        side = x["team"]
        who = x["identity"]
        if t > 2 or x["batch"] != "0":
            continue
        d0 = {1: 2, 2: 1}[t]
        for sample in ("first", "next"):

            def calc(n):
                return [mean(index[who, l, str(t) + d, side, sample][n] for l in span(t)) for d in days]

            orig = calc("before")
            fixed = calc("after")
            gain = calc("gain")
            delta = 0.025 * fsum(gain)
            if sample == "first":
                for k, v in zip(days, orig):
                    eq(v, float(x[k]))
                eq(0.025 * orig[d0], float(x["tilt"]))
            recalibrated.append(
                dict(
                    identity=who,
                    tier=t,
                    team=side,
                    set=sample,
                    **dict(zip(days, fixed)),
                    initial=orig[d0],
                    corrected=fixed[d0],
                    firstTierEffect=0.025 * orig[d0],
                    afterTierEffect=0.025 * fixed[d0],
                    sameAfter=effect(fixed, [0.5 if j == d0 else 0.1875 for j in range(5)]),
                    ordinary25=delta
                )
            )
    write(out / "adjusted.csv", recalibrated)
    return dict(
        profiles=len(raw),
        old=len(old),
        foci=len(controls),
        recovered=sum(r["label"] == MISSILE for r in raw),
        added=sum(r["label"] == MISSILE and r["empty"] == 1 for r in raw),
    )


def intervals(work, out, order):
    """Probe the significance of not knowing who brings what. No winner is fed back into selection."""
    from strength.adventure.wizard_portfolio_report import value
    from strength.function.core import FIELD_W
    from book_runs import MISSILE

    eq(fsum(FIELD_W), 0.22)
    with gzip.open(work / "field.json.gz") as f:
        field = {r["index"]: r for r in json.load(f)}
    with gzip.open(work / "books.json.gz") as f:
        raw = json.load(f)
    with gzip.open(W / "observations.json.gz") as f:
        obs = {x["index"]: x for x in json.load(f) if not x["added"]}
    # Prior study used the same reference and the same two field batches across cards.
    ctrl = {}
    for k, r in field.items():
        c = [[0, *x[1:]] for x in r["values"]]
        assert ctrl.setdefault(r["level"], c) == c
    changes = {}
    if order != "legacy":
        with gzip.open(work / "filled.json.gz") as f:
            all_changes = json.load(f)
        changes = {(x["index"], x["label"]): x for x in all_changes if order in x["orders"]}
        assert len(changes) == 136
    group = defaultdict(list)
    paid = Counter()
    revised = defaultdict(list)
    for r in raw:
        k = r["index"]
        l = r["l"]
        if r["label"] not in ("original", MISSILE):
            continue
        old = obs[k]
        v = [x["own"] for x in r["results"][:20]]
        comp = [[0, x["ref"]] for x in r["results"][:20]] + ctrl[l]
        if r["label"] == "original":
            v += old["values"][20:]
            name = r["sheet"]
        else:
            assert r["profile"] == field[k]["profile"]
            v += [x[0] for x in field[k]["values"]]
            name = MISSILE
        confirmation = [x["own"] - x["ref"] for x in r["results"][20:]]
        if order != "legacy" and r["empty"]:
            alt = changes.pop((k, r["label"]))
            assert len(alt["extra"]) == r["empty"] and alt["level"] == l
            results = alt["results"]
            assert len(results) == 108
            assert [z[0][1] for z in results[:40]] == [x["ref"] for x in r["results"]]
            assert [z[0][1:] for z in results[40:]] == [x[1:] for x in ctrl[l]]
            v = [z[0][0] for z in results[:20] + results[40:]]
            confirmation = [x[0][0] - x[0][1] for x in results[20:40]]
            for i, (_, costs) in enumerate(results):
                for spell in alt["extra"]:
                    paid["day" if i < 40 else "field", spell] += costs.get(spell + "/slot", 0)
        for i, z in enumerate(confirmation):
            revised[r["who"], l, name, i // 4, i % 4 // 2].append(
                (r["share"], 100 * z, 100 * (v[i] - comp[i][1]))
            )
        for side, batch in product(range(2), repeat=2):
            score = value(v, comp, side, batch)
            day = [(v[i] - comp[i][1]) * 100 for i in range(2 * side + batch, 20, 4)]
            group[r["who"], l, name, side, batch].append((r["share"], score, day))
    rates = {}
    endpoints = []
    for r in table(out / "wizard.csv"):
        t = int(r["tier"])
        a = r["identity"]
        team = r["team"]
        batch = int(r["batch"])
        if t > 2:
            continue

        def scores(name):
            ys = []
            for l, side, i in product(span(t), range(2), range(2)):
                if team not in ("both", teams[side]) or batch not in (0, i + 1):
                    continue
                cells = group[a, l, name, side, i]
                mass = fsum(x[0] for x in cells)
                eq(mass, 0.75 if name == "混合卡" else 0.25)
                ys.append(
                    [fsum(w * s for w, s, d in cells) / mass]
                    + [fsum(w * d[j] for w, s, d in cells) / mass for j in range(5)]
                )
            return [mean(c) for c in zip(*ys)]

        mix, scout, mm = map(scores, ("混合卡", "侦察卡", MISSILE))
        prior = 0.75 * mix[0] + 0.25 * scout[0]
        if order == "legacy" or t == 1:
            eq(prior, float(r["base72"]))
            for i, d in enumerate(days, 1):
                eq(scout[i] - mix[i], float(r[d]))
        j = {1: 3, 2: 2}[t]

        # q is the share of an otherwise unchanged scout book taking the alternate ordinary choice.
        # p is the scout book share for the one advertised heist. Others stay at 25%.
        # field is matched to the marginal share over the five tested missions.
        def blended(p, q):
            target = minus([(1 - q) * x + q * y for x, y in zip(scout, mm)], mix)
            w = 0.25 + (p - 0.25) / 5
            return mix[0] + w * target[0] + 0.1 * (p - 0.25) * (target[j] - mean(target[1:]))

        v = [blended(p, q) for p, q in ((0.25, 0), (0.5, 0), (0.25, 1), (0.5, 1))]
        eq(v[0], prior)
        if order == "legacy" or t == 1:
            eq(v[1] - prior, float(r["full72"]))
        for i, (p, q) in enumerate(((0.25, 0), (0.5, 0), (0.25, 1), (0.5, 1))):
            # Rebuild as a five-term mixture. No optimization over spell lists or tasks.
            sc = mm if q else scout
            many = fsum((p if d == j else 0.25) * (sc[d] - mix[d]) for d in range(1, 6))
            check = (
                mix[0] + 0.1 * many + (p + 1) / 5 * (sc[0] - mix[0] - 0.5 * mean(minus(sc[1:], mix[1:])))
            )
            eq(v[i], check)
        rates[t, team, batch, a] = v
        first = 0.025 * fsum(minus(mm[1:], scout[1:]))
        endpoints.append(
            dict(
                order=order,
                tier=t,
                identity=a,
                team=team,
                batch=batch,
                base=v[0],
                heist=v[1],
                slot=v[2],
                both=v[3],
                slotDay=first,
                slotField=v[2] - v[0] - first,
                heistAfter=v[3] - v[2],
            )
        )
    compare = []
    fixed = table(C / "all.csv")

    def threshold(u, v):
        if not flip(u, v):
            return ""
        return u / (u - v)

    for (t, team, batch, who), v in rates.items():
        candidates = [
            ("named", r["identity"], r["variant"], [float(r["value"])] * 4)
            for r in fixed
            if (int(r["tier"]), r["team"], int(r["batch"])) == (t, team, batch)
        ]
        candidates.extend(
            ("wizard", other, "", y)
            for (tier, m, b, other), y in rates.items()
            if (tier, m, b) == (t, team, batch) and other > who
        )
        for groupname, other, variant, y in candidates:
            e = minus(v, y)
            compare.append(
                dict(
                    order=order,
                    tier=t,
                    team=team,
                    batch=batch,
                    a=who,
                    b=other,
                    variant=variant,
                    group=groupname,
                    base=e[0],
                    heist=e[1],
                    slot=e[2],
                    both=e[3],
                    rangeLow=min(e),
                    rangeHigh=max(e),
                    strictFlip=flip(min(e), max(e)),
                    touch=int(min(e) <= 1e-8 and max(e) >= -1e-8),
                    heistBefore=flip(e[0], e[1]),
                    heistAfter=flip(e[2], e[3]),
                    slotBefore=flip(e[0], e[2]),
                    slotAfter=flip(e[1], e[3]),
                    q25=threshold(e[0], e[2]),
                    q50=threshold(e[1], e[3]),
                )
            )
    assert len(compare) == 1260
    assert not changes
    contrasts = []
    for t in (1, 2):
        for team in ("both", *teams):
            for d in range(5):
                for l in (0, *span(t)):
                    for label, j in [("first", 2), ("next", 1)]:

                        def calc(name):
                            cells = []
                            for a, lev, side in product(sorted({k[3] for k in rates}), span(t), range(2)):
                                if (l and l != lev) or team not in ("both", teams[side]):
                                    continue
                                xs = revised[a, lev, name, d, side]
                                mass = fsum(x[0] for x in xs)
                                eq(mass, 1.5 if name == "混合卡" else 0.5)
                                cells.append(fsum(x[0] * x[j] for x in xs) / mass)
                            return mean(cells)

                        a, b, m = map(calc, ("混合卡", "侦察卡", MISSILE))
                        contrasts.append(
                            dict(
                                order=order,
                                set=label,
                                day=str(t) + days[d],
                                level=l,
                                team=team,
                                mixed=a,
                                scout=b,
                                missile=m,
                                before=b - a,
                                after=m - a,
                            )
                        )
    return endpoints, compare, contrasts, {k + "/" + n: v for (k, n), v in paid.items()}


def summary(work, out):
    from hashlib import sha256
    import platform
    import subprocess

    if out.is_relative_to(ROOT):
        raise ValueError("use external paths")
    out.mkdir()
    wizard(out)
    fixed(out)
    refs = spells(work, out)
    meta = books(work, out, refs)
    endpoints = []
    pairs = []
    days_out = []
    paid = {}
    for policy in ("legacy", "lock", "eye"):
        a, b, c, spent = intervals(work, out, policy)
        endpoints.extend(a)
        pairs.extend(b)
        days_out.extend(c)
        paid[policy] = spent
    write(out / "scores.csv", endpoints)
    write(out / "sensitivity.csv", pairs)
    write(out / "daily.csv", days_out)
    rates = []
    for order, t, group, team, batch in product(
        ("legacy", "lock", "eye"), (1, 2), ("wizard", "named"), ("both", "mixed", "bard"), (0, 1, 2)
    ):
        if batch and team != "both":
            continue
        observed = [
            x
            for x in pairs
            if (x["order"], x["tier"], x["group"], x["team"], x["batch"]) == (order, t, group, team, batch)
        ]
        assert len(observed) == (36 if group == "wizard" else 90)
        for q in (0, 0.25, 0.50, 0.75, 1):
            d = sum(flip(x["base"], (1 - q) * x["base"] + q * x["slot"]) for x in observed)
            p = sum(
                flip((1 - q) * x["base"] + q * x["slot"], (1 - q) * x["heist"] + q * x["both"])
                for x in observed
            )
            rates.append(
                dict(
                    order=order,
                    tier=t,
                    group=group,
                    team=team,
                    batch=batch,
                    q=q,
                    pairs=len(observed),
                    slotFlips=d,
                    heistFlips=p,
                    anyCorner=sum(x["strictFlip"] for x in observed),
                    tieOrFlip=sum(x["touch"] for x in observed),
                )
            )
    write(out / "grid.csv", rates)
    # Both cohorts match their source in the original run. Do not permit a second-order
    # reweighting to silently swap the roles of the two interventions.
    for q in (0, 0.25, 0.5, 0.75, 1):

        def result_rows(k):
            return [
                (r["slotFlips"], r["heistFlips"])
                for r in rates
                if r["order"] == k and r["team"] == "both" and not r["batch"] and r["q"] == q
            ]

        assert result_rows("lock") == result_rows("eye")
    assert all(not x["slotFlips"] for x in rates if not x["q"])
    assert len(days_out) == 1080
    assert len(set(SEEDS + SECOND)) == 4
    data_files = [work / (n + ".json.gz") for n in ("panel", "books", "focus", "field", "filled")]
    sources = (
        [W / f for f in ("histories.csv.gz", "observations.json.gz", "stages.csv")]
        + [C / f for f in ("paired.csv.gz", "all.csv", "bard-levels.csv", "report.json")]
        + [N / "tier-adventure-days/cards.json", N / "adventure-policy-evidence/module-loot-reviewed.json"]
    )
    digest = lambda f: sha256(f.read_bytes()).hexdigest()
    result = dict(
        rankEligible=False,
        scripts={x.name: digest(x) for x in sorted(Path(__file__).parent.glob("*.py"))},
        priorStudy="6dd6edbc5c0b203349ce0af3dcc25655a92bb984",
        original=SEEDS,
        new=SECOND,
        profiles=meta,
        paymentsByFiller=paid,
        engines=json.loads((C / "report.json").read_bytes())["engines"],
        material={str(x.relative_to(ROOT)): digest(x) for x in sources},
        python=platform.python_version(),
        node=subprocess.check_output(["node", "--version"], text=True).strip(),
        raw={f.name: digest(f) for f in data_files},
        derived={f.name: digest(f) for f in sorted(out.glob("*.csv"))},
    )
    (out / "report.json").write_text(
        json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    )
    print(meta, paid)


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("enable assertions")
    summary(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
