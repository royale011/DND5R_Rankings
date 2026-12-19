"""Independent openings for the claim about timing, with actual pressure and custody."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from . import aftermath_evidence as old
from . import draw_report as archive
from . import grid_policy as grid
from . import rescue_audit as audit
from . import rescue_recall_report as recall
from . import rescue_repeat as study
from . import rescue_report as base
from .decision_trials import table
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle


def folder(scene):
    return base.PUBLIC / f"rescue-repeat-{scene}-20261215"


def raw(root, scene):
    src = root / "trials"
    label = study.label(scene)
    seal = json.loads((src / "complete.json").read_bytes())
    require(
        seal["label"] == digest(label)
        and (src / "plan.json").read_bytes() == encode(label)
        and all((src / n).read_bytes() == b for n, b in study.scripts().items()),
        "altered confirmation",
    )
    refs = json.loads((src / "actors.json").read_bytes())
    for *_, v in refs:
        verify_bundle(root / "bases/icecrown_finish" / v, v)
    rows = []
    for q, pin in zip(study.inputs(scene), seal["records"], strict=True):
        item = study.trial.build.earlier.draws.old.load(src / (digest(q) + ".json.gz"))
        require(pin == digest(item), "changed case")
        rows.append(item)
    return refs, old.condense("4A", rows), rows


def inspect(mode, k, r):
    recall.inspect(mode, k, r)
    if k == ("coverage",):
        return
    for e in r["events"]:
        if e["kind"] == "reaction-held":
            require(
                r["request"]["scene"] == "reserve"
                and e["id"] == "lich-east"
                and e["owner"] in audit.FOES
                and e["caster"] in base.chamber.PARTY,
                "unseen trigger",
            )
            grid.consistent(e["feet"] <= 60, "unseen cast")
        if e["kind"] == "Disrupt Life":
            require(len(e["targets"]) >= 2, "incorrect target policy")


def immune(a, b):
    # A new reaction order must do nothing until the first real opportunity.
    i = next(
        (n for n, e in enumerate(b["events"]) if e["kind"] == "reaction-held"), None
    )
    if i is None:
        require(a == b, "latent opponent instruction leaked")
        return
    e = b["events"][i]
    j = next(n for n, f in enumerate(b["frames"]) if f[1:3] == [e["round"], e["owner"]])
    require(
        a["events"][:i] == b["events"][:i]
        and a["frames"][:j] == b["frames"][:j]
        and a["begin"] == b["begin"],
        "premature change",
    )


def render(scene, versions, hist, rows):
    refs = {tuple(k): v for *k, v in versions}
    require(len(refs) == len(versions) == 4, "lost version")
    groups = {m: {} for m in grid.MODES}
    for q, x in zip(study.inputs(scene), rows, strict=True):
        study.trial.build.earlier.crown.validate(q, x, refs[study.trial.address(q)])
        r = x["observation"]
        archive.verify_words(q, "separate", r["words"])
        k = q["seed"], q["control"], q["policy"]
        require(k not in groups[q["mode"]], "repeated")
        groups[q["mode"]][k] = {**r, "request": q}
    decision = grid.choose(
        {m: {**v, ("coverage",): (hist[m], v)} for m, v in groups.items()}, inspect
    )
    peers = {}
    if scene == "reserve":
        require(
            decision
            == json.loads((folder("guard") / "summary.json").read_bytes())["grid"],
            "different primary",
        )
        peers = {
            recall.code(x["input"]): x["observation"]
            for x in archive.restore(folder("guard"), "4A")[2]
        }
    cases = []
    totals = defaultdict(Counter)
    summary = []
    clashes = [
        [
            "grid",
            "block",
            "seed",
            "seat",
            "policy",
            "before",
            "changedRound",
            "timing",
            "failedPledge",
            "hits",
            "fallen",
            "normal",
            "blocked",
            "next",
            "other",
            "otherBlocked",
            "otherNext",
            "normalReceived",
            "otherReceived",
        ]
    ]
    trials = defaultdict(dict)
    for x in rows:
        q = x["input"]
        m, seed, ref, p = recall.code(q)
        if m in decision["quarantined"]:
            continue
        seat = "Ref" if ref else "Cleric"
        r = x["observation"]
        if scene == "reserve":
            immune(peers[m, seed, ref, p], r)
        code, stats = base.economics(q, r)
        events = r["events"]
        restores = [e for e in events if e["kind"] == "return-attempt"]
        stats.update(
            replayed=1,
            passes=sum(e["kind"] == "reaction-held" for e in events),
            recallAttempts=len(restores),
            raised=int(any(e["accepted"] for e in restores)),
            copies=sum(p[4] == "Wish (Resurrection)" for p in r["paid"]),
            divine=sum(p[4] == "Revivify" for p in r["paid"]),
            adjacentHazard=int(
                any(
                    e["kind"] == "Disrupt Life"
                    and audit.W in e["targets"]
                    and audit.C in e["targets"]
                    for e in events
                )
            ),
            intervention=int(any(e["kind"] == "approach-body" for e in events)),
        )
        if not cases:
            cases.append(["grid", "block", "seed", "seat", "policy", "crew", *stats])
            summary.append(["grid", "block", "seat", "policy", *stats])
        cases.append([m, q["block"], seed, seat, p, code, *stats.values()])
        family = trials[m, q["block"], seed, seat]
        family[p] = (r, stats)
        for b in (q["block"], "combined"):
            totals[m, b, seat, p].update(stats)
    counts = defaultdict(Counter)
    for (m, b, seed, seat), family in trials.items():
        require(set(family) == set(study.CONDITIONS[scene]), "incomplete options")
        main, regular = family["regular"]
        late, delayed = family["later"]
        split = base.branch(main, late)
        if split:
            clashes.append(
                [
                    m,
                    b,
                    seed,
                    seat,
                    "later",
                    *split,
                    regular["received"],
                    delayed["received"],
                ]
            )
        if scene == "peril":
            for p in ("single", "double", "divine", "declined"):
                recall.compare(late, family[p][0])
            recall.consent(family["single"][0], family["declined"][0])
            if seat == "Ref":
                require(
                    family["single"][0] == family["double"][0]
                    and late == family["divine"][0],
                    "unearned divine feature",
                )
        for p, (_, v) in family.items():
            for other in (
                ["regular", "later", "single"] if scene == "peril" else ["regular"]
            ):
                if p == other:
                    continue
                z = family[other][1]
                for block in (b, "combined"):
                    counts[m, block, seat, p, other].update(
                        n=1,
                        delivered=v["received"] - z["received"],
                        adds=int(v["received"] > z["received"]),
                        loses=int(v["received"] < z["received"]),
                        stress=v["stress"] - z["stress"],
                        deaths=v["deaths"] - z["deaths"],
                        plusRisk=int(v["stress"] > z["stress"]),
                        minusRisk=int(v["stress"] < z["stress"]),
                        groupHit=v["adjacentHazard"] - z["adjacentHazard"],
                    )
    for tag, s in sorted(totals.items()):
        require(s["replayed"] == (128 if tag[1] == "combined" else 64), "panel size")
        summary.append([*tag, *[s[k] for k in summary[0][4:]]])
    diffs = [
        ["grid", "block", "seat", "policy", "against", *next(iter(counts.values()))]
    ]
    for tag, s in sorted(counts.items()):
        diffs.append([*tag, *[s[k] for k in diffs[0][5:]]])
    data = {
        **archive.pack("4A", versions, hist, rows),
        "plan.json": encode(study.label(scene)),
        "cases.csv": table(cases),
        "groups.csv": table(summary),
        "branches.csv": table(clashes),
        "deltas.csv": table(diffs),
    }
    result = {
        "rankEligible": False,
        "runs": len(rows),
        "scene": scene,
        "grid": decision,
        "forks": len(clashes) - 1,
        "code": {
            n: sha((HERE / n).read_bytes())
            for n in (
                "rescue_repeat_report.py",
                "rescue_recall_report.py",
                "rescue_audit.py",
                "rescue_report.py",
            )
        },
        "files": {k: sha(v) for k, v in data.items()},
    }
    data["summary.json"] = encode(result)
    return data


def verify(scene, path=None):
    here = path or folder(scene)
    data = render(scene, *archive.restore(here, "4A"))
    require(
        set(data) == {f.name for f in here.iterdir()}
        and all((here / k).read_bytes() == b for k, b in data.items()),
        "changed repeat",
    )
    return json.loads(data["summary.json"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("scene", choices=study.CONDITIONS)
    p.add_argument("--generate", nargs=2, type=Path)
    p.add_argument("--verify", type=Path)
    a = p.parse_args()
    if a.generate:
        root, dest = a.generate
        require(
            not dest.exists() and not dest.resolve().is_relative_to(ROOT),
            "not an external report",
        )
        data = render(a.scene, *raw(root, a.scene))
        for n, v in data.items():
            write(dest / n, v)
        result = json.loads(data["summary.json"])
    else:
        result = verify(a.scene, a.verify)
    print(a.scene, result["runs"], result["grid"])
