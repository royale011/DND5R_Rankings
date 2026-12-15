"""A supplied destination tests access and staffing separately. It is never a free main-route clue."""

import argparse
import json
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path

from . import attempt_coast as coast
from . import attempt_follow as follow
from . import attempt_report as baseline
from . import attempt_reserve as reserve
from . import attempt_trials as trial
from . import contest_report as store
from . import draw_cove_report as dice
from . import grid_policy as grid
from .corridor_report import csv
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

PUBLIC = baseline.PUBLIC.parent / "attempt-briefing-20261215"
KIND = ("same", "pair")
raid = coast.scene.raid


def groups():
    plan = json.loads((baseline.PUBLIC / "inputs.json").read_bytes())
    require(plan["plan"] == follow.label(), "different coast programme")
    for (mode, ref, batch), spec in zip(trial.groups(), plan["groups"], strict=True):
        require(
            [mode, ref] == spec[:2]
            and digest(batch) == spec[4]
            and digest({**spec[6], **spec[10]}) == spec[7],
            "different opening",
        )
        for kind in KIND:
            jobs = []
            for raw in batch:
                w = raw["world"]
                if w["situation"]["rescue"] != "courier":
                    continue
                require(
                    w["survey"] is False and w["situation"]["strategy"] == "recover",
                    "changed observation",
                )
                q = {**raw, "world": {**w, "survey": True}}
                if kind == "pair":
                    q["world"]["situation"] = {
                        **w["situation"],
                        "formation": "pair",
                        "form": False,
                    }
                    q["policy"] = {**raw["policy"], "caster": "warlock"}
                jobs.append(q)
            require(len(jobs) == 192, "missing opening")
            yield mode, ref, kind, spec[7], jobs


def identifier(mode, ref, kind):
    return f"{mode}-{int(ref)}-{kind}"


def run(engines, path, workers):
    require(
        not path.is_relative_to(ROOT)
        and not path.is_relative_to(engines)
        and not (path / "control.json").exists(),
        "external fresh work area required",
    )
    path.mkdir(parents=True, exist_ok=True)
    pins = {}
    for m, ref, kind, uid, jobs in groups():
        program = engines / uid
        verify_bundle(program, uid)
        for i in range(0, len(jobs), 32):
            key = identifier(m, ref, kind) + f"-{i}"
            file = path / (key + ".json")
            rows = jobs[i : i + 32]
            if not file.exists():
                data = trial.driver.jobs(
                    [*trial.driver.NODE, str(program / "contest_observer.mjs")],
                    rows,
                    workers,
                    1,
                )
                write(file, encode([digest(rows), digest(data), data]))
            before, after, data = json.loads(file.read_bytes())
            require(
                before == digest(rows)
                and after == digest(data)
                and len(rows) == len(data),
                "changed receipt",
            )
            pins[key] = [before, after]
    write(path / "control.json", encode(pins))


def load(engines, path):
    pins = json.loads((path / "control.json").read_bytes())
    result = {}
    for m, ref, kind, uid, jobs in groups():
        verify_bundle(engines / uid, uid)
        label = identifier(m, ref, kind)
        result[label] = []
        for i in range(0, len(jobs), 32):
            key = label + f"-{i}"
            a, b, rows = json.loads((path / (key + ".json")).read_bytes())
            require(
                pins.pop(key) == [a, b] == [digest(jobs[i : i + 32]), digest(rows)]
                and len(rows) == 32,
                "incorrect job",
            )
            result[label].extend(rows)
    require(not pins, "extra jobs")
    return result


def check(mode, q, r, ref, kind):
    w = q["world"]
    b = r["battle"]
    team = kind == "same" and not ref
    # In this intervention the offset is from the mayor's successful briefing.
    # No invented Arcane Eye inspection or relay is attached to either side.
    require(
        w["survey"] is True
        and r["seed"] == w["seed"]
        and r["label"] == q["label"]
        and r["mode"] == mode
        and r["rankEligible"] is False
        and r["roster"] == ["Ref" if ref else "Wizard", "Guard", "Bard", "Guide"]
        and r["fire"] == 1
        and {n for n, t in r["victims"] if 28806 <= t < raid.NIGHT}
        == {"pinned", "unconscious", "kitchen"}
        and len(r["victims"]) == 3
        and all(
            b[k] == w["situation"][k]
            for k in ("formation", "strategy", "form", "casualties", "focus")
        )
        and r["knowledge"]
        == {
            "note": None,
            "source": None,
            "relay": None,
            "legs": 0,
            "shapeAt": b["shape"]["at"] if team else None,
        }
        and b["pilot"] == "warlock"
        and b["extra"] == ("wizard" if team else None)
        and bool(b["shape"]) == team
        and len(b["arrival"]) == 1 + int(team)
        and not r["stopEvidence"]["faults"],
        "different party or unearned survey",
    )
    if team:
        v = b["shape"]
        require(
            v["caster"] == "warlock"
            and v["beneficiary"] == "cleric"
            and v["until"] == v["at"] + 3600
            and [v["at"], "warlock", "Polymorph", 4, "main", v["id"]] in b["charges"]
            and v["at"] < r["travel"][0][0],
            "missing transformation",
        )
    require(
        r["port"]["items"][0]["taken"] < r["travel"][0][0]
        and len(r["travel"]) >= len(b["arrival"]),
        "no first gem or briefing",
    )
    coast.scene.plan_check(r, q)
    proof = coast.scene.field_proof(r)
    require(not proof["jumps"] and not proof["handoffs"], "unexpected extraction")
    raid.check_payment(r, relief=proof)
    raid.check_items(r, relief=proof)
    raid.check_fight(
        r, mode, relief=proof, horizon=30, examinations=coast.medical(r)[0]
    )
    inside = set()
    for i, (t, pilot, other, to, rank, feet, offset) in enumerate(r["travel"]):
        inbound = i < len(b["arrival"])
        require(
            rank >= 4
            and (pilot, other) in (("warlock", "rogue"), ("wizard", "cleric"))
            and to == (raid.ENTRY if inbound else "cove"),
            "wrong passenger",
        )
        grid.consistent(
            offset == ([-215, -380, 0] if inbound else [215, 380, 0])
            and coast.scene.grid.span(offset, mode) == feet <= 500,
            "bad offset",
        )
        pair = {pilot, other}
        if inbound:
            v = b["arrival"][i]
            require(
                [v["id"], v["partner"], v["at"]] == [pilot, other, t]
                and not pair & inside,
                "missing arrival",
            )
            grid.consistent(
                tuple(v["caster"]) == raid.PADS["second" if i else "pilot"]
                and tuple(v["companion"]) == raid.PADS["guard" if i else "guide"]
                and raid.distance(v["caster"], v["companion"], mode) == 5,
                "incorrect landing",
            )
            inside.update(pair)
        else:
            require(pair <= inside, "missing passenger")
            inside -= pair
    require(
        inside == {p[0] for p in r["slots"] if p[6] not in coast.shore.SHELTER}
        and not any(p[2] == "Arcane Eye" for p in r["paid"])
        and (team or not any(p[1] == "wizard" for p in r["paid"])),
        "remote actor changed encounter",
    )
    require(
        not follow.air(b["combat"])[0] and not follow.cause(r),
        "remaining effect or timeout",
    )
    if b["combat"]:
        require(
            len(b["combat"]["initial"]) == 4 + len(b["arrival"]) * 2,
            "outside participation",
        )
    return coast.scene.measure(r)


def render(data, probes):
    evidence = reserve.inspect(probes)
    conditions = {m: {} for m in grid.MODES}
    plan = []
    for mode, ref, kind, version, jobs in groups():
        label = identifier(mode, ref, kind)
        plan.append([label, version, digest(jobs), digest(data[label])])
        for q, r in zip(jobs, data[label], strict=True):
            k = q["label"], q["world"]["seed"], ref, kind
            require(k not in conditions[mode], "duplicate observation")
            conditions[mode][k] = (q, r)
    require(set(data) == {x[0] for x in plan}, "extra series")
    seen, errors = dice.scan(data, True)
    require(not errors, "attack stream drift")
    values = {}

    def inspect(m, k, item):
        q, r = item
        values[m, k] = check(m, q, r, k[2], k[3])

    decision = grid.choose(conditions, inspect)
    counts = defaultdict(Counter)
    cases = []
    for mode, group in conditions.items():
        if mode in decision["quarantined"]:
            continue
        for k, (_, r) in group.items():
            batch, seed, ref, kind = k
            treatment = group[batch, seed, False, "pair"][1]
            require(
                [e[1:] for e in r["checks"]] == [e[1:] for e in treatment["checks"]],
                "different scout",
            )
            if kind == "pair" or ref:
                require(
                    r["battle"]["combat"] == treatment["battle"]["combat"]
                    and r["vane"] == treatment["vane"]
                    and r["travel"] == treatment["travel"],
                    "nonparticipant changed fight",
                )
            v = values[mode, k]["day"]
            counts[mode, batch, kind, ref].update(
                n=1,
                arrivals=len(r["battle"]["arrival"]),
                delivered=r["vane"] is True,
                unknown=r["vane"] is None,
                low=v["low"],
                high=v["high"],
            )
            cases.append(
                {
                    "mode": mode,
                    "panel": batch,
                    "seed": seed,
                    "ref": int(ref),
                    "order": kind,
                    "pairs": len(r["battle"]["arrival"]),
                    "delivered": r["vane"],
                    "low": v["low"],
                    "high": v["high"],
                    "debits": sum(e[3] > 0 for e in r["paid"])
                    + len(r["battle"]["shields"]),
                    "trace": digest(r),
                }
            )
    table = []
    for (mode, batch, kind, ref), row in sorted(counts.items()):
        if ref:
            continue
        other = counts[mode, batch, kind, True]
        n = row["n"]
        require(
            n == other["n"] == (128 if batch == "replication" else 64),
            "missing counterpart",
        )
        table.append(
            {
                "mode": mode,
                "panel": batch,
                "order": kind,
                "n": n,
                "delivered": row["delivered"],
                "unknown": row["unknown"],
                "refDelivered": other["delivered"],
                "refUnknown": other["unknown"],
                "low": F(row["low"] - other["high"], n),
                "high": F(row["high"] - other["low"], n),
            }
        )
    files = {**store.collect(data), "cases.csv": csv(cases), "bounds.csv": csv(table)}
    files["party.json"] = encode(probes)
    files["summary.json"] = encode(
        {
            "rankEligible": False,
            "condition": "supplied-route-only",
            "original": evidence,
            "grid": decision,
            "records": plan,
            "draws": seen,
            "parent": sha((baseline.PUBLIC / "summary.json").read_bytes()),
            "scripts": {
                n: sha((HERE / n).read_bytes())
                for n in (
                    "attempt_briefing.py",
                    "contest_audit.py",
                    "split_audit.py",
                    "attempt_coast.py",
                    "attempt_reserve.py",
                    "attempt_party.mjs",
                    "split_rest.mjs",
                    "split_rest.py",
                    "grid_policy.py",
                )
            },
            "files": {k: sha(v) for k, v in files.items()},
        }
    )
    return files


def verify(path=PUBLIC):
    result = render(store.restore(path), json.loads((path / "party.json").read_bytes()))
    require(
        set(result) == {p.name for p in path.iterdir()}
        and all((path / k).read_bytes() == b for k, b in result.items()),
        "changed route controls",
    )
    return json.loads(result["summary.json"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--generate", nargs=3, type=Path)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    if a.generate:
        engines, work, out = (v.resolve() for v in a.generate)
        require(
            not out.is_relative_to(ROOT) and not out.exists(), "external output only"
        )
        if not (work / "control.json").exists():
            run(engines, work, a.workers)
        observations = load(engines, work)
        result = render(observations, reserve.run(engines, a.workers))
        for name, b in result.items():
            write(out / name, b)
        meta = json.loads(result["summary.json"])
    else:
        meta = verify()
    print(meta["grid"], meta["draws"])
