"""Reconstruct signed observations separately from the charge to a turn."""

from collections import defaultdict

from . import dens_grid as board
from . import grid_policy as grid
from . import wing_count as prior
from .field_profiles import require
from .perch_audit import B, G, W


def base_check(n, m, job, base, r):
    role, _arm, label, q = job
    require(
        r["seed"] == q["world"]["seed"] == base["seed"]
        and r["first"]["initial"]["roster"] == [role, "Guard", "Bard", "Guide"]
        and not r["first"]["rankEligible"]
        and not q["world"]["survey"]
        and "packet" not in q["world"]["situation"],
        "foreign party or map",
    )
    old = base["route"]
    f = r["route"]
    if old is None:
        require(
            f is None and not r.get("visit") and label in ("declared", "upper"),
            "new first attempt",
        )
        return
    require(
        f["before"] == old["before"]
        and f["rest"] == old["rest"]
        and f["told"] == old["told"]
        and f["at"] < r["first"]["night"]
        and not f["rankEligible"],
        "changed opening",
    )
    if label in ("declared", "upper") or "loss" in r or "escape" in r:
        require(
            normalize(f) == normalize(old),
            "changed original path",
        )
        if label in ("declared", "upper"):
            prev = base["visit"]
            v = r["visit"]
            require(bool(v) == bool(prev), "changed original entry")
            if prev:
                prev, nextv = prev.get("first", prev), v.get("first", v)
                before = prev["prior"]["next"]
                adjusted = {
                    **before,
                    "shared": {
                        **before["shared"],
                        "sourceRef": "project:2D-declared-traversal",
                    },
                }
                require(
                    adjusted == nextv["prior"]["next"]
                    and prev["prior"]["last"] == nextv["prior"]["last"]
                    and prev["after"] == nextv["after"]
                    and r["visit"]["after"] == base["visit"]["after"],
                    "changed follow-up",
                )
    if n == "muster":
        return
    course = f["course"]
    book = course["book"]
    cfg = q["world"]["situation"]["bearing"]
    signal = f["told"]
    require(
        book["start"]
        == {
            "owner": W,
            "at": signal["at"],
            "id": signal["id"],
            "from": "cove",
            "declared": cfg["intent"],
            "retained": True,
        }
        and signal["who"] == G
        and signal["to"] == W
        and book["strict"] == cfg["strict"]
        and role in prior.staff.GROUP
        and f["actions"][0]
        == [signal["id"], signal["at"], G, "show-approach", "exclusive", W],
        "unearned declaration",
    )
    shift = f["report"]["state"]
    require(
        shift["at"] > signal["at"]
        and shift["mental"] == ([5, 1, -1] if role == prior.staff.AU else [1, 5, 0])
        and shift["source"] == prior.staff.refs(role)[1]["sourceId"],
        "observer capabilities",
    )
    receipt = book["receipt"]
    report = (f["picture"] or {}).get("report")
    if receipt:
        stamp = book["stamp"]
        require(
            stamp
            and report
            and f["location"] == "cove"
            and f["hp"] > 0
            and not f["report"]["active"]
            and report["bearing"] == stamp["bearing"]
            and receipt
            == {
                "owner": W,
                "to": B,
                "id": report["id"],
                "source": stamp["id"],
                "at": report["when"],
            }
            and receipt["at"] == f["at"] > stamp["at"]
            and f["actions"][-1]
            == [receipt["id"], f["at"], W, "wing-report", "exclusive", B],
            "false delivery",
        )
    require(
        bool(receipt)
        == bool(report and report["bearing"])
        == bool(
            r.get("visit") and "escape" not in r and f["outcome"] != "back-without-view"
        ),
        "false handoff",
    )
    if not cfg["intent"]:
        require(
            not book["log"]
            and book["lost"] == [["not-planned", signal["id"]]]
            and not any(book[k] for k in ("receipt", "stamp", "anchor", "fix")),
            "retrospective navigation",
        )
    require(
        (cfg["drift"] != "off") == bool(course["pushed"]) == bool(course["changes"])
        and (cfg["drift"] == "return") == bool(course["retraced"]) == bool(book["fix"]),
        "extra pressure",
    )


def movement(m, job, r):
    role, _arm, _label, q = job
    f = r["route"]
    if not f:
        return
    cfg = q["world"]["situation"]["bearing"]
    sit = q["world"]["situation"]["wing"]
    c = f["course"]
    push = c["pushed"]
    ret = c["retraced"]
    book = c["book"]
    steps = []
    lost = []
    offset = [0, 0, 0]
    anchor = None
    fix = None
    stamp = None

    def move(t, tx, a, b, kind="self", heading=True, length=True):
        nonlocal offset
        if not cfg["intent"] or stamp:
            return
        delta = board.delta(a, b)
        grid.consistent(
            max(map(abs, delta)) == 5 and all(d in (-5, 0, 5) for d in delta),
            "unmeasured leg",
        )
        direction = [d // 5 for d in delta] if heading else None
        reliable = heading and length
        source = (
            ("tracked" if kind == "self" else "confirmed") if reliable else "incomplete"
        )
        steps.append([t, tx, kind, direction, 5 if length else None, source])
        if not reliable or kind == "forced" and cfg["strict"]:
            lost.append(["strict" if cfg["strict"] else "unknown", tx])
            offset = None
        elif offset is not None:
            offset = [x + y for x, y in zip(offset, delta, strict=True)]

    records = defaultdict(list)
    for a in f["actions"]:
        if a[3] in ("wing-mark", "dash", "wing-fly", "bearing-revisit"):
            records[a[1]].append(a)
    legs = iter(f["legs"])
    marks = iter(f["marks"])
    i = board.COVE
    delta = -1
    mark = 0
    shifted = False
    witness = []
    prev = f["report"]["state"]["at"]
    for t, start, end, spent, allowed in f["turns"]:
        require(
            t > prev
            and (t - prev) % 6 == 0
            and t < f["report"]["state"]["until"]
            and start == i,
            "turn order",
        )
        paid = odd = 0
        budget = 60
        prev = t
        for tx, _, who, kind, ch, to in records.pop(t):
            require(who == W, "wrong observer")
            if kind == "dash":
                require(ch == "main" and budget == 60, "double dash")
                budget = 120
                continue
            require(ch == "movement", "no movement")
            if kind == "wing-mark":
                a, b = prior.POINTS[mark : mark + 2]
                x = next(marks)
                mark += 1
                require(
                    i == 2
                    and x
                    == dict(
                        id=tx,
                        at=t,
                        paid=paid + 5,
                        budget=budget,
                        **{"from": a, "to": b},
                    )
                    and b == to,
                    "false landing",
                )
                move(t, tx, a, b)
                paid += 5
                if mark == 2 and cfg["intent"]:
                    stamp = {"at": t, "id": tx, "place": "B13-entry", "bearing": offset}
                    if offset is not None:
                        grid.consistent(
                            offset == board.delta(board.TRACK[-1], b),
                            "position differs from observations",
                        )
                if mark == 4:
                    delta = 1
            elif kind == "bearing-revisit":
                require(
                    shifted
                    and i == 27
                    and to == board.ZONES[28]
                    and anchor
                    and not fix
                    and offset is None,
                    "not the earlier landmark",
                )
                paid += 5
                require(
                    ret == {"id": tx, "at": t, "paid": paid, "carry": odd},
                    "free recalibration",
                )
                grid.consistent(
                    board.visible(m, board.TRACK[27], 1, board.TRACK[28], 5),
                    "unknown reference",
                )
                fix = {
                    "name": anchor["name"],
                    "id": tx,
                    "at": t,
                    "source": anchor["id"],
                }
                offset = anchor["offset"]
                i = 28
                witness.append([28, t])
            else:
                j = i + delta
                a, b = (prior.sight.point(k, True) for k in (i, j))
                cost, odd = board.price(m, a, b, odd)
                paid += cost
                row = next(legs)
                require(
                    to == board.ZONES[j] and row[:3] == [j, t, tx],
                    "disconnected flight",
                )
                grid.consistent(
                    row[3:] == [cost, odd, paid]
                    and (
                        max(i, j) > board.WEST
                        or all(not board.wall(p) for p in board.sweep(a, b))
                    ),
                    "route cost or obstruction",
                )
                witness.append(row)
                i = j
                known = not (i == 28 and sit["skip"])
                move(t, tx, a, b, heading=known, length=known)
                if i == 28 and delta < 0 and cfg["intent"] and known:
                    anchor = {"name": "corridor-turn", "id": tx, "offset": offset}
                    if push:
                        require(
                            not shifted
                            and push
                            == {
                                "from": 28,
                                "to": 27,
                                "id": push["id"],
                                "at": t,
                                "spent": paid,
                                "carry": odd,
                            }
                            and c["changes"][0]
                            == {
                                "id": W,
                                "from": board.ZONES[28],
                                "at": board.ZONES[27],
                                "oldHolder": None,
                                "holder": None,
                            },
                            "no world event",
                        )
                        shifted = True
                        i = 27
                        b2 = prior.sight.point(27, True)
                        grid.consistent(
                            board.visible(m, b, 1, b2, 5)
                            and board.price(m, b, b2, odd) == (5, odd),
                            "unobserved shift",
                        )
                        move(
                            t,
                            push["id"],
                            b,
                            b2,
                            "forced",
                            cfg["drift"] != "no-heading",
                            cfg["drift"] in ("known", "no-heading"),
                        )
                        witness.append([27, t])
            grid.consistent(paid <= budget, "overdrawn movement")
        grid.consistent([i, paid, budget] == [end, spent, allowed], "turn balance")
    require(
        not records
        and next(legs, None) is None
        and next(marks, None) is None
        and shifted == bool(push)
        and i == f["i"]
        and mark in (0, 4),
        "incomplete travel",
    )
    require(
        book["log"] == steps
        and book["anchor"] == anchor
        and book["fix"] == fix
        and book["stamp"] == stamp
        and (not cfg["intent"] or book["lost"] == lost),
        "log mismatch",
    )
    if push:
        focus = prior.watches(m, r["seed"], {**f, "legs": witness}, sit)
        require(focus == f["focus"], "lost concentration")
    if r["visit"] and "escape" not in r and f["outcome"] != "back-without-view":
        if q["world"]["situation"].get("news") == "share":
            # A plan to relay a *possible* second scout's sensor is not
            # evidence of a spell. A physical report still uses the same
            # communication, position, combat and payment checks.
            visit = r["visit"]
            packet = visit.get("first", visit)["prior"]["next"]
            require(
                not packet["eye"]["sensor"] and packet["shared"]["speaker"] == W,
                "borrowed sight",
            )
            if "first" in visit and visit["after"]["departed"]:
                report = visit["after"]["ready"]["sight"]
                require(
                    not report["available"]
                    and report["reason"] == "inactive"
                    and report["message"] is None
                    and report["source"] is None,
                    "fictitious sensor",
                )
            q = {
                **q,
                "world": {
                    **q["world"],
                    "situation": {**q["world"]["situation"], "news": "ended"},
                },
            }
        prior.transfer(m, role, q, r)


def clearance(m, f):
    """Compare the low track with a predeclared climb. Look only at posts at that turn."""
    if not f or not f.get("join"):
        return 0, 0
    plans = iter(f["upper"])
    up = passing = ended = False
    cells = [[x * 5, y * 5, 0] for x, y in board.MAP["sentries"]]
    steps = iter(f["legs"])
    leg = next(steps, None)

    def above(i):
        return [*board.TRACK[i][:2], 10 if 18 <= i <= 35 else 5]

    for t, start, end, *_ in f["turns"]:
        for row in f["watch"]:
            if row["at"] < t or row["at"] == t and not f["join"]["first"]:
                cells[row["k"]] = (
                    row["trail"]["cells"][-1] if row["trail"] else row["from"]
                )
        occupied = {point for v in cells for point in board.squares(v, 2)}
        prev = start
        while leg and leg[1] == t:
            j, _, tx, *_ = leg
            up = j > prev
            if up and 16 <= prev <= 36:
                a, b = above(prev), above(j)
                require(next(plans) == [tx, a, b], "wrong height")
                grid.consistent(
                    all(
                        not board.wall(p)
                        and (p[2] >= 10 or (*p[:2], 0) not in occupied)
                        for p in board.sweep(a, b)
                    )
                    and board.price(m, a, b, 0)
                    == board.price(m, board.TRACK[prev], board.TRACK[j], 0),
                    "airspace collision",
                )
            if tuple(board.TRACK[j]) in occupied:
                grid.consistent(up and 18 <= j <= 35, "unresolved hostile square")
                passing = True
                if end == j:
                    ended = True
            prev = j
            leg = next(steps, None)
    require(next(plans, None) is None and leg is None, "extra air movement")
    return int(passing), int(ended)


def normalize(f):
    if not f:
        return None
    # A different number of nodes inspected by the chase search is not an
    # extra movement. Keep the entire executed route, time, charge and rolls.
    return {
        **{k: v for k, v in f.items() if k not in ("upper", "course", "watch")},
        "watch": [
            {
                **row,
                "trail": {k: v for k, v in row["trail"].items() if k != "explored"}
                if row["trail"]
                else None,
            }
            for row in f["watch"]
        ],
    }
