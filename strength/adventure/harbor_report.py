"""Reproduce item-level delivery and paired team results, retaining incomplete intervals."""

import argparse
import json
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path

from . import course_report as earlier
from . import harbor_analysis as analysis
from . import harbor_archive as archive
from . import harbor_cross as cross
from . import harbor_pairs as pairs
from . import harbor_receipts as audit
from . import harbor_trials as trials
from .decision_trials import table
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .recovery_run import read
from .validation import digest, encode, verify_bundle

PUBLIC = ROOT / "docs/work-notes/adventure-policy-evidence/harbor-20261214"
CONTROL = earlier.CONTROL
FILES = (
    "harbor.mjs",
    "harbor_policy.mjs",
    "harbor_check.mjs",
    "harbor_edition.py",
    "harbor_roles.mjs",
    "harbor_pairs.py",
    "harbor_teams.py",
    "harbor_trials.py",
    "harbor_receipts.py",
    "harbor_archive.py",
    "harbor_report.py",
    "companion_skills.mjs",
    "response_value.py",
    "course_evidence.py",
)
COLUMNS = (
    "earned",
    "possible",
    "subLow",
    "subHigh",
    "netLow",
    "netHigh",
    "pressure",
    "pressureMax",
    "pressureSub",
    "pressureSubMax",
    "pressureLow",
    "pressureHigh",
    "villagers",
    "second",
    "complete",
    "afterDusk",
    "pending",
    "firstOnly",
)


def stats(cells):
    """Each opening retains the full denominator, including unjudged encounters."""
    paired = audit.paired(cells, "2D-common")
    values = []
    for mode in ("main", "pressure"):
        r = paired[mode]
        values.extend(
            map(
                F,
                [*r["team"], *r["reference"], r["bounds"]["low"], r["bounds"]["high"]],
            )
        )
    left = [cell[0][0] for cell in cells]

    def count(f):
        return sum(F(f(r)) for r in left) / len(left)

    values.extend(
        [
            count(lambda r: r["saved"]),
            count(lambda r: r["port"]["items"][1]["taken"] is not None),
            count(lambda r: r["vane"] is True),
            count(lambda r: r["vane"] is True and r["port"]["strict"] is False),
            count(lambda r: r["vane"] is None),
            count(lambda r: r["installed"].count(None) == 1),
        ]
    )
    require(
        len(values) == len(COLUMNS)
        and values[0] >= values[6]
        and values[1] >= values[7],
        "pressure exceeded actual delivery",
    )
    return tuple(values)


def mean(rows):
    total = sum(weight for weight, _ in rows)
    require(
        abs(total - 1) < F(1, 10**9) and all(w > 0 for w, _ in rows),
        "invalid family mix",
    )
    return tuple(
        sum(w * v for (w, _), v in zip(rows, vals, strict=True)) / total
        for vals in zip(*(p for _, p in rows), strict=True)
    )


def main_clock(version, series, original, original_index):
    require(
        not version["rankEligible"]
        and version["card"] == trials.edition.check_inputs()
        and version["source"] == digest(original_index),
        "unreviewed task",
    )
    index = original_index["registry"]
    controls = earlier.sources(index, original_index["coverage"])
    members = {p["edition"]: p["candidates"] for p in index["packs"]}
    expected = {*archive.FIXED, *members}
    require(version["versions"].keys() == expected, "missing guest group")
    keys = defaultdict(dict)
    matches = Counter()
    for k in sorted(expected):
        rows = series[k]
        sample = version["versions"][k]
        tasks = trials.individual() if k in archive.FIXED else trials.group(members[k])
        require(
            digest(rows) == sample["records"] and digest(tasks) == sample["plan"],
            "changed episodes",
        )
        start = original[k]
        old = original["deadline-" + k] if k in archive.FIXED else ()
        for j, (q, r) in enumerate(zip(tasks, rows, strict=True)):
            fixed = k in archive.FIXED
            actor = k if fixed else q["world"]["subject"]
            if j < len(start):
                require(
                    {name: v for name, v in r.items() if name != "port"} == start[j],
                    "earlier behavior changed",
                )
                matches["repeated"] += 1
            elif fixed and j - len(start) < len(old) // 2:
                base = old[2 * (j - len(start))]
                p = r["port"]
                require(
                    (
                        r["label"],
                        r["seed"],
                        p["strict"],
                        p["startHash"],
                        p["changeHash"],
                    )
                    == (
                        base["label"],
                        base["seed"],
                        base["vane"],
                        base["clock"]["firstActions"],
                        base["clock"]["firstTransfers"],
                    ),
                    "changed prefix",
                )
                matches["clock"] += 1
            body = (
                audit.deadline(r, q, actor)
                if fixed
                else audit.roster(r, q, controls[actor])
            )
            bundle = keys[actor, r["label"]]
            require(r["seed"] not in bundle, "repeated seed")
            bundle[r["seed"]] = (r, body)
    require(matches == {"repeated": 4192, "clock": 352}, "historical coverage")

    def cells(k, reference):
        left, right = keys[k], keys[reference, k[1]]
        require(left and left.keys() == right.keys(), "different openings")
        return [(left[n], right[n]) for n in sorted(left)]

    examples = {}
    for k in keys:
        if k[0] != "Warlock":
            continue
        group = cells(k, "Ref")
        pair = audit.paired(group, k[1])
        for i, name in enumerate(archive.FIXED):
            rows = [g[i][0] for g in group]
            pair[name] = {
                "clear": sum(r["vane"] is True for r in rows),
                "strict": sum(r["port"]["strict"] is True for r in rows),
                "later": sum(
                    r["vane"] is True and not r["port"]["strict"] for r in rows
                ),
                "unresolved": sum(r["vane"] is None for r in rows),
            }
        examples[k[1]] = pair
    ids = sorted(index["choices"])
    details = [["option", "case", *COLUMNS]]
    summary = [["identity", "case", *COLUMNS]]
    grouped = defaultdict(list)
    counts = defaultdict(Counter)
    for actor in ids:
        who = controls[actor]
        for label in trials.ACTIVE:
            data = stats(cells((actor, label), CONTROL))
            grouped[who["id"], label].append((F(str(who["weight"])), data))
            details.append([actor, label, *data])
            counts[label]["options"] += 1
            for target, col in [
                ("allDelivered", 14),
                ("allStrict", 6),
                ("positiveDelta", 4),
                ("positiveStrictDelta", 10),
            ]:
                if target == "allStrict":
                    hit = data[6] == F(13, 60) * data[12] + F(7, 20)
                elif target == "allDelivered":
                    hit = data[col] == 1
                else:
                    hit = data[col] > 0
                counts[label][target] += int(hit)
    for (identity, label), rows in sorted(grouped.items()):
        values = mean(rows)
        summary.append([identity, label, *values])
        counts[label]["identities"] += 1
        counts[label]["positiveIdentities"] += int(values[4] > 0)
    return (
        {"matches": dict(matches), "conditions": examples, "crew": dict(counts)},
        table(details),
        table(summary),
    )


def select_party(episode):
    return episode["team"]["subject"], episode["label"], episode["team"]["partner"]


def benchmark(data, series, main, source, crossed=None):
    controls = earlier.sources(source["registry"], source["coverage"])
    require(
        data["parent"] == main["versions"]["Warlock"]["edition"]
        and data["sources"] == digest(source["registry"])
        and data["rankEligible"] is False,
        "invalid benchmark",
    )
    variants = defaultdict(dict)
    count = Counter()
    candidates = []
    for spec in data["groups"]:
        rows = series[spec["edition"]]
        jobs = pairs.schedule(spec["subjects"])
        candidates.extend(spec["subjects"])
        require(
            digest(jobs) == spec["plan"] and digest(rows) == spec["records"],
            "changed benchmark",
        )
        for r, q in zip(rows, jobs, strict=True):
            actor, design, support = select_party(r)
            entry = variants[actor, design, support]
            require(r["seed"] not in entry, "duplicate benchmark")
            entry[r["seed"]] = (r, audit.team(r, q, controls))
            count[design] += 1
    require(
        len(candidates) == len(set(candidates)) and set(candidates) == set(controls),
        "missing actors",
    )
    if crossed is not None:
        for (person, partner, n), pair in crossed.items():
            bucket = variants[person, "regular", partner]
            if n in bucket:
                require(bucket[n] == pair, "inconsistent existing Bard episode")
            else:
                bucket[n] = pair
                count["regular"] += 1
    outputs = [["option", "case", "team", *COLUMNS]]
    by_id = defaultdict(list)
    group_stats = defaultdict(Counter)
    for actor in sorted(set(candidates) - {CONTROL}):
        rule = controls[actor]
        for design in (
            ("regular", *pairs.EXTRA) if actor in pairs.PROBES else ("regular",)
        ):
            for team in pairs.HOSTS:
                mixes = []
                setups = (CONTROL,) if team == "mixed" else pairs.team.BARDS
                for mate in setups:
                    alpha, base = [
                        variants[sub, design, mate] for sub in (actor, CONTROL)
                    ]
                    require(
                        len(alpha)
                        == (
                            12
                            if mate == CONTROL
                            or (crossed is not None and design == "regular")
                            else 2
                        )
                        and alpha.keys() == base.keys(),
                        "bad pair",
                    )
                    weight = (
                        F(1) if mate == CONTROL else F(str(controls[mate]["weight"]))
                    )
                    samples = [(alpha[n], base[n]) for n in sorted(alpha)]
                    mixes.append((weight, stats(samples)))
                    metrics = group_stats[team + "/" + design]
                    for (x, _), (y, _) in samples:
                        require(
                            x["witness"]["crew"][:3] == y["witness"]["crew"][:3],
                            "different helper team",
                        )
                        metrics["pairs"] += 1
                        metrics["complete"] += int(x["vane"] is True)
                        metrics["refComplete"] += int(y["vane"] is True)
                        metrics["pending"] += int(x["vane"] is None)
                        metrics["refPending"] += int(y["vane"] is None)
                        metrics["rescued"] += x["saved"]
                        metrics["retry"] += int(
                            any(not success for _, _, _, success in x["team"]["rolls"])
                        )
                        metrics["maxRolls"] = max(
                            metrics["maxRolls"], len(x["team"]["rolls"])
                        )
                data = mean(mixes)
                outputs.append([actor, design, team, *data])
                if design == "regular":
                    by_id[rule["id"], team].append((F(str(rule["weight"])), data))
                    for name, flag in (
                        ("all", data[14] == 1),
                        ("none", not data[14] and not data[16]),
                        ("positive", data[4] > 0),
                        ("open", data[4] != data[5]),
                    ):
                        group_stats[team + "/regular"][name] += int(flag)
    grouped = [["identity", "team", *COLUMNS]]
    for (identity, team), choices in sorted(by_id.items()):
        v = mean(choices)
        grouped.append([identity, team, *v])
        group_stats[team + "/regular"]["positiveSubjects"] += int(v[4] > 0)
    require(len(grouped) == 59, "not all registered identities")
    return (
        {"plays": dict(count), "plans": dict(group_stats)},
        table(outputs),
        table(grouped),
    )


def complete_cross(index, series, aligned, actors):
    plan = index["cross"]
    require(
        plan["rankEligible"] is False and plan["parent"] == digest(index["aligned"]),
        "different cross",
    )
    primary = {
        r["parent"]: r["edition"]
        for r in index["aligned"]["groups"]
        if r["placement"] == "original"
    }
    tests = {r["edition"]: r for r in plan["entries"]}
    require(len(tests) == len(plan["entries"]), "duplicate cross")
    by_case = {}
    original = defaultdict(dict)

    def include(r, q, existing):
        candidate = q["world"]["subject"]
        partner = q["world"]["partner"]
        seed = q["world"]["seed"]
        key = candidate, partner, seed
        require(
            key not in by_case and (candidate, "regular", partner) == select_party(r),
            "unexpected cross",
        )
        analysis.replay_guide(r)
        by_case[key] = (r, audit.team(r, q, actors))
        if existing:
            original[candidate, partner][seed] = by_case[key]

    for part in index["pairs"]["groups"]:
        folder = part["edition"]
        for r, q in zip(aligned[folder], pairs.schedule(part["subjects"]), strict=True):
            if r["label"] == "regular" and r["team"]["partner"] != CONTROL:
                include(r, q, True)
        jobs = cross.missing(part["subjects"])
        if not jobs:
            continue
        h = primary[folder]
        rec = tests.pop(h)
        rows = series["cross-" + h]
        require(
            digest(jobs) == rec["plan"] and digest(rows) == rec["records"],
            "different cross input",
        )
        for r, q in zip(rows, jobs, strict=True):
            include(r, q, False)
    require(not tests and len(by_case) == 10800, "missing partner or trial")
    seeds = sorted({k[2] for k in by_case})
    require(len(seeds) == 12, "cross seed drift")
    table_rows = [["option", "method", *COLUMNS]]
    changed = 0
    for candidate in sorted(actors):
        for n in seeds:
            values = [by_case[candidate, partner, n][0] for partner in pairs.team.BARDS]
            signatures = {
                digest(
                    [
                        x["arrived"],
                        x["team"]["rolls"],
                        x["witness"]["spells"],
                        x["installed"],
                        x["vane"],
                    ]
                )
                for x in values
            }
            changed += int(len(signatures) > 1)
        for method in ("selected", "crossed"):
            pool = []
            for mate in pairs.team.BARDS:
                use = (
                    seeds if method == "crossed" else sorted(original[candidate, mate])
                )
                require(
                    len(use) == (12 if method == "crossed" else 2), "frequency drift"
                )
                score = stats(
                    [
                        (by_case[candidate, mate, n], by_case[CONTROL, mate, n])
                        for n in use
                    ]
                )
                pool.append((F(str(actors[mate]["weight"])), score))
            table_rows.append([candidate, method, *mean(pool)])
    return (
        by_case,
        table(table_rows),
        {
            "measured": len(by_case),
            "additional": len(by_case) - 1800,
            "changed": changed,
        },
    )


def load(folder):
    return json.loads((folder / "inputs.json").read_bytes())


def render(index, series, old):
    source = load(earlier.PUBLIC)
    main = index["replay"]
    bench = index["pairs"]
    require(
        set(series)
        == set(main["versions"])
        | {r["edition"] for r in bench["groups"] + index["aligned"]["groups"]}
        | {r["placement"] + "-" + r["mode"] for r in index["ranges"]["entries"]}
        | {"cross-" + r["edition"] for r in index["cross"]["entries"]}
        | {v["edition"] for v in index["invocations"]["arms"].values()},
        "wrong number of batches",
    )
    base, detail, people = main_clock(main, series, old, source)
    original, raw, grouped = benchmark(bench, series, main, source)
    setup, aligned, positions, change = analysis.matched(index, series)
    by_cell, traces, law = analysis.phases(
        index,
        series,
        positions,
        earlier.sources(source["registry"], source["coverage"]),
    )
    crossed, balanced, comparison_meta = complete_cross(
        index, series, aligned, earlier.sources(source["registry"], source["coverage"])
    )
    comparison, rows, totals = benchmark(setup, aligned, main, source, crossed)
    geography = [
        [
            "subject",
            "team",
            "placement",
            "range",
            "delivered",
            "justOne",
            "unresolvedB6",
            "unresolvedB13",
        ]
    ]
    for key, v in sorted(by_cell.items()):
        geography.append([*key, *[v[n] for n in ("delivered", "one", "B6", "B13")]])
    sightings = [
        [
            "seed",
            "subject",
            "team",
            "placement",
            "range",
            "hide",
            "result",
            "stoppedAt",
            "rescues",
            "teleports",
        ],
        *traces,
    ]
    programs = {
        f.name: sha(f.read_bytes())
        for f in HERE.glob("harbor*")
        if f.suffix in (".py", ".mjs")
    }
    info = dict(
        rankEligible=False,
        programs=programs,
        source=trials.clock.SOURCE,
        prior=digest(source),
        inputs=digest(index),
        records=sum(map(len, series.values())),
        **base,
        benchmarks=comparison,
        sequential=original,
        guide=change,
        exact=law,
        placementChecks=len(traces),
        cross=comparison_meta,
        optional=analysis.invocations(index, series),
    )
    return {
        "summary.json": (
            json.dumps(info, sort_keys=True, ensure_ascii=False, indent=2) + "\n"
        ).encode(),
        "cooperation.csv": detail,
        "cooperation-subjects.csv": people,
        "benchmarks.csv": rows,
        "benchmark-subjects.csv": totals,
        "sequential.csv": raw,
        "sequential-subjects.csv": grouped,
        "locations.csv": table(geography),
        "bard-cross.csv": balanced,
        "sightings.csv": table(sightings),
    }


def generate(work, bench, out):
    require(
        not out.resolve().is_relative_to(ROOT) and not out.exists(),
        "new external destination required",
    )
    main = json.loads((work / "completed.json").read_bytes())
    pairs = json.loads((bench / "teams.json").read_bytes())
    aligned = json.loads((bench / "matched.json").read_bytes())
    ranges = json.loads((bench / "ranges.json").read_bytes())
    index = {
        "replay": main,
        "pairs": pairs,
        "aligned": aligned,
        "ranges": ranges,
        "cross": json.loads((bench / "cross.json").read_bytes()),
        "invocations": json.loads((bench / "invocations.json").read_bytes()),
    }
    old = archive.history()
    series = {}
    for key, v in main["versions"].items():
        h = v["edition"]
        verify_bundle(work / h, h)
        series[key] = read(work / (h + ".jsonl"))
    for g in pairs["groups"]:
        h = g["edition"]
        verify_bundle(bench / h, h)
        verify_bundle(bench / g["native"], g["native"])
        series[h] = read(bench / (h + ".jsonl"))
    for g in aligned["groups"]:
        h = g["edition"]
        verify_bundle(bench / h, h)
        series[h] = read(bench / (h + ".jsonl"))
    for g in ranges["entries"]:
        h = g["edition"]
        verify_bundle(bench / h, h)
        key = g["placement"] + "-" + g["mode"]
        series[key] = read(bench / (key + ".jsonl"))
    for g in index["cross"]["entries"]:
        key = "cross-" + g["edition"]
        series[key] = read(bench / (key + ".jsonl"))
    for v in index["invocations"]["arms"].values():
        for key in ("edition", "native", "original"):
            verify_bundle(bench / v[key], v[key])
        series[v["edition"]] = read(bench / (v["edition"] + ".jsonl"))
    files = render(index, series, old)
    for k, v in {
        "inputs.json": encode(index),
        **archive.store(series, old),
        **files,
    }.items():
        write(out / k, v)
    require(archive.restore(out, old) == series, "changed stored receipts")
    return json.loads(files["summary.json"])


def verify(folder=PUBLIC):
    old = archive.history()
    rows = archive.restore(folder, old)
    data = render(load(folder), rows, old)
    require(
        all((folder / name).read_bytes() == content for name, content in data.items()),
        "edited report",
    )
    return json.loads(data["summary.json"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument(
        "--generate", nargs=3, type=Path, metavar=("DAY", "TEAMS", "PUBLICATION")
    )
    p.add_argument("--case")
    p.add_argument("--seed", type=int, default=trials.pilot.SEEDS[0])
    args = p.parse_args()
    info = generate(*args.generate) if args.generate else verify()
    print(info["records"], info["matches"], info["benchmarks"]["plays"])
    if args.case:
        entries = archive.restore(
            args.generate[2] if args.generate else PUBLIC, archive.history()
        )
        for arm in archive.FIXED:
            (row,) = [
                r
                for r in entries[arm]
                if r["seed"] == args.seed and r["label"] == args.case
            ]
            print(json.dumps(row, ensure_ascii=False))
