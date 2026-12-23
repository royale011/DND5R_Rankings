"""Make every table from paired opening records. Keep raw packs outside the checkout."""

import gzip
import json
import sys
from pathlib import Path

from strength.storage import ROOT

from . import (
    grid_policy,
    raiders_aid_move,
    raiders_check,
    raiders_duty,
    raiders_groups,
    raiders_walk,
    slot_evidence,
    triboar_proof,
)
from . import long_road_report as road
from . import raiders_tables as tables
from .captive_report import data
from .chain_catalog import require
from .chapter_trials import save
from .live_pilot import sha
from .validation import digest

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/raid-orders-20261223"
LAYOUT = {
    "s0": (raiders_duty.cases, raiders_duty.PLANS, tables.BASE),
    "s1": (raiders_groups.cases, raiders_groups.STANDARD, tables.UNITS),
    "s3": (raiders_walk.cases, raiders_walk.PLANS, tables.PATHS),
    "s2": (raiders_groups.cases, raiders_groups.SPELLS, tables.ARTS),
    "s5": (raiders_aid_move.cases, raiders_aid_move.PLANS, tables.MOVE),
}
ARTIFACTS = ("battles", "residents", "totals", "pairs", "changes", "history")
NAMES = (*tables.BASE, *tables.UNITS, *tables.PATHS, *tables.ARTS, *tables.MOVE)


def pins():
    inputs = (
        "raiders_orders.js.inc",
        "raiders_orders.mjs",
        "raiders_initiative.mjs",
        "raiders_duty.py",
        "raiders_groups.py",
        "raiders_check.py",
        "raiders_report.py",
        "raiders_tables.py",
        "raiders_paths.mjs",
        "raiders_paths.js.inc",
        "raiders_walk.py",
        "raiders_wake.py",
        "raiders_aid_move.py",
    )
    p = {
        "strength/adventure/" + name: sha((HERE / name).read_bytes()) for name in inputs
    }
    for f in [
        road.PUBLIC / "evidence.json",
        ROOT / "docs/work-notes/tier-adventure-days/cards.md",
        *[
            ROOT / "strength/adventure" / k
            for k in (
                "passage_targets.json",
                "triboar_proof.py",
                "long_road_trials.py",
                "triboar_focus.py",
                "captive_initiative.py",
                "slot_evidence.py",
                "slot_excavation.py",
            )
        ],
    ]:
        p[f.relative_to(ROOT).as_posix()] = sha(f.read_bytes())
    return p


def file(k):
    require(k in ARTIFACTS, "unregistered file")
    return k + (".csv.gz" if k in ("battles", "residents") else ".csv")


def rows(k, folder=PUBLIC):
    return data(folder / file(k))


def decide(parent, checks):
    require(parent in grid_policy.MODES and set(checks) == set(LAYOUT), "missing ruler")
    fallback = parent == "alternating"
    for v in checks.values():
        if set(v["quarantined"]) - {"square"}:
            raise grid_policy.RangeConflict("second ruler inconsistent")
        invalid = bool(v["quarantined"])
        require(
            v["primary"] == ("alternating" if invalid else "square"),
            "unauthorized switch",
        )
        fallback |= invalid
    return "alternating" if fallback else "square"


def verify(folder=PUBLIC):
    h = json.loads((folder / "evidence.json").read_bytes())
    require(
        h["schema"] == "2A-duty-1"
        and h["files"] == pins()
        and h["rankEligible"] is h["scoresWritten"] is False
        and h["conditions"] == list(NAMES)
        and h["primary"] == decide(road.verify()["primary"], h["geometry"]),
        "unverified report",
    )
    require(
        [p for p, _, _ in h["tables"]] == [file(n) for n in ARTIFACTS],
        "wrong archive contents",
    )
    for k, (p, n, stamp) in zip(ARTIFACTS, h["tables"], strict=True):
        require(
            sha((folder / p).read_bytes()) == stamp and len(rows(k, folder)) == n > 0,
            "stale " + p,
        )
    require(
        len(rows("battles", folder)) == 192 * len(NAMES)
        and len(rows("residents", folder)) == 8 * 192 * len(NAMES),
        "incomplete matrix",
    )
    return h


def check_follow(q, plans, prev):
    first = plans["chase/same/stop"]
    resumed = plans["chase/same"]
    require(
        prev["input"] == q
        and all(first[k] == v for k, v in prev["choices"]["same"].items()),
        "changed pressure control",
    )
    if not first["extended"]:
        require(first == resumed, "unexpected extension")
    else:
        require(
            first["prior"] == resumed["prior"]
            and first["now"] == 144 <= resumed["now"]
            and all(
                resumed[name][: len(first[name])] == first[name]
                for name in (
                    "attacks",
                    "travel",
                    "decisions",
                    "notices",
                    "ledger",
                    "exitLog",
                )
            ),
            "changed original sequence",
        )
    a, b = plans["guard/same"], plans["route/same"]
    if not any(t["kind"] == "pass" for t in b["decisions"]):
        require(
            a["tape"] == b["tape"] and a["end"] == b["end"],
            "unseen change before contact",
        )


def check_orders(q, plans, prev):
    require(prev["input"] == q, "other start")
    a = plans["route/same"]
    for b in plans.values():
        if not any(t["kind"] == "down" for t in b["decisions"]):
            continue
        before = (
            prev["choices"]["route/same"]
            if b is plans.get("pass/same/individual")
            else a
        )
        if b is plans.get("pass/same/type"):
            continue
        seq = next(t["seq"] for t in b["decisions"] if t["kind"] == "down")
        for field in ("attacks", "ledger"):
            require(
                [t for t in b[field] if t[0] < seq]
                == [t for t in before[field] if t[0] < seq],
                "changed before the first fall",
            )
    for b, original in (
        (plans["pass/same"], a),
        (plans["pass/same/individual"], prev["choices"]["route/same"]),
    ):
        if not any(t["kind"] == "down" for t in b["decisions"]):
            require(
                b["tape"] == original["tape"] and b["end"] == original["end"],
                "no fallen resident",
            )


def subjects(x):
    for name, at, where, hp, stable, burning, status in slot_evidence.town.census(x):
        acts = [z for z in x["attacks"] if z[6] == name]
        log = [z for z in x["exitLog"] if z["id"] == name]
        arrival = next(
            (n for n, z in enumerate(log) if z["action"] == "civilian-arrived"), None
        )
        first = (
            next(
                (
                    z
                    for z in log[(arrival or 0) + 1 :]
                    if z["action"] == "damage" and z["amount"]
                ),
                None,
            )
            if arrival is not None
            else None
        )
        yield {
            "name": name,
            "arrival": "" if at is None else at,
            "where": where,
            "hp": hp,
            "stable": stable,
            "burning": burning,
            "status": status,
            "firstHitAfter": first["cause"] if first else "",
            "firstHitTime": first["at"] if first else "",
            "attacks": json.dumps(acts, separators=(",", ":")),
            "harm": json.dumps(
                [z for z in x["ledger"] if z[4] == name], separators=(",", ":")
            ),
            "treatment": json.dumps(
                [
                    z
                    for z in x["events"]
                    if z["action"] in ("Healing Word", "Cure Wounds", "Spare the Dying")
                    and z.get("target") == name
                ],
                sort_keys=True,
                separators=(",", ":"),
            ),
            "saves": json.dumps(
                [s for s in x["residentSaves"] if s[1] == name], separators=(",", ":")
            ),
        }


def packet(path, q, expected):
    r = json.loads(gzip.decompress(path.read_bytes()))
    require(
        r["input"] == q
        and r["rankEligible"] is False
        and list(r["choices"]) == list(expected),
        "missing or changed case",
    )
    return r


def collect(source, base, root, key, partial=False):
    make, plans, names = LAYOUT[key]
    marks = {
        (v["grid"], int(v["seed"]), v["side"]): v["stamp"]
        for v in data(road.PUBLIC / "town.csv")
        if v["trial"] == "same"
    }
    records = []
    people = []
    geometry = []
    tested = set()
    issues = []
    reports = {}
    measured = set()
    byname = dict(zip(plans, names, strict=True))
    for q, folder, old, path in make(source, base, root / key):
        if partial and not path.exists():
            continue
        seed, mode, side = q["seed"], q["mode"], "ref" if q["control"] else "party"
        if folder not in reports:
            reports[folder] = json.loads(
                (folder / "adventure/giants-binding.json").read_bytes()
            )["models"]
        if key == "s2":
            # The spell controls start from the grouped, single-pass treatment.
            old = root / "s1" / "results" / folder.name / old.name
        if key == "s5":
            old, walking = old
        prev = packet(
            old,
            q,
            {
                "s0": ("same", "south"),
                "s1": raiders_duty.PLANS,
                "s3": raiders_groups.STANDARD,
                "s2": raiders_groups.STANDARD,
                "s5": raiders_groups.STANDARD,
            }[key],
        )
        if key == "s5":
            straight = packet(walking, q, raiders_walk.PLANS)["choices"]["pass/line"]
            controls = {
                t: (straight if t == "pass/line" else prev["choices"][t]) for t in plans
            }
        full = (
            controls
            if key == "s5" and q["control"]
            else packet(path, q, plans)["choices"]
        )
        if key == "s0":
            require(
                digest(prev["choices"]["same"]) == marks[mode, seed, side],
                "parent not published",
            )
            check_follow(q, full, prev)
        elif key == "s1":
            check_orders(q, full, prev)
        reference = prev["choices"][
            {
                "s0": "same",
                "s1": "route/same",
                "s3": "pass/same",
                "s2": "pass/same",
                "s5": "pass/same",
            }[key]
        ]
        for tag, x in full.items():
            label = byname[tag]
            keypart = {
                "seed": seed,
                "grid": mode,
                "part": q["block"],
                "side": side,
                "trial": label,
            }
            after = []
            version = folder.name
            if key == "s5":
                after = raiders_aid_move.receipts(q, x, controls[tag])
                reference = full["pass/same"]
                if q["control"]:
                    version = (walking if tag == "pass/line" else old).parent.name
            values, extra = raiders_check.prepare(q, x, tag, reference, reports[folder])
            values["movedAfterAid"] = int(
                bool(after and after[0]["before"] != after[0]["after"])
            )
            values["castAid"] = sum(t["action"] == "Aid" for t in x["events"])
            extra["moveAfterAid"] = json.dumps(
                after, sort_keys=True, separators=(",", ":")
            )
            cast = next(
                (t for t in x["spells"]["events"] if t["action"] == "cast"), None
            )
            try:
                triboar_proof.spatial(mode, seed, cast)
                triboar_proof.site.verify(mode, x)
            except grid_policy.RangeConflict as ex:
                if mode != "square":
                    raise
                issues.append([keypart, str(ex)])
            people.extend(keypart | person for person in subjects(x))
            records.append(
                keypart | {"program": version, "trace": digest(x)} | values | extra
            )
            geometry.append({"input": q, "arm": tag, "observation": x})
        tested.add((seed, side, mode))
        if not partial and len(tested) % 4 == 0:
            require(
                {t["input"]["seed"] for t in geometry} == {seed}
                and seed not in measured,
                "split geometry proof",
            )
            measured.add(seed)
            check = slot_evidence.grid(geometry)
            if check["quarantined"]:
                issues.append([seed, check["quarantined"]["square"]])
            geometry.clear()
        if len(tested) % 48 == 0:
            print(key, len(tested), flush=True)
    if partial:
        return records, people, {}
    require(len(tested) == 192, "incomplete arm")
    require(not geometry and len(measured) == 48, "missing geometry proof")
    grid = {"primary": "square", "quarantined": {}}
    if issues:
        grid["quarantined"].setdefault("square", []).extend(issues)
        grid["primary"] = "alternating"
    return records, people, grid


def emit(source, base, root, out):
    require(
        all(
            not p.resolve().is_relative_to(ROOT.resolve())
            for p in (source, base, root, out)
        ),
        "external only",
    )
    anchor = road.verify()["primary"]
    payload = {"battles": [], "residents": []}
    checks = {}
    for key in LAYOUT:
        battles, subjects, checks[key] = collect(source, base, root, key)
        payload["battles"].extend(battles)
        payload["residents"].extend(subjects)
    primary = decide(anchor, checks)
    payload.update(tables.build(payload["battles"], NAMES))
    out.mkdir(parents=True)
    h = {
        "schema": "2A-duty-1",
        "scoresWritten": False,
        "rankEligible": False,
        "conditions": NAMES,
        "files": pins(),
        "geometry": checks,
        "primary": primary,
        "tables": [
            save(out, k, payload[k], compress=file(k).endswith(".gz"))
            for k in ARTIFACTS
        ],
    }
    (out / "evidence.json").write_text(json.dumps(h, sort_keys=True, indent=2) + "\n")
    verify(out)
    print(primary, len(payload["battles"]), len(payload["residents"]))


if __name__ == "__main__":
    if len(sys.argv) == 1:
        verify()
    else:
        emit(*map(Path, sys.argv[1:5]))
