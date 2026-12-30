"""F1 to the first character crossing. No award for crossing or reaching a living dragon."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from . import corridor_audit as audit
from . import corridor_trials as study
from . import draw_report as archive
from . import grid_policy as grid
from .aftermath_trials import load
from .field_profiles import require
from .frontier_crown import validate
from .live_pilot import HERE, ROOT, sha, write
from .receipt_report import csv
from .validation import digest, encode, verify_bundle

PUBLIC = study.receipt.parent.original.PUBLIC / "corridor-20261215"


def raw(root):
    home = root / "trials"
    seals = json.loads((home / "complete.json").read_bytes())
    plan = study.label(False)
    require(
        digest(plan) == seals["label"]
        and (home / "plan.json").read_bytes() == encode(plan)
        and all((home / n).read_bytes() == b for n, b in study.scripts().items()),
        "wrong setup",
    )
    versions = json.loads((home / "actors.json").read_bytes())
    for *_, v in versions:
        verify_bundle(root / "bases/icecrown_finish" / v, v)
    rows = []
    for q, pin in zip(study.schedule(), seals["records"], strict=True):
        x = load(home / (digest(q) + ".json.gz"))
        require(digest(x) == pin, "changed episode")
        rows.append(x)
    return versions, {}, rows


def labels(q):
    return (
        q["seed"],
        q["control"],
        q["activation"],
        q["plan"],
        q["sprint"],
        q["approach"],
    )


def record(q, r, exposure):
    def events(k):
        return [e for e in r["events"] if e["kind"] == k]

    alarm = events("alarm")
    reason = events("terminal")
    status = reason[-1]["reason"] if reason else "observation"
    first = r["edges"][-1] if status == "arrival" else None
    sister = next((at for at, k in r["edges"] if k == audit.S), None)
    entrant = None if not first else first[1]
    if entrant == "Cleric" and q["control"]:
        entrant = "Ref"
    return {
        "grid": q["mode"],
        "seed": q["seed"],
        "seat": "Ref" if q["control"] else "Cleric",
        "activation": q["activation"],
        "plan": q["plan"],
        "sprint": int(q["sprint"]),
        "approach": q["approach"],
        "status": status,
        "time": r["now"],
        "entrant": entrant,
        "sister": sister,
        "alarm": alarm[0]["at"] if alarm else None,
        "reached": int(bool(first)),
        "lead": first[0] - sister if first and sister is not None else None,
        "atDoor": r["dragon"]["hp"] if first else None,
        "living": int(bool(first and r["dragon"]["alive"])),
        "exposed": int(exposure),
        "wizard9": r["end"][0][7][8],
        "priest9": None if q["control"] else r["end"][1][7][8],
        "slots": sum(t[5] > 0 for t in r["paid"]),
        "dead": sum(p[3] for p in r["end"]),
        "awake": sum(p[2] > 0 for p in r["end"]),
        "area": sum(len(e["targets"]) for e in events("area")),
        "dashes": len(events("cunning-dash")),
        "paid9": int(any(t[3] == "Wizard" and t[5] == 9 for t in r["paid"])),
    }


def match(pack):
    for (seed, ref, clock, plan, sprint, aim), r in pack.items():
        if aim != "group" or clock != "threshold":
            continue
        for mode in ("arrival", "room"):
            other = pack[seed, ref, mode, plan, sprint, aim]
            # No role may react before the team can observe the room. No
            # refill, healing or new movement follows from this experiment.
            require(
                all(
                    r[k] == other[k]
                    for k in (
                        "begin",
                        "end",
                        "paid",
                        "edges",
                        "gap",
                        "loc",
                        "initial",
                        "now",
                        "moves",
                    )
                ),
                "F2 changed a prior route",
            )

            def before(x):
                trace = x["events"]
                n = next(
                    (j for j, e in enumerate(trace) if e["kind"] == "pursuit-crossing"),
                    len(trace),
                )
                return trace[:n]

            require(before(other) == before(r), "premature change")
        if sprint:
            peer = pack[seed, ref, clock, plan, False, aim]
            j = next(
                (i for i, e in enumerate(r["events"]) if e["kind"] == "cunning-dash"),
                None,
            )
            require(
                r["events"][:j] == peer["events"][:j] and r["begin"] == peer["begin"],
                "anticipating Dash",
            )


def same_opening(detail):
    # These are selected diagnostics. Keep all 64 in the public table,
    # including the exact reason a paired comparison cannot be made.
    select = {
        (v["grid"], v["seed"], v["seat"], v["activation"]): v
        for v in detail
        if v["approach"] == "group" and v["plan"] == "save" and v["sprint"]
    }
    rows = []
    summary = defaultdict(Counter)
    for (mode, seed, seat, clock), v in sorted(select.items()):
        if seat != "Cleric":
            continue
        ref = select[mode, seed, "Ref", clock]
        both = bool(v["reached"] and ref["reached"])
        clear = both and not (v["exposed"] or ref["exposed"])
        rows.append(
            {
                "grid": mode,
                "seed": seed,
                "activation": clock,
                "party": v["status"],
                "replacement": ref["status"],
                "firstHP": v["atDoor"],
                "secondHP": ref["atDoor"],
                "both": int(both),
                "outsideReach": int(clear),
            }
        )
        for limit, counted in (("both", both), ("outsideReach", clear)):
            summary[mode, clock, limit].update(
                openings=1,
                compared=int(counted),
                party=int(counted) * v["living"],
                replacement=int(counted) * ref["living"],
                difference=int(counted) * (v["living"] - ref["living"]),
            )
    require(all(g["openings"] == 64 for g in summary.values()), "selective comparison")
    return {
        "opening.csv": csv(rows),
        "entry.csv": csv(
            [
                dict(grid=m, activation=a, subset=k, **g)
                for (m, a, k), g in sorted(summary.items())
            ]
        ),
    }


def render(versions, hist, rows):
    batches = {m: {} for m in grid.MODES}
    refs = {tuple(k): v for *k, v in versions}
    require(not hist and len(versions) == len(refs) == 4, "missing build")
    for q, x in zip(study.schedule(), rows, strict=True):
        validate(q, x, refs[study.key(q)])
        group = batches[q["mode"]]
        require(labels(q) not in group, "duplicate")
        group[labels(q)] = {**x["observation"], "request": q}
    flags = {}

    def check(m, k, r):
        flags[m, k] = audit.audit(m, k, r)

    decision = grid.choose(batches, check)
    groups = defaultdict(Counter)
    differences = defaultdict(Counter)
    detail = []
    for m, g in batches.items():
        if m in decision["quarantined"]:
            continue
        match(g)
        by = {}
        for k, r in g.items():
            v = record(r["request"], r, flags[m, k])
            detail.append(v)
            by[k] = v
            group = tuple(
                v[h]
                for h in ("grid", "seat", "activation", "plan", "sprint", "approach")
            )
            groups[group].update(
                n=1,
                reached=v["reached"],
                living=v["living"],
                alarm=v["alarm"] is not None,
                unresolvedCorpse=v["status"] == "corpse",
                outOfTime=v["status"] == "observation",
                partyLost=v["status"] == "no-actor",
                exposed=v["exposed"],
                noExposureReached=(1 - v["exposed"]) * v["reached"],
                noExposureLiving=(1 - v["exposed"]) * v["living"],
                ninthSpent=v["paid9"],
                slots=v["slots"],
                deaths=v["dead"],
                sprintPaid=v["dashes"],
            )
        for (seed, ref, clock, plan, sprint, aim), base in by.items():
            if aim != "group" or not sprint or plan != "save" or clock != "threshold":
                continue
            cases = {
                "waitLiches": by[seed, ref, "arrival", plan, sprint, aim],
                "waitRoom": by[seed, ref, "room", plan, sprint, aim],
                "noBonus": by[seed, ref, clock, plan, False, aim],
                "spend": by[seed, ref, clock, "available", sprint, aim],
                "first": by[seed, ref, clock, plan, sprint, "first"],
                "detour": by[seed, ref, clock, plan, sprint, "around"],
            }
            for name, row in cases.items():
                both = row["reached"] and base["reached"]
                clean = both and not (row["exposed"] or base["exposed"])
                differences[m, base["seat"], name].update(
                    n=1,
                    both=both,
                    clean=clean,
                    earlier=both and base["time"] < row["time"],
                    later=both and base["time"] > row["time"],
                    onlyBase=both and base["living"] > row["living"],
                    onlyVariant=both and base["living"] < row["living"],
                    cleanOnlyBase=clean and base["living"] > row["living"],
                    cleanOnlyVariant=clean and base["living"] < row["living"],
                    baseReachedAlone=base["reached"] > row["reached"],
                    variantReachedAlone=base["reached"] < row["reached"],
                )
    totals = [
        dict(
            grid=m,
            seat=seat,
            activation=clock,
            plan=plan,
            sprint=run,
            approach=aim,
            **v
        )
        for (m, seat, clock, plan, run, aim), v in sorted(groups.items())
    ]
    changes = [
        dict(grid=m, seat=seat, change=change, **v)
        for (m, seat, change), v in sorted(differences.items())
    ]
    data = {
        **archive.pack("4A", versions, hist, rows),
        **same_opening(detail),
        "cases.csv": csv(detail),
        "groups.csv": csv(totals),
        "paired.csv": csv(changes),
        "plan.json": encode(study.label(False)),
    }
    result = {
        "rankEligible": False,
        "runs": len(rows),
        "grid": decision,
        "files": {n: sha(b) for n, b in data.items()},
        "checks": {
            n: sha((HERE / n).read_bytes())
            for n in ("corridor_audit.py", "corridor_report.py")
        },
    }
    data["summary.json"] = encode(result)
    return data


def verify(path=PUBLIC):
    data = render(*archive.restore(path, "4A"))
    require(
        set(data) == {p.name for p in path.iterdir()}
        and all((path / k).read_bytes() == v for k, v in data.items()),
        "approach changed",
    )
    return json.loads(data["summary.json"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--generate", nargs=2, type=Path)
    a = p.parse_args()
    if a.generate:
        work, out = a.generate
        require(
            not out.exists() and not out.resolve().is_relative_to(ROOT),
            "external empty output required",
        )
        data = render(*raw(work))
        for k, b in data.items():
            write(out / k, b)
        result = json.loads(data["summary.json"])
    else:
        result = verify()
    print(result["runs"], result["grid"])
