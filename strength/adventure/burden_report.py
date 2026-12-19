"""A predeclared equipment comparison. This module cannot write ranking inputs."""

import argparse
import gzip
import json
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path

from . import burden_audit as audit
from . import burden_gate as gate
from . import burden_room as room
from . import burden_sheets as stock
from . import burden_shield as shields
from . import burden_street as street
from . import grid_policy, life_report, life_trial, recovery_report
from . import survival_score as life
from .decision_trials import table
from .field_profiles import require
from .live_pilot import ROOT, sha, write
from .validation import digest, encode

HERE = Path(__file__).parent
PUBLIC = life_trial.PUBLIC.parent / "burden-20261217"
COHORT = ("initial", "observed", "fresh")
ROLES = stock.ROLES
METRICS = ("self", "allies", "survival", "together")


def snapshots():
    return {
        p.name: sha(p.read_bytes())
        for p in HERE.glob("burden_*")
        if p.suffix in (".mjs", ".inc", ".py")
    }


def archive(folder):
    index = json.loads((folder / "ledger.json").read_bytes())
    groups = [
        list(map(json.loads, (folder / f"{m}-{r}-{c}.jsonl").read_bytes().splitlines()))
        for m, r, c, *_ in index["batches"]
    ]
    return [index, groups]


def compact(data):
    return gzip.compress(encode(data), compresslevel=6, mtime=0)


def rounded(value):
    return round(float(value), 6)


def avg(rows):
    return life_trial.show(life_trial.mean(rows))


def header(fields):
    return [tag + suffix for tag in fields for suffix in ("Low", "High")]


def physical_day(label, records):
    columns = ["study", "kit", "cost", "class", "pairs"]
    labels = header(("task", *METRICS))
    totals = [
        [
            *columns,
            "pillar",
            "returned",
            "contained",
            "ownDeaths",
            "peerDeaths",
            "unresolved",
            "carry",
            "hold",
            "drag",
            "surge",
            "firstAid",
            "extraChecks",
            "interrupted",
            "prepaid",
            "shield",
            "paid",
            "averted",
            "enemy",
            "ally",
            "stoppedCounter",
            *labels,
        ]
    ]
    net = [
        [
            *columns,
            "sameObjectives",
            "sameButDifferentLives",
            "moreLives",
            "fewerLives",
            *labels,
        ]
    ]
    paired = [
        [
            *columns[:-1],
            "seed",
            "team",
            "replacement",
            "goals",
            "refGoals",
            "task",
            "self",
            "allies",
            "survival",
        ]
    ]
    for (mode, policy, name), rows in sorted(records.items()):
        deaths = Counter()
        costs = Counter()
        states = []
        for b, (code, flags, score, proof) in rows:
            costs.update(proof)
            deaths.update(i for i, c in enumerate(code) if c == "D")
            costs["unresolved"] += sum(c in "US" for c in code)
            costs["firstAid"] += sum(e["type"] == "aid-check" for e in b["effects"])
            known = set()
            for e in b["effects"]:
                if e["type"] == "aid-check" and (e["at"], e["target"]) in known:
                    costs["extraChecks"] += 1
                if e["type"] == "aid-check" and e["success"]:
                    known.add((e["at"], e["target"]))
            states.append(score[:5])
            costs["prepaid"] += len(b["prepaid"])
        if label != "initial":
            require(not costs["extraChecks"], "repeated witnessed stabilization")
        group = [label, mode, policy, name]
        totals.append(
            [
                *group,
                len(rows),
                *map(sum, zip(*(val[1] for _, val in rows), strict=True)),
                deaths[1],
                sum(deaths.values()) - deaths[1],
                *(
                    costs[k]
                    for k in (
                        "unresolved",
                        "carry",
                        "hold",
                        "drag",
                        "surge",
                        "firstAid",
                        "extraChecks",
                        "interrupted",
                        "prepaid",
                        "shield",
                        "paid",
                        "averted",
                        "enemy",
                        "ally",
                        "stoppedCounter",
                    )
                ),
                *avg(states),
            ]
        )
        if name == "Ref":
            continue
        others = records[mode, policy, "Ref"]
        delta = []
        more = less = same = changed = 0

        def fmt(flags):
            return "".join("Y" if f else "-" for f in flags)

        for (a, x), (b, y) in zip(rows, others, strict=True):
            require(a["q"]["seed"] == b["q"]["seed"], "different seeds")
            for k in ("team", "prepared"):
                one, two = a["before"][k], b["before"][k]
                require(one[:1] + one[2:] == two[:1] + two[2:], "different peers")
            obs = life_trial.difference(x[2][:5], y[2][:5])
            delta.append(obs)
            more += obs[3][0] > 0
            less += obs[3][1] < 0
            same += x[1] == y[1]
            changed += x[1] == y[1] and (obs[3][0] > 0 or obs[3][1] < 0)
            paired.append(
                [
                    *group,
                    a["q"]["seed"],
                    x[0],
                    y[0],
                    fmt(x[1]),
                    fmt(y[1]),
                    *(rounded(d[0]) if d[0] == d[1] else "" for d in obs[:4]),
                ]
            )
        net.append([*group, len(rows), same, changed, more, less, *avg(delta)])
    return {
        label + "-" + k + ".csv": table(x)
        for k, x in [("teams", totals), ("net", net), ("pairs", paired)]
    }


def workshop(label, source, events):
    index, batches = source
    fresh = label == "fresh"
    n = 256 if fresh else 64
    keys = [
        (m, c, k)
        for m in (("travel",) if fresh else room.MODES)
        for c in room.COST
        for k in room.room.NAMES
    ]
    require(
        index["windows"] == n
        and index["rankEligible"] is False
        and [tuple(x[:3]) for x in index["batches"]] == keys,
        "unpaired kits",
    )
    records = defaultdict(list)
    checks = Counter()
    differences = Counter()
    aggregate = {}
    for spec, rows in zip(index["batches"], batches, strict=True):
        mode, policy, who, version, qhash, rawhash = spec
        jobs = room.requests(who, n, fresh)
        require(
            len(version) == 64
            and digest(jobs) == qhash
            and digest(rows) == rawhash
            and [b["q"] for b in rows] == jobs,
            "different play",
        )
        for b in rows:
            seed = b["q"]["seed"]
            code, flags, out, costs, rolls = audit.room_result(b, mode, policy)
            for tag, roll in life_report.witnesses(b, rolls):
                k = (seed, tag)
                if k in events:
                    require(events[k] == roll, "unpaired die " + str(tag))
                    checks[tag[2]] += 1
                events[k] = roll
            sig = (policy, who, seed)
            result = (code, flags, b["end"], b["paid"])
            if mode == "travel":
                aggregate[sig] = result
            elif result != aggregate[sig]:
                differences[mode] += 1
            records[mode, policy, who].append((b, (code, flags, out, costs)))
    count = sum(map(len, records.values()))
    return physical_day(label, records), {
        "episodes": count,
        "checks": dict(checks),
        "kitDifferences": dict(differences),
    }


def gate_case(b, arm, strict):
    recovery_report.check_scene(b)
    require(
        b["role"] == ("Cleric" if arm == "cleric" else "Ref")
        and b["start"] == b["at"]
        and b["plan"] == "stand"
        and b["policy"] == "prior"
        and b["choice"] == "ordinary"
        and b["initial"] == b["final"],
        "different first withdrawal",
    )
    start = b["beforeBurden"]
    require(
        [i[0] for i in start] == list(ROLES)
        and [i[1] for i in start]
        == [1500, 3700 if arm == "cleric" else 5700, 2600, 2500],
        "wrong equipment",
    )
    actual = {r[0]: r[1] for r in start}
    styles = Counter()
    passengers = {}
    for k, t, helper, target, *data in b["transport"]:
        require(0 <= t <= b["at"], "future action")
        if k == "lift":
            m, speed, rate = data
            idx = ROLES.index(helper)
            name = "Ref" if idx == 1 and arm == "reference" else helper.title()
            require(
                helper not in passengers
                and target not in passengers
                and target not in [v[0] for v in passengers.values()]
                and [t, helper, target, "lift", m["method"], m["weight100"] / 100]
                in b["care"],
                "unpaid rescue",
            )
            a, c = m["personal"], m["equipment"]
            for id0, lb in ((helper, a), (target, c)):
                if id0 == "rogue":
                    require(
                        actual[id0] - 500 <= lb <= actual[id0] + 200,
                        "unknown arrow stock",
                    )
                else:
                    require(lb == actual[id0], "unexplained personal load")
            level = stock.kit(name, 3, "cache")
            need = 1500 * level["strength"]
            require(
                a + c + m["body"] == m["weight100"]
                and m["strict"] is strict
                and m["normal100"] == need
                and m["body"] == 100 * stock.MASS[ROLES.index(target)]
                and m["hands"] in (1, 2),
                "bad party mass",
            )
            method = (
                "carry"
                if m["weight100"] <= need and m["hands"] == 2
                else "drag"
                if strict and m["hands"] == 2
                else "hold"
            )
            if strict:
                require(m["weight100"] <= 2 * need, "limit")
            require(
                m["method"] == method
                and speed == (5 if strict and m["weight100"] > need else 30)
                and rate in (1 + (method == "hold"), 2 + (method == "hold")),
                "wrong grip cost",
            )
            styles[method] += 1
            passengers[helper] = (target, method)
        elif k == "set-down":
            require(passengers.pop(helper)[0] == target, "unattested release")
        else:
            length, rate, paid, budget = data
            require(
                k == "movement"
                and len(target) == 1
                and length >= 0
                and abs(length * rate - paid) < 1e-6
                and paid <= budget + 1e-6
                and rate in (1, 2, 3),
                "free movement",
            )
            if helper in passengers:
                require(
                    target == [passengers[helper][0]]
                    and rate >= 1 + int(passengers[helper][1] == "hold"),
                    "cheap hold",
                )
    states = []
    for i, (_, distance, hp, dead, stable, _) in enumerate(b["final"]):
        require(b["final"][i][0] == ROLES[i], "different crew")
        safe = distance <= 20
        states.append(life.end_state(hp, dead, stable, safe=safe, pending=not safe))
    task = tuple(F(50 * x) for x in b["credit"]["halfUnits"])
    require(
        task[0] <= task[1]
        and (not b["credit"]["withdrawal"] or set(states) <= set("AH")),
        "false withdrawal",
    )
    team = life.facts(ROLES, "".join(states), [None] * 4, "cleric")
    return "".join(states), [task, *[team[k] for k in METRICS]], styles


def gate_day(items):
    out = [
        [
            "party",
            "cost",
            "seeds",
            "entry",
            "returned",
            "carry",
            "hold",
            "drag",
            "dead",
            "unresolved",
            *header(("task", *METRICS)),
        ]
    ]
    rows = [
        [
            "party",
            "cost",
            "seed",
            "states",
            "carry",
            "hold",
            "drag",
            "taskLow",
            "taskHigh",
        ]
    ]
    request = [
        q["seed"]
        for q in gate.old.plan()
        if q["policy"] == "prior" and q["choice"] == "ordinary"
    ]
    groups = {}
    for arm, strict, version, plan, records in items:
        policy = "strict" if strict else "normal"
        require(
            arm in gate.ARMS
            and len(version) == 64
            and (arm, strict) not in groups
            and request == [x["seed"] for x in records]
            and plan["cash"] >= 0
            and plan["provisioned"],
            "inconsistent gate",
        )
        values = groups[arm, strict] = []
        parts = Counter()
        for b in records:
            code, rates, costs = gate_case(b, arm, strict)
            parts.update(costs)
            values.append(rates)
            parts["dead"] += code.count("D")
            parts["open"] += sum(c in "SU" for c in code)
            parts["entry"] += len(b["entry"]) == 4
            parts["returned"] += bool(b["credit"]["withdrawal"])
            rows.append(
                [
                    arm,
                    policy,
                    b["seed"],
                    code,
                    *(costs[t] for t in ("carry", "hold", "drag")),
                    *life_trial.show([rates[0]]),
                ]
            )
        out.append(
            [
                arm,
                policy,
                len(values),
                *(
                    parts[k]
                    for k in (
                        "entry",
                        "returned",
                        "carry",
                        "hold",
                        "drag",
                        "dead",
                        "open",
                    )
                ),
                *avg(values),
            ]
        )
    require(len(groups) == 4, "partial gate")
    for strict in (False, True):
        pairs = [
            life_trial.difference(x, y)
            for x, y in zip(
                groups["cleric", strict], groups["reference", strict], strict=True
            )
        ]
        out.append(
            [
                "net",
                "strict" if strict else "normal",
                len(pairs),
                *[""] * 7,
                *avg(pairs),
            ]
        )
    return {"gate.csv": table(out), "gate-cases.csv": table(rows)}


def street_day(records):
    groups = defaultdict(list)
    outputs = [
        [
            "rule",
            "cost",
            "party",
            "n",
            "dead",
            "unresolved",
            "lifts",
            "delivered",
            "returningPCs",
            "aidUsed",
            "safePCs",
            *header(METRICS),
        ]
    ]
    samples = [
        [
            "rule",
            "cost",
            "party",
            "seed",
            "until",
            "code",
            "lifts",
            "delivered",
            "gridSteps",
            "verifiedDistances",
            "movedWithPatient",
        ]
    ]
    batches = {k: {} for k in grid_policy.MODES}
    expected = {
        digest(q) for q in street.native.plans("2A", False) if q["plan"] == "aid"
    }
    require(len(records) == 2 * len(expected), "missing street records")
    for strict, entry in records:
        q, b = entry["input"], entry["observation"]
        k = (strict, q["seed"], q["control"])
        by_mode = batches[q["mode"]]
        require(
            digest(q) in expected
            and entry["rankEligible"] is False
            and k not in by_mode,
            "foreign street record",
        )
        by_mode[k] = (q, b)
    reads = Counter()

    def validate(mode, key, value):
        strict, seed, ref = key
        q, b = value
        counts, steps = audit.street_geometry(mode, b)
        code, stats, result = audit.street_result(q, b, strict)
        party = "Ref" if ref else "Cleric"
        rule = "strict" if strict else "normal"
        passengers = sum(bool(m[-2]) for m in b["geo"]["moves"])
        samples.append(
            [
                mode,
                rule,
                party,
                seed,
                b["now"],
                code,
                stats["lifts"],
                stats["deliveredPatient"],
                steps,
                counts,
                passengers,
            ]
        )
        reads[mode + "Steps"] += steps
        reads[mode + "Ranges"] += counts
        groups[mode, rule, party].append((seed, stats, [result[k] for k in METRICS]))

    ruling = grid_policy.choose(batches, validate)
    for (mode, rule, party), rows in sorted(groups.items()):
        if mode in ruling["quarantined"]:
            continue
        totals = Counter()
        for _, stats, _ in rows:
            totals.update(stats)
        outputs.append(
            [
                mode,
                rule,
                party,
                len(rows),
                *(
                    totals[k]
                    for k in (
                        "dead",
                        "unresolved",
                        "lifts",
                        "deliveredPatient",
                        "arrived",
                        "heals",
                        "secure",
                    )
                ),
                *avg([v[2] for v in rows]),
            ]
        )
        if party == "Cleric":
            rival = groups[mode, rule, "Ref"]
            require(len(rival) == len(rows) == 32, "incomplete street cohort")
            pairs = []
            for a, b in zip(sorted(rows), sorted(rival), strict=True):
                require(a[0] == b[0], "seed drift")
                pairs.append(life_trial.difference(a[2], b[2]))
            outputs.append([mode, rule, "net", len(pairs), *[""] * 7, *avg(pairs)])
    return {"street.csv": table(outputs), "street-cases.csv": table(samples)}, {
        "reads": reads,
        "ruling": ruling,
    }


def cast_archive(root):
    batches = []
    for part in ("shield", "reserve"):
        folder = root / part
        meta = json.loads((folder / "ledger.json").read_bytes())
        require(
            meta["pilot"] is False and meta["rankEligible"] is False, "pilot reactions"
        )
        for style, who, version, proof in meta["batches"]:
            rows = list(
                map(
                    json.loads,
                    (folder / f"{style}-{who}.jsonl").read_bytes().splitlines(),
                )
            )
            batches.append([style, who, version, meta["driver"], proof, rows])
    return [batches, json.loads((root / "factor/factor.json").read_bytes())]


def casting(source, rolls):
    batches, extra = source
    keys = [(k, c) for k in (*shields.STYLES, "reserve") for c in room.room.NAMES]
    require([tuple(b[:2]) for b in batches] == keys, "incomplete reaction comparison")
    groups = defaultdict(list)
    checked = Counter()
    histogram = Counter()
    for style, who, edition, caller, proof, rows in batches:
        require(
            digest(rows) == proof
            and len(edition) == len(caller) == 64
            and [r["q"] for r in rows] == room.requests(who, 256, True),
            "missing paired rolls",
        )
        for b in rows:
            code, flags, metrics, costs, swings = audit.room_result(
                b, "travel", "normal", style
            )
            for tag, v in life_report.witnesses(b, swings):
                key = (b["q"]["seed"], tag)
                if key in rolls:
                    require(rolls[key] == v, "changed shared roll " + str(key))
                    checked[tag[2]] += 1
                rolls[key] = v
            require(not (style == "reserve" and costs["enemy"]), "held reaction spent")
            groups["travel", style, who].append((b, (code, flags, metrics, costs)))
            histogram.update(costs)
    tables = physical_day("reactions", groups)
    tables.update(interaction(batches, extra, rolls))
    return tables, {
        "separateFactor": len(extra[-1]),
        "checks": dict(checked),
        "costs": dict(histogram),
        "episodes": sum(map(len, groups.values())),
    }


def interaction(batches, extra, rolls):
    version, receipt, rows = extra
    require(
        len(version) == 64
        and digest(rows) == receipt
        and [b["q"] for b in rows] == room.requests("Ref", 256, True),
        "broken factor",
    )
    comparisons = {
        mode: matches
        for mode, who, _, _, _, matches in batches
        if who == "Ref" and mode != "support"
    }
    comparisons["reserveOpen"] = rows
    head = [
        "arm",
        "n",
        "dispelled",
        "through",
        "contained",
        "deaths",
        "rescues",
        "attempts",
        "paid",
        "counters",
        "swordHitsAverted",
        "task",
        "extraPillars",
        "lostPillars",
    ]
    output = [head]
    scores = {}
    for kind, raw in comparisons.items():
        cnt = Counter()
        marks = []
        t = []
        for b in raw:
            style = "announced" if kind == "reserveOpen" else kind
            code, flags, metrics, costs, swings = audit.room_result(
                b, "travel", "normal", style
            )
            if kind == "reserveOpen":
                require(not costs["enemy"], "unexpected enemy response")
                for tag, v in life_report.witnesses(b, swings):
                    k = b["q"]["seed"], tag
                    require(rolls.setdefault(k, v) == v, "wrong crossover dose")
            cnt.update(costs)
            marks.append(tuple(map(int, flags)))
            t.append(metrics[0][0])
            cnt["dead"] += code.count("D")
        scores[kind] = (cnt, marks, t)
    for kind, (cnt, marks, t) in scores.items():
        peer = "reserveOpen" if kind.startswith("reserve") else "announced"
        delta = [a[0] - b[0] for a, b in zip(marks, scores[peer][1], strict=True)]
        output.append(
            [
                kind,
                len(t),
                *map(sum, zip(*marks, strict=True)),
                cnt["dead"],
                sum(cnt[k] for k in ("hold", "carry", "drag")),
                *(cnt[k] for k in ("shield", "paid", "enemy", "averted")),
                rounded(sum(t) / len(t)),
                delta.count(1),
                delta.count(-1),
            ]
        )
    return {"timing.csv": table(output)}


def plans():
    sheets, refs, variants = stock.sheet_report()
    items = {}
    fixed = {}
    for cls in [*stock.HELPERS, *stock.stats()]:
        for level in stock.LEVELS:
            kit = stock.kit(cls, level)
            for name, num, part in kit["items"]:
                obj = stock.item(name)
                require(obj["hundredths"] * num == part, "item weight")
                items[name] = obj
            require(
                kit["openingCp"] + kit["extraCp"]
                == sum(x[1] for x in kit["spent"])
                + kit["coins"] * 100
                + kit["unissuedCp"]
                and kit["unissuedCp"] >= 0,
                "kit money",
            )
            fixed[f"{cls}/{level}"] = kit
    choices = {q: {c: stock.party(c, q) for c in room.room.NAMES} for q in room.MODES}
    return {
        "sheets.csv": sheets,
        "variants.csv": variants,
        "bundles.json.gz": compact(
            {
                "role": fixed,
                "items": items,
                "choices": choices,
                "source": refs,
                "magic": stock.item_weights(),
                "start": sheets_source(),
                "rankEligible": False,
            }
        ),
    }


def sheets_source():
    return {n: payload for n, payload in stock.supply.evidence()[0].items()}


BLOBS = (*COHORT, "gate", "street", "reactions")


def collect(label, root):
    if label in COHORT:
        return archive(root / label)
    if label == "reactions":
        return cast_archive(root)
    file = root / label / (label + ".json")
    return json.loads(file.read_bytes())


def evaluate(label, rows, events):
    if label in COHORT:
        return workshop(label, rows, events)
    if label == "street":
        return street_day(rows)
    if label == "gate":
        return gate_day(rows), {"episodes": sum(len(b[-1]) for b in rows)}
    return casting(rows, events)


def run(folder, root=None):
    fresh = root is not None
    if fresh:
        require(
            not folder.exists()
            and not folder.is_relative_to(ROOT)
            and not root.is_relative_to(ROOT),
            "fresh external output required",
        )
        folder.mkdir(parents=True)
    else:
        manifest = json.loads((folder / "summary.json").read_bytes())
        require(
            manifest["programs"] == snapshots() and manifest["rankEligible"] is False,
            "changed program",
        )
    hashes = {}
    stats = {}
    rolls = {}

    def accept(file, raw):
        require(file not in hashes, "duplicated output")
        hashes[file] = sha(raw)
        if fresh:
            write(folder / file, raw)
        else:
            require((folder / file).read_bytes() == raw, "changed report " + file)

    for label in BLOBS:
        filename = label + ".json.gz"
        if fresh:
            rows = collect(label, root)
            accept(filename, compact(rows))
        else:
            raw = (folder / filename).read_bytes()
            require(sha(raw) == manifest["files"][filename], "changed replay")
            hashes[filename] = sha(raw)
            rows = json.loads(gzip.decompress(raw))
        result, statistics = evaluate(label, rows, rolls)
        del rows
        stats[label] = statistics
        for file, content in result.items():
            accept(file, content)
        print(label, flush=True)
    for file, content in plans().items():
        # Compare decoded bytes for generated compressed records. Python/zlib
        # headers can differ between compatible build environments.
        if not fresh and file.endswith(".gz"):
            raw = (folder / file).read_bytes()
            require(
                gzip.decompress(raw) == gzip.decompress(content),
                "changed starting supplies",
            )
            content = raw
        accept(file, content)
    summary = {
        "programs": snapshots(),
        "rankEligible": False,
        "files": hashes,
        "stats": stats,
    }
    if fresh:
        write(folder / "summary.json", encode(summary))
    else:
        require(
            encode(summary) == encode(manifest)
            and {p.name for p in folder.iterdir()} == set(hashes) | {"summary.json"},
            "unexpected files or statistics",
        )
    return summary


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path)
    p.add_argument("--out", type=Path, default=PUBLIC)
    a = p.parse_args()
    run(a.out.resolve(), a.root.resolve() if a.root else None)
