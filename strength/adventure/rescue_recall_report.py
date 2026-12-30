"""Verify paid revivals, refusal twins and actual transfer; never refund a failed action."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from . import aftermath_evidence as old
from . import draw_report as archive
from . import frontier_crown_report as crown
from . import grid_policy as grid
from . import rescue_audit as audit
from . import rescue_recall as study
from . import rescue_report as base
from .decision_trials import table
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle


def folder(scene):
    return base.PUBLIC / f"recall-{scene}-20261215"


def raw(root, scene):
    src = root / "trials"
    label = study.label(scene, False)
    seal = json.loads((src / "complete.json").read_bytes())
    require(
        seal["label"] == digest(label)
        and (src / "plan.json").read_bytes() == encode(label)
        and all((src / n).read_bytes() == b for n, b in study.scripts().items()),
        "unverified recovery lane",
    )
    versions = json.loads((src / "actors.json").read_bytes())
    for *_, v in versions:
        verify_bundle(root / "bases/icecrown_finish" / v, v)
    rows = []
    for q, pin in zip(study.inputs(scene), seal["records"], strict=True):
        item = study.trial.build.earlier.draws.old.load(src / (digest(q) + ".json.gz"))
        require(pin == digest(item), "altered replay")
        rows.append(item)
    return versions, old.condense("4A", rows), rows


def contact(mode, e, before):
    here = crown.point(e["start"])
    if e["steps"]:
        crown.walk(mode, e, before)
        here = tuple(e["steps"][-1][3])
    else:
        require(e["left"] == e["after"], "unpaid walk")
    distance = min(
        crown.audit.span(mode, [here[0] - x, here[1] - y, 0])
        for x in (-5, 0, 5)
        for y in (50, 55, 60)
    )
    grid.consistent(
        here == crown.point(e["to"]) and e["feet"] == distance, "wrong contact distance"
    )
    for p in [crown.point(e["start"]), *(step[3] for step in e["steps"])]:
        grid.consistent(
            all(
                crown.audit.span(mode, [p[0] - x, p[1] - 55, 0]) > 5 for x in (-20, 20)
            ),
            "unchecked interruption",
        )


def check_life(q, r):
    ticks = defaultdict(list)
    for e in r["events"]:
        ticks[e["round"], e["owner"]].append(e)
    payments = []
    refusal = False
    penalty = 0
    death = None
    prior = None
    invoked = False
    for row in r["frames"]:
        at, turn, who = row[:3]
        events = ticks[turn, who]
        for e in events:
            k = e["kind"]
            if k == "approach-body":
                require(
                    not refusal
                    and prior
                    and prior[5] == 0
                    and not prior[4]
                    and e["age"] == at - death
                    and e["id"] == who
                    and who in (audit.W, audit.C)
                    and e["target"] == crown.DRAGON,
                    "not a dead target",
                )
                route = "intervention" if who == audit.C else "wish"
                require(
                    q["request"]["recovery"] in ("combined", route),
                    "unapproved attempt",
                )
                require(
                    who != audit.C
                    or (not q["control"] and not invoked and e["age"] < 60),
                    "expired or unavailable intervention",
                )
                contact(q["mode"], e, prior[3])
                require(
                    sum(z["kind"] == "return-attempt" for z in events)
                    == int(e["feet"] == 5),
                    "distant revival",
                )
            elif k == "return-attempt":
                priest = who == audit.C
                require(
                    sum(z["kind"] == "approach-body" for z in events) == 1
                    and e["feet"] == 5
                    and e["age"] == at - death >= 0
                    and e["id"] == who,
                    "unfunded reach",
                )
                require(
                    (e["route"], e["spell"], e["rank"])
                    == (
                        ("intervention", "Revivify", 3)
                        if priest
                        else ("wish", "Resurrection", 7)
                    ),
                    "wrong revival",
                )
                require(
                    any(
                        z["kind"] == "main"
                        and z["what"] == ("Divine Intervention" if priest else "Wish")
                        for z in events
                    ),
                    "free action",
                )
                if priest:
                    require(
                        not invoked
                        and e["before"][1]
                        and e["after"] == [e["before"][0], False],
                        "feature debit",
                    )
                    invoked = True
                    payments.append([at, turn, who, who, "Revivify", 0, "main"])
                else:
                    require(
                        e["before"][0] == 1
                        and e["after"] == [int(e["stopped"]), e["before"][1]],
                        "ninth slot",
                    )
                    if not e["stopped"]:
                        payments.append(
                            [at, turn, who, who, "Wish (Resurrection)", 9, "main"]
                        )
                accepted = None if e["stopped"] else q["request"]["acceptReturn"]
                require(
                    e["accepted"] == accepted
                    and e["hp"] == ((1 if priest else 222) if accepted else 0)
                    and e["free"] == (accepted is True and not priest),
                    "incorrect resurrection",
                )
                refusal = accepted is False
                if accepted and not priest:
                    penalty = 4
                require(e["penalty"] == penalty, "wrong recovery cost")
            elif k == "Rend":
                require(
                    e["penalty"] == penalty
                    and (e["damage"] > 0)
                    == (
                        e["face"] == 20
                        or e["face"] != 1
                        and e["face"] + 15 - penalty >= e["ac"]
                    ),
                    "lost attack penalty",
                )
            elif k == "save" and e["id"] == crown.DRAGON:
                require(
                    e["penalty"] == penalty
                    and e["passed"]
                    == (
                        e["legendaryResistance"]
                        or e["face"] is not None
                        and e["face"] + e["mod"] - penalty >= e["dc"]
                    ),
                    "lost saving throw penalty",
                )
        if row[5] == 0 and (
            not prior
            or prior[5] > 0
            or any(e["kind"] == "return-attempt" and e["accepted"] for e in events)
        ):
            death = at
        if prior and prior[5] == 0 and row[5] > 0:
            require(
                any(e["kind"] == "return-attempt" and e["accepted"] for e in events),
                "healed a corpse",
            )
        prior = row
    require(
        payments
        == [p for p in r["paid"] if p[4] in ("Revivify", "Wish (Resurrection)")],
        "different authority ledger",
    )


def inspect(mode, k, row):
    audit.inspect(mode, k, row)
    if k != ("coverage",):
        check_life(row["request"], row)


def code(q):
    return q["mode"], q["seed"], q["control"], q["policy"]


def compare(oldrow, r):
    require(oldrow["begin"] == r["begin"], "not the same start")
    # Nothing before the first change in behaviour can be attributed to a recovery plan.
    first = next((e for e in r["events"] if e["kind"] == "approach-body"), None)
    if not first:
        require(
            all(
                oldrow[k] == r[k]
                for k in (
                    "frames",
                    "paid",
                    "words",
                    "loc",
                    "end",
                    "custody",
                    "stop",
                    "paused",
                )
            ),
            "changed outcome without an attempt",
        )
    else:
        pos = next(
            i
            for i, f in enumerate(r["frames"])
            if f[1:3] == [first["round"], first["id"]]
        )
        require(oldrow["frames"][:pos] == r["frames"][:pos], "backdated rescue")
        require(pos and r["frames"][pos - 1][5] == 0, "intervened before death")


def consent(a, b):
    def truncate(r):
        out = []
        for e in r["events"]:
            if e["kind"] == "unbound":
                continue
            if e["kind"] == "return-attempt" and not e["stopped"]:
                out.append(
                    {
                        k: v
                        for k, v in e.items()
                        if k not in ("accepted", "hp", "penalty", "free")
                    }
                )
                break
            out.append(e)
        return out

    require(truncate(a) == truncate(b), "secret answer changed earlier conduct")


def render(scene, versions, hist, rows):
    refs = {tuple(k): v for *k, v in versions}
    require(len(versions) == len(refs) == 4, "wrong number of teams")
    pairs = {m: {} for m in grid.MODES}
    for q, x in zip(study.inputs(scene), rows, strict=True):
        study.trial.build.earlier.crown.validate(q, x, refs[study.trial.address(q)])
        r = x["observation"]
        archive.verify_words(q, "separate", r["words"])
        k = code(q)[1:] + (q["recovery"],)
        require(k not in pairs[q["mode"]], "duplicate")
        pairs[q["mode"]][k] = {**r, "request": q}
    decision = grid.choose(
        {m: {**v, ("coverage",): (hist[m], v)} for m, v in pairs.items()}, inspect
    )
    require(
        decision
        == json.loads((base.folder(scene) / "summary.json").read_bytes())["grid"],
        "mixed grids",
    )
    oldcases = {
        code(x["input"]): x["observation"]
        for x in archive.restore(base.folder(scene), "4A")[2]
        if x["input"]["policy"] in study.PLANS
    }
    cases = []
    summary = []
    groups = defaultdict(Counter)
    decisions = [
        [
            "grid",
            "seed",
            "seat",
            "order",
            "option",
            "round",
            "second",
            "who",
            "age",
            "spell",
            "distance",
            "stopped",
            "accepted",
            "hp",
            "penalty",
            "free",
            "delivered",
        ]
    ]
    for x in rows:
        q = x["input"]
        m, seed, ref, plan = code(q)
        if m in decision["quarantined"]:
            continue
        r = x["observation"]
        baseline = oldcases[code(q)]
        compare(baseline, r)
        policy = q["recovery"]
        seat = "Ref" if ref else "Cleric"
        if policy == "refusal":
            p = "wish" if ref else "combined"
            consent(pairs[m][seed, ref, plan, p], r)
        status, metrics = base.economics(q, r)
        before = baseline["views"][-1]
        attempts = [e for e in r["events"] if e["kind"] == "return-attempt"]
        paths = [e for e in r["events"] if e["kind"] == "approach-body"]
        start = [m, seed, seat, plan, policy]
        for e in attempts:
            decisions.append(
                [
                    *start,
                    e["round"],
                    e["at"],
                    e["id"],
                    e["age"],
                    e["spell"],
                    e["feet"],
                    int(e["stopped"]),
                    e["accepted"],
                    e["hp"],
                    e["penalty"],
                    e["free"],
                    metrics["received"],
                ]
            )
        spells = [v[4] for v in r["paid"]]
        paid = spells.count("Wish (Resurrection)")
        require(paid + metrics["instant"] <= 1, "two ninth-level spells on one slot")
        stats = {
            "runs": 1,
            "previousDragonDied": int(not before["dragon"]["alive"]),
            "previousDelivery": int(before["delivered"]),
            "walked": int(bool(paths)),
            "reached": int(bool(attempts)),
            "recallAttempts": len(attempts),
            "stopped": sum(v["stopped"] for v in attempts),
            "refusal": int(any(e["accepted"] is False for e in attempts)),
            "raised": int(any(e["accepted"] for e in attempts)),
            "atOne": sum(bool(e["accepted"]) and e["hp"] == 1 for e in attempts),
            "full": sum(bool(e["accepted"]) and e["hp"] == 222 for e in attempts),
            "DI": spells.count("Revivify"),
            "copies": paid,
            "newDelivery": int(metrics["received"] and not before["delivered"]),
            "lostDelivery": int(before["delivered"] and not metrics["received"]),
            **metrics,
        }
        if not cases:
            cases.append(["grid", "seed", "seat", "order", "option", "crew", *stats])
            summary.append(["grid", "block", "seat", "order", "option", *stats])
        cases.append([*start, status, *stats.values()])
        for block in [q["block"], "combined"]:
            groups[m, block, seat, plan, policy].update(stats)
    for tag, total in sorted(groups.items()):
        require(total["runs"] == (128 if tag[1] == "combined" else 64), "partial panel")
        summary.append([*tag, *[total[k] for k in summary[0][5:]]])
    data = {
        **archive.pack("4A", versions, hist, rows),
        "cases.csv": table(cases),
        "groups.csv": table(summary),
        "attempts.csv": table(decisions),
        "plan.json": encode(study.label(scene, False)),
    }
    result = {
        "rankEligible": False,
        "scene": scene,
        "grid": decision,
        "runs": len(rows),
        "code": {
            n: sha((HERE / n).read_bytes())
            for n in ("rescue_recall_report.py", "rescue_audit.py", "rescue_report.py")
        },
        "files": {n: sha(b) for n, b in data.items()},
    }
    data["summary.json"] = encode(result)
    return data


def verify(scene, path=None):
    root = path or folder(scene)
    data = render(scene, *archive.restore(root, "4A"))
    require(
        set(data) == {f.name for f in root.iterdir()}
        and all((root / n).read_bytes() == b for n, b in data.items()),
        "changed continuation",
    )
    return json.loads(data["summary.json"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("scene", choices=study.SCENES)
    p.add_argument("--generate", nargs=2, type=Path)
    p.add_argument("--verify", type=Path)
    a = p.parse_args()
    if a.generate:
        work, out = a.generate
        require(
            not out.exists() and not out.resolve().is_relative_to(ROOT),
            "new destination",
        )
        files = render(a.scene, *raw(work, a.scene))
        for n, b in files.items():
            write(out / n, b)
        result = json.loads(files["summary.json"])
    else:
        result = verify(a.scene, a.verify)
    print(result["scene"], result["runs"], result["grid"])
