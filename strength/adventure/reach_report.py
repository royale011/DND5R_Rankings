"""Verify the two spatial readings and the complete route before calculating paired intervals."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from . import grid_policy
from . import harbor_archive as storage
from . import harbor_report as prior
from . import reach_audit as audit
from . import reach_edition as ed
from . import reach_trials as trials
from .decision_trials import table
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .recovery_run import read
from .validation import digest, encode, verify_bundle

PUBLIC = ROOT / "docs/work-notes/adventure-policy-evidence/reach-20261214"
FILES = (
    "reach_contact.mjs",
    "reach_scene.mjs",
    "reach_policy.mjs",
    "reach_witness.mjs",
    "reach_edition.py",
    "reach_install.py",
    "reach_trials.py",
    "reach_audit.py",
    "reach_report.py",
)


def scan(teams):
    out = []
    groups = prior.load(prior.PUBLIC)["pairs"]["groups"]
    for bundle in groups:
        address = bundle["native"]
        path = teams / address
        verify_bundle(path, address)
        data = json.loads((path / "packet.json").read_bytes())["selections"]
        for name in bundle["subjects"]:
            if name == ed.REF:
                continue
            actor = data[name]
            grants = [
                g
                for g in actor["access"]["planner"]["grants"]
                if g["resource"] in ("Mage Hand", "Arcane Eye", "Dimension Door")
            ]
            out.append(
                {
                    "pick": name,
                    "source": address,
                    "grants": [
                        [g["resource"], g["acquisition"], g["route"], g["id"]]
                        for g in grants
                    ],
                    "known": ed.HAND in actor["profile"]["known"],
                    "gap": any(
                        g.get("resource") == ed.HAND for g in actor["bindingGaps"]
                    ),
                }
            )
    return out


def coverage(raw):
    groups = prior.load(prior.PUBLIC)["pairs"]["groups"]
    require(
        [(r["pick"], r["source"]) for r in raw]
        == [(n, t["native"]) for t in groups for n in t["subjects"] if n != ed.REF],
        "wrong historical panel",
    )
    counts = Counter()
    for item in raw:
        hand = [g for g in item["grants"] if g[0] == ed.HAND]
        require(len(hand) <= 1, "review multiple hand grants")
        key = hand[0][1] if hand else "unrepresented"
        require(item["known"] == (key == "acquired"), "list mistaken for selection")
        if item["known"]:
            require(
                len(item["grants"]) == 1
                and item["pick"].startswith("Rogue/Arcane Trickster/")
                and hand[0][2] == "prepared",
                "review fixed option",
            )
        counts[key] += 1
        if item["gap"]:
            counts["bindingGaps"] += 1
    require(
        len(raw) == 149
        and counts
        == {"acquired": 4, "eligible": 99, "unrepresented": 46, "bindingGaps": 33},
        "review reach coverage",
    )
    return dict(counts)


def key_for(q, place, chosen):
    w = q["world"]
    x = w["situation"]
    return (
        place,
        q["label"],
        w["subject"],
        w["partner"],
        chosen,
        q["policy"]["method"],
        w.get("b13Cover", "total"),
        w["seed"],
        x["noise"],
        x["object"],
        x["reply"],
    )


def inspect(index, runs):
    parents = {a["edition"]: a for a in ed.inputs()["groups"]}
    require(
        index["rankEligible"] is False and ed.sources() == index["sources"],
        "unbound sources",
    )
    groups = index["groups"]
    require(
        set(runs) == {g["edition"] for g in groups} and len(runs) == len(groups),
        "bad batch",
    )
    batches = {m: {} for m in ed.MODES}
    readings = {}
    evidence = defaultdict(set)
    for spec, (who, place, selected, mode, jobs) in zip(
        groups, trials.batches(), strict=True
    ):
        folder = spec["edition"]
        rows = runs[folder]
        base = parents[spec["parent"]]
        require(
            digest(spec["files"]) == folder
            and all(
                spec["files"][k] == sha((HERE / k).read_bytes())
                for k in FILES
                if k.endswith(".mjs")
            ),
            "unmatched code",
        )
        require(
            (base["placement"], base["mode"]) == (place, mode)
            and all(
                spec["files"][k] == base["manifest"][k]
                for k in (
                    "grid_rule.mjs",
                    "grid_geometry.mjs",
                    "horizon_map.mjs",
                    "grid_stops.mjs",
                )
            ),
            "different spatial rules",
        )
        require(
            (
                spec["subject"],
                spec["place"],
                spec["selected"],
                spec["mode"],
                spec["packet"],
                spec["plan"],
                spec["records"],
            )
            == (
                who,
                place,
                selected,
                mode,
                ed.PACKS[selected],
                digest(jobs),
                digest(rows),
            ),
            "unpaired records",
        )
        for q, r in zip(jobs, rows, strict=True):
            key = key_for(q, place, selected)
            require(key not in batches[mode], "duplicate opening")
            batches[mode][key] = place, selected, q, r
            readings[mode, key] = audit.result(r, q, selected)
            # The same lineup must reproduce rescue actions across geometry,
            # tactics and cantrips. A different member may need assistance.
            evidence[who, q["world"]["partner"], r["seed"], "rescue"].add(
                digest([r["flow"], r["arrived"], r["saved"], r["brief"]])
            )
            # Before looking at the treasure, neither its visibility nor the
            # response or future hearing roll may alter any declaration.
            if r["reach"]["before"]:
                peer = q["world"]["partner"]
                common = mode, place, who, peer, selected, r["seed"]
                evidence[common, "look"].add(r["reach"]["before"])
                if r["reach"]["throughCast"]:
                    evidence[common, "hand"].add(r["reach"]["throughCast"])
    require(
        evidence and all(len(v) == 1 for v in evidence.values()),
        "future facts leaked into an earlier declaration",
    )
    decision = grid_policy.choose(batches, audit.inspect)
    return batches, readings, decision


def classify(row):
    v = row["reach"]
    t = row["grid"]["touch"]
    if row["vane"] is True:
        return "installed"
    if v["alert"]:
        return v["alert"]["decision"]
    if t:
        return "B6-pending"
    if row["vane"] is None:
        return "search-pending"
    if v["hand"]:
        return "expired"
    return "no-passage"


def conditions(batches, readings, rules):
    groups = defaultdict(list)
    headers = [
        "site",
        "subject",
        "partner",
        "cantripSetWithHand",
        "method",
        "cover",
        "rule",
    ]
    raw = [
        [
            "site",
            "condition",
            "subject",
            "partner",
            "cantripSetWithHand",
            "method",
            "cover",
            "seed",
            "noise",
            "object",
            "reply",
            "rule",
            "rescued",
            "pilot",
            "voiceAtDragon",
            "handToDragon",
            "observed",
            "heard",
            "first",
            "result",
            "walkFt",
            "returnedAt",
            "installedAt",
        ]
    ]
    for mode, rows in batches.items():
        for key, (_, _, q, r) in sorted(rows.items()):
            place, label, who, partner, b, method, cover, _seed, *_rest = key
            reach = r["reach"]
            arm = reach["hand"]
            signal = arm["signals"][0] if arm else None
            alert = reach["alert"]
            rolls = alert["rolls"] if alert else []
            done = r["vane"] is True
            exit_time = r["route"]["transits"][1]["at"] if reach["closed"] else None
            raw.append(
                [
                    *key,
                    mode,
                    r["saved"],
                    reach["pilot"],
                    signal["voice"] if signal else None,
                    signal["target"] if signal else None,
                    int(alert["visual"]) if alert else None,
                    int(alert["spoken"]) if alert else None,
                    rolls[0]["role"] if rolls else None,
                    classify(r),
                    r["grid"]["walk"],
                    exit_time,
                    max(r["installed"]) if done else None,
                ]
            )
            if label != "paired" or who == ed.REF or mode in rules["quarantined"]:
                continue
            reference = (*key[:2], ed.REF, *key[3:])
            pair = rows[reference][-1]
            require(
                (r["saved"], r["arrived"], r["brief"])
                == (pair["saved"], pair["arrived"], pair["brief"]),
                "changed rescue context",
            )
            for x, y in zip(r["team"]["rolls"], pair["team"]["rolls"]):
                require(x[1:] == y[1:], "different shared roll")
            groups[place, who, partner, b, method, cover, mode].append(
                ((r, readings[mode, key]), (pair, readings[mode, reference]))
            )
    output = [
        [
            *headers,
            "days",
            "installed",
            "returnedWithOne",
            "unresolved",
            "noPassage",
            "B6",
            "hands",
            "netLow",
            "netHigh",
        ]
    ]
    for key, pairs in sorted(groups.items()):
        out = prior.audit.paired(pairs, "2D-reach")["main"]["bounds"]
        count = Counter(classify(row) for (row, _), _ in pairs)
        output.append(
            [
                *key,
                len(pairs),
                count["installed"],
                count["first-withdrawal"] + count["warning"],
                sum(row["vane"] is None for (row, _), _ in pairs),
                count["no-passage"],
                count["B6-pending"],
                sum(bool(row["reach"]["hand"]) for (row, _), _ in pairs),
                out["low"],
                out["high"],
            ]
        )
    return table(raw), table(output)


def hearing(batches, rules):
    cases = defaultdict(dict)
    for mode, rows in batches.items():
        if mode in rules["quarantined"]:
            continue
        for (place, label, who, _, _, _, _, _, noise, *rest), (
            _,
            _,
            _,
            r,
        ) in rows.items():
            if label == "audibility":
                require(noise not in cases[mode, place, who], "duplicate hearing total")
                cases[mode, place, who][noise] = r
    weights = Counter(a + b for a in range(1, 7) for b in range(1, 7))
    answer = [["rule", "site", "actor", "outOf36", "heard", "installed", "unresolved"]]
    for k, rr in sorted(cases.items()):
        require(
            set(rr) == set(weights) and all(r["reach"]["hand"] for r in rr.values()),
            "incomplete sound contrasts",
        )

        def weighted(f, rr=rr):
            return sum(weights[i] for i, r in rr.items() if f(r))

        answer.append(
            [
                *k,
                36,
                weighted(
                    lambda r: any(t["heard"] for t in r["reach"]["hand"]["signals"])
                ),
                weighted(lambda r: r["vane"] is True),
                weighted(lambda r: r["vane"] is None),
            ]
        )
    require(
        len(answer) == 9 - 4 * len(rules["quarantined"]), "missing hearing condition"
    )
    return table(answer)


def timing(batches, rules):
    out = [
        [
            "rule",
            "site",
            "actor",
            "partner",
            "cover",
            "seed",
            "method",
            "result",
            "pilot",
            "tripStart",
            "leaveCove",
            "seconds",
            "guideTurns",
            "guideFt",
        ]
    ]
    for mode, rows in batches.items():
        if mode in rules["quarantined"]:
            continue
        for key, (_, _, _, r) in sorted(rows.items()):
            place, label, who, partner, b, method, cover, seed, *_ = key
            if label != "paired" or who == ed.REF or not b:
                continue
            group = [
                rows[(*key[:5], m, *key[6:])][-1] for m in ("walk", "pace", "consider")
            ]
            require(
                len({x["reach"]["before"] for x in group}) == 1,
                "different initial inspection",
            )
            require(
                group[0]["vane"] == group[1]["vane"]
                and group[0]["grid"]["touch"] == group[1]["grid"]["touch"],
                "movement changed exposure",
            )
            reach = r["reach"]
            if not reach["pilot"]:
                continue
            start = r["route"]["transits"][0]["at"]
            leave = r["port"]["items"][1]["departure"] if r["vane"] is True else None
            out.append(
                [
                    mode,
                    place,
                    who,
                    partner,
                    cover,
                    seed,
                    method,
                    classify(r),
                    reach["pilot"],
                    start,
                    leave,
                    leave - start if leave is not None else None,
                    len(reach["budgets"]),
                    sum(x[2] for x in reach["budgets"]),
                ]
            )
    return table(out)


def render(index, runs, choices):
    batches, readings, rules = inspect(index, runs)
    days, results = conditions(batches, readings, rules)
    frequencies = {}
    for m, cases in batches.items():
        frequencies[m] = dict(Counter(classify(v[-1]) for v in cases.values()))
    changes = Counter()
    for k in batches["square"]:
        a, b = (classify(batches[m][k][-1]) for m in ed.MODES)
        changes[a + " -> " + b] += 1
    summary = {
        "inputs": digest(index),
        "authorization": digest(choices),
        "coverage": coverage(choices),
        "sourceChecks": audit.sources(),
        "pilotFirst": {str(m): audit.opening_count(m) for m in (2, 3)},
        "rules": rules,
        "rankEligible": False,
        "plays": sum(map(len, runs.values())),
        "outcomes": frequencies,
        "contrasts": dict(changes),
        "programs": {k: sha((HERE / k).read_bytes()) for k in FILES},
    }
    return {
        "summary.json": (
            json.dumps(summary, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
        ).encode(),
        "inputs.json": encode(index),
        "opportunities.json": encode(choices),
        **storage.store(runs, {}),
        "days.csv": days,
        "conditions.csv": results,
        "hearing.csv": hearing(batches, rules),
        "timing.csv": timing(batches, rules),
    }


def verify(folder=PUBLIC):
    inputs = json.loads((folder / "inputs.json").read_bytes())
    raw = json.loads((folder / "opportunities.json").read_bytes())
    out = render(inputs, storage.restore(folder, {}), raw)
    require(
        set(out) == {p.name for p in folder.iterdir()}
        and all((folder / k).read_bytes() == v for k, v in out.items()),
        "unverified reach receipts",
    )
    return json.loads(out["summary.json"])


def generate(work, teams, out):
    require(
        not out.resolve().is_relative_to(ROOT) and not out.exists(),
        "fresh external target required",
    )
    index = json.loads((work / "reach.json").read_bytes())
    runs = {}
    for g in index["groups"]:
        require(g["edition"] == digest(g["files"]), "invalid run")
        for k in ["edition", "native", "packet"]:
            verify_bundle(work / g[k], g[k])
        runs[g["edition"]] = read(work / (g["edition"] + ".jsonl"))
    for name, data in render(index, runs, scan(teams)).items():
        write(out / name, data)
    verify(out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--generate", nargs=3, metavar=("DAYS", "TEAMS", "OUTPUT"), type=Path
    )
    args = parser.parse_args()
    if args.generate:
        generate(*args.generate)
    else:
        facts = verify()
        print(facts["plays"], facts["rules"], facts["outcomes"])
