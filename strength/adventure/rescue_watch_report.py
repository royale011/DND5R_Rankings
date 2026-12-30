"""Exactly replay the combat before inspecting a possible local continuation."""

import argparse
import json
from collections import Counter, defaultdict
from copy import deepcopy
from pathlib import Path

from . import aftermath_evidence as old
from . import draw_report as archive
from . import frontier_crown_report as c
from . import grid_policy as grid
from . import rescue_watch as study
from .decision_trials import table
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

PUBLIC = study.original.PUBLIC / "rescue-watch-20261215"
ELF = {"x": 0, "y": 11, "zone": "F2", "w": 1}


def raw(root):
    src = root / "trials"
    label = study.label()
    seals = json.loads((src / "complete.json").read_bytes())
    require(
        digest(label) == seals["label"]
        and (src / "plan.json").read_bytes() == encode(label)
        and all((src / n).read_bytes() == b for n, b in study.scripts().items()),
        "wrong session",
    )
    versions = json.loads((src / "actors.json").read_bytes())
    for *_, v in versions:
        verify_bundle(root / "bases/icecrown_finish" / v, v)
    rows = []
    for q, pin in zip(study.schedule(), seals["records"], strict=True):
        item = study.trial.build.earlier.draws.old.load(src / (digest(q) + ".json.gz"))
        require(digest(item) == pin, "changed branch")
        rows.append(item)
    return versions, old.condense("4A", rows), rows


def original():
    # The compact events field differs between observers. The complete
    # native journal digest, checkpoints, positions and slots may not.
    out = {}
    for tag in study.SOURCES:
        wanted = set(study.cases(tag))
        for x in archive.restore(study.folder(tag), "4A")[2]:
            q = x["input"]
            if q["seed"] not in wanted:
                continue
            if (
                q["option"] != "ordinary"
                if tag == "legacy"
                else q["policy"] != "regular"
            ):
                continue
            k = tag, q["seed"], q["mode"], q["control"]
            require(k not in out, "duplicate starting record")
            out[k] = {
                name: o for name, o in x["observation"].items() if name != "events"
            }
    return out


def distance(mode, a, b):
    return c.audit.span(mode, [5 * (a["x"] - b["x"]), 5 * (a["y"] - b["y"]), 0])


def movement(mode, e, positions, team, prone, cross):
    who = e["id"]
    left = 30 - (15 if who in prone else 0)
    prone.discard(who)
    require(
        e["start"] == positions[who]
        and e["owner"] == who
        and e["seats"]
        == [[name, positions[name], team[name][2]] for name in c.PARTY if name != who],
        "wrong blocker",
    )
    grid.consistent(
        e["left"] == left and e["stand"] == 30 - left and not e["debt"], "free stand"
    )
    blocked = {c.point(positions[k]): team[k][2] for k in c.PARTY if k != who}

    def free(x, y):
        return (
            5 <= y <= 65
            and abs(x) <= (5 if y == 5 else 20)
            and (x, y) != c.point(ELF)
            and (cross or not blocked.get((x, y), False))
        )

    here = c.point(e["start"])
    carry = 0
    for _, actor, a, b, old_debt, new_debt, paid, budget in e["steps"]:
        slow = int(cross and blocked.get(tuple(b), False))
        cost, tail = c.audit.segment(mode, a, b, carry, slow)
        grid.consistent(
            who == actor
            and here == tuple(a)
            and free(*b)
            and free(a[0], b[1])
            and free(b[0], a[1])
            and left == budget
            and old_debt == carry
            and new_debt == tail
            and cost == paid <= left,
            "bad transit",
        )
        here, carry, left = tuple(b), tail, left - paid
    grid.consistent(
        here == c.point(e["to"])
        and here not in blocked
        and e["after"] == left
        and e["feet"] == distance(mode, e["to"], positions[e["target"]]),
        "bad stopping point",
    )
    positions[who] = e["to"]


def follow(q, r):
    last = r["views"][-1]
    v = r["later"]
    require(
        (v is not None)
        == (
            last["dragon"]["alive"]
            and last["dragon"]["bonds"] == "unbound"
            and last["chamber"]
            and not last["delivered"]
        ),
        "ineligible handover",
    )
    if not v:
        return
    start = v["start"]
    require(
        start == last["now"]
        and v["policy"] == q["watch"]
        and v["crossing"] == q["crossing"]
        and v["places"] == r["loc"]
        and v["current"] == [k["holder"] for k in r["custody"]]
        and len(set(v["current"])) == 1,
        "changed checkpoint",
    )
    team = {m[0]: m for m in deepcopy(v["initial"])}
    require(
        len(team) == 4
        and all(team[m[0]][1:4] == m[2:5] and team[m[0]][5] == m[7] for m in r["end"]),
        "invented healing",
    )
    dice = archive.verify_words(q, "separate", v["words"])
    positions = {**dict(v["places"]), c.DRAGON: ELF}
    at = start
    due = {}
    prone = set()
    appointed = None
    receipt = []
    carrier = v["current"][0]

    def alive(name):
        return name == c.DRAGON or (team[name][1] > 0 and not team[name][2])

    for e in v["journal"]:
        kind = e["kind"]
        t = e["at"]
        name = e["id"]
        require(at <= t <= v["end"] and name in team, "backdated step")
        at = t
        if kind == "stable":
            n = c.PARTY.index(name)
            j = len(r["frames"]) - 1
            while j and r["frames"][j - 1][3][n][2]:
                j -= 1
            (number,) = dice.pop(("encounter", 0, "quiet", n + 1, "recovery", name, 0))
            require(
                team[name][3]
                and name not in due
                and t == start
                and e["since"] == r["frames"][j][0]
                and e["hours"] == 1 + number * 4 // 2**32
                and e["due"] == e["since"] + e["hours"] * 3600,
                "restarted recovery",
            )
            due[name] = e["due"]
            prone.add(name)
            continue
        if kind == "wake":
            require(
                due.pop(name) == at
                and team[name][1:4] == [0, False, True]
                and e["hp"] == 1,
                "free wakeup",
            )
            team[name][1:4] = [1, False, False]
            continue
        require(alive(name), "inactive actor")
        if kind == "appointed":
            require(
                appointed is None
                and e["source"] == carrier
                and name != carrier
                and alive(carrier)
                and (name == c.NEXT or (v["policy"] == "delegate" and team[c.NEXT][2])),
                "unlicensed recipient",
            )
            appointed = name
            continue
        target = e["target"]
        receipt.append([at - 6, at, kind, name, target])
        if kind == "walk":
            movement(q["mode"], e, positions, team, prone, v["crossing"])
        elif kind == "recall":
            require(
                v["policy"] in ("accept", "refuse")
                and target == c.NEXT
                and team[target][2]
                and e["willing"] == (v["policy"] == "accept")
                and e["from"] == positions[name]
                and e["to"] == positions[target],
                "not a valid return",
            )
            grid.consistent(
                distance(q["mode"], e["from"], e["to"]) == e["feet"] == 5,
                "not in contact",
            )
            if e["route"] == "intervention":
                require(
                    name == "Cleric"
                    and not q["control"]
                    and team[name][4]
                    and e["spell"] == "Raise Dead",
                    "free intervention",
                )
                team[name][4] = False
                amount = 1
            else:
                require(
                    name == "Wizard"
                    and e["route"] == "wish"
                    and e["spell"] == "Resurrection"
                    and team[name][5][8] == 1
                    and "Wish" in r["begin"]["prepared"][0],
                    "unpaid restoration",
                )
                team[name][5][8] = 0
                amount = r["begin"]["team"][3][2]
            if e["willing"]:
                team[target][1:4] = [amount, False, False]
                prone.add(target)
            require(
                e["penalty"] == (4 if e["willing"] else 0)
                and e["nowHp"] == team[target][1],
                "unverified return",
            )
        else:
            require(
                kind == "receive"
                and appointed == name
                and target == carrier
                and alive(target)
                and e["items"] == c.ITEMS
                and e["contact"] == [positions[target], positions[name]],
                "invalid custody",
            )
            grid.consistent(
                e["feet"] == distance(q["mode"], *e["contact"]) == 5, "remote receipt"
            )
            carrier = name
    require(
        not dice
        and all(at < dueTime for dueTime in due.values())
        and at == v["end"]
        and v["team"] == list(team.values())
        and v["final"] == [[n, positions[n]] for n in c.PARTY]
        and v["custody"] == [carrier] * 4,
        "incorrect final state",
    )
    require(
        (v["outcome"] == "received") == (carrier == appointed)
        and v["recipient"] == appointed,
        "unsettled receipt",
    )
    require(
        receipt == [row[:5] for row in v["checks"]]
        and len({row[-1] for row in v["checks"]}) == len(receipt)
        and all(
            row[0] >= (receipt[i - 1][1] if i else start)
            for i, row in enumerate(receipt)
        ),
        "missing or concurrent actions",
    )


def inspect(mode, key, r):
    c.inspect(mode, key, r)
    if key != ("coverage",):
        follow(r["request"], r)


def render(versions, hist, rows):
    parents = original()
    channels = {m: {} for m in grid.MODES}
    refs = {tuple(k): v for *k, v in versions}
    require(len(versions) == len(refs) == 12, "missing lane")
    for q, item in zip(study.schedule(), rows, strict=True):
        study.trial.build.earlier.crown.validate(q, item, refs[study.key(q)])
        r = item["observation"]
        archive.verify_words(q, "separate", r["words"])
        before = parents[q["study"], q["seed"], q["mode"], q["control"]]
        require(all(r[name] == o for name, o in before.items()), "combat changed")
        k = q["study"], q["seed"], q["control"], q["watch"], q["crossing"]
        channels[q["mode"]][k] = {**r, "request": q}
    decision = grid.choose(
        {m: {**v, ("coverage",): (hist[m], v)} for m, v in channels.items()}, inspect
    )
    cases = [
        [
            "study",
            "grid",
            "seed",
            "seat",
            "watch",
            "crossing",
            "outcome",
            "start",
            "end",
            "elapsed",
            "recipient",
            "spell",
            "aliveAtEnd",
        ]
    ]
    groups = defaultdict(Counter)
    for item in rows:
        q = item["input"]
        m = q["mode"]
        r = item["observation"]
        v = r["later"]
        if m in decision["quarantined"] or not v:
            continue
        seat = "Ref" if q["control"] else "Cleric"
        opts = q["watch"], int(q["crossing"])
        dt = v["end"] - v["start"]
        spells = [e["spell"] for e in v["journal"] if e["kind"] == "recall"]
        ok = v["outcome"] == "received"
        cases.append(
            [
                q["study"],
                m,
                q["seed"],
                seat,
                *opts,
                v["outcome"],
                v["start"],
                v["end"],
                dt,
                v["recipient"],
                "|".join(spells),
                sum(not t[2] for t in v["team"]),
            ]
        )
        groups[q["study"], m, seat, *opts].update(
            n=1,
            received=ok,
            by10min=ok and dt <= 600,
            by1h=ok and dt <= 3600,
            by4h=ok and dt <= 14400,
            assigned=ok and v["recipient"] == c.NEXT,
            substitute=ok and v["recipient"] != c.NEXT,
            spells=len(spells),
            blocked=v["outcome"].startswith("blocked"),
        )
    totals = [
        ["study", "grid", "seat", "watch", "crossing", *next(iter(groups.values()))]
    ]
    for key, v in sorted(groups.items()):
        totals.append([*key, *[int(v[n]) for n in totals[0][5:]]])
    data = {
        **archive.pack("4A", versions, hist, rows),
        "cases.csv": table(cases),
        "groups.csv": table(totals),
        "plan.json": encode(study.label()),
    }
    result = {
        "rankEligible": False,
        "runs": len(rows),
        "eligible": len(cases) - 1,
        "grid": decision,
        "files": {n: sha(b) for n, b in data.items()},
        "checker": sha((HERE / "rescue_watch_report.py").read_bytes()),
    }
    data["summary.json"] = encode(result)
    return data


def verify(source=PUBLIC):
    data = render(*archive.restore(source, "4A"))
    require(
        set(data) == {p.name for p in source.iterdir()}
        and all((source / n).read_bytes() == b for n, b in data.items()),
        "watch changed",
    )
    return json.loads(data["summary.json"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--generate", nargs=2, type=Path)
    p.add_argument("--verify", type=Path, default=PUBLIC)
    a = p.parse_args()
    if a.generate:
        work, out = a.generate
        require(
            not out.exists() and not out.resolve().is_relative_to(ROOT),
            "fresh destination required",
        )
        data = render(*raw(work))
        for k, b in data.items():
            write(out / k, b)
        result = json.loads(data["summary.json"])
    else:
        result = verify(a.verify)
    print(result["runs"], result["eligible"], result["grid"])
