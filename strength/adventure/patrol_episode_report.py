"""One opening, independent continuations. Aggregate the rescue and life ledgers separately."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from pathlib import Path

from strength.adventure import grid_policy as grids
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode

if __package__:
    from . import patrol_episode as score
    from . import patrol_support_runs as study
else:
    import patrol_episode as score
    import patrol_support_runs as study

prior = study.earlier.prior
base = prior.base
PUBLIC = ROOT / "docs/work-notes/patrol-episode-20261226"
TAPE = "help.jsonl.xz"
POLICY = study.earlier.ARMS + study.ARMS


def verify_move(grid, op, arm, activity):
    conflict, requests, receipt, later, woke = activity
    require(
        woke in (0, 1)
        and later >= 0
        and (not conflict or conflict[0] in ("occupied", "dance", "area")),
        "invalid contact",
    )
    moment = 0
    for i, (tick, actor, pos, point, stable, ready) in enumerate(requests):
        require(
            tick > moment
            and actor == op
            and pos in range(10)
            and stable in (0, 1)
            and ready in (0, 1)
            and tuple(point) in study.moves.floor
            and (not ready or i == len(requests) - 1),
            "wrong owner",
        )
        moment = tick
    require(bool(receipt) == bool(requests and requests[-1][-1]), "unpaid turn")
    if not receipt:
        require(not later and not woke, "phantom healing")
        return
    order, walk, allies, foes, hit = receipt
    require(
        requests[-1] == order
        and 4 <= hit <= 18
        and (not conflict or conflict[3] and conflict[1] >= moment),
        "wrong duration",
    )
    route, i, feet, phase = walk
    plan = (tuple(map(tuple, route)), i, feet, phase)
    a, b = frozenset(map(tuple, allies)), frozenset(map(tuple, foes))
    goal = tuple(order[3])
    require(
        plan == study.moves.route(grid, goal, a, b, arm == "cross"),
        "different movement",
    )
    study.moves.audit(grid, goal, a, b, plan)


def packet(g, who, arm, activity, point, terminal, reg, frame, expected=None):
    end, after = frame[1]
    base.admit("contact", reg, frame, False)
    if end == "incapacitated":
        require(terminal and terminal[0] == after[0], "unknown agency")
    else:
        require(not terminal, "wrong terminal")
    if who is not None:
        if arm in study.ARMS:
            require(arm in study.ARMS and activity is not None, "missing movement log")
        else:
            prior.control(g, who, arm, activity)
    if expected is not None:
        require(
            expected[1][0] == "incapacitated"
            and point
            and point[0] == expected[1][1][0]
            and (point[1] >> 4, point[2] >> 4) == tuple(expected[1][1][2:4]),
            "lost prior stop",
        )
    return [reg, frame, terminal, activity]


def join(case, original, mounted, replays, paths, labels):
    hero = case[1].index(0)
    others = [case[1].index(x + 1) for x, cls in enumerate(case[2]) if cls == "Paladin"]
    old = {(i, h, g, person): v for i, h, g, person, v in mounted}
    primary = {(i, h, g, arm): rest for i, h, g, arm, *rest in replays}
    runs = {(i, h, g): [a, v] for i, h, g, a, v in paths}
    require(
        len(primary) == len(replays)
        and len(runs) == len(paths)
        and len(old) == len(mounted),
        "duplicate observation",
    )
    visited = set()
    for i, h, g, policy, s, *t in original:
        if policy != "respond":
            continue
        require((g, i) not in visited, "duplicate seat")
        visited.add((g, i))
        crew = others + ([hero] if labels[i] in prior.play.TARGETS else [])
        holder = crew[0] if crew else None
        fresh = {}
        if holder is not None:
            slots = old.pop((i, h, g, holder))
            # Only the ally-first condition is used; never count a second
            # owner's alternative as an additional trial.
            for extra in crew[1:]:
                old.pop((i, h, g, extra))
            for name, log, reg, frame in slots:
                if name == "check":
                    require([reg, frame] == [s[:11], t], "different control")
                else:
                    fresh[name] = [log, reg, frame]
        trace = {}
        for key in study.earlier.ARMS:
            if key != "ground" and holder is None:
                continue
            who = None if key == "ground" else holder
            old_log, prev, before = (None, s[:11], t) if key == "ground" else fresh[key]
            marker = None
            if before[1][0] == "incapacitated":
                a, point, kind, log, recent, after = primary.pop((i, h, g, key))
                require(a == who and point[0] == before[1][1][0], "wrong comparison")
                if kind != "due":
                    require(
                        [old_log, prev, before] == [log, recent, after], "early change"
                    )
                else:
                    require(
                        who is not None
                        and not old_log[2]
                        and not old_log[0]
                        and (after[1][1][0] > point[0] or point[0] == 60),
                        "late action without time",
                    )
                stop = point if kind != "due" else final_point(point, after)
                trace[key] = packet(
                    g,
                    who,
                    key,
                    log,
                    point,
                    stop if after[1][0] == "incapacitated" else None,
                    recent,
                    after,
                    before,
                )
                marker = (kind, point[0])
            else:
                trace[key] = [prev, before, None, old_log]
            yield i, h, g, key, who, trace[key], marker
        if holder is not None:
            who, options = runs.pop((i, h, g))
            require(who == holder, "wrong actor")
            for arm, values in zip(study.ARMS, options, strict=True):
                k, info, note, reg, final = values
                require(k == arm and len(note) in (0, 1, 2), "wrong exercise")
                if not info[2]:
                    require([reg, final] == [s[:11], t], "changed without payment")
                mark = None
                if note:
                    point, tag = note[0]
                    mark = (tag, point[0])
                    require(
                        (
                            tag == "due"
                            or (final[1][0] == "incapacitated" and point == note[-1])
                        )
                        and (len(note) == 2) == (final[1][0] == "incapacitated"),
                        "missing outcome",
                    )
                packet(
                    g,
                    who,
                    k,
                    info,
                    None,
                    note[1] if len(note) == 2 else None,
                    reg,
                    final,
                )
                yield (
                    i,
                    h,
                    g,
                    k,
                    who,
                    [reg, final, note[1] if len(note) == 2 else None, info],
                    mark,
                )
        else:
            for k in POLICY[1:]:
                yield i, h, g, k, None, trace["ground"], None
    require(
        not primary and not runs and not old and len(visited) == 82, "surplus input"
    )


def final_point(original, frame):
    # A party may fall again after the previously skipped member acts.
    # Requiring fresh evidence prevents the previous checkpoint from discharging it.
    if frame[1][0] != "incapacitated":
        return None
    require(len(original) == 12 and original[-1], "need new cause evidence")
    return original[-1]


def results(folder):
    counts = defaultdict(Counter)
    samples = []
    movements = {g: {} for g in grids.MODES}
    causes = defaultdict(Counter)
    deck = {
        int(z["index"]): z["identity"]
        for z in data(prior.parent.play.archived.checks.PUBLIC / "parties.csv")
    }
    with (
        lzma.open(folder / TAPE) as stream,
        lzma.open(base.PUBLIC / base.TAPE) as native,
        lzma.open(prior.PUBLIC / prior.TAPE) as share,
    ):
        for j, case in enumerate(prior.play.trace.replay.model.fresh()):
            seed, ori = json.loads(next(native))
            stamp, horse = json.loads(next(share))
            n, old, path = json.loads(next(stream))
            require(seed == stamp == case[0] == n, "different opening")
            opening = {}
            for i, h, g, k, who, (status, obs, terminal, act), mark in join(
                case, ori, horse, old, path, deck
            ):
                route = f"{seed}/{i}/{g}/{k}"
                possible = score.incomplete_support(
                    deck[i], case[2], mounted=who is not None
                )
                tally, reason = score.summarize(
                    route, status, obs, terminal, who, k, act, possible
                )
                delayed = bool(mark and mark[0] == "due")
                charge = bool(act and act[2])
                stay = int(
                    charge and k == "stay" and act[2][1][0][0] != act[2][1][0][-1]
                )
                tally.update(
                    activated=int(charge),
                    later=int(delayed),
                    laterUsed=int(delayed and charge),
                    laterUp=int(delayed and bool(act[4])),
                    laterRescue=int(delayed) * tally["rescued"],
                    remained=stay,
                )
                if who is not None and k in study.ARMS:
                    movements[g][j, i, k] = (who, act)
                if delayed:
                    samples.append(
                        {
                            "seed": seed,
                            "grid": g,
                            "index": i,
                            "arm": k,
                            "holder": who,
                            "at": mark[1],
                            "after": obs[1][1][0],
                            "used": int(charge),
                            "ready": int(bool(act[4])),
                            "next": int(act[3] > 0),
                            "rescued": tally["rescued"],
                            "reason": reason,
                        }
                    )
                opening[i, g, k] = tally
                cause = causes[g, k, reason]
                cause.update(tally)
            require(len(opening) == 41 * 2 * len(POLICY), "missing attempt")
            for (i, g, k), row in opening.items():
                old = opening[i, g, "ground"]
                ref = opening[0, g, k]
                ref_old = opening[0, g, "ground"]
                dt = row["observed"] - old["observed"]
                complete = not row["conflict"] and not ref["conflict"]
                delta = dt - ref["observed"] + ref_old["observed"]
                for batch in ("all", "ab"[j // 286]):
                    outcome = counts[g, k, i, batch]
                    outcome.update(row)
                    outcome.update(
                        plus=max(dt, 0),
                        minus=max(-dt, 0),
                        common=int(complete),
                        checkedChange=int(complete) * delta,
                        net=row["rescued"] - ref["rescued"],
                        low=row["rescued"]
                        - ref["rescued"]
                        - (ref["taskOpen"] if i else 0),
                        high=row["rescued"]
                        - ref["rescued"]
                        + (row["taskOpen"] if i else 0),
                    )
        require(
            not stream.read(1) and not native.read(1) and not share.read(1), "surplus"
        )

    def ruler(g, key, entry):
        who, steps = entry
        verify_move(g, who, key[-1], steps)

    decision = grids.choose(movements, ruler)
    table = []
    for (g, arm, i, b), t in sorted(counts.items()):
        require(
            t["n"] == (572 if b == "all" else 286)
            and t["rescued"] + t["ended"] + t["taskOpen"] == t["n"] * 3
            and t["low"] <= t["net"] <= t["high"]
            and (i != 0 or t["net"] == t["low"] == t["high"] == 0),
            "unverified aggregate",
        )
        table.append(
            dict(
                grid=g,
                policy=arm,
                index=i,
                batch=b,
                identity=deck[i],
                **t,
                rankEligible=False,
            )
        )
    rows = [
        dict(grid=g, policy=arm, reason=reason, **v)
        for (g, arm, reason), v in sorted(causes.items())
    ]
    return {"seats": table, "stops": rows, "extra": samples}, decision


def meta(folder):
    return {
        "schema": "supported-window-1",
        "rankEligible": False,
        "signed": [
            sha((a / "evidence.json").read_bytes())
            for a in (prior.PUBLIC, base.PUBLIC, score.aid_inventory.PUBLIC)
        ],
        "programs": study.signature()
        | {
            p.name: sha(p.read_bytes())
            for p in map(Path, (__file__, score.__file__, score.episode.__file__))
        },
        "conditions": prior.play.rules(),
        "history": sha((folder / TAPE).read_bytes()),
    }


def publish(a, b, out):
    signed = [prior.play.rules(), sha((prior.PUBLIC / "evidence.json").read_bytes())]
    require(
        json.loads((a / "inputs.txt").read_bytes())
        == [sha(Path(study.earlier.__file__).read_bytes()), *signed]
        and json.loads((b / "inputs.json").read_bytes())
        == [study.signature(), *signed],
        "unmatched raw series",
    )
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "external",
    )
    out.mkdir()
    with lzma.open(out / TAPE, "wb", preset=4) as f:
        for seed, *_ in prior.play.trace.replay.model.fresh():
            one, x = json.loads((a / f"{seed}.json").read_bytes())
            two, y = json.loads((b / f"{seed}.json").read_bytes())
            require(one == two == seed, "different roster")
            f.write(encode([seed, x, y]) + b"\n")
    items, selected = results(out)
    receipt = meta(out)
    receipt.update(distance=selected, files=[save(out, k, v) for k, v in items.items()])
    (out / "evidence.json").write_bytes(encode(receipt) + b"\n")


def verify(folder=PUBLIC):
    receipt = json.loads((folder / "evidence.json").read_bytes())
    files = receipt.pop("files")
    grid = receipt.pop("distance")
    require(receipt == meta(folder), "source mismatch")
    tables, actual = results(folder)
    require(encode(actual) == encode(grid), "inconsistent measurement")
    for (k, v), (name, n, pin) in zip(tables.items(), files, strict=True):
        require(
            k == name.split(".")[0]
            and n == len(v)
            and sha((folder / name).read_bytes()) == pin
            and data(folder / name)
            == [{s: str(t) for s, t in row.items()} for row in v],
            "wrong report " + k,
        )
    require(
        {p.name for p in folder.iterdir()}
        == {"evidence.json", TAPE, *(k + ".csv" for k in tables)},
        "surplus files",
    )
    return len(tables["seats"])


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 3:
        publish(*args)
    else:
        print(verify(*args))
