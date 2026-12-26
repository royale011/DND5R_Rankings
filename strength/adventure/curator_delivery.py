"""Audit the direct after-hours approach separately from acquisition and actual handoff."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

from strength.adventure import curator_route as attempt
from strength.adventure import gala_follow, gemstone_audit
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

audit = attempt.access
fork = audit.ENTRY
PUBLIC = ROOT / "docs/work-notes/curator-door-20261226"
TAPE = "doors.jsonl.xz"
RUNS = {
    "bay-grasp-service-mundane": "00b89a1451217bb46db3996c2fa022c630a99d05199e3db73eaaebc02eb9e760",
    "bay-grasp-service-wand": "ef4e6cbf7a0e391029365f37ccdd1d3521cec2aff048005efd56f7e4bba37777",
}


@lru_cache(None)
def bind(label):
    return RUNS[label], digest(attempt.driver(label))


def sight(v, old, state, packet):
    # The observed rejection or return at the desk is immutable. The
    # rerun branches only after the last fact available before setting off.
    task = packet["expedition"]
    details = task["detour"]
    runner = fork.GUEST
    ac = state["ac"]
    history = v["storage"]["response"]["journal"]
    previous = old["storage"]["response"]["journal"]
    left = [
        z for z in previous if z["at"] <= state["decision"] and z["event"] != "stall"
    ]
    require(
        history[:-1] == left
        and history[-1] == {"actor": runner, "at": state["arrival"], "event": "stall"}
        and v["check"] == old["check"]
        and v["storage"]["contacts"] == old["storage"]["contacts"]
        and v["storage"]["armor"] == ac == task["actualArmor"]
        and v["storage"]["at"]["holder"]
        == (runner if ac == 15 else old["storage"]["at"]["holder"])
        and v["gate"]["clearance"]
        and v["gate"]["fixed"]
        and v["night"]["downline"],
        "moved earlier evidence",
    )
    for k in ("given", "target", "before", "after", "die", "until"):
        require(
            v.get("gift", {}).get(k) == old.get("gift", {}).get(k), "new inspiration"
        )
    require(
        next((u[0] for u in v["responseLog"] if u[2] == "take-post"), 0)
        == state["guide"]
        and next(u[0] for u in v["night"]["steps"] if u[2] == "lower") == state["line"]
        and [s[0] for s in v["night"]["steps"] if s[1] == task["prep"]["agent"]][-1]
        == state["ground"]
        and v["gate"]["milestones"][0]
        == dict(t=fork.PLAY, key="launch", **{"from": "west-lock", "to": "gallery"}),
        "missing passage",
    )
    private = v["privy"]
    if ac == 15:
        require(
            [z[2] for z in private[:4]]
            == ["meet-stalls", "unpack-at-stalls", "give-at-stalls", "dress-at-stalls"]
            and [z[0] for z in private[:4]] == [7206, 7212, 7218, 7278]
            and [z[4] for z in private[:4]]
            == ["loan-bag", "loan-bag", task["prep"]["agent"], runner],
            "remote trade",
        )
        private = private[4:]
    elif ac == 16:
        require(
            v["ward"]["remaining"] == 1 and v["ward"]["payment"] == [[runner, 6, 1]],
            "spell benefit lost",
        )
    if details["study"]:
        readAt, actor, action, where, *_ = private[0]
        require(
            actor == runner
            and action == "read-roster"
            and where == "V15"
            and max(7200, state["worn"] or 0) + 60 <= readAt <= 7470,
            "reading while dressing or walking",
        )
        private = private[1:]
    pairs = details["pairs"]
    require(
        details["holder"] == runner
        and details["key"]
        and details["passCard"]
        and (details["map"] or not details["study"])
        and details["post"] == "pedestal"
        and details["budget"] == [30, 30]
        and details["window"] == "door-two"
        and not details["climb"]
        and [t[2] for t in private]
        == ["stage-aisle"] + ["hide-before-door"] * len(pairs) + ["unlock-gallery"]
        and [t[0] for t in private]
        == [7476, 7482] + ([7488] if len(pairs) == 2 else []) + [7500]
        and private[-1][6] == {"feet": 30, "key": True, "pass": True}
        and all(y[1] == runner and y[5] == ac for y in private)
        and private[0][6] == {"from": "V15", "to": "north-turn"},
        "missing unlock or resources",
    )
    for i, ((a, b), e) in enumerate(zip(pairs, private[1:-1], strict=True)):
        require(
            e[6] == {"a": a, "b": b, "success": max(a, b) >= 10}
            and (max(a, b) >= 10) == (i == len(pairs) - 1)
            and bool(b) == details["study"],
            "wrong hide or unearned knowledge",
        )


def collect(readback):
    totals = defaultdict(Counter)
    matched = {}
    rows = []
    for (row, old, _, choice), n, profile, case in attempt.inputs():
        grid, seed, arm = row["grid"], int(row["seed"]), row["arm"]
        key = grid, seed, arm, n, profile
        require(key not in matched, "duplicate assessment")
        values = [None, None]
        proof = None
        if case is not None:
            label, q, (record, opening, hall, roof, exit) = case
            body = readback(attempt.tag(label), q)
            sight(body, old, choice, q)
            gemstone_audit.check(
                record, "pass", opening, hall, roof, exit, ac=choice["ac"]
            )
            gemstone_audit.observe(
                record, hall, roof, exit, q, body, binding=bind(label)
            )
            low, high = gala_follow.leaf(body)
            require(0 <= low <= high <= 1, "invalid measurement")
            values = [body["award"][k] for k in ("handoff", "free")]
            # Conditional direct passage has already been paid. No time is
            # added to the pursuit for failures in another approach.
            proof = digest(
                [
                    body["gate"]["milestones"],
                    body["night"]["steps"],
                    body["galleryHits"],
                    values,
                ]
            )
        matched[key] = proof, values
        totals[grid, arm, profile].update(
            n=1,
            atCase=int(case is not None),
            unseen=int(case is None),
            delivered=int(values[0] == 75),
            free=int(values[1] == 25),
            pending=int(values[0] is None),
            separate=int(values[0] == 75 and values[1] is None),
        )
    changes = []
    for (grid, seed, arm, n, profile), (p, x) in matched.items():
        if profile == "studied":
            previous, _y = matched[grid, seed, arm, n, "both"]
            require(
                not previous or previous == p,
                "crossed outcomes after identical approaches",
            )
            if p and not previous:
                changes.append(
                    {
                        "grid": grid,
                        "seed": seed,
                        "arm": arm,
                        "roll": n,
                        "delivered": int(x[0] == 75),
                        "free": int(x[1] == 25),
                        "rankEligible": False,
                    }
                )
    for (grid, arm, profile), v in sorted(totals.items()):
        require(v["n"] == 64 and v["atCase"] + v["unseen"] == 64, "missing trial")
        rows.append(
            {"grid": grid, "arm": arm, "profile": profile, **v, "rankEligible": False}
        )
    require(len(rows) == 12, "missing control")
    return {"results": rows, "extra": changes}


def meta(out):
    return {
        "rankEligible": False,
        "programs": {
            t.name: sha(t.read_bytes())
            for t in (
                Path(__file__),
                Path(attempt.__file__),
                Path(audit.__file__),
                attempt.HERE / "curator_steps.js.inc",
                attempt.HERE / "curator_driver.js.inc",
            )
        },
        "bindings": {k: bind(k) for k in RUNS},
        "source": audit.authority(),
        "vertices": audit.GRID.choose(
            {g: {"door": audit.WALK} for g in audit.GRID.MODES}, audit.audit
        ),
        "receipts": sha((out / TAPE).read_bytes()),
    }


def publish(root, out):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "external directory",
    )
    out.mkdir()
    pending = {
        (attempt.tag(k), q.stem)
        for k in RUNS
        for q in (root / attempt.tag(k)).glob("*.json")
    }
    with lzma.open(out / TAPE, "wb", preset=4) as f:

        def receipt(label, q):
            token = digest(q)
            pending.remove((label, token))
            result = json.loads((root / label / (token + ".json")).read_bytes())
            require(encode(result.pop("q")) == encode(q), "changed request")
            f.write(encode([label, token, result]) + b"\n")
            return result | {"q": q}

        tables = collect(receipt)
    require(not pending, "unused or duplicate receipt")
    (out / "evidence.json").write_bytes(
        encode(meta(out) | {"tables": [save(out, k, v) for k, v in tables.items()]})
        + b"\n"
    )


def verify(folder=PUBLIC):
    info = json.loads((folder / "evidence.json").read_bytes())
    tables = info.pop("tables")
    require(encode(meta(folder)) == encode(info), "changed programme")
    with lzma.open(folder / TAPE) as f:

        def receipt(label, q):
            old, key, v = json.loads(next(f))
            require(old == label and key == digest(q), "foreign receipt")
            return v | {"q": q}

        records = collect(receipt)
        require(not f.read(1), "orphan record")
    for (k, v), (name, n, h) in zip(records.items(), tables, strict=True):
        require(
            name == k + ".csv"
            and n == len(v)
            and sha((folder / name).read_bytes()) == h
            and data(folder / name)
            == [{key: str(x) for key, x in t.items()} for t in v],
            "wrong result",
        )
    return sum(z[1] for z in tables)


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 2:
        publish(*args)
    else:
        print(verify(*args))
