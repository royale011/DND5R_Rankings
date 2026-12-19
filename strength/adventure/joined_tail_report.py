"""Small matched continuations after clearing both rooms. Keep the full denominator."""

import argparse
import csv
import json
from copy import deepcopy
from pathlib import Path

from . import grid_policy as grid
from . import hall_recheck
from . import joined_archive as store
from . import joined_audit as audit
from . import joined_report as parent
from . import joined_tail as trial
from .aftermath_audit import segment
from .corridor_audit import DRAGON as D
from .corridor_audit import PARTY, distance, point
from .field_profiles import require
from .frontier_crown import validate
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode

PUBLIC = parent.PUBLIC.parent / "joined-return-20261215"


def selected(q):
    return (q["seed"], q["variant"]) in trial.CASES


def key(q):
    return q["seed"], q["mode"], q["control"], q["variant"]


def originals(path):
    with (path / "cases.csv").open(encoding="utf-8-sig") as f:
        expected = {
            (int(r["seed"]), r["variant"])
            for r in csv.DictReader(f)
            if r["pendingDelivery"] == "1"
        }
    require(expected == trial.CASES, "lost outstanding cases")
    return {key(t["input"]): t["observation"] for t in store.restore(path, selected)[1]}


def audit_after(q, r, v):
    eligible = bool(
        r["views"][-1]["cleared"]
        and any(not m[3] for m in r["end"])
        and not r["delivered"]
        and not r["later"]
    )
    require(eligible == (v is not None), "unmatched continuation")
    if not v:
        return
    team = {x[0]: x for x in deepcopy(v["before"])}
    pos = dict(v["initial"])
    mode = q["mode"]
    at = r["now"]
    require(
        not r["gap"]
        and r["dragon"]["bonds"] == "unbound"
        and v["initial"] == r["loc"][:4] + r["loc"][-1:]
        and list(team) == list(PARTY)
        and v["start"] == at
        and v["limit"] == at + q["duration"]
        and at <= v["end"] <= v["limit"]
        and all(t[2:5] == team[t[0]][1:4] and t[7] == team[t[0]][5] for t in r["end"]),
        "wrong state",
    )
    words = audit.archive.verify_words(q, "separate", v["words"])
    dead = {t for t, p in team.items() if p[2]}
    since = {}
    for e in r["events"]:
        if e["kind"] == "mortality" and e["stable"]:
            since[e["id"]] = e["at"]
        if e["kind"] == "after-check" and e["success"]:
            since[e["target"]] = e["at"]
    due = {}
    prone = set()
    assigned = None
    got = None
    raised = False
    hp = r["dragon"]["hp"]
    for e in v["journal"]:
        k, t = e["kind"], e["id"]
        require(
            not got and at <= e["at"] <= v["end"] and t in PARTY and t not in dead,
            "impossible step",
        )
        previous = at
        at = e["at"]
        if k == "stable":
            (raw,) = words.pop(
                ("encounter", 0, "quiet", PARTY.index(t) + 1, "recovery", t, 0)
            )
            require(
                e["since"] == since[t]
                and team[t][1:4] == [0, False, True]
                and at == v["start"]
                and e["hours"] == raw * 4 // 2**32 + 1
                and e["due"] == since[t] + e["hours"] * 3600,
                "bad timer",
            )
            due[t] = e["due"]
            continue
        if k == "wake":
            require(due.pop(t) == at and e["hp"] == 1, "bad recovery")
            team[t][1:4] = [1, False, False]
            prone.add(t)
            continue
        require(team[t][1] > 0, "unconscious actor")
        if k == "appointed":
            require(hp > 0 and at == previous and not assigned, "premature transfer")
            assigned = t
            continue
        require(at == previous + 6, "unpaid action")
        if k == "walk":
            left, carry = (15 if t in prone else 30), 0
            prone.discard(t)
            require(
                e["steps"] and e["start"] == pos[t] and left == e["left"],
                "wrong stride",
            )
            for dest, remaining in e["steps"]:
                a = pos[t]
                if a["zone"] != dest["zone"]:
                    grid.consistent(
                        a["zone"] == "F1"
                        and a["y"] == 0
                        and dest == {**a, "zone": "F2", "y": 1},
                        "skipped threshold",
                    )
                    audit.check_body(dest, pos, set(), t, PARTY)
                    fee, carry = segment(
                        mode,
                        point(a),
                        point(dest),
                        carry,
                        int(any(pos[n] == dest for n in dead)),
                    )
                    grid.consistent(left - fee == remaining >= 0, "free threshold")
                    pos[t] = dest
                else:
                    carry = audit.step(
                        mode, t, pos, set(), dead, dest, carry, left, remaining, PARTY
                    )
                left = remaining
            audit.check_body(pos[t], pos, set(), t, ())
        elif k == "raise":
            require(
                hp == 0
                and not raised
                and not q["control"]
                and t == "Cleric"
                and team[t][4]
                and not e["remaining"]
                and e["accepted"] == q["willing"]
                and e["penalty"] == 4 * int(q["willing"])
                and e["hp"] == int(q["willing"]),
                "illegal return",
            )
            grid.consistent(distance(mode, pos[D], pos[t]) == 5, "distant revival")
            raised = True
            team[t][4] = False
            hp = e["hp"]
            if hp:
                p = pos[D]
                pos[D] = {**p, "x": p["x"] + 1, "y": p["y"] + 1, "w": 1}
            grid.consistent(pos[D] == e["place"], "moved after revival")
        else:
            require(
                k == "take" and hp and assigned == t and e["items"] == audit.ITEMS,
                "false delivery",
            )
            grid.consistent(distance(mode, pos[D], pos[t]) == 5, "no actual receipt")
            got = t
    require(
        not words
        and all(t > v["end"] for t in due.values())
        and (at == v["end"] or v["end"] == v["limit"])
        and v["team"] == list(team.values())
        and v["places"] == [[t, pos[t]] for t in (*PARTY, D)]
        and v["custody"] == [got or D] * 4
        and v["hp"] == hp
        and v["alive"] == bool(hp)
        and (v["outcome"] == "received") == bool(got)
        and v["penalty"] == 4 * int(raised and q["willing"]),
        "wrong endpoint",
    )


def render(path, versions, rows):
    before = originals(path)
    refs = {tuple(k): v for *k, v in versions}
    require(
        len(versions) == len(refs) == 8 and len(before) == 20, "missing matched party"
    )
    pairs = {m: {} for m in grid.MODES}
    outputs = []
    for q, x in zip(trial.schedule(), rows, strict=True):
        validate(q, x, refs[trial.key(q)])
        original = before[key(q)]
        r = x["observation"]
        tail = r.pop("epilogue")
        if "geo" in r:
            parent.geometry(q["mode"], r)
        require(r == original, "prefix changed")
        k = q["seed"], q["control"], q["variant"], q["duration"], q["willing"]
        pairs[q["mode"]][k] = (q, r, tail)
        outputs.append([q, x["edition"], digest(r), tail])
    decision = grid.choose(pairs, lambda m, k, x: audit_after(*x))
    detail = []
    for m, pack in pairs.items():
        if m in decision["quarantined"]:
            continue
        for k, (q, r, v) in pack.items():
            if not v:
                continue
            yes = pack[(*k[:3], 14460, True)][2]
            if q["duration"] == 3600:
                require(
                    v["journal"]
                    == [z for z in yes["journal"] if z["at"] <= v["limit"]],
                    "future clock known",
                )
            elif not q["willing"]:

                def prefix(a):
                    tape = a["journal"]
                    return tape[
                        : next(
                            (i for i, j in enumerate(tape) if j["kind"] == "raise"),
                            len(tape),
                        )
                    ]

                require(prefix(v) == prefix(yes), "unrevealed consent")
            detail.append(
                {
                    "seed": q["seed"],
                    "grid": m,
                    "variant": q["variant"],
                    "duration": q["duration"],
                    "willing": int(q["willing"]),
                    "start": v["start"],
                    "end": v["end"],
                    "seconds": v["end"] - v["start"],
                    "outcome": v["outcome"],
                    "actual": int(r["delivered"]),
                    "hp": v["hp"],
                    "recipient": (
                        v["custody"][0] if v["outcome"] == "received" else None
                    ),
                    "costDI": sum(e["kind"] == "raise" for e in v["journal"]),
                    "conditional": 45
                    + 45 * int(v["alive"])
                    + 10 * int(v["outcome"] == "received"),
                }
            )
    data = {
        "inputs.json": encode([versions, trial.label()]),
        "results.jsonl": b"".join(encode(x) + b"\n" for x in outputs),
        "cases.csv": parent.csv(detail),
    }
    data["summary.json"] = encode(
        {
            "rankEligible": False,
            "runs": len(outputs),
            "continued": len(detail),
            "grid": decision,
            "base": sha((path / "summary.json").read_bytes()),
            "files": {k: sha(b) for k, b in data.items()},
            "check": sha((HERE / "joined_tail_report.py").read_bytes()),
        }
    )
    return data


def verify(path=PUBLIC, base=parent.PUBLIC):
    versions, plan = json.loads((path / "inputs.json").read_bytes())
    require(digest(plan) == digest(trial.label()), "changed branches")
    previous = originals(base)
    rows = []
    for b in (path / "results.jsonl").read_bytes().splitlines():
        q, edition, proof, v = json.loads(b)
        r = previous[key(q)]
        require(digest(r) == proof, "wrong parent")
        rows.append(
            {
                "input": q,
                "edition": edition,
                "observation": {**r, "epilogue": v},
                "rankEligible": False,
            }
        )
    data = render(base, versions, rows)
    require(
        set(data) == {p.name for p in path.iterdir()}
        and all((path / k).read_bytes() == v for k, v in data.items()),
        "changed results",
    )
    return json.loads(data["summary.json"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--generate", nargs=3, type=Path)
    a = p.parse_args()
    if a.generate:
        source, base, out = a.generate
        require(
            not out.exists() and not out.resolve().is_relative_to(ROOT),
            "external output required",
        )
        files = render(base, *hall_recheck.raw(source, trial))
        for k, v in files.items():
            write(out / k, v)
        print(json.loads(files["summary.json"])["continued"])
    else:
        print(verify()["continued"])
