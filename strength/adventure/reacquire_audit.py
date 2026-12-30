"""Independent ledger checks over positions, allowance, ownership and recontact."""

from itertools import pairwise

from .chain_catalog import require
from .grid_policy import consistent
from .reacquire_replay import segment
from .reacquire_sight import GROUND, HATCH, RIM


def cost(line, a, b):
    cells = line[a : b + 1]
    consistent(len(cells) == b - a + 1 and b >= a, "inverted path")
    feet = 0
    for p, q in pairwise(cells):
        consistent(
            sum(abs(x - y) for x, y in zip(p, q, strict=True)) == 1, "missed step"
        )
        feet += 5 * (1 + int(p[2] != q[2] and p != (4, 1, 12)))
    return feet


def check(key, x, r, rule, *, extra=0, layout="blocks"):
    from .museum_floor import die

    seed, n, _mode, plan = key
    line, corners = segment(x, extra, layout)
    last = [e for e in x["steps"] if e[1] == "move"][-1]
    start = x["end"]
    rush = [
        sum(e[1] == "move" and e[-1] == "dash" and e[0] < last[0] for e in x["steps"]),
        sum(e[1] == "follow" and e[4] > e[5] for e in x["steps"]),
    ]
    wear = [0, 0]
    for e in x["steps"]:
        if e[1] == "wear" and e[0] < last[0]:
            wear[e[2]] = e[4]
    lead = [RIM, line.index(x["loc"]["tail"])]
    actions = set()
    paid = set()
    stock = int(plan == "grasp" and not (x["spentV13"] or x["spent"]))
    donated = 0
    found = 0
    lost = 0
    looking = False
    faces = {}
    previous = start - 12

    def balance():
        return rush + wear

    for when, kind, *a in r["actions"]:
        require(previous <= when < 21600 and (when - start) % 6 == 0, "foreign clock")
        previous = when
        if kind == "break":
            old, pos, runner, rolls, total, state, goal, mark = a
            require(
                not looking
                and runner - pos > 1
                and mark == balance()
                and any(old < b < runner for b in (HATCH, RIM, *corners)),
                "no screen",
            )
            require(
                rolls == [die(seed, n, f"watch/hide/{when}/{k}") for k in range(2)]
                and total == min(rolls) + 5 - 2 * wear[0],
                "stealth",
            )
            bonus = faces.get((when, "corner"), 0)
            require((state != "pursuit") == (total + bonus > 12), "false escape")
            if state != "pursuit":
                lost += 1
            looking = state == "search"
            if looking:
                require(
                    goal > pos and goal in (41, 47, 66, *corners, 110),
                    "hidden destination",
                )
        elif kind == "seek":
            p, goal, _last_view, fee, cap = a
            require(
                looking
                and p <= goal
                and fee <= cap
                and goal in (41, 47, 66, *corners, 110),
                "blind pursuit",
            )
        elif kind == "found":
            p, z, mark = a
            require(looking and mark == balance(), "unpaid reset")
            consistent(
                z > p
                and not (p <= HATCH - int(rule.open_lip) < z)
                and not any(p < k < z for k in (RIM, GROUND, *corners)),
                "through a corner",
            )
            found += 1
            looking = False
        elif kind == "walk":
            who, first, last_cell, fee, cap, act, mark = a
            require((when, who) not in actions and mark == balance(), "free movement")
            actions.add((when, who))
            bound = (
                last[4] - last[5]
                if not who and when == start
                else (30 - 5 * wear[who]) * (1 + int(act == "dash"))
            )
            require(fee <= bound and 0 <= cap <= 60, "extra movement")
            consistent(
                lead[who] == first and cost(line, first, last_cell) == fee,
                "charged wrong path",
            )
            lead[who] = last_cell
            consistent(lead[0] > lead[1], "co-occupancy")
            if act in ("dash", "scan", "escape"):
                paid.add((when, who))
        elif kind == "dash":
            who, face, mark = a
            require((when, who) in paid, "unpaid Dash")
            rush[who] += 1
            if rush[who] > (4 if who else 5):
                require(
                    face == die(seed, n, f"aid/chase/{who}/con/{rush[who]}"), "new roll"
                )
                add = 1 if who else 2 + faces.get((when, "save"), 0)
                wear[who] += int(face + add - 2 * wear[who] < 10)
            else:
                require(face is None, "early save")
            require(mark == balance(), "fresh exhaustion")
        elif kind == "give":
            p, d, channel = a
            require(
                rule.extra
                and not donated
                and stock == 0
                and p == lead[0]
                and channel == rule.allow
                and (54 if channel == "line" else 66) <= p <= 72,
                "unearned grant",
            )
            consistent(d == max(5, abs(p - GROUND) * 5) <= 60, "too far")
            stock = 2
            donated = 1
        elif kind == "spend":
            token, use, label, face, mod, dc, add, ok = a
            require(
                stock == token
                and token in (1, 2)
                and (token == 2 or when < 9006)
                and add
                == die(
                    seed,
                    n,
                    "night/bardic/three" if token == 1 else "trail/street/three",
                    6,
                )
                and face + mod < dc
                and ok == (face + mod + add >= dc),
                "double die",
            )
            require(
                (when, use) not in faces
                and (use == "grip" or rule.gift in (use, "early")),
                "wrong trigger",
            )
            if use != "corner":
                require(face == die(seed, n, label), "substituted test")
            faces[when, use] = add
            stock = 0
        elif kind == "withdraw":
            require(wear[a[0]] == 5 and a[1] == balance(), "early withdrawal")
        elif kind == "grab":
            require(
                not looking
                and (when, 1) not in paid
                and lead[0] == lead[1] + 1
                and wear[1] < 5,
                "no legal contact",
            )
            require(
                a[0] == die(seed, n, f"watch/rope/grab/{(when - start) // 6}")
                and a[1]
                == (a[0] + 5 - 2 * wear[0] + faces.get((when, "grip"), 0) < 11),
                "wrong hold",
            )
        else:
            require(kind in ("outside", "escape"), "unknown event")
    require(
        lead == [r["runner"], r["guard"]]
        and donated == r["grants"]
        and rush == r["rush"]
        and wear == r["wear"]
        and max(wear) <= 5
        and lost == r["losses"]
        and found == r["regained"]
        and (
            r["stop"] != "clear" or r["ground"] and r["trail"] in ("withdrawn", "cold")
        ),
        "terminal mismatch",
    )
