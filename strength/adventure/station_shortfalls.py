"""Reconstruct only exceptional stops, preserving the original clock and repeating the identical roll addresses."""

import json
import lzma
import sys
from collections import Counter
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import patch

from strength.adventure import (
    ability_outcomes,
    choice_station,
)
from strength.adventure import continuation_audit as trial
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

if __package__:
    from . import continuation_review as broad
    from . import station_options as option
else:
    import continuation_review as broad
    import station_options as option

PUBLIC = ROOT / "docs/work-notes/fort-continuations-20261226"
TAPE = "events.jsonl.xz"
ARMS = {
    "after": ("prior",),
    "courtyard": ("prior", "yard"),
    "cap": ("prior", "longer", "step", "force", "thunder", "axe"),
    "unseen": ("prior",),
}


def checked(g):
    # Record availability only. Positive slots do not certify remaining
    # reagents, contact, consent, willingness, or a successful revival.
    return [
        g.tick,
        g.soldiers[0].hp,
        int(g.soldiers[0].dead),
        int(g.soldiers[0].stable),
        bool(g.room.gate.blocked),
        g.keeper,
        sorted(g.station.withdrawn),
        list(g.goods.gems),
        [
            [
                p.i,
                p.active,
                p.hp,
                bool(p.life.dead),
                bool(p.awake),
                p.level("Cleric"),
                p.divine,
                "Revivify" in p.available,
                p.slot(3),
                "Raise Dead" in p.available,
                p.slot(5),
            ]
            for p in g.party[:4]
        ],
    ]


def make(cfg, case, job):
    _j, origin, style, name, grid, _part = job
    _, _, boards, cost = cfg[0]
    f = trial.trial.positions if origin == "original" else trial.same_origin.archers
    [row] = [t for t in f(cfg, case) if t[:2] == (style, name)]
    _role, _tag, _i, key, crew, seat, gear = row
    args = crew, seat, case[0], grid, key, cost, boards[grid], gear, "respond"
    return args


def one(args, job, policy):
    _, _, role, tag, _, part = job
    seat = args[1]
    addr = trial.AREA.address
    meet = choice_station.Delivery.assessment

    def address(g, k):
        raw = addr(g, k)
        require(raw.startswith("fort/"), "wrong address")
        return raw if not part else f"{raw}/station-repeat/{part}"

    records = []

    def witness(g, subject):
        outcome = meet(g, subject)
        if g.finished == "cleared":
            records.append(checked(g))
        return outcome

    events = []
    log = []
    with (
        patch.object(trial.AREA, "address", address),
        patch.object(choice_station.Delivery, "assessment", witness),
        option.explore(policy, events),
        trial.trial.try_role(role, seat, tag) if role != "reserve" else nullcontext({}),
        trial.test.pilot.supply.charges(),
    ):
        z = trial.verify(args, "prior", log)
    require(
        len(log) == 1 and all(r == records[0] for r in records),
        "different first clearance",
    )
    if policy == "yard":
        # The saved field may be reconstructed once for the continuation.
        # Count identical paid legs once, not as additional movement.
        events = list({digest(e): e for e in events}.values())
    return [policy, z, log[0], events, records[0] if records else None]


def run(src, reference, out):
    option.source()
    cfg = trial.test.bridge.setup(src)
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "external",
    )
    out.mkdir()
    with lzma.open(out / TAPE, "wb", preset=4) as f:
        for job, kind, case, baseline, expected in pending(reference):
            args = make(cfg, case, job)
            try:
                results = [one(args, job, p) for p in ARMS[kind]]
                require(
                    encode(results[0][1:3]) == encode([baseline, expected]),
                    "old stop did not reproduce",
                )
            except Exception as e:
                raise ValueError((job, kind)) from e
            f.write(encode([job, kind, results]) + b"\n")
    rows = report(reference, out)
    saved = save(out, "review", rows)
    (out / "evidence.json").write_bytes(
        encode(meta(reference, out) | {"table": saved}) + b"\n"
    )
    print(saved)


def pending(reference):
    selected = {job_number(x): x["category"] for x in data(reference / "cases.csv")}
    for j, case, x, y, out in broad.stream(reference):
        seed, seat, rows = out
        require(seed == case[0] and seat == case[1].index(0), "other position")
        for (label, role, name, scenes), prior in zip(rows, x[2] + y[2], strict=True):
            for (g, stamp, first, events), s in zip(scenes, prior[4], strict=True):
                require(stamp == digest([s[1], s[4]]), "new rolls")
                seq = [[s[1][0], *v] for _, v, _ in s[4]] or [s[1]]
                for n, (receipt, z) in enumerate(zip(events, seq, strict=True)):
                    key = (j, label, role, name, g, n)
                    if key in selected:
                        yield key, selected.pop(key), case, z, [first, *receipt]
    require(not selected, "missing replays")


def job_number(x):
    return (
        int(x["opening"]),
        x["origin"],
        x["style"],
        x["name"],
        x["grid"],
        int(x["part"]),
    )


def meta(base, out):
    return {
        "code": sha(Path(__file__).read_bytes()),
        "source": option.source(),
        "decision": sha(Path(option.__file__).read_bytes()),
        "prior": sha((base / "evidence.json").read_bytes()),
        "tape": sha((out / TAPE).read_bytes()),
        "rankEligible": False,
    }


def report(reference, folder):
    output = []
    with lzma.open(folder / TAPE) as f:
        for required, raw in zip(pending(reference), f, strict=True):
            job, kind, case, baseline, expected = required
            key, tag, series = json.loads(raw)
            require(
                list(job) == key
                and kind == tag
                and series[0][1:3] == [baseline, expected]
                and [x[0] for x in series] == list(ARMS[kind]),
                "wrong choice",
            )
            for policy, z, log, events, history in series:
                require(z[0] == baseline[0] and log[0] == expected[0], "new approach")
                outcome = ability_outcomes.proof(z, case[1].index(0))
                latest = log[-1][1] if log[-1] else None
                totals = Counter()
                for e in events:
                    k, _tick = e[:2]
                    if k == "withdraw":
                        points = tuple(map(tuple, e[3]))
                        cost, _ = option.board.travel(job[4], points)
                        require(
                            e[4] == cost and 0 < cost <= 30 and policy == "yard",
                            "free movement",
                        )
                        totals.update(walked=cost, escaped=int(e[-1]))
                    elif k in ("force", "thunder", "axe"):
                        require(k == policy, "other attack")
                        if k == "force":
                            require(e[4] == (e[3] + 7 >= 25), "wrong skill")
                            totals["door"] += e[4]
                        else:
                            _, _, _, face, sound, cut, hp, left = e
                            require(
                                left == max(hp - sound - cut, 0)
                                and (policy == "axe" or not cut)
                                and bool(sound) == (face + 7 >= 17),
                                "unpaid breach",
                            )
                            totals["door"] += int(left == 0)
                        totals["attempts"] += 1
                    elif k == "advance":
                        require(0 <= e[-1] <= 10, "movement")
                        totals["step"] += e[-1]
                    else:
                        require(k in ("old", "end"), "unknown action")
                if kind == "cap" and policy != "prior":
                    require(
                        events
                        and events[0][0] == "old"
                        and events[-1][0] == "end"
                        and events[0][1] == expected[-1][1]["tick"]
                        and 1 <= events[-1][1] - events[0][1] <= 100,
                        "different stopping point",
                    )
                nor = latest["norDead"] if latest else history[2] if history else ""
                direct = int(
                    bool(
                        history
                        and any(
                            a[4]
                            and (
                                a[6]
                                or a[7]
                                and a[8]
                                and sum(history[7])
                                or a[9]
                                and a[10]
                            )
                            for a in history[8]
                        )
                    )
                )
                output.append(
                    {
                        "seed": case[0],
                        "origin": job[1],
                        "style": job[2],
                        "name": job[3],
                        "grid": job[4],
                        "repeat": job[5],
                        "case": kind,
                        "rule": policy,
                        "steps": totals["step"],
                        "walk": totals["walked"],
                        "escaped": totals["escaped"],
                        "attempts": totals["attempts"],
                        "opened": totals["door"],
                        "end": latest["stop"] if latest else "initial",
                        "round": latest["tick"]
                        if latest
                        else history[0]
                        if history
                        else "",
                        "lostNor": nor,
                        "possibleRecovery": direct,
                        "delivery": outcome["finish"],
                        "safe": outcome["saved"],
                        "dead": outcome["dead"],
                        "unknown": outcome["open"],
                        "rankEligible": False,
                    }
                )
    return output


def verify(folder=PUBLIC, reference=broad.PUBLIC):
    manifest = json.loads((folder / "evidence.json").read_bytes())
    name, n, h = manifest.pop("table")
    require(
        encode(manifest) == encode(meta(reference, folder))
        and name == "review.csv"
        and sha((folder / name).read_bytes()) == h,
        "wrong roll",
    )
    rows = report(reference, folder)
    require(
        n == len(rows)
        and data(folder / name) == [{k: str(v) for k, v in t.items()} for t in rows],
        "branch outcomes",
    )
    return n


if __name__ == "__main__":
    if len(sys.argv) > 1:
        run(*map(Path, sys.argv[1:]))
    else:
        print(verify())
