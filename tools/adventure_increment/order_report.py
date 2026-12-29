"""Report separate policy uncertainty and unresolved adventure outcomes."""

from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path
from statistics import fmean, pstdev
import gzip, json, lzma, sys
from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode, digest
from field_report import guarded
from priority import STRATEGIES, SEEDS, conditions, panels
from totals import table, load
from door_order import ROLES, FOCUS, validate
from twins import archive

SUB = ROLES[2]
SCALE = 10**12
GRIDS = ("square", "alternating")


def group_count(events):
    # One use can be paired at most once. Raw members of the same profile,
    # location, owner and complete candidate set, not the sequence number.
    aligned = grouped = 0
    waves = [defaultdict(Counter), defaultdict(Counter)]
    for i, marks in events.items():
        panel = panels()[i]
        waves[panel["batch"]][panel["peers"]].update(marks)
    for k in waves[0].keys() & waves[1].keys():
        matched = (waves[0][k] & waves[1][k]).total()
        aligned += 2 * matched
        grouped += matched > 0
    return dict(
        events=sum(r.total() for r in events.values()),
        openings=sum(bool(v) for v in events.values()),
        matched=aligned,
        pairs=grouped,
    )


def compact(q, v, spot):
    a = v["r"]
    group = panels()[q["index"]]["actors"]

    def unit(id):
        return group[int(id[4:])]

    marks = Counter()
    for d in v["hits"]:
        if d["paid"] is not None:
            candidates = tuple(sorted(unit(n) for n in d["raw"]))
            marks[d["site"], d["owner"], candidates] += 1
    report = dict(
        strategies=v["strategies"],
        observed=[[*key, n] for key, n in sorted(marks.items())],
        outcome=dict(
            figures=a["figures"],
            dead=a["dead"],
            departed=sorted(a["departed"]),
            entered=sorted(a["entered"]),
            clock=a["clock"],
        ),
        features=dict(
            opportunities=dict(preserve=v.get("channels", 0)),
            activations=dict(preserve=a["personal"].get("Preserve Life", 0)),
        ),
        stream=v["stream"],
        calls=v["draws"],
        result=digest(a),
        ledger=a["casting"]["proof"],
        probes=len(v["hits"]),
        tieStates=len(set((h["site"], h["owner"], h["at"]) for h in v["hits"])),
    )
    if spot:
        report.update(
            first=v["first"],
            dice=v["diceChange"],
            target=v["healChange"],
            bill=v["paidChange"],
            heals=v["heals"],
            balances=[a["starts"][q["hero"]][4], a["final"][q["hero"]][4]],
        )
    return report


def evidence(root, folder, classification, spot, clock):
    stamp = (folder / "plan").read_text()
    require(len(stamp) == 64, "bad run")
    report = []
    efforts = Counter()
    if classification == "gate":
        old = archive()
        cases = defaultdict(list)
        for i in range(0, 15 if spot else 5720, 20):
            envelope = json.loads(gzip.decompress((folder / f"{i}.gz").read_bytes()))
            rows = envelope["rows"]
            require(envelope["proof"] == digest([stamp, i, rows]), "receipt")
            for q, values in rows:
                validate(q, values, old, "witness" if spot else "all")
                key = q["picks"][q["hero"]]
                allele = int(key.split(":")[-2])
                mass = Fraction(q["weight"]) * SCALE
                require(
                    mass.denominator == 1 and (key.split(":")[0] == q["role"]), "weight"
                )
                for r in values:
                    efforts[r["strategies"][0]] += r["ns"]
                cases[q["index"]].append(
                    [
                        q["role"],
                        allele,
                        q["ruler"],
                        int(mass),
                        [compact(q, r, spot) for r in values],
                    ]
                )
        report = list(sorted(cases.items()))
    else:
        for i in [299] if spot else range(572):
            record = json.loads(gzip.decompress((folder / f"{i}.gz").read_bytes()))
            rows = record["rows"]
            require(
                record["seal"] == stamp
                and record["i"] == i
                and record["proof"] == digest([stamp, i, rows]),
                "receipt",
            )
            efforts.update(record["effort"])
            report.append([i, rows])
    verify(classification, report, spot)
    return dict(schedule=stamp, rows=report, effort=dict(efforts), timing=clock)


def verify(kind, rows, spot):
    require(
        [i for i, _ in rows] == (sorted(FOCUS) if kind == "gate" else [299])
        if spot
        else [i for i, _ in rows] == list(range(572)),
        "panels",
    )
    family = {}
    for i, entries in rows:
        weights = Counter()
        distinct = set()
        for role, j, grid, w, groups in entries:
            require(
                role in ROLES and w > 0 and (role, j, grid) not in distinct, "collision"
            )
            distinct.add((role, j, grid))
            weights[role, grid] += w
            require(family.setdefault((role, j), w) == w, "changed share")
            seen = []
            for trial in groups:
                seen.extend(trial["strategies"])
                require(
                    all(len(trial[k]) == 64 for k in ("stream", "result", "ledger")),
                    "unsigned",
                )
                for _, owner, options, c in trial["observed"]:
                    require(
                        owner in panels()[i]["actors"]
                        and c > 0
                        and len(set(options)) == len(options) >= 2,
                        "tie",
                    )
                if kind == "gate":
                    low, high = trial["outcome"]["figures"]
                    require(0 <= low <= high <= 2, "invalid bounds")
                else:
                    s = trial["outcome"]
                    require(
                        0 <= s["road"] <= 3 - s["patrolLost"]
                        and s["delivered"] in (0, 1)
                        and not s["lost"] & s["confirmed"]
                        and s["lost"] | s["confirmed"] <= 15,
                        "mission results",
                    )
            require(
                sorted(seen)
                == sorted([*STRATEGIES, *(("rev", "mix") if spot else ())]),
                "missing arm",
            )
        grids = (FOCUS[i],) if spot and kind == "gate" else GRIDS
        require(
            weights == {(r, g): SCALE for r in ROLES for g in grids}, "unbalanced draws"
        )
        require(
            len(distinct) == (5 if kind == "gate" else 17) * len(grids), "profile count"
        )
    return family


def effective(kind, value):
    # The mission score is measured in twelfths. Keep confirmed delivery
    # and road rescue as separate observations. The only modeled
    # mission score interval is issued by the gate. The separate party count
    # retains unresolved lives. Neither is a statistical confidence band.
    if kind == "gate":
        lo, hi = value["figures"]
        return {"gate": (6 * lo, 6 * hi)}
    a = value["road"]
    b = value["delivered"]
    return {
        "road": (4 * a, None),
        "delivery": (12 * b, None),
        "trial25": (a + 9 * b, None),
        "party": (
            3 * value["confirmed"].bit_count(),
            3 * (4 - value["lost"].bit_count()),
        ),
    }


def population(kind, entries):
    samples = defaultdict(lambda: defaultdict(Counter))
    ties = defaultdict(lambda: defaultdict(Counter))
    abilities = defaultdict(Counter)
    slots = {}
    for index, rows in entries:
        for who, j, grid, mass, groups in rows:
            for trial in groups:
                outcome = trial["outcome"]
                for strategy in trial["strategies"]:
                    base = (who, grid, strategy)
                    row = samples[base][index]
                    for metric, (lo, hi) in effective(kind, outcome).items():
                        row[metric] += lo * mass
                        if hi is not None:
                            row[metric + "_upper"] += hi * mass
                    if who != SUB:
                        continue
                    for site, owner, options, c in trial["observed"]:
                        k = "strike" if kind == "station" else site
                        ties[grid, strategy, k, j][index][
                            site, owner, tuple(options)
                        ] += c
                    if kind == "station":
                        for site, owner, options, c in trial["allStrikes"]:
                            ties[grid, strategy, "includingChecks", j][index][
                                site, owner, tuple(options)
                            ] += c
                    slots[grid, j] = mass
                    if strategy == "original":
                        f = trial["features"]
                        for feat in (
                            ("preserve", "disciple", "blessed")
                            if kind == "station"
                            else ("preserve",)
                        ):
                            offered = f["opportunities"].get(feat, 0)
                            used = f["activations"].get(feat, 0)
                            require(0 <= used <= offered, "overreported ability")
                            z = abilities[grid, feat]
                            z.update(
                                dict(
                                    chances=offered * mass,
                                    used=used * mass,
                                    seen=int(offered > 0) * mass,
                                    fired=int(used > 0) * mass,
                                    selfHealed=f["opportunities"].get("blessedHP", 0)
                                    * mass
                                    if feat == "blessed"
                                    else 0,
                                )
                            )
                            if offered:
                                z["opened", index] += mass
                            if used:
                                z["activated", index] += mass
    return samples, ties, slots, abilities


def net(samples, kind):
    result = []
    metrics = ("gate",) if kind == "gate" else ("road", "delivery", "trial25", "party")
    for grid in GRIDS:
        for compare in ROLES[:2]:
            for strategy in STRATEGIES:
                x = samples[SUB, grid, strategy]
                y = samples[compare, grid, strategy]
                require(len(x) == len(y) == 572, "missing comparison")
                for metric in metrics:
                    u = metric + "_upper"

                    def pp(rows, which):
                        return (
                            100 * sum(x[i][which[0]] - y[i][which[1]] for i in rows)
                        ) / (len(rows) * 12 * SCALE)

                    both = range(572)
                    a, b = (metric, metric)
                    row = dict(
                        task=kind,
                        grid=grid,
                        control=compare,
                        metric=metric,
                        policy=strategy,
                        subjectPP=100
                        * sum(x[i][metric] for i in both)
                        / (572 * 12 * SCALE),
                        otherPP=100
                        * sum(y[i][metric] for i in both)
                        / (572 * 12 * SCALE),
                        confirmedPP=pp(both, (a, b)),
                        waveA=pp(range(286), (a, b)),
                        waveB=pp(range(286, 572), (a, b)),
                    )
                    if metric in ("gate", "party"):
                        row.update(low=pp(both, (a, u)), high=pp(both, (u, b)))
                    else:
                        row.update(low=None, high=None)
                    result.append(row)
    return result


def scatter(rows):
    groups = defaultdict(dict)
    for r in rows:
        key = tuple(r[k] for k in ("task", "grid", "control", "metric"))
        groups[key][r["policy"]] = r
    results = []
    for (kind, grid, control, metric), arms in groups.items():
        prior = arms["original"]["confirmedPP"]
        for k in ("independent", "balanced"):
            obs = [arms[k + "-" + str(seed)] for seed in SEEDS]
            data = [r["confirmedPP"] for r in obs]
            require(
                all(
                    arms["independent-" + str(s)]["waveA"]
                    == arms["balanced-" + str(s)]["waveA"]
                    for s in SEEDS
                ),
                "mismatched initial wave",
            )
            results.append(
                dict(
                    task=kind,
                    grid=grid,
                    control=control,
                    metric=metric,
                    policy=k,
                    prior=prior,
                    mean=fmean(data),
                    sdPP=pstdev(data),
                    span=max(data) - min(data),
                    largest=max(abs(z - prior) for z in data),
                    waveGap=fmean(abs(r["waveA"] - r["waveB"]) for r in obs),
                )
            )
    return results


def opportunity(kind, slots, features):
    series = []
    for (grid, feat), c in sorted(features.items()):

        def reach(phase):
            return sum(c[phase, i] > 0 for i in range(572))

        series.append(
            dict(
                task=kind,
                grid=grid,
                role=SUB,
                feature=feat,
                openings=572,
                reachedInAny=reach("opened"),
                triggeredInAny=reach("activated"),
                weightedOpened=c["seen"] / SCALE,
                weightedTriggered=c["fired"] / SCALE,
                weightedOpportunities=c["chances"] / SCALE,
                weightedActivations=c["used"] / SCALE,
                increasedCasterHP=c["selfHealed"] / SCALE
                if feat == "blessed"
                else None,
            )
        )
    return series


def coverage(kind, ties, slots):
    data = []
    for grid in GRIDS:
        for label in (
            ("word", "life") if kind == "gate" else ("strike", "includingChecks")
        ):
            for arm in STRATEGIES:
                families = {
                    j: group_count(ties[g, arm, label, j])
                    for g, j in slots
                    if g == grid
                }
                names = list(families[0])
                weighted = {
                    k: sum(v[k] * slots[grid, j] for j, v in families.items()) / SCALE
                    for k in names
                }
                data.append(
                    dict(
                        task=kind,
                        grid=grid,
                        choice=label,
                        policy=arm,
                        **{"first_" + k: families[0][k] for k in names},
                        **weighted,
                    )
                )
    return data


def witnesses(kind, observed):
    result = []
    for i, rows in observed:
        for who, j, grid, mass, groups in rows:
            base, rev, mix = groups[0], groups[-2], groups[-1]
            require(
                [v["strategies"][0] for v in [base, rev, mix]]
                == ["original", "rev", "mix"],
                "witness order",
            )
            if kind == "station" and who == SUB and j == 0:
                require(
                    [v["outcome"]["delivered"] for v in (base, rev)] == [0, 1]
                    and [v["outcome"]["confirmed"] for v in (base, rev)] == [0, 15]
                    and [v["outcome"]["lost"].bit_count() for v in (base, rev)]
                    == [1, 0],
                    "enemy counterexample",
                )
            if kind == "gate" and (who == SUB or i == 429):
                t = rev["first"]
                require(
                    t
                    and t["at"] == {429: 29, 328: 28, 336: 35}[i]
                    and t["paid"] == (6 if i == 429 else 8),
                    "decision",
                )
                require(
                    [v["outcome"]["figures"][0] for v in (base, rev)]
                    == [int(who == SUB), 0 if i == 328 else 2],
                    "doorway witness",
                )
            result.append([i, who, j, grid, mass, groups])
    return result


def compact_records(batch):
    # Only one trace root per opening goes into the public table. Full
    # streams and payments remain in the external patch-by-patch evidence.
    signatures = []
    lookup = {}
    observations = []
    schedule = []
    for i, parts in batch:
        signatures.append(digest([i, parts]))
        rows = []
        for name, j, g, mass, groups in parts:
            result = []
            for group in groups:
                info = {
                    k: group[k]
                    for k in (
                        "features",
                        "observed",
                        "outcome",
                        "allStrikes",
                        "excludedActivations",
                        "probes",
                        "tieStates",
                    )
                    if k in group
                }
                b = encode(info)
                number = lookup.setdefault(b, len(lookup))
                if number == len(observations):
                    observations.append(info)
                mask = sum(1 << STRATEGIES.index(k) for k in group["strategies"])
                result.append([mask, number])
            rows.append([name, j, g, mass, result])
        schedule.append([i, rows])
    return dict(
        stamps=signatures, opens=schedule, observations=observations, keys=STRATEGIES
    )


def unpack(compact_data):
    require(
        tuple(compact_data["keys"]) == STRATEGIES
        and len(compact_data["stamps"]) == 572,
        "different treatment",
    )
    items = compact_data["observations"]
    rows = []
    for i, entries in compact_data["opens"]:
        block = []
        for role, j, g, mass, groups in entries:
            variants = []
            for mask, idx in groups:
                require(
                    0 < mask < 1 << len(STRATEGIES) and 0 <= idx < len(items), "index"
                )
                variants.append(
                    dict(
                        items[idx],
                        strategies=[
                            a for n, a in enumerate(STRATEGIES) if mask & (1 << n)
                        ],
                    )
                )
            block.append([role, j, g, mass, variants])
        rows.append([i, block])
    return rows


def publish(root, out, kind, main, spots):
    require(kind in ("station", "gate"), "scope")
    witness = evidence(root, root / (spots + "-data"), kind, True, guarded(root, spots))
    proof = witnesses(kind, witness["rows"])
    print(kind, "witness", len(proof), flush=True)
    if main == "test":
        return
    full = evidence(root, root / (main + "-data"), kind, False, guarded(root, main))
    origin = root / (main + "-data") / "origins.json"
    if origin.exists():
        full["provenance"] = load(origin)
        require(
            digest(full["provenance"]["members"]) == full["schedule"],
            "broken assignment",
        )
        full["timingPurpose"] = "join and verify local and remote packs only"
    seen = {
        (i, r, j, g): groups for i, rows in full["rows"] for r, j, g, w, groups in rows
    }
    for i, r, j, g, w, tests in proof:
        for t in tests:
            [arm] = t["strategies"]
            if arm not in STRATEGIES:
                continue
            [match] = [v for v in seen[i, r, j, g] if arm in v["strategies"]]
            require(
                all(t[k] == v for k, v in match.items() if k != "strategies"),
                "shared execution changed case",
            )
    summary = analyse(kind, full["rows"])
    for name, row in summary.items():
        table(out / (kind + "-" + name + ".csv"), row)
    count = sum(len(x[-1]) for i, v in full["rows"] for x in v)
    full["worlds"] = count
    full["compact"] = compact_records(full.pop("rows"))
    require(
        encode(analyse(kind, unpack(full["compact"]))) == encode(summary),
        "changed publication",
    )
    # Never turn a matching outcome into a decision key.
    result = dict(
        panels=conditions(), rankEligible=False, trial=kind, witness=witness, main=full
    )
    packed = encode(result)
    document = out / (kind + ".json.xz")
    document.write_bytes(lzma.compress(packed, preset=2))
    require(lzma.decompress(document.read_bytes()) == packed, "write failed")
    print(
        document.name,
        digest(result),
        len(packed),
        count,
        flush=True,
    )


def analyse(kind, rows):
    samples, ties, slots, features = population(kind, rows)
    data = net(samples, kind)
    return dict(
        net=data,
        coverage=coverage(kind, ties, slots),
        variation=scatter(data),
        features=opportunity(kind, slots, features),
    )


if __name__ == "__main__":
    publish(*map(Path, sys.argv[1:3]), *sys.argv[3:6])
