"""Matched checks, the consequences that actually changed, and their denominators."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from . import event_audit as audit
from . import event_trials as study
from . import grid_policy as grid
from .decision_trials import table
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

PUBLIC = ROOT / "docs/work-notes/adventure-policy-evidence/event-20261215"


def restore(path):
    plan = json.loads((path / "spec.json").read_bytes())
    pins = json.loads((path / "seal.json").read_bytes())
    rows = []
    for day, mode, arm, parent, child in plan["spec"]:
        for v in (parent, child):
            verify_bundle(path / day / v, v)
        for n in range(0, len(study.SEEDS), 4):
            name = f"{day}-{mode}-{arm}-{n}.json"
            b = (path / name).read_bytes()
            require(pins.pop(name) == sha(b), "changed event group")
            rows.extend(json.loads(b))
    require(not pins, "foreign records")
    return plan, rows


def matched(plan, rows):
    expected = [
        (d, m, a) for d in study.TASKS for m in study.modes(d) for a in study.ARMS
    ]
    require(
        [tuple(v[:3]) for v in plan["spec"]] == expected
        and not plan["pilot"]
        and plan["code"] == study.stamp()
        and plan["plan"] == digest(list(study.scheduled())),
        "different jobs",
    )
    for d in study.TASKS:
        pairs = [(x, y) for k, _, _, x, y in plan["spec"] if k == d]
        require(
            len({x for x, _ in pairs}) == 1
            and len({y for _, y in pairs}) == len(pairs)
            and all(len(x) == len(y) == 64 and x != y for x, y in pairs),
            "unbound build",
        )
    groups = defaultdict(dict)
    legs = {m: {} for m in grid.MODES}
    for q, row in zip(study.scheduled(), rows, strict=True):
        audit.inspect(q, row)
        d, m, arm, seed, op = (q[k] for k in ("day", "mode", "arm", "seed", "action"))
        groups[d, m, seed][arm, op] = row
        if d == "3D":
            legs[m][arm, seed, op] = row["value"]
    selected = grid.choose(legs, audit.geometry)
    for (d, m, _), pack in groups.items():
        for name in study.TASKS[d]:
            a, b = pack["paired", name], pack["unused", name]
            require(
                a["value"] == b["value"] and a["rolls"] == b["rolls"][1:],
                "discard leaked",
            )
    return selected, groups


def outcome(day, r):
    if day == "3C":
        return sorted((p["id"], p["after"]) for p in r["rows"])
    if day == "4C":
        return r["price"]
    if day == "3D":
        return r["health"], r["opened"], r["launches"], r["folds"]
    return r["parts"], r["ring"], r["elapsed"]


def comparisons(d, g, arm):
    def get(k):
        return g[arm, k]["value"]

    if d == "3C":

        def details(name):
            return {
                p["id"]: (p["roll"]["faces"], p["after"]) for p in get(name)["rows"]
            }

        for action in ("study", "reverse"):
            original, other = details("direct"), details(action)
            yield action, {
                "shifted": sum(original[k][0] != other[k][0] for k in original),
                "damagedDifferently": sum(
                    original[k][1] != other[k][1] for k in original
                ),
                "differentParty": outcome(d, get("direct")) != outcome(d, get(action)),
                "changedDelivery": get(action)["parts"] != get("direct")["parts"],
            }
    if d == "3D":
        guard, late = get("guard"), get("late")
        retry, wait = get("retry"), get("wait")
        yield "late", {
            "cooldown": guard["launches"][0][2] != late["launches"][0][2],
            "sameRoundFace": sum(
                a[2] != b[2] for a, b in zip(guard["hits"], late["hits"], strict=False)
            ),
            "interrupted": late["opened"] > guard["opened"],
            "doctorDamage": 99 - late["health"][1][1],
            "fighterDamage": 158 - late["health"][0][1],
            "changedGoal": guard["parts"] != late["parts"],
        }
        require(
            retry["attempts"][1:] == wait["attempts"]
            and retry["launches"] == wait["launches"]
            and retry["folds"] == wait["folds"],
            "failed attempt moved recharge",
        )
        yield "retry", {
            "readyAtFour": wait["attempts"][0][1] == "completion",
            "readyOnlyAtEight": len(wait["attempts"]) == 2,
            "sealedInOriginal": get("ordinary")["parts"][-1],
            "sealedInExtended": wait["parts"][-1],
        }
    if d == "4C":
        for name in study.TASKS[d]:
            r = get(name)
            yield name, {
                "differentFace": r["faces"] != get("wizard")["faces"],
                "lowerDemand": r["price"] == 250,
            }
    if d == "4E.17":

        def attempts(a):
            return [e for e in get(a)["checks"] if e["skill"] == "Investigation"]

        for name in ("pass", "ask", "offer"):
            first, other = attempts("pass"), attempts(name)
            yield name, {
                "firstShifted": first[0]["faces"] != other[0]["faces"],
                "extraSearches": len(other) - 1,
                "onFirst": other[0]["success"],
                "repeated": len(other) > 1,
                "gotFragment": get(name)["parts"][0],
                "rescued": get(name)["parts"][1],
                "ringSpent": get(name)["ring"] != "Bard",
            }


def exact():
    # This table concerns one test under the stated fixed modifiers. It
    # cannot turn a negotiated price or an interrupted ritual into a score.
    rows = [["day", "check", "actor", "facesMeetingThreshold", "possible"]]
    for day, kind, bonus, dc in [
        ("3C", "travel", (10, 1, 5, 3), 20),
        ("4C", "bargain", (-1, 6, 11, 6), 20),
    ]:
        for name, mod in zip(audit.PEOPLE, bonus, strict=True):
            floor = 10 if day == "4C" and name == "rogue" else 1
            rows.append(
                [
                    day,
                    kind,
                    name,
                    sum(max(floor, n) + mod >= dc for n in range(1, 21)),
                    20,
                ]
            )
    rows.extend(
        [
            ["3D", "interrupt", "Melecio", sum(n + 8 >= 12 for n in range(1, 21)), 20],
            ["3D", "readyAtFour", "worlds-cloth", sum(n <= 4 for n in range(1, 9)), 8],
            ["4E.17", "ask", "Bard", sum(n + 17 >= 30 for n in range(1, 21)), 20],
            [
                "4E.17",
                "offer",
                "Bard",
                sum(max(n, m) + 17 >= 30 for n in range(1, 21) for m in range(1, 21)),
                400,
            ],
            [
                "4E.17",
                "Investigation",
                "Bard",
                sum(n + 12 >= 18 for n in range(1, 21)),
                20,
            ],
        ]
    )
    return table(rows)


def render(plan, rows):
    decision, groups = matched(plan, rows)
    noise = defaultdict(Counter)
    real = defaultdict(Counter)
    for (day, mode, _), g in groups.items():
        if mode in decision["quarantined"]:
            continue
        for a, b in (("original", "shift"), ("paired", "unused")):
            for op in study.TASKS[day]:
                x, y = g[a, op], g[b, op]
                noise[day, mode, a].update(
                    n=1,
                    rolls=x["rolls"] != y["rolls"][1:],
                    outcome=outcome(day, x["value"]) != outcome(day, y["value"]),
                )
            for name, stats in comparisons(day, g, a):
                key = day, mode, a, name
                real[key].update(n=1, **stats)
                if a == "paired":
                    for name0 in (
                        "shifted",
                        "differentParty",
                        "cooldown",
                        "sameRoundFace",
                        "differentFace",
                        "firstShifted",
                    ):
                        require(not stats.get(name0), "misaligned " + name0)
    controls = [["day", "grid", "stream", "n", "drawChanges", "localChanges"]]
    checks = [["day", "grid", "stream", "comparison", "measure", "count", "seeds"]]
    for k, v in sorted(noise.items()):
        controls.append([*k, v["n"], v["rolls"], v["outcome"]])
    for k, v in sorted(real.items()):
        for stat in sorted(set(v) - {"n"}):
            checks.append([*k, stat, int(v[stat]), v["n"]])
    data = {
        "inputs.json": encode(plan),
        "rows.jsonl": b"".join(encode(x) + b"\n" for x in rows),
        "control.csv": table(controls),
        "exact.csv": exact(),
        "events.csv": table(checks),
    }
    result = {
        "rankEligible": False,
        "cases": len(rows),
        "grid": decision,
        "files": {n: sha(b) for n, b in data.items()},
        "checks": {
            n: sha((HERE / n).read_bytes())
            for n in ("event_audit.py", "event_report.py")
        },
    }
    data["summary.json"] = encode(result)
    return data


def verify(path=PUBLIC):
    data = render(
        json.loads((path / "inputs.json").read_bytes()),
        [json.loads(b) for b in (path / "rows.jsonl").read_bytes().splitlines()],
    )
    require(
        set(data) == {f.name for f in path.iterdir()}
        and all((path / n).read_bytes() == b for n, b in data.items()),
        "mismatched data",
    )
    return json.loads(data["summary.json"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--generate", type=Path, nargs=2)
    a = p.parse_args()
    if a.generate:
        lab, out = a.generate
        require(
            not out.exists() and not out.resolve().is_relative_to(ROOT),
            "fresh directory required",
        )
        data = render(*restore(lab))
        for n, b in data.items():
            write(out / n, b)
        r = json.loads(data["summary.json"])
    else:
        r = verify()
    print(r["cases"], r["grid"])
