"""A conditional opportunity study. Never choose a policy from the score of a run."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from . import grid_policy as grid
from . import perch_report as parent
from . import vigil_audit as audit
from . import vigil_ledger as ledger
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .receipt_report import csv
from .validation import digest, encode

PUBLIC = ledger.PUBLIC


def parse(path):
    return (
        json.loads((path / "inputs.json").read_bytes()),
        {
            name: list(
                map(json.loads, (path / (name + ".jsonl")).read_bytes().splitlines())
            )
            for name in ledger.PHASES
        },
        list(map(json.loads, (path / "pool.jsonl").read_bytes().splitlines())),
    )


def measure(m, key, request, run):
    phase, ref, arm, choice, seed = key
    first = run["first"]["after"]
    z = run["after"]
    d = z["defender"]
    team = z["end"]["people"]
    stage = z["stage"]
    paid = z["debits"]
    home = sum(v[1] in audit.HOME and not v[3] for v in team)
    dead = sum(v[3] for v in team)
    held = bool(d["owner"])
    policy = request["world"]["situation"]["vigil"]
    e = z["events"]
    tape = z["tape"]
    fast = phase in audit.RUSH

    def spent(k):
        return sum(
            sum(before) - sum(after) for who, _, _, _, before, after in paid if who == k
        ) + sum(who == k for _, who, _ in z["shields"])

    trips = [v for v in z["entries"] if v[2] == "journey"]
    stats = {
        "cases": 1,
        "itemEvidence": int(any(a["kind"] == "gem" for a in d["seen"])),
        "secured": int(held),
        "noLocation": int(stage == "no-location"),
        "entered": int(bool(z["departed"])),
        "pickedUp": int(any(x["op"] == "lift" for x in e)),
        "lostGem": int(any(x[2] == "dropped" and audit.D in x[5] for x in tape)),
        "installed": int(stage == "installed"),
        "backEmpty": int(stage == "empty"),
        "stranded": int(stage == "stranded"),
        "wReturn": int(bool(z["back"]) and z["back"]["who"] == audit.W),
        "healed": int(any(x["op"] == "healing" for x in e)),
        "shields": len(z["shields"]),
        "opportunity": sum(v[2] == "attack" and v[5] == "opportunity" for v in tape),
        "bardSpent": spent(audit.B),
        "seatSpent": spent(audit.W),
        "safe": home,
        "dead": dead,
        "leftAlive": len(team) - home - dead,
        "allSafe": int(home == len(team)),
        "returnedFirst": int(fast and z["sequence"]["first"]),
        "piratesDispersed": int(audit.BOSS in z["defeated"]),
    }
    detail = {
        "grid": m,
        "phase": phase,
        "arm": arm,
        "choice": choice,
        "seat": "substitute" if ref else "wizard",
        "seed": seed,
        "defence": policy,
        "cues": "|".join(x["event"] for x in d["seen"]),
        "purpose": d["plan"]["purpose"],
        "goal": d["plan"]["goal"],
        "actual": d["truth"],
        "firstExit": first["end"]["at"],
        "firstDefenderTurn": d["turns"][0]["at"] if d["turns"] else None,
        "reentry": (z["departed"] or {}).get("at"),
        "back": (z["back"] or {}).get("at"),
        "leaveCove": trips[0][4] if trips else None,
        "end": z["end"]["at"],
        "stage": stage,
        "prefix": digest(first),
        "result": digest(z),
        # Mask only the observation list. All remaining state, including the
        # physical detection record and exact decisions, must still match.
        "exceptCues": (
            digest({**z, "defender": {**d, "seen": None}})
            if phase in ("main", "notices") and choice == "oracle"
            else None
        ),
        "proof": digest(run),
        **stats,
    }
    return detail, stats


def comparisons(data):
    pairs = []
    masked = []
    rush = []
    controls = []
    net = defaultdict(Counter)
    for (m, phase, side, arm, policy, seed), v in data.items():

        def other(group, seat, plan, m=m, arm=arm, seed=seed):
            return data[m, group, seat, arm, plan, seed]

        if phase == "main":
            require(
                v["prefix"] == other("main", None, "secure")["prefix"],
                "first attempt varied with the enemy response",
            )
            if policy == "suspect":
                require(
                    v["result"] == other("main", None, "oracle")["result"],
                    "guess no longer matches the oracle on unmasked cases",
                )
            continue
        if phase == "notices" and policy == "secure":
            a = other("main", None, "secure")
            b = other(phase, None, "oracle")
            require(
                a["prefix"] == v["prefix"] == b["prefix"]
                and b["exceptCues"] == other("main", None, "oracle")["exceptCues"],
                "the mask changed the world",
            )
            masked.append(
                {
                    "grid": m,
                    "arm": arm,
                    "seed": seed,
                    "seen": a["cues"],
                    "masked": v["cues"],
                    "lastKnown": v["goal"],
                    "actual": v["actual"],
                    "observed": a["stage"],
                    "missed": v["stage"],
                    "oracle": b["stage"],
                    "record": v["proof"],
                }
            )
        if phase == "hands":
            a = other("quick", None, policy)
            require(
                a["returnedFirst"] == v["returnedFirst"]
                and a["reentry"] == v["reentry"]
                and a["secured"] == v["secured"],
                "storage gave extra time",
            )
            rush.append(
                {
                    "grid": m,
                    "arm": arm,
                    "seed": seed,
                    "first": a["returnedFirst"],
                    "opportunity": a["opportunity"],
                    "pickedUp": a["pickedUp"],
                    "initial": a["stage"],
                    "initialDead": a["dead"],
                    "stored": v["stage"],
                    "storedDead": v["dead"],
                    "shields": v["shields"],
                    "initialProof": a["proof"],
                    "storedProof": v["proof"],
                }
            )
        if side is not False:
            continue
        a = v
        b = other(phase, True, policy)
        if phase in ("shared", "healed"):
            for ref in (False, True):
                require(
                    other(phase, ref, policy)["prefix"]
                    == other("shared", ref, "pair")["prefix"],
                    "treatment contaminated first trip",
                )
            if policy == "alone":
                require(
                    all(
                        a[k] == b[k]
                        for k in (
                            "stage",
                            "safe",
                            "dead",
                            "leftAlive",
                            "pickedUp",
                            "bardSpent",
                        )
                    ),
                    "solo difference",
                )
        if phase == "contrast":
            require(
                policy == ("watch" if a["itemEvidence"] else "suspect"),
                "control assigned after the outcome",
            )
            x, y = (other("healed", seat, "pair") for seat in (False, True))
            for baseline, control in ((x, a), (y, b)):
                require(
                    all(
                        baseline[k] == control[k]
                        for k in ("prefix", "entered", "reentry", "cues", "healed")
                    ),
                    "different players or preparation",
                )
            controls.append(
                {
                    "grid": m,
                    "arm": arm,
                    "seed": seed,
                    "comparison": policy,
                    "observedW": x["installed"],
                    "observedRef": y["installed"],
                    "observedDelta": x["installed"] - y["installed"],
                    "controlW": a["installed"],
                    "controlRef": b["installed"],
                    "controlDelta": a["installed"] - b["installed"],
                }
            )
        line = {
            "cases": 1,
            "entered": a["entered"],
            "wizard": a["installed"],
            "substitute": b["installed"],
            "installedDelta": a["installed"] - b["installed"],
            "onlyWizard": int(a["installed"] > b["installed"]),
            "onlySubstitute": int(b["installed"] > a["installed"]),
            "wizardSafe": a["safe"],
            "substituteSafe": b["safe"],
            "safeDelta": a["safe"] - b["safe"],
            "wizardDead": a["dead"],
            "substituteDead": b["dead"],
            "wizardOpen": a["leftAlive"],
            "substituteOpen": b["leftAlive"],
        }
        require(
            a["entered"] == b["entered"] and a["itemEvidence"] == b["itemEvidence"],
            "unmatched information",
        )
        pairs.append(
            {
                "grid": m,
                "phase": phase,
                "arm": arm,
                "choice": policy,
                "seed": seed,
                **line,
                "wizardProof": a["proof"],
                "substituteProof": b["proof"],
            }
        )
        net[m, phase, arm, policy].update(line)
    return {
        "paired.csv": csv(pairs),
        "net.csv": csv(
            [
                {"grid": m, "phase": phase, "arm": arm, "choice": policy, **line}
                for (m, phase, arm, policy), line in net.items()
            ]
        ),
        "pressure.csv": csv(controls),
        "masked.csv": csv(masked),
        "quick.csv": csv(rush),
    }


def render(meta, series, pool):
    groups = {m: {} for m in grid.MODES}
    for m, key, q, r in ledger.unpack(meta, series, pool):
        require(key not in groups[m], "duplicate case")
        groups[m][key] = (q, r)
    keys = set().union(*groups.values())

    def review(m, key, pair):
        if pair:
            audit.check(m, key, *pair)

    decision = grid.choose(
        {m: {k: g.get(k) for k in sorted(keys, key=str)} for m, g in groups.items()},
        review,
    )
    data = {}
    scores = defaultdict(Counter)
    totals = defaultdict(Counter)
    seeds = defaultdict(set)
    for m, group in groups.items():
        if m in decision["quarantined"]:
            continue
        for key, (q, r) in group.items():
            phase, _ref, arm, policy, seed = key
            v, stats = measure(m, key, q, r)
            data[m, *key] = v
            seat = v["seat"]
            scores[m, phase, arm, policy, seat].update(stats)
            totals[m, phase, policy, seat].update(stats)
            seeds[m, phase, policy, seat].add(seed)
    files = {
        "inputs.json": encode(meta),
        "cases.csv": csv(list(data.values())),
        "summary.csv": csv(
            [
                {
                    "grid": m,
                    "phase": phase,
                    "arm": arm,
                    "choice": policy,
                    "seat": seat,
                    **s,
                }
                for (m, phase, arm, policy, seat), s in scores.items()
            ]
        ),
        "totals.csv": csv(
            [
                {
                    "grid": m,
                    "phase": phase,
                    "choice": policy,
                    "seat": seat,
                    "seeds": len(seeds[m, phase, policy, seat]),
                    **s,
                }
                for (m, phase, policy, seat), s in totals.items()
            ]
        ),
        **comparisons(data),
        **{
            k + ".jsonl": b"".join(encode(v) + b"\n" for v in lines)
            for k, lines in {**series, "pool": pool}.items()
        },
    }
    files["summary.json"] = encode(
        {
            "rankEligible": False,
            "scope": "B13-one-return-conditional",
            "grid": decision,
            "records": len(data),
            "distinctSeeds": len({x["seed"] for x in data.values()}),
            "batches": {k: len(v) for k, v in series.items()},
            "rules": parent.sources(),
            "checks": {
                k: sha((HERE / k).read_bytes())
                for k in (
                    "grid_policy.py",
                    "grid_audit.py",
                    "perch_window.py",
                    "perch_audit.py",
                    "perch_report.py",
                    "contest_audit.py",
                    "vigil_ledger.py",
                    "vigil_audit.py",
                    "vigil_report.py",
                )
            },
            "files": {k: sha(v) for k, v in files.items()},
        }
    )
    return files


def verify(path=PUBLIC):
    files = render(*parse(path))
    require(
        set(files) == {p.name for p in path.iterdir()}
        and all((path / k).read_bytes() == v for k, v in files.items()),
        "different evidence",
    )
    return json.loads(files["summary.json"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--generate", type=Path, nargs=2)
    a = p.parse_args()
    if a.generate:
        base, path = a.generate
        require(
            not path.exists() and not path.resolve().is_relative_to(ROOT),
            "new external output",
        )
        files = render(*ledger.read(base))
        for k, v in files.items():
            write(path / k, v)
        result = json.loads(files["summary.json"])
    else:
        result = verify()
    print(result["grid"], result["batches"], result["records"])
