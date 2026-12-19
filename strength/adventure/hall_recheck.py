"""Keep the corrected geometry and reproduce every old entrance observation."""

import argparse
import json
from collections import Counter
from pathlib import Path

from . import corridor_report as earlier
from . import draw_report as archive
from . import grid_policy as grid
from . import hall_bounds as study
from .aftermath_trials import load
from .decision_trials import table
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

PUBLIC = earlier.PUBLIC.parent / "hall-bounds-20261215"


def raw(root, trial):
    src = root / "trials"
    label = trial.label()
    source = trial.parent if trial is study else trial
    seals = json.loads((src / "complete.json").read_bytes())
    require(
        digest(label) == seals["label"]
        and (src / "plan.json").read_bytes() == encode(label)
        and all((src / n).read_bytes() == b for n, b in source.scripts().items()),
        "different campaign",
    )
    programs = json.loads((src / "actors.json").read_bytes())
    for *_, v in programs:
        verify_bundle(root / "bases/icecrown_finish" / v, v)
    rows = []
    for q, pin in zip(source.schedule(), seals["records"], strict=True):
        r = load(src / (digest(q) + ".json.gz"))
        require(digest(r) == pin, "changed campaign")
        rows.append(r)
    return programs, rows


def check_floor(e):
    if e["kind"] in ("Divine Surge", "area"):
        p = e["center"]
        grid.consistent(
            p["zone"] != "F1" or -23 <= p["x"] <= 2 and -12 <= p["y"] <= -8,
            "unmapped centre",
        )
    if e["kind"] in ("door-turn", "move"):
        p = e["to" if e["kind"] == "move" else "place"]
        grid.consistent(p["zone"] != "F1" or p["y"] >= -12, "unmapped north edge")


def render(versions, rows):
    parents = archive.restore(earlier.PUBLIC, "4A")[2]
    require(len(versions) == 4, "missing edition")
    refs = {tuple(k): v for *k, v in versions}
    groups = {m: {} for m in grid.MODES}
    patches = []
    diffs = []

    def amounts(r):
        return Counter({tuple(t[:4]): t[4] for t in r["ranges"]})

    for q, x, y in zip(study.parent.schedule(), parents, rows, strict=True):
        m = q["mode"]
        earlier.validate(q, y, refs[study.parent.key(q)])
        old, new = x["observation"], y["observation"]
        require(q == x["input"] and old.keys() == new.keys(), "unmatched condition")
        # A range query is counted even if it loses the comparison. Store
        # only its signed count change and the replacement events.
        delta = amounts(new)
        delta.subtract(amounts(old))
        fixes = []
        for i, (a, b) in enumerate(zip(old["events"], new["events"], strict=True)):
            if a == b:
                continue
            require(
                a["kind"] == b["kind"] == "area"
                and a["center"]["y"] < -12
                and {n: v for n, v in a.items() if n != "center"}
                == {n: v for n, v in b.items() if n != "center"},
                "changed action",
            )
            diffs.append(
                [
                    m,
                    q["seed"],
                    int(q["control"]),
                    q["activation"],
                    q["plan"],
                    int(q["sprint"]),
                    q["approach"],
                    i,
                    a["center"]["y"],
                    b["center"]["y"],
                ]
            )
            fixes.append([i, b["center"]])
        require(
            all(new[k] == old[k] for k in new if k not in ("ranges", "events", "tape"))
            and bool(fixes) == (old["tape"] != new["tape"]),
            "different result",
        )
        patches.append(
            [[[*k, v] for k, v in sorted(delta.items()) if v], fixes, new["tape"]]
        )
        groups[m][earlier.labels(q)] = {**new, "request": q}

    def inspect(m, k, r):
        for e in r["events"]:
            check_floor(e)
        earlier.audit.audit(m, k, r)

    decision = grid.choose(groups, inspect)
    for m, g in groups.items():
        if m not in decision["quarantined"]:
            earlier.match(g)
    data = {
        "setup.json": encode([versions, study.label()]),
        "changes.jsonl": b"".join(encode(v) + b"\n" for v in patches),
        "centres.csv": table(
            [
                [
                    "grid",
                    "seed",
                    "control",
                    "activation",
                    "plan",
                    "sprint",
                    "approach",
                    "event",
                    "oldY",
                    "newY",
                ],
                *diffs,
            ]
        ),
    }
    result = {
        "rankEligible": False,
        "runs": len(rows),
        "corrected": sum(bool(d) for _, d, _ in patches),
        "grid": decision,
        "files": {n: sha(b) for n, b in data.items()},
        "base": sha((earlier.PUBLIC / "summary.json").read_bytes()),
        "check": sha((HERE / "hall_recheck.py").read_bytes()),
    }
    data["summary.json"] = encode(result)
    return data


def verify(folder=PUBLIC):
    versions, plan = json.loads((folder / "setup.json").read_bytes())
    refs = {tuple(k): v for *k, v in versions}
    require(digest(plan) == digest(study.label()), "wrong study")
    rows = archive.restore(earlier.PUBLIC, "4A")[2]
    for row, patch in zip(
        rows, (folder / "changes.jsonl").read_bytes().splitlines(), strict=True
    ):
        row["edition"] = refs[study.parent.key(row["input"])]
        r = row["observation"]
        delta, fixes, r["tape"] = json.loads(patch)
        for i, point in fixes:
            r["events"][i]["center"] = point
        tally = Counter({tuple(k[:4]): k[4] for k in r["ranges"]})
        tally.update({tuple(k): v for *k, v in delta})
        require(min(tally.values()) >= 0, "invalid count")
        r["ranges"] = [[*k, v] for k, v in sorted(tally.items()) if v]
    data = render(versions, rows)
    require(
        set(data) == {p.name for p in folder.iterdir()}
        and all((folder / n).read_bytes() == b for n, b in data.items()),
        "bad recheck",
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
            "external output required",
        )
        data = render(*raw(lab, study))
        for k, b in data.items():
            write(out / k, b)
        result = json.loads(data["summary.json"])
    else:
        result = verify()
    print(result["runs"], result["corrected"], result["grid"])
