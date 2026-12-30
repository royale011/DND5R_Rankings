"""CM 7.1/7.2: bound advance, messenger and response separately; no assumed alarm probability."""

import json
import subprocess
import sys
from collections import Counter
from itertools import product
from pathlib import Path

from strength.adventure import grid_policy as policy
from strength.adventure import lily_intercept as timing
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import read, require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/lily-relay-20261227"
FEATURES = ("place", "stair", "fly", "closed", "run", "lag", "travel", "move")
BASE = ((30, 34), (20, 30, 40), (True, False), (True, False), (True, False), (0, 1))
SUB = (("solo", "reader", "partner"), (False, True), (False, True))


def inputs():
    pins = json.loads((HERE / "lily_path.json").read_bytes())
    require(len(pins) == 12, "check map or turn data")
    for key, value in pins.items():
        require(digest(read(*key.split("#"))) == value, "reread " + key)
    base = "adventure/adventure-cm.json"
    start = "/adventureData/0/data/7/entries/5/entries/"
    for path, grid, ids in (
        ("9/entries/1", (64, 7, 31), {"216", "223", "23a"}),
        ("10/entries/2/entries/4/entries/1", (70, 6, 14), {"243", "245"}),
    ):
        image = read(base, start + path + "/images/0")
        require(
            image["grid"]
            == {
                "type": "square",
                "size": grid[0],
                "offsetX": grid[1],
                "offsetY": grid[2],
            }
            and ids <= {i["area"] for i in image["mapRegions"]},
            "different map",
        )
    mm = "bestiary/bestiary-mm.json"
    sentry = read(mm, "/monster/151")
    hag = read(mm, "/monster/204")
    require(
        sentry["speed"] == {"walk": 30, "fly": 60}
        and hag["speed"]["walk"] == 30
        and not set(hag["languages"]) & set(sentry["languages"]),
        "review alarm interpreter",
    )
    return {
        "rankEligible": False,
        "pins": digest(pins),
        "trigger": timing.check_sources(),
        "code": {
            x.name: sha(x.read_bytes())
            for x in (
                Path(__file__),
                HERE / "lily_relay.mjs",
                HERE / "grid_geometry.mjs",
                Path(policy.__file__),
            )
        },
    }


def meter(mode, kinds, speed, dash, doors=()):
    # Independent bookkeeping. Test the cost of each candidate whole prefix,
    # not the Javascript step accumulator. Count diagonal pairs anew per turn.
    trace = []
    i = 0
    while i < len(kinds):
        end = i
        for j in range(i + 1, len(kinds) + 1):
            opens = sum(i < k <= j for k in doors)
            allowance = speed * (2 if dash and opens < 2 else 1)
            cost = 5 * (j - i + (sum(kinds[i:j]) // 2 if mode == "alternating" else 0))
            if opens > 2 or cost > allowance:
                break
            end, paid, placed = j, cost, opens
        require(i < end, "impassable")
        trace.append([end, paid, placed])
        i = end
    return trace


def audit(mode, key, record):
    place, stair, fly, closed, run, lag, travel, move = key
    # South of tower, 4 diagonal steps, west to the north T7 door,
    # through both thresholds and into the lounge. Move back up the tower.
    first = [0] + [1] * 4 + [0] * (place - 17)
    last = [0] * (3 + stair // 5)
    route = first + first[::-1] + last
    outgoing = meter(mode, route, 60 if fly else 30, True, (10, 18) if closed else ())
    returner = meter(mode, first[::-1] + last, 30, run)
    within = meter(mode, last[1:], 30, False)
    receipt = next(i for i, t in enumerate(outgoing, 1) if t[0] >= len(first))
    left = receipt - 1 + lag + len(returner)
    right = len(outgoing)
    start = min(left, right)
    together = max(left, right)
    when = travel + move + 1
    expected = {
        "received": receipt,
        "sentry": right,
        "morgan": left,
        "study": when,
        "first": start,
        "joint": together,
        "firstTries": max(0, start - when - 1),
        "jointTries": max(0, together - when - 1),
        "firstTie": max(0, start - when),
        "jointTie": max(0, together - when),
        "trace": outgoing,
        "reply": returner,
        "approach": within,
    }
    policy.consistent(
        all(record[k] == v for k, v in expected.items()),
        "movement, action or turn mismatch",
    )


def verify_lane(stair, order, far, brisk, landing):
    # This is a distinct, deliberately clear lane. Identification is one
    # action. An attempt requires its own action and a free, reached position.
    end = stair + 25
    target = end + (20 if far else 5)
    lead = 0
    back = -5
    info = side = done = False
    spend = 0
    prev = 0
    counts = Counter()
    for turn, actor, start, stop, act in landing["trace"]:
        require(not done and prev <= turn <= prev + 1, "turn overlap")
        prev = turn
        require(
            actor in ("lead", "other")
            and act in ("dash", "move", "identify", "attempt"),
            "unknown step",
        )
        counts[turn, actor] += 1
        require(
            counts[turn, actor] == 1
            and (brisk or act != "dash")
            and 0 <= stop - start <= (60 if act == "dash" else 30),
            "unpaid action",
        )
        if actor == "lead":
            require(
                start == lead and stop <= (target if order == "solo" else end + 5),
                "jumped",
            )
            lead = stop
            if act == "identify":
                require(lead >= end and not info, "unseen")
                info = True
            side = info and order != "solo" and lead == end + 5
        else:
            require(
                order != "solo"
                and start == back
                and (side or stop <= min(lead, end) - 5)
                and stop <= (target if info else end - 5),
                "blocked passage",
            )
            back = stop
        if act == "attempt":
            require(
                info and stop == target and (actor == "other" or order == "solo"),
                "missing study",
            )
            done = True
        spend += stop - start
    require(
        done
        and landing["turn"] == prev
        and spend == target + (end + 10 if order != "solo" else 0),
        "work not reached",
    )
    return prev


def frames():
    script = """import {pathToFileURL} from 'node:url'
    const {routes,sequence}=await import(pathToFileURL(process.argv[1]))
    const fast=[]
    for(const stair of [20,30,40])for(const order of ['solo','reader','partner'])
      for(const far of [false,true])for(const brisk of [false,true])
          fast.push([stair,order,far,brisk,sequence(stair,far,brisk,order)])
    console.log(JSON.stringify([routes(),fast]))"""
    trials, lanes = json.loads(
        subprocess.check_output(
            ["node", "--input-type=module", "-e", script, str(HERE / "lily_relay.mjs")]
        )
    )
    output = {}
    for mode, items in trials.items():
        out = {tuple(v[k] for k in FEATURES): v for v in items}
        require(
            len(items) == len(out)
            and set(out)
            == {
                (*p, t, m)
                for p in product(*BASE)
                for t in ((p[1] + 39) // 30, 3)
                for m in (1, 2)
            },
            "missing rerun",
        )
        output[mode] = out
    decision = policy.choose(output, audit)
    checked = {
        (h, k, f, q): verify_lane(h, k, f, q, result) for h, k, f, q, result in lanes
    }
    require(len(checked) == len(lanes) == 36, "missing approach")
    return decision, output, checked


def panels():
    meta = inputs()
    decision, results, lanes = frames()
    meta.update(decision)
    paths = []
    attempts = []
    for mode in policy.MODES:
        for key, v in sorted(results[mode].items()):
            paths.append(
                {
                    "mode": mode,
                    **{
                        k: (
                            json.dumps(x, separators=(",", ":"))
                            if isinstance(x, list)
                            else x
                        )
                        for k, x in v.items()
                    },
                    "rankEligible": False,
                }
            )
            # Room distance and stair movement in the distributed approach
            # replace, not multiply, the sequential duration assumptions.
            if key[-2:] != (3, 1):
                continue
            for order, far, brisk in product(*SUB):
                tick = lanes[v["stair"], order, far, brisk]
                attempts.append(
                    {
                        "mode": mode,
                        **dict(zip(FEATURES[:-2], key[:-2], strict=True)),
                        "order": order,
                        "far": far,
                        "brisk": brisk,
                        "turn": tick,
                        "first": v["first"],
                        "early": tick < v["first"],
                        "sameTurn": tick == v["first"],
                        "beforeBoth": tick < v["joint"],
                        "rankEligible": False,
                    }
                )
    return meta, paths, attempts


def save_all(out):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "use an external directory",
    )
    meta, rows, attempts = panels()
    out.mkdir()
    meta["tables"] = [
        save(out, k, v, compress=True)
        for k, v in (("approach", rows), ("division", attempts))
    ]
    (out / "evidence.json").write_bytes(encode(meta))
    print(meta["primary"], len(rows), len(attempts))


def verify():
    live, rows, tries = panels()
    receipt = json.loads((PUBLIC / "evidence.json").read_bytes())
    tables = receipt.pop("tables")
    require(receipt == live, "unrecognized access route")
    for (name, n, h), (file, expected) in zip(
        tables, (("approach.csv.gz", rows), ("division.csv.gz", tries)), strict=True
    ):
        require(
            name == file
            and n == len(expected)
            and sha((PUBLIC / file).read_bytes()) == h
            and data(PUBLIC / file)
            == [{k: str(v) for k, v in q.items()} for q in expected],
            "unreplicated clock",
        )


if __name__ == "__main__":
    if len(sys.argv) == 1:
        verify()
    else:
        save_all(Path(sys.argv[1]))
