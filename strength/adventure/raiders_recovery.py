"""Conditional, local recovery after all raiders leave. Never replace recorded survival."""

import itertools
import json
import sys
from collections import Counter, defaultdict, deque
from pathlib import Path

from strength.storage import ROOT

from . import (
    raiders_aid_move,
    raiders_check,
    raiders_groups,
    raiders_report,
    raiders_wake,
)
from .captive_report import data
from .chain_catalog import require
from .chapter_trials import save
from .live_pilot import sha
from .validation import digest

PUBLIC = ROOT / "docs/work-notes/triboar-recovery-20261223"
FILES = ("patients.csv", "openings.csv", "safe.csv")


def pins():
    return {
        "afterAid": sha(Path(raiders_aid_move.__file__).read_bytes()),
        "watch": sha(Path(raiders_wake.__file__).read_bytes()),
        "proof": sha(Path(__file__).read_bytes()),
        "initiative": sha(Path(raiders_groups.__file__).read_bytes()),
        "clock": sha(Path(raiders_report.__file__).read_bytes()),
    }


def squares(centre, width):
    n = width // 5
    return {
        (
            int(centre[0] + 5 * i - (width - 5) / 2),
            int(centre[1] + 5 * j - (width - 5) / 2),
        )
        for i in range(n)
        for j in range(n)
    }


def walk(start, blocked, fires):
    """An explicit feasible route suffices. Cardinal moves on the same street avoid diagonal assumptions."""
    require(start[1] > -245 and all(v % 5 == 0 for v in start), "off grid")
    if start in blocked or start in fires:
        return []
    todo = deque([start])
    parents = {start: None}
    while todo:
        x, y = todo.popleft()
        if y == -245:
            path = []
            cursor = (x, y)
            while cursor is not None:
                path.append(cursor)
                cursor = parents[cursor]
            return path[::-1]
        for dx, dy in ((0, -5), (-5, 0), (5, 0), (0, 5)):
            nxt = (x + dx, y + dy)
            if not (-125 <= nxt[0] <= 125 and -245 <= nxt[1] <= max(0, start[1])):
                continue
            if nxt in parents or nxt in blocked or nxt in fires:
                continue
            parents[nxt] = (x, y)
            todo.append(nxt)
    return []


def distance(pt, heat):
    return min((max(abs(pt[0] - x), abs(pt[1] - y)) for x, y in heat), default=None)


def time_of(x, events, who):
    event = next(t for t in reversed(events) if t["id"] == who)
    draws = next(
        values
        for k, values in x["words"]
        if k == ["turn", event["round"], event["turn"], 0, "recovery", who, 0]
    )
    hours = 1 + 4 * draws[0] // 2**32
    require(
        len(draws) == 1
        and hours == event["hours"]
        and event["due"] == event["at"] + 3600 * hours
        and event["at"] <= x["now"] < event["due"],
        "wrong recovery schedule",
    )
    return event


def paths(x, last, commoner):
    require(
        not x["alive"] and not x["finished"] and x["round"] == 80,
        "outside local endpoint",
    )
    require(
        not any(
            r[3] > 0
            and r[0] not in (*raiders_check.GUARDS, *raiders_check.RESIDENTS, "buster")
            for r in last["bodies"]
        ),
        "remaining foe",
    )
    active = {
        id
        for id, point, width, hp, dead, burn, stable in last["bodies"]
        if id in raiders_check.GUARDS and hp > 0 and not dead and not burn
    }
    blocks = set()
    fires = set()
    victims = []
    remaining = Counter()
    for t in last["tents"]:
        blocks.update(squares(t["xy"], t["width"]))
        if t["burning"]:
            fires.update(squares(t["xy"], t["width"]))
    # Reserve every recorded body, including the fallen. Do not turn an old
    # ignition flag on a corpse into an indefinitely burning structure.
    for id, point, width, hp, dead, burn, stable in last["bodies"]:
        if (
            id in raiders_check.RESIDENTS
            and stable
            and not hp
            and not dead
            and point[1] > -245
        ):
            require(
                width == 5 and commoner["speed"] == 30 and commoner["strength"] == 10,
                "changed resident",
            )
            # The registered evacuees carry no equipment and fell prone at zero.
            e = time_of(x, last["recovery"], id)
            start = tuple(point)
            remaining[start] += 1
            victims.append(
                (e["due"], id, e, start, 30, True, burn, {"lb": 0, "capacity": 150})
            )
        else:
            blocks.update(squares(point, width))
    for (who, hp, speed, stable, prone, burn, dead), team, loc, load in zip(
        last["hp"], x["end"], x["loc"], last["loads"], strict=True
    ):
        require(
            who == team[0] == loc[0] == load["id"] and [hp, dead, stable] == team[2:5],
            "missing body",
        )
        start = tuple(loc[1:3])
        remaining[start] += 1
        if not stable or dead or loc[3] != "town":
            continue
        e = time_of(x, last["recovery"], who)
        require(not hp and e["due"] >= last["next"], "wrong clock")
        victims.append((e["due"], who, e, start, speed, prone, burn, load))
    require(victims, "no conditional case")
    available = x["now"]
    for due, who, e, start, speed, prone, burn, load in sorted(victims):
        remaining[start] -= 1
        occupied = blocks | {p for p, k in remaining.items() if k}
        route = (
            []
            if burn or speed <= 0 or load["lb"] > load["capacity"]
            else walk(start, occupied, fires)
        )
        stand = speed // 2 if prone else 0
        finish = begin = steps = 0
        if route:
            require(
                route[0] == start
                and route[-1][1] == -245
                and all(t not in occupied and t not in fires for t in route)
                and all(
                    abs(u - x1) + abs(v - y1) == 5
                    for (u, v), (x1, y1) in itertools.pairwise(route)
                ),
                "unwalkable",
            )
            # Do not assume movement prior to waking. Avoid simultaneous
            # arrivals by waiting for the earlier traveler to finish.
            begin = max(available, due)
            steps = (len(route) - 1) * 5
            rounds = (steps + stand + speed - 1) // speed
            finish = begin + 6 * rounds
            require(
                stand + steps <= rounds * speed and finish < 4 * 86400,
                "missed earliest second attack",
            )
            available = finish
        remaining[route[-1] if route else start] += 1
        yield {
            "who": who,
            "x": start[0],
            "y": start[1],
            "turn": e["turn"],
            "rd": e["round"],
            "at": e["at"],
            "hours": e["hours"],
            "due": due,
            "burning": int(burn),
            "tents": sum(t["burning"] for t in last["tents"]),
            "closest": distance(start, fires),
            "closestWalk": distance(start, fires)
            if not route or not fires
            else min(distance(p, fires) for p in route),
            "load": load["lb"],
            "capacity": load["capacity"],
            "speed": speed,
            "stand": stand,
            "feet": steps,
            "begin": begin,
            "finish": finish,
            "couldExit": int(bool(route)),
            "readyGuards": len(active),
            "path": json.dumps(route, separators=(",", ":")),
        }


def summarize(openings):
    data = defaultdict(Counter)
    for row in openings:
        for part in (row["part"], "all"):
            t = data[row["trial"], row["grid"], row["side"], part]
            t["n"] += 1
            for k in (
                "safe",
                "dead",
                "unknown",
                "canWalk",
                "guardStanding",
                "civilWalk",
                "selfSafe",
                "othersSafe",
                "selfWalk",
                "othersWalk",
            ):
                t[k] += int(row[k])
    require(
        len(data) == 24
        and len(openings) == 384
        and {r["trial"] for r in openings} == {"orders", "advance"}
        and len({(r["trial"], r["grid"], r["side"], int(r["seed"])) for r in openings})
        == 384,
        "incomplete population",
    )
    return [
        dict(
            trial=trial,
            grid=g,
            side=s,
            part=p,
            **v,
            conditional=v["safe"] + v["canWalk"],
            unresolved=v["unknown"] - v["canWalk"],
        )
        for (trial, g, s, p), v in sorted(data.items())
    ]


def verify(folder=PUBLIC):
    h = json.loads((folder / "evidence.json").read_bytes())
    require(
        h["files"] == pins()
        and h["rankEligible"] is h["scoresWritten"] is False
        and [k for k, _, _ in h["tables"]] == list(FILES),
        "mismatched conditional study",
    )
    for k, n, stamp in h["tables"]:
        require(
            sha((folder / k).read_bytes()) == stamp and len(data(folder / k)) == n > 0,
            "stale continuation",
        )
    return h


def emit(source, base, root, out, partial=False):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "outside checkout")
    info = []
    selected = {}
    for q, bundle, old, path in raiders_wake.cases(source, base, root / "s4"):
        if partial and not path.exists():
            continue
        x = raiders_report.packet(path, q, [raiders_wake.POLICY])["choices"][
            raiders_wake.POLICY
        ]
        original = raiders_report.packet(old, q, raiders_groups.STANDARD)["choices"][
            raiders_wake.POLICY
        ]
        final = x.pop("last")
        require(x == original, "observer changed battle")
        common = {
            "grid": q["mode"],
            "part": q["block"],
            "side": "ref" if q["control"] else "party",
            "seed": q["seed"],
        }
        model = json.loads((bundle / "adventure/giants-binding.json").read_bytes())[
            "models"
        ]["Commoner"]
        pending = [common | v for v in paths(x, final, model)]
        selected[digest(q)] = pending
    if partial:
        print("verified", len(selected), sum(map(len, selected.values())))
        return
    info = []
    openings = []

    def compare(q, x, travelers, trial):
        info.extend(dict(t, trial=trial) for t in travelers)
        code, _stats = raiders_report.slot_evidence.outcome(q, x)
        labels = raiders_report.slot_evidence.life(code, 1)
        residents = [t for t in travelers if t["who"] in raiders_check.RESIDENTS]
        pending = [t for t in travelers if t["who"] in raiders_check.NAMES]
        require(
            {t["who"] for t in residents}
            == {
                u[0]
                for u, s in zip(x["arriving"], x["localVitals"], strict=True)
                if u[2] == "town" and not u[3] and not u[4] and s[1] and not x["alive"]
            },
            "lost resident",
        )
        require(
            {t["who"] for t in pending}
            == {
                s[0]
                for s, p in zip(x["end"], x["loc"], strict=True)
                if s[4] and p[3] == "town" and not x["alive"]
            },
            "lost patient",
        )
        require(len(pending) <= labels["unknown"], "double exit")
        done = {z["who"] for z in pending if z["couldExit"]}
        openings.append(
            {
                "grid": q["mode"],
                "part": q["block"],
                "side": "ref" if q["control"] else "party",
                "seed": q["seed"],
                "trial": trial,
                "safe": labels["safe"],
                "dead": labels["dead"],
                "unknown": labels["unknown"],
                "canWalk": len(done),
                "civilWalk": sum(t["couldExit"] for t in residents),
                "selfSafe": labels["selfSafe"],
                "othersSafe": labels["othersSafe"],
                "selfWalk": int("cleric" in done),
                "othersWalk": len(done - {"cleric"}),
                "guardStanding": sum(bool(t["readyGuards"]) for t in pending),
                "referee": x["tape"],
                "stamp": digest(x),
            }
        )

    for q, bundle, (parent, _), path in raiders_aid_move.cases(
        source, base, root / "s5"
    ):
        x = raiders_report.packet(parent, q, raiders_groups.STANDARD)["choices"][
            raiders_wake.POLICY
        ]
        compare(q, x, selected.get(digest(q), []), "orders")
        if q["control"]:
            raiders_aid_move.receipts(q, x, x)
            compare(q, x, selected.get(digest(q), []), "advance")
            continue
        y = raiders_report.packet(path, q, raiders_aid_move.PLANS)["choices"][
            raiders_wake.POLICY
        ]
        raiders_aid_move.receipts(q, y, x)
        patients = []
        if not y["alive"] and (
            any(
                v[4] and p[3] == "town" for v, p in zip(y["end"], y["loc"], strict=True)
            )
            or any(
                u[2] == "town" and s[1]
                for u, s in zip(y["arriving"], y["localVitals"], strict=True)
            )
        ):
            common = {
                "grid": q["mode"],
                "part": q["block"],
                "side": "party",
                "seed": q["seed"],
            }
            model = json.loads((bundle / "adventure/giants-binding.json").read_bytes())[
                "models"
            ]["Commoner"]
            patients = [common | v for v in paths(y, y["last"], model)]
        compare(q, y, patients, "advance")
    out.mkdir(parents=True)
    h = {
        "files": pins(),
        "rankEligible": False,
        "scoresWritten": False,
        "tables": [
            save(out, "patients", info),
            save(out, "openings", openings),
            save(out, "safe", summarize(openings)),
        ],
    }
    (out / "evidence.json").write_text(json.dumps(h, sort_keys=True, indent=2) + "\n")
    verify(out)
    print("remaining", len(selected), len(info))


if __name__ == "__main__":
    if len(sys.argv) == 1:
        verify()
    else:
        emit(*map(Path, sys.argv[1:5]), partial="partial" in sys.argv)
