"""Local mission and cost evidence. No policy reads this report."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from . import aftermath_evidence as old
from . import draw_report as archive
from . import frontier_crown_report as chamber
from . import rescue_audit as audit
from . import rescue_trials as trial
from .decision_trials import table
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

PUBLIC = ROOT / "docs/work-notes/adventure-policy-evidence"


def folder(scene):
    return PUBLIC / f"rescue-{scene}-20261215"


def raw(root, scene):
    source = root / "trials"
    label = trial.label(scene, False)
    marker = json.loads((source / "complete.json").read_bytes())
    require(
        marker["label"] == digest(label)
        and (source / "plan.json").read_bytes() == encode(label)
        and all(
            (source / k).read_bytes() == body for k, body in trial.scripts().items()
        ),
        "altered decision program",
    )
    versions = json.loads((source / "actors.json").read_bytes())
    for *_, v in versions:
        verify_bundle(root / "bases/icecrown_finish" / v, v)
    rows = []
    for q, pin in zip(trial.schedule(scene), marker["records"], strict=True):
        x = trial.build.earlier.draws.old.load(source / (digest(q) + ".json.gz"))
        require(digest(x) == pin, "changed trial")
        rows.append(x)
    return versions, old.condense("4A", rows), rows


def economics(q, r):
    status, result = chamber.outcomes(q, r)
    events = r["events"]
    calls = [e for e in events if e["kind"] == "wish-attempt"]
    costs = [e["strain"] for e in calls if e["strain"]]
    camp = r["camp"]
    prior = camp["stress"]
    stress = [*costs, *([prior] if prior else [])]
    ninth = Counter(
        [p[3] for p in r["paid"] if p[5] == 9]
        + [v["id"] for v in camp["casts"] if v["rank"] == 9]
    )
    require(sum(v["lost"] for v in stress) <= 1, "lost twice")
    result.update(
        attempts=len(calls),
        blocked=sum(int(e["interrupted"]) for e in calls),
        instant=len(costs),
        prevention=int(bool(prior)),
        exposed=int(bool(stress)),
        stress=len(stress),
        lost=sum(v["lost"] for v in stress),
        lostBeforeEntry=int(bool(prior and prior["lost"])),
        wizard9=ninth["Wizard"],
        cleric9=ninth["Cleric"],
        wards=int(bool(camp["ward"])),
        wardTriggered=sum(e["kind"] == "ward-spent" for e in events),
        resistance=sum(
            e["amount"] - e["actual"] for e in events if e["kind"] == "resistance"
        ),
        counteredMass=sum(
            e["kind"] == "cast-interrupted" and e["spell"] == "Mass Heal"
            for e in events
        ),
        sentence=sum(e["kind"] == "sentence" for e in events),
        dragonDied=int(not r["views"][-1]["dragon"]["alive"]),
    )
    return status, result


def next_turn(r, n):
    event = r["events"][n]
    before = next(
        j for j, f in enumerate(r["frames"]) if f[1:3] == [event["round"], "Wizard"]
    )
    window = r["frames"][before : before + 7]
    if any(x[4] for x in window):
        return "unbound"
    if any(x[5] == 0 for x in window):
        return "dead"
    if any(
        e["kind"] == "rescue-decision"
        for e in r["events"][n + 1 :]
        if e["round"] == event["round"] + 1
    ):
        return "next"
    if window[-1][3][0][0] == 0:
        return "wizard-down"
    return "pending"


def branch(a, b):
    i = audit.pair(a, b)
    if i is None:
        return None
    record = a["events"][i]
    data = record["signs"]
    output = [
        record["before"],
        record["round"],
        data["window"],
        int(data["failed"]),
        data["strikes"],
        data["fallen"],
    ]
    for r in (a, b):
        h = r["events"][i]
        wishes = [
            e
            for e in r["events"]
            if e["round"] == h["round"] and e["kind"] == "wish-attempt"
        ]
        output.extend(
            [h["act"], int(bool(wishes and wishes[0]["interrupted"])), next_turn(r, i)]
        )
    return output


def summary(scene, runs, ms):
    extra = next(iter(ms.values()))
    columns = list(extra)
    groups = [["grid", "block", "seat", "policy", "n", *columns]]
    pairs = [
        [
            "grid",
            "block",
            "seat",
            "policy",
            "against",
            "n",
            "taskFloor",
            "taskCeiling",
            "safeFloorPct",
            "safeCeilingPct",
            "moreDelivered",
            "lessDelivered",
            "fewerDead",
            "moreDead",
            "lowerExposure",
            "higherExposure",
        ]
    ]
    for tag, pack in sorted(runs.items()):
        mode, block, seat, policy = tag
        n = len(pack)
        require(n == trial.SIZE * (2 if block == "combined" else 1), "partial set")
        a = sum((Counter(ms[k]) for k in pack.values()), Counter())
        groups.append([*tag, n, *[a[k] for k in columns]])
        base = "rest" if scene == "camp" else "regular"
        alternatives = []
        if seat == "Cleric":
            alternatives.append(("Ref", runs[mode, block, "Ref", policy]))
        if policy != base:
            alternatives.append((base, runs[mode, block, seat, base]))
        for title, other in alternatives:
            require(pack.keys() == other.keys(), "missing counterpart")
            b = sum((Counter(ms[k]) for k in other.values()), Counter())
            diffs = [
                sum(sign * ms[pack[s]][c] > sign * ms[other[s]][c] for s in pack)
                for c, sign in [
                    ("received", 1),
                    ("received", -1),
                    ("deaths", -1),
                    ("deaths", 1),
                    ("stress", -1),
                    ("stress", 1),
                ]
            ]
            pairs.append(
                [
                    *tag,
                    title,
                    n,
                    (a["taskLow"] - b["taskHigh"]) / n,
                    (a["taskHigh"] - b["taskLow"]) / n,
                    100 * (a["allSafeLow"] - b["allSafeHigh"]) / n,
                    100 * (a["allSafeHigh"] - b["allSafeLow"]) / n,
                    *diffs,
                ]
            )
    return {"groups.csv": table(groups), "matched.csv": table(pairs)}


def render(scene, versions, hist, rows):
    decision = audit.validate(scene, versions, hist, rows)
    groups = defaultdict(dict)
    observations = {}
    metrics = {}
    arms = [
        "received",
        "deaths",
        "stress",
        "taskLow",
        "taskHigh",
        "allSafeLow",
        "allSafeHigh",
    ]
    forks = [
        [
            "grid",
            "block",
            "seed",
            "seat",
            "change",
            "prefix",
            "round",
            "helper",
            "failed",
            "strikes",
            "otherDown",
            "actualDecision",
            "actualBlocked",
            "actualNext",
            "alternativeDecision",
            "alternativeBlocked",
            "alternativeNext",
            *[prefix + key for prefix in ("main_", "fork_") for key in arms],
        ]
    ]
    cases = []
    actions = [
        [
            "grid",
            "block",
            "seed",
            "seat",
            "policy",
            "round",
            "helper",
            "attemptSeen",
            "injuries",
            "otherDown",
            "observedThreat",
            "declared",
            "actual",
            "fork",
            "before",
        ]
    ]
    for x in rows:
        q = x["input"]
        r = x["observation"]
        mode, block, seed, p = q["mode"], q["block"], q["seed"], q["policy"]
        if mode in decision["quarantined"]:
            continue
        seat = "Ref" if q["control"] else "Cleric"
        key = mode, block, seed, seat, p
        observations[key] = r
        code, m = economics(q, r)
        metrics[key] = m
        for b in (block, "combined"):
            groups[mode, b, seat, p][seed] = key
        if not cases:
            cases.append(
                [
                    "grid",
                    "block",
                    "seed",
                    "seat",
                    "policy",
                    "crew",
                    "round",
                    "outcome",
                    *m,
                ]
            )
        cases.append([*key, code, r["round"], r["stop"], *m.values()])
        for e in r["events"]:
            if e["kind"] == "rescue-decision":
                v = e["signs"]
                actions.append(
                    [
                        *key,
                        e["round"],
                        v["window"],
                        int(v["failed"]),
                        v["strikes"],
                        v["fallen"],
                        int(v["warning"]),
                        e["normal"],
                        e["act"],
                        int(e["fork"]),
                        e["before"],
                    ]
                )
    for key, r in observations.items():
        *tag, p = key
        if p in ("earlier", "later"):
            k = (*tag, "regular")
            comparison = branch(observations[k], r)
            if comparison:
                forks.append(
                    [
                        *tag,
                        p,
                        *comparison,
                        *[metrics[a][n] for a in (k, key) for n in arms],
                    ]
                )
        if p in ("rumour", "refuse"):
            require(observations[*tag, "rest"] == r, "unused information changed state")
    data = {
        **archive.pack("4A", versions, hist, rows),
        **summary(scene, groups, metrics),
        "cases.csv": table(cases),
        "actions.csv": table(actions),
        "branches.csv": table(forks),
        "plan.json": encode(trial.label(scene, False)),
    }
    result = {
        "rankEligible": False,
        "grid": decision,
        "runs": len(rows),
        "forks": len(forks) - 1,
        "scene": scene,
        "decisions": len(actions) - 1,
        "sources": {
            n: sha((HERE / n).read_bytes())
            for n in (
                "rescue_audit.py",
                "rescue_report.py",
                "frontier_crown_report.py",
                "frontier_follow_report.py",
                "draw_report.py",
                "grid_policy.py",
            )
        },
        "files": {k: sha(v) for k, v in data.items()},
    }
    data["summary.json"] = encode(result)
    return data


def verify(scene, source=None):
    base = source or folder(scene)
    data = render(scene, *archive.restore(base, "4A"))
    require(
        set(data) == {p.name for p in base.iterdir()}
        and all((base / k).read_bytes() == v for k, v in data.items()),
        "report changed",
    )
    return json.loads(data["summary.json"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("scene", choices=trial.SCENES)
    p.add_argument("--generate", nargs=2, type=Path)
    p.add_argument("--verify", type=Path)
    a = p.parse_args()
    if a.generate:
        work, out = a.generate
        require(
            not out.exists() and not out.resolve().is_relative_to(ROOT),
            "fresh external output needed",
        )
        data = render(a.scene, *raw(work, a.scene))
        for k, z in data.items():
            write(out / k, z)
        result = json.loads(data["summary.json"])
    else:
        result = verify(a.scene, a.verify)
    print(result["scene"], result["runs"], result["forks"], result["grid"])
