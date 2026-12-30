"""One fixed strategy per opening. Report interception and delivery separately."""

import argparse
import csv as reader
import itertools
import json
from collections import Counter, defaultdict
from pathlib import Path

from . import grid_policy as grid
from . import lookout_ledger as ledger
from . import lookout_outcome as replay
from . import lookout_relief as relief
from . import lookout_sources as sources
from . import wing_report as previous
from . import wing_staff as people
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .receipt_report import csv
from .validation import digest, encode

PUBLIC = ledger.PUBLIC
PRIOR = ledger.watch.PRIOR
CONDITIONS = ledger.watch.CONDITIONS
ARMS = [
    ("Ref", "owl"),
    ("Wizard", "owl"),
    ("Druid", "survey"),
    ("Druid", "quiet"),
    (people.MOON, "survey"),
    (people.MOON, "quiet"),
    (people.AU, "survey"),
]


def ancestor(name):
    path = PRIOR / (name + ".csv")
    meta = json.loads((PRIOR / "summary.json").read_bytes())
    require(sha(path.read_bytes()) == meta["files"][path.name], "changed baseline")
    with path.open(encoding="utf-8-sig") as source:
        return list(reader.DictReader(source))


def check(m, seed, batch):
    opening = {}
    familiar = {}
    blocked = {}
    for study, job, out in batch:
        role, plan, mode, q = job
        settings = q["world"]["situation"]["lookout"]
        bard = "source" in out
        parent = out["source"] if bard else out
        f = parent["probe"] if bard else parent["route"]
        require(
            seed == parent["seed"] == q["world"]["seed"]
            and settings == {**ledger.watch.NORMAL, **CONDITIONS[mode]},
            "wrong treatment",
        )
        before = parent["first"]
        first = {**before, "initial": {**before["initial"], "prior": None}}
        if study == "watch" and ledger.reach.blocked(job, f):
            blocked[role, plan, mode] = (job, f)
        if study == "reach":
            old_job, old = blocked.pop((role, plan, mode))
            require(
                job == old_job
                and old["legs"][: len(f["legs"])] == f["legs"]
                and old["hides"] == f["hides"]
                and not ledger.reach.blocked(job, f),
                "different history before a blocked move",
            )
        require(
            not first["rankEligible"]
            and not first["faults"]
            and first == opening.setdefault(role, first),
            "lost opening or duplicate scouting",
        )
        if study == "holdout" and not f:
            require(
                first["stop"] != "returned"
                and not any(out.get(k) for k in ("escape", "visit", "care")),
                "lost holdout",
            )
            continue
        if bard:
            replay.companion(m, job, out)
        else:
            replay.review(m, job, out, study in ("reach", "holdout"))
        if not f:
            continue
        scope = (role, plan)
        require(
            f["hides"][:1] == familiar.setdefault(scope, f["hides"][:1]),
            "new Hide roll",
        )
        turns = f["turns"]
        before = any(t[2] == 68 for t in turns)
        after = any(t[2] == 50 for t in turns)
        require(
            before == (bool(turns) and settings["inside"]), "missing approach decision"
        )
        if not bard:
            returning = any(t[1] == 45 and t[2] > 45 for t in turns)
            require(after == (returning and settings["outside"]), "wrong departure")
        for t1, t2 in itertools.pairwise(turns):
            if t1[2] in (68, 50):
                require(t2[1] == t1[2] and t2[0] == t1[0] + 6, "free phase change")
        windows = f["lookout"]["windows"]
        if study == "watch":
            require(windows, "lost exposed bird")
        if study in ("scouts", "companions"):
            require(not windows, "new exposure outside controls")
        if windows:
            require(windows[0]["i"] in (51, 67), "unequal opening")
            for w in windows:
                require(
                    w["at"] >= first["end"] and w["at"] < first["night"], "stray clock"
                )

    require(not blocked, "unreplayed occupancy")


def observe(study, m, job, out):
    seat, plan, label, _q = job
    bard = "source" in out
    parent = out["source"] if bard else out
    f = parent.get("probe") if bard else parent["route"]
    notes = f["lookout"] if f else {}
    win = notes.get("windows", [])
    selected = int(not (study == "watch" and ledger.reach.blocked(job, f)))
    first = parent["first"]
    alarm = notes.get("alarm")
    esc = parent.get("retreat") if bard else out.get("escape")
    combat = (esc["alarm"] if bard else esc) if alarm else {}
    after = esc if alarm else f or {}
    active = out.get("visit")
    result = first["stop"] if not f else f["outcome"]
    if alarm:
        result = ("retreated" if esc["jump"] else "down") if bard else esc["status"]
    if active:
        result, stats = previous.count("bard" if bard else "transfer", out)
    else:
        stats = Counter()
    ids = [x["id"] for x in combat.get("log", [])]
    cases = {
        "study": study,
        "selected": selected,
        "grid": m,
        "seat": seat,
        "plan": plan,
        "seed": parent["seed"],
        "arm": label,
    }
    rows = []
    for n, w in enumerate(win, 1):
        witness = next((x for x in w["turns"] if x["id"] == replay.clock.EYES), None)
        mage = next((x for x in w["turns"] if x["id"] == replay.clock.MAGE), None)
        reason = next((x.get("reason") for x in w["turns"] if x.get("reason")), None)
        on = witness and witness["action"] == "search"
        rows.append(
            {
                **cases,
                "which": n,
                "side": "inner" if w["fromDark"] else "west",
                "start": w["at"],
                "triggerCell": w["i"],
                "lastObserved": w["trail"][-1],
                "endCell": w["turnEnd"],
                "seenBefore": int(w["repeat"]),
                "wasChecking": int(notes["initial"]["prior"]),
                "stationarySight": int(
                    replay.clock.sees(
                        replay.clock.GUARDS[replay.clock.EYES], w["turnEnd"]
                    )
                ),
                "observerAt": witness["at"] if witness else "",
                "pursuit": (witness.get("motion") or {}).get("feet", 0)
                if witness
                else "",
                "searched": int(bool(on)),
                "mageAction": (mage or {}).get("action") or "",
                "mageAt": mage["at"] if mage and mage["action"] else "",
                "mageDistance": (mage or {}).get("feet") or "",
                "reason": reason or "",
                "available": len(alarm["remaining"]) if reason else "",
                "callRange": alarm["call"]["radius"] if reason else "",
                "heardAtB2": sum(
                    x[3]
                    for x in alarm["call"]["listeners"]
                    if not x[0].endswith("crocodile/0")
                )
                if reason
                else "",
            }
        )
    cases.update(
        first=first["stop"],
        exposure=win[0]["i"] if win else "",
        windows=len(win),
        reason=alarm["reason"] if alarm else "",
        role="bard" if bard else "seat",
        actualHP=after.get("hp", ""),
        status=result,
        noticed=int(bool(win)),
        twice=int(len(win) > 1),
        reaction=int(bool(alarm)),
        vault=int(any(x.startswith("vault") for x in ids)),
        cave=int(any(x.startswith("cave") for x in ids)),
        down=int(bool(after and not after.get("hp"))),
        report=int(bool((after.get("picture") or {}).get("report", {}).get("bearing"))),
        sensor=int(
            bool(active and not bard and not (after.get("picture") or {}).get("report"))
        ),
        **{k: stats[k] for k in ("contact", "installed", "safe", "dead", "left")},
    )
    require(
        cases["contact"] * 4 == cases["safe"] + cases["dead"] + cases["left"]
        and cases["installed"] <= cases["contact"],
        "survival population",
    )
    return cases, rows


def paired(data):
    baseline = {
        (v["grid"], v["seat"], v["plan"], int(v["seed"])): v
        for v in ancestor("policies")
    }
    require(len(baseline) == 640, "missing old policy")
    cohort = defaultdict(dict)
    for row in data:
        key = (row["grid"], row["seat"], row["plan"], row["seed"])
        require(row["arm"] not in cohort[key], "duplicate case")
        cohort[key][row["arm"]] = row
    covered = set()

    def pick(key, label):
        _, seat, arm, _ = key
        plans = cohort.get(key, {})
        if not plans:
            old = baseline[key]
            require(
                old["first"] in ledger.pace.EXCLUDE
                and old["alert"] == old["passage"]
                and old["exposed"] == "0",
                "uncovered flight",
            )
            return {
                "status": old["alert"],
                "installed": int(old["alertDelivery"]),
                "contact": 0,
                "down": 0,
                "reaction": 0,
            }, "earlier"
        usual = plans["usual"]
        actual = label
        if arm == "owl" and label in ("departure", "pace"):
            actual = "usual" if label == "departure" else "approach"
        if actual == "pace-search" and actual not in plans and "pace" in plans:
            require(not plans["pace"]["noticed"], "missing paced investigation")
            actual = "pace"
        if actual not in plans:
            require(not usual["noticed"], "missing intervention")
            inside = CONDITIONS[label].get("inside")
            actual = "approach" if inside and "approach" in plans else "usual"
            if arm != "owl":
                base = baseline[key]
                require(
                    base["exposed"] == "0"
                    and (
                        base["first"] != "reported"
                        or seat == people.AU
                        or not CONDITIONS[label].get("outside")
                    ),
                    "omitted departure",
                )
        covered.add((*key, actual))
        return plans[actual], actual

    summary = []
    detail = []
    for m in grid.MODES:
        seeds = sorted(k[-1] for k in cohort if k[:3] == (m, "Ref", "owl"))
        require(len(seeds) == 64, "reference sample")
        for label in CONDITIONS:
            for seat, arm in ARMS:
                sums = Counter()
                for s in seeds:
                    row, used = pick((m, seat, arm, s), label)
                    ref, _ = pick((m, "Ref", "owl", s), label)
                    common = bool(row["contact"] and ref["contact"])
                    diff = row["installed"] - ref["installed"]
                    here = {
                        "grid": m,
                        "arm": label,
                        "seat": seat,
                        "plan": arm,
                        "seed": s,
                        "used": used,
                        "stage": row["status"],
                        "refStage": ref["status"],
                        "alert": row["reaction"],
                        "scoutDown": row["down"],
                        "installed": row["installed"],
                        "reference": ref["installed"],
                        "change": diff,
                        "gain": int(diff > 0),
                        "loss": int(diff < 0),
                        "both": int(common),
                        "safeDiff": row["safe"] - ref["safe"] if common else "",
                        "deadDiff": row["dead"] - ref["dead"] if common else "",
                    }
                    detail.append(here)
                    sums.update(
                        {
                            k: v
                            for k, v in here.items()
                            if type(v) is int and k != "seed"
                        }
                    )
                require(
                    sums["change"]
                    == sums["gain"] - sums["loss"]
                    == sums["installed"] - sums["reference"],
                    "wrong substitution",
                )
                summary.append(
                    {
                        "grid": m,
                        "arm": label,
                        "seat": seat,
                        "plan": arm,
                        "n": len(seeds),
                        **{
                            k: sums[k]
                            for k in (
                                "alert",
                                "scoutDown",
                                "installed",
                                "reference",
                                "change",
                                "gain",
                                "loss",
                                "both",
                                "safeDiff",
                                "deadDiff",
                            )
                        },
                    }
                )
    require(len(covered) == len(data), "orphan control")
    return summary, detail


def render(read):
    out = {}
    rows = []
    observations = []
    messages = []
    trials = {m: defaultdict(list) for m in grid.MODES}
    for study in ledger.PROGRAMS:
        parts = read(study)
        out.update(ledger.old.files(study, *parts))
        for m, job, r in ledger.unpack(study, *parts):
            seed = job[-1]["world"]["seed"]
            trials[m][seed].append((study, job, r))
            a, b = observe(study, m, job, r)
            rows.append(a)
            observations.extend(b)
            if a["selected"] and a["reaction"]:
                cue = relief.cues(m, job, r)
                messages.append(
                    {
                        **{
                            k: a[k]
                            for k in (
                                "study",
                                "grid",
                                "seat",
                                "plan",
                                "seed",
                                "arm",
                                "reason",
                            )
                        },
                        **cue,
                    }
                )
    decision = grid.choose(trials, check)
    holdout = [r for r in rows if r["study"] == "holdout"]
    require(
        len(holdout) == 256
        and len({(r["grid"], r["seed"]) for r in holdout}) == 256
        and {r["seed"] for r in holdout}.isdisjoint(
            {r["seed"] for r in rows if r["study"] != "holdout"}
        ),
        "holdout leakage",
    )
    summary, pairs = paired(
        [r for r in rows if r["selected"] and r["study"] != "holdout"]
    )
    out.update(
        {
            "cases.csv": csv(rows),
            "signals.csv": csv(messages),
            "initiative.csv": csv(replay.clock.initiative_table()),
            "windows.csv": csv(observations),
            "paired.csv": csv(pairs),
            "policies.csv": csv(summary),
            "sources.json": encode(sources.evidence()),
        }
    )
    out["summary.json"] = encode(
        {
            "grid": decision,
            "scope": "2D-level-10-fixed-bard-alert-and-pace",
            "rankEligible": False,
            "cases": ledger.SIZES,
            "records": len(rows),
            "windows": len(observations),
            "policies": len(summary),
            "matched": len(pairs),
            "programs": {
                n: digest(mod.protocol()) for n, mod in ledger.PROGRAMS.items()
            },
            "scripts": {
                f.name: sha(f.read_bytes()) for f in sorted(HERE.glob("lookout_*.py"))
            },
            "files": {k: sha(v) for k, v in out.items()},
        }
    )
    return out


def verify(path=PUBLIC):
    tables = render(lambda n: ledger.old.parse(path, n))
    require(
        set(tables) == {f.name for f in path.iterdir()}
        and all((path / k).read_bytes() == v for k, v in tables.items()),
        "partial or stale evidence",
    )
    return json.loads(tables["summary.json"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--generate", nargs=2, type=Path)
    args = p.parse_args()
    if args.generate:
        work, target = args.generate
        require(
            not target.exists() and not target.resolve().is_relative_to(ROOT),
            "fresh external output",
        )
        payload = render(lambda n: ledger.read(work, n))
        for k, v in payload.items():
            write(target / k, v)
        final = json.loads(payload["summary.json"])
    else:
        final = verify()
    print(final["grid"], final["records"])
