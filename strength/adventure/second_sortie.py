"""Keep an actual fresh engagement distinct from a paid journey or an unobserved continuation."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from pathlib import Path

from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode

if __package__:
    from . import back_on_trail as field
else:
    import back_on_trail as field

PUBLIC = ROOT / "docs/work-notes/trail-return-20261225"
TAPE = "engagements.jsonl.xz"
ORDER = field.ARRIVAL
trial = field.test


def admissible(arm, option, truth):
    harm, result = option
    require(len(harm) == len(arm[6]), "missing mishap")
    for loss, party in zip(arm[6], harm, strict=True):
        require(
            3 <= loss <= 30
            and len(party) == 4
            and all(
                v >= 0
                and dead in (0, 1)
                and dying in (0, 1)
                and not (dead and dying)
                and (not (dead or dying) or not v)
                for v, dead, dying in party
            ),
            "unreported losses",
        )
    require(
        (result is not None) == bool(arm[5] == "on" and truth == "active"),
        "assumed return",
    )
    return result


def inspect(folder, care):
    sums = defaultdict(Counter)
    draws = defaultdict(set)
    records = []
    with (
        lzma.open(folder / TAPE) as f,
        lzma.open(field.trip.road.PUBLIC / field.trip.road.TAPE) as first,
    ):
        for j, case, plan in field.candidates(care):
            tag, all_steps = json.loads(next(first))
            seed, entries = json.loads(next(f))
            require(seed == case[0] == tag, "new scenario")
            before = {
                (i, g): (hand, summary, battle)
                for i, hand, g, arm, summary, _, battle, *r in all_steps
                if arm == "respond"
            }
            for entry, (ix, h, g, operator, t, capture, members) in zip(
                entries, plan, strict=True
            ):
                (
                    seat,
                    num,
                    grid,
                    signature,
                    actor,
                    at,
                    checks,
                    snapshot,
                    prior,
                    results,
                ) = entry
                require(
                    [seat, num, grid, signature, actor, at]
                    == [ix, h, g, capture, operator, t],
                    "wrong party or resources",
                )
                original, stamp, (end, after) = before[ix, g]
                require(
                    original == h
                    and stamp[3:5] == [15, 0]
                    and prior[1] == stamp[2]
                    and not prior[1] & prior[2],
                    "lost passengers",
                )
                status, turn, hitpoints, seen = snapshot
                if status == "prior":
                    require(
                        t + 1 >= after[0] and snapshot[1:] == [None] * 3,
                        "interrupted original fight",
                    )
                elif status == "active":
                    require(
                        t + 1 == turn == seen[0]
                        and turn <= after[0]
                        and seen[8]
                        and hitpoints
                        and (seen[1] & ~stamp[2] or seen[4]),
                        "early exit",
                    )
                    field.trip.road.health(seen)
                else:
                    require(status == end and seen == after, "premature stopping claim")
                for rule, attempt, outcome in zip(ORDER, checks, results, strict=True):
                    holder = attempt[4]
                    bill = [
                        prior[0],
                        t,
                        list(range(4)),
                        holder,
                        0,
                        [[p[:14], p[:14]] for p in members],
                    ]
                    require(
                        attempt
                        == field.trip.landing(g, bill, operator, "slot", seed, rule),
                        "wrong destination or cost",
                    )
                    result = admissible(attempt, outcome, status)
                    continued = bool(result and result[0] == "resumed")
                    batch = "ab"[j // 286]
                    active = status == "active"
                    r = Counter(
                        n=1,
                        visible=int(bool(prior[2])),
                        live=int(active),
                        arrive=int(active and attempt[5] == "on"),
                        occupied=int(result == ["occupied"]),
                        miss=int(attempt[5] != "on"),
                        mishaps=len(attempt[6]),
                        after=int(not active),
                        unconfirmed=int(not continued),
                    )
                    if continued:
                        (
                            outcome_tag,
                            joined,
                            battle,
                            finish,
                            answer,
                            sent,
                            safe,
                            fallen,
                            squad,
                            loss,
                            slots,
                        ) = result
                        require(
                            outcome_tag == "resumed"
                            and joined == at + 1
                            and joined <= battle <= finish
                            and sent == prior[1]
                            and not sent & ~safe
                            and not safe & fallen
                            and not squad & loss
                            and safe | fallen <= 7
                            and squad | loss <= 15
                            and not seen[3] & ~fallen
                            and slots >= sum(u[12] for u in members) + 1,
                            "new handoff or impossible recovery",
                        )
                        require(
                            answer == "cleared" or (safe == sent and not squad),
                            "ongoing danger",
                        )
                        extra = (safe & ~stamp[0]).bit_count()
                        forgone = (stamp[0] & ~safe).bit_count()
                        r.update(
                            replayed=1,
                            paidTurns=finish - joined,
                            cleared=int(answer == "cleared"),
                            extra=extra,
                            forgone=forgone,
                            heroDead=int(bool(loss & (1 << case[1].index(0)))),
                            knownDead=loss.bit_count(),
                            safe=squad.bit_count(),
                            pending=4 - squad.bit_count() - loss.bit_count(),
                            priorDead=stamp[1].bit_count(),
                            roadDead=fallen.bit_count(),
                            gainedWithLoss=int(extra and bool(loss)),
                            terminalAid=int(bool(extra)),
                            earlierLoss=int((fallen & ~stamp[1]).bit_count()),
                            avertedLoss=(stamp[1] & ~fallen).bit_count(),
                        )
                    for scope in ((g, rule, ix), (g, rule, -1)):
                        sums[scope].update(r)
                        if continued:
                            draws[scope, "live"].add(seed)
                            if r["extra"]:
                                draws[scope, "gain"].add(seed)
                            if r["knownDead"]:
                                draws[scope, "loss"].add(seed)
                    records.append(
                        {
                            "seed": seed,
                            "batch": batch,
                            "grid": g,
                            "index": ix,
                            "hand": h,
                            "operator": operator,
                            "knowledge": rule,
                            "depart": prior[0],
                            "aidEnd": at,
                            "return": at + 1,
                            "visible": prior[2],
                            "earlierEnd": after[0],
                            "battle": status,
                            "result": attempt[5],
                            "mishaps": len(attempt[6]),
                            "disposition": result[0] if result else "open",
                            "extra": r["extra"] if continued else "",
                            "dead": r["knownDead"] if continued else "",
                            "safe": r["safe"] if continued else "",
                            "pending": r["pending"] if continued else "",
                            "rankEligible": False,
                        }
                    )
        require(not f.read(1) and not first.read(1), "extra deployment")
    cols = sorted(set().union(*(p.keys() for p in sums.values())))
    groups = []
    for scope, c in sorted(sums.items()):
        g, label, i = scope
        require(
            c["live"] + c["after"] == c["replayed"] + c["unconfirmed"] == c["n"]
            and c["replayed"] + c["occupied"] == c["arrive"]
            and c["safe"] + c["knownDead"] + c["pending"] == 4 * c["replayed"],
            "inconsistent duty",
        )
        groups.append(
            dict(
                grid=g,
                knowledge=label,
                index=i,
                **{k: c[k] for k in cols},
                distinct=len(draws[scope, "live"]),
                additionalSeeds=len(draws[scope, "gain"]),
                fatalSeeds=len(draws[scope, "loss"]),
                rankEligible=False,
            )
        )
    return {"returns": records, "summary": groups}


def header(root, care):
    return {
        "schema": "personal-revisit-1",
        "rankEligible": False,
        "arrival": sha((care / "evidence.json").read_bytes()),
        "prior": sha((field.trip.road.PUBLIC / field.trip.road.TAPE).read_bytes()),
        "revision": {
            p.name: sha(p.read_bytes())
            for p in map(
                Path,
                (
                    __file__,
                    field.__file__,
                    field.watch_trail.__file__,
                    field.portal.patrol.__file__,
                ),
            )
        },
        "archive": sha((root / TAPE).read_bytes()),
    }


def publish(raw, out, care):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "external",
    )
    out.mkdir()
    with lzma.open(out / TAPE, "wb", preset=3) as f:
        for j in range(572):
            f.write((raw / f"{j}.json").read_bytes() + b"\n")
    info = header(out, care)
    info["files"] = [
        save(out, k, v, compress=k == "returns") for k, v in inspect(out, care).items()
    ]
    (out / "evidence.json").write_bytes(encode(info) + b"\n")


def verify(root=PUBLIC, care=trial.PUBLIC):
    info = json.loads((root / "evidence.json").read_bytes())
    labels = info.pop("files")
    require(info == header(root, care), "changed program")
    tables = inspect(root, care)
    for (k, v), (f, n, s) in zip(tables.items(), labels, strict=True):
        require(
            f.split(".")[0] == k
            and len(v) == n
            and sha((root / f).read_bytes()) == s
            and data(root / f) == [{q: str(w) for q, w in t.items()} for t in v],
            "mismatch " + k,
        )
    return len(tables["returns"])


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 3:
        publish(*args)
    else:
        print(verify(*args))
