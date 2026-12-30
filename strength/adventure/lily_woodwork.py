"""Check a noisy, covered approach against the same teams without weapon attacks."""

import json
import sys
from collections import Counter
from fractions import Fraction as F
from itertools import product
from pathlib import Path

from strength.adventure import benefit_review as ledger
from strength.adventure import grid_policy as grid
from strength.adventure import lily_breaks, lily_effects, lily_foresight
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode

if __package__:
    from . import lily_breach as trial
else:
    import lily_breach as trial

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/lily-wood-20261227"
COST = ("team", "team3")


def meta():
    lily_breaks.verify()
    arms, proof = trial.armory()
    return {
        "rankEligible": False,
        "prior": sha((lily_breaks.PUBLIC / "evidence.json").read_bytes()),
        "sources": proof,
        "kit": arms,
        "files": {
            p.name: sha(p.read_bytes())
            for p in (
                Path(__file__),
                Path(trial.__file__),
                HERE / "lily_breach.mjs",
                HERE / "refresh_window.mjs",
            )
        },
    }


def controls():
    original = {}
    for r in data(lily_effects.PUBLIC / "rescue.csv.gz"):
        if r["policy"] == "cooperate" and r["identity"] == "Ref":
            original["ref", r["mode"], int(r["batch"]), r["entry"]] = r
    for r in data(lily_foresight.PUBLIC / "readings.csv.gz"):
        for key, (name, _, power) in trial.STYLES.items():
            if name == r["identity"] and power == r["use"]:
                original[key, r["mode"], int(r["wave"]), r["entry"]] = r
    for r in data(lily_breaks.PUBLIC / "openings.csv"):
        if r["profile"] in ("hunt", "middle"):
            original[r["profile"], r["mode"], int(r["batch"]), r["entry"]] = r
    return original


def validate(v, base, k, e):
    require(
        v["n"] == 4576 and all(type(x) is int and x >= 0 for x in v.values()),
        "unexpected count",
    )
    require(
        v["n"] == v["quiet"] + v["diversion"]
        and v["hacking"] <= v["diversion"]
        and v["n"]
        >= v["reached"]
        >= v["entered"]
        >= v["full"]
        >= v["freed"]
        >= v["brokenFreed"],
        "entry",
    )
    require(
        0 <= v["brokenShare"] <= min(v["equal"], 48 * v["broke"])
        and v["broke"] <= min(v["entered"], v["hacking"])
        and v["hacking"] <= v["blows"]
        and v["damaged"] <= 18 * v["hacking"]
        and v["damaged"] >= 18 * v["broke"],
        "door",
    )
    require(
        v["critical"] <= v["hits"] <= v["blows"]
        and v["substituted"] <= v["blows"]
        and v["replaced"]
        == sum(v[t] for t in ("conversation", "tower", "paint", "claw", "substituted")),
        "invalid attack",
    )
    require(
        v["reached"] * 6 <= v["cost"] <= v["reached"] * (6 if e == "team" else 18)
        and v["cost"] % 6 == 0,
        "time",
    )
    require(
        all(
            v[x] == base[x]
            for x in (
                "n",
                "diversion",
                "quiet",
                "waited",
                "reached",
                "help",
                "prior",
                "knows",
                "conversation",
            )
        ),
        "changed earlier knowledge",
    )
    if k in ("checks", "alone", "pair"):
        require(
            not v["swapped"]
            and (not v["hacking"] if k == "checks" else v["hacking"] == v["diversion"]),
            "attack when quiet",
        )
    else:
        require(v["hacking"] == v["swapped"], "attacked too soon")
        if e == "team":
            require(v == base, "no extra round")
    require(
        v["changed"] == v["more"] + v["less"] <= v["hacking"]
        and v["entered"] == base["entered"] + v["earlier"] - v["later"],
        "unmatched",
    )


def values(work):
    records = {}
    checks = controls()
    for f in sorted(work.glob("*.part")):
        for b in json.loads(f.read_bytes()):
            for e, items in b["totals"].items():
                for k, v in items.items():
                    who, m, w = b["holder"], b["mode"], b["wave"]
                    check = items["checks"]
                    validate(v, check, k, e)
                    tag = who, m, w, e, k
                    require(tag not in records, "duplicate")
                    records[tag] = v
                    if k == "checks":
                        original = checks[who, m, w, e]
                        fields = [
                            "n",
                            "entered",
                            "dead",
                            "equal",
                            "lost",
                            "freed",
                            "first",
                        ]
                        if who != "ref":
                            fields += [
                                "help",
                                "full",
                                "down",
                                "claw",
                                "replaced",
                                "hurt",
                                "knows",
                            ]
                        require(
                            all(v[x] == int(original[x]) for x in fields),
                            "different baseline " + str(tag),
                        )
    require(
        set(records)
        == set(product(trial.STYLES, grid.MODES, (1, 2), COST, trial.PLANS)),
        "missing conditions",
    )
    for who, m, e, k in product(trial.STYLES, grid.MODES, COST, trial.PLANS):
        combined = Counter(records[who, m, 1, e, k])
        combined.update(records[who, m, 2, e, k])
        records[who, m, 0, e, k] = combined
    return records


def tables(work):
    z = values(work)
    history = data(lily_breaks.PUBLIC / "history.csv")
    require(len(history) == 2773, "lost comparisons")
    results = []
    effects = []
    for (who, m, w, e, k), v in sorted(z.items()):
        ref = z["ref", m, w, e, k]
        n = 48 * v["n"]
        score = v["equal"]
        gap = F(score - ref["equal"], n)
        start = z[who, m, w, e, "checks"]
        rec = dict(
            style=who,
            identity=trial.STYLES[who][0],
            mode=m,
            batch=w,
            entry=e,
            plan=k,
            **v,
        )
        rec.update(
            equalNet=gap,
            ownChange=F(score - start["equal"], n),
            withoutNewOwnReceipts=gap - F(v["brokenShare"], n),
            withoutNewRefReceipts=gap + F(ref["brokenShare"], n),
            rankEligible=False,
        )
        results.append(rec)
    for m, e, k in product(grid.MODES, COST, trial.PLANS[1:]):
        tag = f"5/weapons/{m}/{e}/checks/{k}"
        count = Counter()
        for who in trial.STYLES:
            if who == "ref":
                continue
            pair = [z[c, m, 0, e, s] for c in (who, "ref") for s in ("checks", k)]
            parts = [F(v["equal"], 48 * v["n"]) for v in pair]
            line = ledger.flow(
                tag,
                trial.STYLES[who][0],
                who,
                "subclass",
                "equal",
                "Ref",
                parts,
                lambda v: (v, v),
            )
            for f in ("entered", "freed", "dead", "down", "cost", "waited"):
                line[f + "Shift"] = pair[1][f] - pair[0][f]
                line[f + "RefShift"] = pair[3][f] - pair[2][f]
            count[line["known"]] += 1
            effects.append(line)
        history.append(
            dict(
                scope=tag, n=sum(count.values()), **{x: count[x] for x in ledger.LABELS}
            )
        )
    return {"doors": results, "effects": effects, "history": history}


def build(work, out):
    require(
        not out.exists()
        and not any(t.resolve().is_relative_to(ROOT.resolve()) for t in (work, out)),
        "new external paths",
    )
    groups = tables(work)
    proof = meta()
    out.mkdir()
    proof["tables"] = [
        save(out, k, t, compress=k == "doors") for k, t in groups.items()
    ]
    (out / "evidence.json").write_bytes(encode(proof))
    print([len(x) for x in groups.values()])


def verify():
    proof = json.loads((PUBLIC / "evidence.json").read_bytes())
    tables = proof.pop("tables")
    require(
        proof == meta()
        and [(p, n) for p, n, h in tables]
        == [("doors.csv.gz", 588), ("effects.csv", 144), ("history.csv", 2797)],
        "unverified records",
    )
    for p, n, h in tables:
        require(
            len(data(PUBLIC / p)) == n and sha((PUBLIC / p).read_bytes()) == h,
            "changed data",
        )


if __name__ == "__main__":
    if len(sys.argv) == 1:
        verify()
    else:
        people, volume, doses, work, out = map(Path, sys.argv[1:6])
        trial.run(people, volume, doses, work, int(sys.argv[6]))
        build(work, out)
