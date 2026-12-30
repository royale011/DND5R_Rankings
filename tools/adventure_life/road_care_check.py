"""Actual 2024 first aid before a victim's next turn. Never a general heal."""

import gzip
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from strength.adventure.grid_policy import MODES, choose, consistent

from west_care_check import people
from west_check import digest, encode, read, require, roll, source

POLICIES = ("historical", "next", "nearby", "reach")


def pack(root, name, j):
    return json.loads(gzip.decompress((root / name / f"{j}.gz").read_bytes()))


def reach(a, b, grid):
    x, y, z = sorted([abs(i - j) for i, j in zip(a, b, strict=True)], reverse=True)
    consistent(not z and x % 5 == 0 and y % 5 == 0, "outside road")
    return x + 5 * (y // 10) * int(grid == "alternating")


def visit(x, policy):
    profile = people(x)
    grid = x["ruler"]
    tape = x["tape"]
    team = {v[0]: v[11] for v in x["before"]}
    foe = {f"road-goblin-{i + 1}": [15, k, 0] for i, k in enumerate((-10, -5, 5, 10))}
    pos = {**team, **foe}
    opposition = set(foe)
    hp = {w[0]: w[1] for w in x["before"]}
    require(
        len(tape) >= 8
        and {v[2] for v in tape[:8]} == set(pos)
        and all(t[3] == "initiative" for t in tape[:8]),
        "initiative",
    )
    order = [v[2] for v in sorted(tape[:8], key=lambda v: -v[4])]

    def clock(rd, k):
        return x["arrival"] + 6 * (rd - 1) + 6 * order.index(k) // 8

    choices = x.get("aidLog", [])
    require(x.get("firstAid", "historical") == policy, "policy")
    seen = {(v["rd"], v["by"]): v for v in choices if v["chosen"]}
    require(len(seen) == sum(v["chosen"] is not None for v in choices), "double action")
    charges = {}
    for q in x["rolls"]:
        if q[9] == "road-first-aid":
            key = q[7], q[8]
            require(
                q[0] == q[8]
                and q[6] == "road"
                and q[11:] == [0, 20, 1]
                and q[5] == roll(x["seed"], 20, "one-a", *q[6:])
                and key not in charges,
                "invalid die",
            )
            charges[key] = (q[10], q[5])
    count = Counter(starts=1, considered=int(bool(choices)), acted=int(bool(seen)))
    appointed = set()
    down = set()
    knocked = set()
    hero = f"seat{x['slot']}"
    captured = set()
    prev = (0, 0)
    for at, (rd, t, k, event, args) in enumerate(tape[8:], 8):
        slot = order.index(k)
        require(prev <= (rd, slot) and clock(rd, k) == t, "lost time")
        prev = (rd, slot)
        if event == "move":
            line, used, budget, escape = args
            consistent(line[0] == pos[k] and used <= budget, "new start")
            pos[k] = line[-1]
        if event == "harm":
            z, _, _, n, _, until = args
            hp[z] = n
            if until:
                require(n == 1 and until == t + 3600 and z not in down, "non-melee KO")
                down.add(z)
                knocked.add(z)
        if event == "rescue":
            z, name, old, _, new, remains = args
            require(
                z in down and old == hp[z] and old < new and not remains,
                "wrong spell target",
            )
            hp[z] = new
            down.remove(z)
            count["funded"] += 1
            count["ownPaid"] += int(k == hero)
        if event == "hurt" and (not args[4] or args[5]):
            opposition.discard(args[0])
            if args[5]:
                captured.add(args[0])
        if event == "report-run":
            opposition.discard(k)
        if event != "combat-first-aid":
            continue
        target, origin, end, face, mod, ok, life, prone = args
        require(
            k in team
            and k not in down
            and target in down
            and hp[target] == life == 1
            and prone,
            "invalid patient",
        )
        require(
            seen.get((rd, k)) is not None and charges.pop((rd, k)) == (target, face),
            "missing die",
        )
        o = seen.pop((rd, k))
        require(
            o["chosen"] == target
            and o["actors"] == order
            and o["at"] == t
            and set(o["opponents"]) == opposition
            and o["roll"] == face
            and o["mod"] == mod == profile[k]["profile"]["skills"][12]
            and o["success"] == ok == (face + mod >= 10),
            "wrong check",
        )
        consistent(
            origin == pos[k] and end == pos[target] and reach(origin, end, grid) == 5,
            "remote aid",
        )
        require(
            not any(v[0] == t and v[1] == k and v[-1] == "main" for v in x["bills"])
            and not any(
                v[0] == rd
                and v[2] == k
                and v[3] in ("attack", "hold", "save", "area", "out-of-reach")
                for v in tape
            ),
            "double action",
        )

        def offset(z, slot=slot):
            return (order.index(z) - slot) % 8

        boundary = min(offset(z) for z in opposition)
        choices_here = []
        require(len(o["plans"]) == len({z["id"] for z in o["plans"]}), "duplicate plan")
        for q in o["plans"]:
            z = q["id"]
            require(z in down and z != k, "invalid choice")
            consistent(
                pos[z] == q["point"]
                and q["dist"] == reach(o["from"], pos[z], grid)
                and q["dist"] <= q["cost"] + 5 + 5 * int(grid == "alternating")
                and q["cost"] <= o["budget"] <= profile[k]["profile"]["speed"],
                "candidate reach",
            )
            if (
                policy == "nearby"
                and q["cost"]
                or policy == "next"
                and offset(z) >= boundary
            ):
                continue
            choices_here.append((offset(z) >= boundary, offset(z), q["cost"], z))
        require(
            choices_here
            and min(choices_here)[3] == target
            and o["readyBeforeFoe"] == (offset(target) < boundary),
            "wrong timing",
        )
        cost = min(choices_here)[2]
        if cost:
            event0 = tape[at - 1]
            require(
                event0[:4] == [rd, t, k, "move"]
                and event0[4][1:] == [cost, o["budget"], False],
                "unpaid travel",
            )
            line = event0[4][0]
            consistent(line[0] == o["from"] and line[-1] == origin, "wrong path")
            delta = phase = 0
            for a, b in zip(line, line[1:]):
                consistent(
                    reach(a, b, "square") == 5
                    and not any(
                        reach(a, pos[g], grid) == 5
                        and reach(b, pos[g], grid) > 5
                        or b == pos[g]
                        for g in opposition
                    ),
                    "unpaid opportunity",
                )
                diag = int(a[0] != b[0] and a[1] != b[1])
                delta += (
                    5
                    + 5 * (phase % 2) * diag * int(grid == "alternating")
                    + 5 * int(any(pos[z] == b for z in (down | captured)))
                )
                phase += diag
            consistent(delta == cost, "different movement cost")
        else:
            consistent(origin == o["from"], "unpaid step")
        appointed.add(k)
        count["attempts"] += 1
        count["ownAid"] += int(k == hero)
        count["onHero"] += int(target == hero)
        count["moved"] += int(cost > 0)
        count["anotherPaid"] += int(
            any(v[0] == rd and v[2] == k and v[3] == "rescue" for v in tape)
        )
        if not ok:
            require(
                not o.get("next") and not o.get("hitAgain"),
                "failed action yielded recovery",
            )
            continue
        down.remove(target)
        count["woken"] += 1
        count["onHeroWoken"] += int(target == hero)
        future = rd + int(order.index(target) <= slot)
        nxt = (future, order.index(target))
        repeated = next(
            (
                z
                for z in tape[at + 1 :]
                if (z[0], order.index(z[2])) < nxt
                and z[3] == "harm"
                and z[4][0] == target
                and z[4][-1]
            ),
            None,
        )
        if repeated:
            require(
                o.get("hitAgain") == repeated[:3] and "next" not in o,
                "lost second blow",
            )
            count["downAgain"] += 1
        elif (tape[-1][0], order.index(tape[-1][2])) >= nxt:
            require(
                o.get("next") == [future, clock(future, target), True, 1]
                and not o.get("hitAgain"),
                "unverified opportunity",
            )
            count["nextTurn"] += 1
            count["onHeroNext"] += int(target == hero)
            count["loggedAction"] += int(
                any(
                    z[0] == future
                    and z[2] == target
                    and z[3]
                    in (
                        "attack",
                        "save",
                        "rescue",
                        "combat-first-aid",
                        "area",
                        "hurt",
                        "Second Wind",
                        "inspire",
                        "Rage",
                    )
                    for z in tape[at + 1 :]
                )
            )
        else:
            require("next" not in o and "hitAgain" not in o, "free turn")
            count["fightEnded"] += 1
    require(
        not seen and not charges and {w[0] for w in x["after"] if w[3]} == down,
        "incomplete treatment",
    )
    count.update(
        ko=int(bool(knocked)),
        ownKO=int(hero in knocked),
        companionKO=int(any(k != hero for k in knocked)),
        cleared=int(x["result"] == "road-clear"),
        ownParticipant=int(hero in appointed),
    )
    return count


def signed(book, ship, result):
    q = ship["q"]
    a = ship["actual"]
    require(
        q["initial"] == digest(book)
        and q["after"] == digest(result)
        and result["won"] == (book["result"] == "road-clear")
        and result["at"] == book["now"] - book["arrival"],
        "unlinked approach",
    )
    require(
        bool(a) == (q["mode"] in ("split", "deliver"))
        and (q["mode"] == "robbed") == (not result["won"]),
        "wrong decision",
    )
    if a:
        require(
            a["signatures"] == 1
            and a["confirmed"]
            and a["witness"] == "e4"
            and a["site"]["holder"] == "barthen"
            and a["site"]["at"] == a["goods"]["at"] == "village"
            and a["goods"]["id"] == "provisions"
            and a["goods"]["holder"] == a["site"]["id"] == "supply-wagon"
            and a["depart"] == result["end"]
            and a["arrival"] == a["intake"] == a["depart"] + 14400
            and a["finish"] == a["arrival"] + 600
            and a["finish"] <= 21600,
            "earlier delivery",
        )
    return bool(a)


def compare(root, name):
    path = root / name
    require(name in POLICIES, "unknown trial")
    grouped = defaultdict(Counter)
    joint = defaultdict(Counter)
    signatures = []
    old = read(source / "road.json")
    fresh = read(path / "road.json")
    require(
        old["target"] == fresh["target"]
        and not old["rankEligible"]
        and not fresh["rankEligible"],
        "not a conditional read",
    )
    faults = {}
    examples = {}
    for j in range(572):
        frames = [
            (
                pack(r, "road-2", j)["rows"],
                pack(r, "crossing-2", j),
                pack(r, "intake-2", j),
            )
            for r in (source, path)
        ]
        require(all(len(v) == 8 for f in frames for v in f), "missing lanes")
        signatures.append([j, *[digest(f) for f in frames]])
        ready = {}
        rows = {rule: {} for rule in MODES}
        for i, a in enumerate(frames[0][0]):
            rows[a["ruler"]][a["edition"], a["role"]] = i

        def audit(grid, key, i, frames=frames, ready=ready, j=j):
            (a, pre, earlier), (b, post, later) = [(v[i] for v in f) for f in frames]
            require(
                all(
                    a[k] == b[k]
                    for k in (
                        "index",
                        "role",
                        "slot",
                        "picks",
                        "before",
                        "seed",
                        "edition",
                        "ruler",
                        "arrival",
                    )
                )
                and a["index"] == j
                and a["tape"][:8] == b["tape"][:8],
                "new party",
            )
            if name == "historical":
                require(a == b and pre == post and earlier == later, "regression")
            x = visit(b, name)
            if not x["acted"]:
                require(
                    {k: v for k, v in b.items() if k not in ("aidLog", "firstAid")} == a
                    and pre == post
                    and earlier["actual"] == later["actual"],
                    "unaffected trajectory changed",
                )
            k = 0
            olddice = {tuple(p[6:]): p[5] for p in a["rolls"]}
            for v in b["rolls"]:
                if tuple(v[6:]) in olddice:
                    require(v[5] == olddice[tuple(v[6:])], "consumed another stream")
                    k += 1
            oldwin = a["result"] == "road-clear"
            newwin = bool(x["cleared"])
            was = signed(a, earlier, pre)
            now = signed(b, later, post)
            x.update(
                commonDice=k,
                oldVictory=int(oldwin),
                oldSigned=int(was),
                signed=int(now),
                winGain=int(newwin and not oldwin),
                winLoss=int(oldwin and not newwin),
                signGain=int(now and not was),
                signLoss=int(was and not now),
                split=int(later["q"]["mode"] == "split"),
                firstPursuit=int(later["q"]["mode"] in ("pursue", "regroup")),
                changedChoice=int(earlier["q"]["mode"] != later["q"]["mode"]),
                wonThenPursued=int(not oldwin and newwin and not now),
                pursuingInstead=int(was and not now and newwin),
                ableToDeliver=int(not was and now and oldwin),
                firstChosen=int(bool(x["acted"])),
            )
            ready[grid, *key] = x
            for stage in ("all", 1 + j // 286):
                grouped[grid, *key, stage].update(x)
            for marker in (
                "winGain",
                "winLoss",
                "signGain",
                "signLoss",
                "anotherPaid",
                "downAgain",
            ):
                if x[marker] and key[0] == "XMM" and grid == "square":
                    examples.setdefault(key[1] + "-" + marker, [j, i])

        verdict = choose(rows, audit)
        if verdict["quarantined"]:
            faults[str(j)] = verdict["quarantined"]
            continue
        for rule in MODES:
            for book in ("XMM", "MM"):
                for k in (
                    "ko",
                    "ownKO",
                    "companionKO",
                    "acted",
                    "cleared",
                    "signed",
                    "firstPursuit",
                ):
                    pattern = "".join(
                        str(int(bool(ready[rule, book, who][k])))
                        for who in ("Cleric", "Ref")
                    )
                    joint[rule, book, k][pattern] += 1
    for key, v in grouped.items():
        require(
            v["oldVictory"] + v["winGain"] - v["winLoss"] == v["cleared"]
            and v["oldSigned"] + v["signGain"] - v["signLoss"] == v["signed"]
            and v["nextTurn"] + v["downAgain"] + v["fightEnded"]
            == v["woken"]
            <= v["attempts"]
            and v["signed"] + v["firstPursuit"] == v["cleared"],
            "unbalanced",
        )
        if key[:2] == ("square", "XMM") and key[-1] == "all":
            print(name, key[2], v)
    note = dict(
        eligible=False,
        case=name,
        old=old["receipts"],
        observed=fresh["receipts"],
        proof=digest(signatures),
        examples=examples,
        quarantined=faults,
        primary="alternating" if faults else "square",
        tally=[[*k, v] for k, v in grouped.items()],
        pairs=[[*k, v] for k, v in joint.items()],
    )
    with (root / ("road-care-" + name + ".json")).open("xb") as f:
        f.write(encode(note))
    return note


if __name__ == "__main__":
    require(__debug__ and sys.argv[2] in POLICIES, "trial")
    compare(Path(sys.argv[1]), sys.argv[2])
