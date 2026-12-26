"""Identify the first different action, then compare a second response to visible casting."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from . import passage_evidence as store
from . import table_report as base
from . import table_reserve as run
from . import table_trials as trial
from .decision_trials import table
from .field_profiles import require
from .live_pilot import ROOT, sha, write
from .validation import digest, encode, verify_bundle

PUBLIC = ROOT / "docs/work-notes/adventure-policy-evidence/reaction-20261215"


def raw(work):
    root = work / "reserve"
    header = run.header()
    require(
        (root / "plan.json").read_bytes() == encode(header)
        and all(
            (root / n).read_bytes() == b for n, b in trial.edition.scripts().items()
        ),
        "changed orders",
    )
    versions = json.loads((root / "versions.json").read_bytes())
    for v in versions:
        verify_bundle(work / "bases/bases/workshop_exit" / v, v)
    proof = json.loads((root / "complete.json").read_bytes())
    require(proof["header"] == digest(header), "different study")
    for q, pin in zip(run.inputs(), proof["seals"], strict=True):
        x = trial.draws.old.load(root / (digest(q) + ".json.gz"))
        require(
            run.validate(x, q, versions[int(q["control"])]) == pin,
            "different opposition",
        )
        yield x


def observed(r):
    acted = {x[0]: x for x in r["reactions"]}
    records = []
    for e in r["events"]:
        if e["type"] != "reaction-kept":
            continue
        require(
            e["spell"] in acted
            and e["when"] in (e["round"], e["round"] - 1)
            and e["at"] == e["round"] * 6
            and e["room"] in ("13", "11c")
            and e["witness"] != e["id"]
            and acted[e["spell"]][3:] == [e["witness"], 6 * e["when"]],
            "unobserved caster",
        )
        records.append(e)
    return records


def fork(a, b):
    """No causal interpretation from a seed alone."""
    left, right = a["main"], b["main"]
    r, s = left["observation"], right["observation"]
    require(r["begin"] == s["begin"], "different opening")
    if r == s:
        return "same"
    u, v = r["orders"], s["orders"]
    i = next(
        (j for j in range(min(len(u), len(v))) if u[j] != v[j]), min(len(u), len(v))
    )
    require(
        0 < i < len(u)
        and u[i][3] == "withdraw-walk"
        and u[i - 1][3] == "dispel-pillar"
        and u[i][:2] == u[i - 1][:2],
        "unexpected first change",
    )
    (p,) = [x for x in left["points"] if x.get("post") and x["n"] == i - 1]
    require(
        any(
            x.get("post") == p["post"]
            and x.get("pre") == p.get("pre")
            and x["id"] == p["id"]
            and x["n"] == p["n"]
            for x in right["points"]
        ),
        "not the same resolved action",
    )
    if p["post"]["stopped"]:
        require(
            a["alternative"]["observation"] == s
            and b["alternative"]["observation"] == r,
            "post-success replay drift",
        )
        return "afterSuccess"
    require(p["t"] == 3, "unplanned departure")
    return "afterMiss"


def link(first, second):
    a, b = first["main"]["observation"], second["main"]["observation"]
    if a["objective"]["disabled"] or not b["objective"]["disabled"]:
        return False

    def stopped(r):
        return any(
            x[1:] == ["Dispel Magic", "countered", "warlock", 18]
            for x in r["reactions"]
        )

    chain = []
    for e in b["events"]:
        if e["at"] != 18:
            continue
        if e["type"] == "aid-lift" and e["id"] == "cleric" and e["target"] == "wizard":
            chain.append("carry")
        if (
            e["type"] == "opportunity-attack"
            and e["enemy"] == "Trobriand"
            and e["id"] == "cleric"
        ):
            chain.append("reaction")
        if e["type"] == "initiative-dice" and e["id"] == "warlock":
            chain.append("turn")
    work = any(
        x["actor"] == "warlock" and x["at"] == 18 and x["success"] for x in b["checks"]
    )
    return (
        stopped(a)
        and not stopped(b)
        and chain == ["carry", "reaction", "turn"]
        and work
    )


def selected(folder):
    for i in base.restore(folder):
        q = i["input"]
        if q["layout"] == "near" and q["cohort"].startswith("test"):
            yield q, [i["result"][trial.PLANS.index(n)] for n in run.PLANS]


def render(folder, items):
    archive = store.Writer()
    records = []
    editions = {}
    cases = [
        [
            "seat",
            "seed",
            "enemy",
            "firstChange",
            "plan",
            "kept",
            "evidence",
            "crew",
            "reactionChain",
            *base.TERMS,
        ]
    ]
    columns = (
        "runs",
        "scoreChanged",
        "stopDelta",
        "mageDelta",
        "crossedDelta",
        "accessDelta",
        "allSafeDelta",
        "paymentsDelta",
        "physicalDelta",
        "scoreDelta",
        "reactionChain",
    )
    groups = defaultdict(Counter)
    totals = defaultdict(Counter)
    for (q, before), row in zip(selected(folder), items, strict=True):
        team = "Ref" if q["control"] else "Cleric"
        version = editions.setdefault(team, row["edition"])
        records.append(run.validate(row, q, version))
        paths = []
        for x, y in zip(before, row["result"], strict=True):
            m, n = y["main"], y["alternative"]
            paths.append([archive.save(m), archive.save(n) if n else None])
            for choice in ("main", "alternative"):
                if x[choice] is None:
                    continue
                old = x[choice]["observation"]
                require(not observed(old), "unexpected reaction choice in control")
                if y[choice] is not None:
                    new = y[choice]["observation"]
                    observed(new)
            old = x["main"]["observation"]
            new = m["observation"]
            if not observed(new):
                require(
                    {**new, "tape": None} == {**old, "tape": None},
                    "outcome changed without intervention",
                )
        archive.index.append(encode([q, version, paths]))
        for mode, sample in [("spend", before), ("reserve", row["result"])]:
            why = fork(*sample)
            chain = link(*sample)
            values = []
            for plan, r in zip(run.PLANS, sample, strict=True):
                kept = len(observed(r["main"]["observation"]))
                score, code, proof, _ = base.assess(q, plan, **r)
                z = dict(zip(base.TERMS, score, strict=True))
                values.append(z)
                totals[mode, team, plan].update(z, runs=1, kept=kept)
                cases.append(
                    [
                        team,
                        q["seed"],
                        mode,
                        why,
                        plan,
                        kept,
                        proof,
                        code,
                        int(chain),
                        *score,
                    ]
                )
            a, b = values
            diff = [
                b[k] - a[k]
                for k in (
                    "workshop",
                    "mage",
                    "crossed",
                    "access",
                    "alive",
                    "payments",
                    "delivered",
                    "verified",
                )
            ]
            groups[mode, team, why].update(
                dict(
                    zip(
                        columns, [1, int(diff[-1] != 0), *diff, int(chain)], strict=True
                    )
                )
            )
            if why == "afterSuccess":
                require(not diff[-1], "same access changed the task score")
    require(
        len(records) == 512 and len(set(editions.values())) == 2, "missing comparison"
    )
    strata = [["enemy", "seat", "plan", "runs", "kept", *base.TERMS]]
    for k, z in sorted(totals.items()):
        strata.append(
            [
                *k,
                z["runs"],
                z["kept"],
                *[z[t] for t in base.TERMS[:-2]],
                *[z[t] / z["runs"] for t in base.TERMS[-2:]],
            ]
        )
    changes = [
        ["enemy", "seat", "firstChange", *columns],
        *[[*k, *[z[n] for n in columns]] for k, z in sorted(groups.items())],
    ]
    data = {
        **archive.files(),
        "cases.csv": table(cases),
        "groups.csv": table(strata),
        "changes.csv": table(changes),
        "plan.json": encode(run.header()),
    }
    data["summary.json"] = encode(
        {
            "rankEligible": False,
            "inputs": digest(records),
            "parent": sha((folder / "summary.json").read_bytes()),
            "code": sha(Path(__file__).read_bytes()),
            "files": {k: sha(b) for k, b in data.items()},
        }
    )
    return data


def verify(where=PUBLIC):
    files = render(base.PUBLIC, base.restore(where))
    require(
        set(files) == {p.name for p in where.iterdir()}
        and all((where / n).read_bytes() == b for n, b in files.items()),
        "reaction records differ",
    )
    return json.loads(files["summary.json"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--generate", nargs=3, type=Path)
    p.add_argument("--verify", type=Path, default=PUBLIC)
    a = p.parse_args()
    if a.generate:
        root, source, out = a.generate
        require(
            not out.exists() and not out.resolve().is_relative_to(ROOT),
            "new isolated report required",
        )
        files = render(source, raw(root))
        for n, b in files.items():
            write(out / n, b)
        print(files["changes.csv"].decode())
    else:
        print(verify(a.verify)["inputs"])
