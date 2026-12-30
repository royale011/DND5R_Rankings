"""Read three independent postcombat conditions from the same expenditure checkpoint."""

import json
import sys
from collections import Counter
from fractions import Fraction as F
from pathlib import Path

from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode

if __package__:
    from . import lily_relief as comparison
else:
    import lily_relief as comparison

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/lily-warning-20261227"
REF = comparison.REF
PAIRS = (
    ("after", "normal"),
    ("normal", "hold"),
    ("kitchen", "sentry"),
    ("hold", "holdEarly"),
)
READ = ("strict", "watch", "clear")
KEYS = ("equal", "lost")


def verify_counts(q):
    e = q["entered"]
    require(
        all(type(x) is int and x >= 0 for x in q.values())
        and q["escapedClear"] == q["escape"]
        and q["clear"] == q["local"] == q["escapedClear"] + q["safe"] <= e
        and q["safeFour"] <= q["clearFour"] <= q["clear"]
        and q["clearTries"] >= q["effort"]
        and q["holdWait"] <= 14400 * q["escapedClear"],
        "invented withdrawal",
    )
    for p in KEYS:
        v, c = q["strict" + p.title()], q["clear" + p.title()]
        # No diagnosis gives the original instant safety. Finishing under
        # protection can change the care plan and die order, so don't impose
        # monotonicity across two different courses of action.
        require(
            48 * q["safeFour"] <= v <= q[p] <= v + 12 * q["open"]
            and 48 * q["clearFour"] <= c <= 48 * q["clear"] + 9 * (e - q["local"]),
            "no evidence for payment",
        )
    require(
        q["strictEqual"] <= q["strictLost"] and q["clearEqual"] <= q["clearLost"],
        "person order",
    )


def panels(work):
    rows = data(comparison.PUBLIC / "panel.csv.gz")
    old = {
        (z["mode"], z["identity"], z["variant"], int(z["wave"]), z["tactic"]): z
        for z in rows
    }
    scene = comparison.scene
    ids = scene.sim.contact.previous.seats()
    roster = data(comparison.prior.previous.study.former.old.PUBLIC / "choices.csv")
    people = {
        (roster[i]["identity"], roster[i]["variant"]): roster[i]["role"] for i in ids
    }
    table = []
    shift = []
    logs = data(comparison.PUBLIC / "history.csv")
    require(len(logs) == 2333, "missing earlier work")
    for mode in comparison.policy.MODES:
        cases = {}
        for (i, w), item in comparison.prior.read_trials(
            work / mode, ids, scene.FOLLOW
        ).items():
            t = roster[i]
            actor = t["identity"], t["variant"]
            require(item["id"] == [*actor, t["role"]], "changed lineup")
            for tactic, row in item["totals"].items():
                orig = old[mode, *actor, w, tactic]
                keys = (*comparison.prior.FIELDS, *scene.EXTRA)
                require(
                    set(row) == set(keys) | set(scene.ADDONS)
                    and all(row[q] == int(orig[q]) for q in keys),
                    "different original handoff",
                )
                verify_counts(row)
                cases[*actor, w, tactic] = row
                cases.setdefault((*actor, 0, tactic), Counter()).update(row)
        for (n, v, w, k), q in sorted(cases.items()):
            ref = cases[*REF, w, k]
            item = dict(
                mode=mode,
                identity=n,
                variant=v,
                wave=w,
                strategy=k,
                **q,
                rankEligible=False,
            )
            for p in KEYS:
                for method in READ:
                    name = p if method == "watch" else method + p.title()
                    item[name + "Diff"] = F(q[name] - ref[name], 48 * q["n"])
            table.append(item)
        for p in KEYS:
            for l, r in PAIRS:
                for method in READ:
                    scope = f"5/post/{mode}/{l}/{r}/{method}/{p}"
                    field = p if method == "watch" else method + p.title()
                    labels = Counter()
                    for hero, role in people.items():
                        if hero == REF:
                            continue
                        group = [cases[*t, 0, k] for t in (hero, REF) for k in (l, r)]
                        totals = [F(z[field], 48 * z["n"]) for z in group]
                        v = comparison.ledger.flow(
                            scope, *hero, role, p, "Ref", totals, lambda z: (z, z)
                        )
                        v["crossed"] = (totals[0] - totals[2]) * (
                            totals[1] - totals[3]
                        ) < 0
                        for key in (
                            "dead",
                            "escape",
                            "fallen",
                            "clearTries",
                            "clearFour",
                        ):
                            v[key + "Shift"] = group[1][key] - group[0][key]
                            v[key + "RefShift"] = group[3][key] - group[2][key]
                        labels[v["known"]] += 1
                        shift.append(v)
                    logs.append(
                        dict(
                            scope=scope,
                            n=29,
                            **{k: labels[k] for k in comparison.ledger.LABELS},
                        )
                    )
    return {"handoffs": table, "effects": shift, "history": logs}


SIZES = {"handoffs.csv.gz": 1080, "effects.csv.gz": 1392, "history.csv": 2381}


def metadata():
    comparison.verify()
    return {
        "rankEligible": False,
        "prior": sha((comparison.PUBLIC / "evidence.json").read_bytes()),
        "code": sha(Path(__file__).read_bytes()),
    }


def save_all(work, out):
    require(
        not out.exists()
        and all(not p.resolve().is_relative_to(ROOT.resolve()) for p in (work, out)),
        "external paths",
    )
    groups = panels(work)
    meta = metadata()
    out.mkdir()
    meta["tables"] = [
        save(out, k, v, compress=k != "history") for k, v in groups.items()
    ]
    require({k: n for k, n, h in meta["tables"]} == SIZES, "not paired")
    (out / "evidence.json").write_bytes(encode(meta))
    print(SIZES)


def verify():
    meta = json.loads((PUBLIC / "evidence.json").read_bytes())
    tables = meta.pop("tables")
    require(
        meta == metadata()
        and len(tables) == 3
        and {k: n for k, n, h in tables} == SIZES,
        "wrong handoff",
    )
    for f, n, h in tables:
        require(
            len(data(PUBLIC / f)) == n and sha((PUBLIC / f).read_bytes()) == h,
            "changed handoff",
        )


if __name__ == "__main__":
    if len(sys.argv) == 1:
        verify()
    else:
        people, volume, doses, work, out = map(Path, sys.argv[1:6])
        comparison.scene.run(
            people, volume, doses, work, int(sys.argv[6]), confirmation=True
        )
        save_all(work, out)
