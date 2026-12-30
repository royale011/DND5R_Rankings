"""Independent follow-ups after an observed collapse, plus the H2 messenger."""

from collections import Counter

from . import custody_prize as prize
from . import custody_records as checks
from . import custody_repeat as repeat
from . import custody_summary as stats
from . import custody_verify as proof
from . import custody_visit as visit
from . import duty_calendar as calendar
from . import duty_check as duty
from .chain_catalog import require
from .cordon_grants import roll
from .ritual_trials import load
from .validation import digest

v = checks.v


def check_items(x):
    op = v.op(x)
    seq = proof.schedule(op)
    active = {}
    spent = set()
    held = op["safekeeping"]
    for t in held:
        require(seq[t["seq"]] == (t["round"], t["by"], t["at"]), "stale reservation")
        if "released" in t:
            require(
                active.pop(t["released"]) == t["keeper"]
                and any(
                    k["type"] == "fallen"
                    and k["id"] == t["keeper"]
                    and k["at"] == t["at"]
                    for k in op["log"]
                ),
                "returned before defeat",
            )
            continue
        require(
            t["witnesses"]
            and t["seq"] > op["interruptions"][0]["seq"]
            and t["seq"] not in spent,
            "extra action",
        )
        spent.add(t["seq"])
        if t.get("took"):
            name = t["took"]
            require(
                name not in active and name in dict(t["available"]), "weapon duplicated"
            )
            a, b = tuple(t["atPoint"]), tuple(dict(t["available"])[name])
            require(
                proof.board.distance(x["q"]["grid"], a, b) <= 5
                and proof.board.visible(a, b, True),
                "confiscation out of reach",
            )
            active[name] = t["by"]
    require(
        x["q"]["ground"] != "guard" or all(not t.get("took") for t in held),
        "unpaid disarm",
    )
    return {
        "watch": int(bool(held)),
        "taken": sum(bool(t.get("took")) for t in held),
        "returned": sum("released" in t for t in held),
        "blade": int(any(t.get("why") == "switch-to-blade" for t in op["log"])),
    }


def guard(test):
    root = test.root
    codes = prize.bind(root, root / "guard")
    test.verify("guard", codes)
    out = []
    for key in sorted(codes):
        xs = prize.inputs(root, key)
        if not xs:
            continue
        ys = test.batch("guard", key, prize.requests(xs))
        for i, y in enumerate(ys):
            x = xs[i // len(prize.PLANS)]
            require(
                checks.first(x) == checks.first(y), "known recovery guided a decision"
            )
            out.append(
                dict(
                    parent=digest(x),
                    ground=y["q"]["ground"],
                    oldLife=stats.fa.status(x),
                    life=stats.fa.status(y),
                    oldHostage=int(x["delivered"]),
                    hostage=int(y["delivered"]),
                    cargo=int(bool(y["cargo"])),
                    seed=y["q"]["seed"],
                    face=v.wave(y)["asked"] or 0,
                    stop=v.op(y)["stop"],
                    **check_items(y),
                    trace=digest(y),
                )
            )
    return out


def samples(test):
    root = test.root
    codes = repeat.bind(root, root / "repeat")
    test.verify("repeat", codes)
    records = []
    for key in sorted(codes):
        x = repeat.opening(root, key)
        ys = test.batch("repeat", key, repeat.requests(x))
        for y in ys:
            q = y["q"]
            require(checks.first(x) == checks.first(y), "rerolled a previous round")
            op = v.op(y)
            faces = []
            for t in y["contact"]["extraSaves"]:
                draw = t["stream"]
                if draw is None:
                    require(t["next"] == t["original"], "changed original save")
                else:
                    require(
                        draw == q["repeat"]
                        and t["next"] == roll(draw, 20, "revive", t["n"], t["id"]),
                        "changed new save",
                    )
                if t["id"] == "rogue" and t["n"] > 9 and 20 not in faces:
                    faces.append(t["next"])
            if q["restart"] == "rise":
                require(faces == [15, 14, 7, 20], "earlier defeat changed")
            require(faces and v.wave(y)["asked"] == 1, "missing save")
            records.append(
                dict(
                    side="full" if key == "aid-main" else "ref",
                    seed=q["seed"],
                    draw=q["repeat"],
                    ground=q["ground"],
                    start=q["restart"],
                    saves=" ".join(map(str, faces)),
                    up=int(20 in faces),
                    won=int(op["stop"] in ("controlled", "tend")),
                    stop=op["stop"],
                    life=stats.fa.status(y),
                    cargo=int(bool(y["cargo"])),
                    hostage=int(y["delivered"]),
                    **check_items(y),
                    trace=digest(y),
                )
            )
    return records


def visit_key(r):
    return (
        r["arm"],
        r["side"],
        int(r["level"]),
        r["grid"],
        int(r["seed"]),
        int(r["face"]),
    )


def meetings(test):
    root = test.root
    code = visit.bind(root, root / "visits")
    test.verify("visits", code)
    previous = {
        visit_key(r): r["effect"]
        for r in checks.prev.read_table(checks.prev.PUBLIC / "visits.csv.gz")
        if r["policy"] == "quarter" and r["effect"] != "none"
    }
    records = []
    for name, plan, rows in visit.batches(root):
        for label, qs in (
            (name, visit.requests(rows)),
            ("move-" + name, [dict(x["q"], duty="quarter") for x in rows]),
        ):
            trials = load(root / "visits", label)
            require([x["q"] for x in trials] == qs, "changed duty")
            test.meta["batches"]["visits/" + label] = [len(trials), digest(trials)]
            # The first possible contact has no fabricated end of combat.
            test.meta["geometry"]["visits/" + label] = checks.validate(
                [x for x in trials if "open" not in x]
            )
        base = load(root / "visits", name)
        moved = load(root / "visits", "move-" + name)
        for j, (x, y) in enumerate(zip(rows, moved, strict=True)):
            a, b = base[2 * j : 2 * j + 2]
            require(a["contact"] == x["contact"], "foreknowledge")
            for t in (b, y):
                calendar.verify_order("quarter", a, t)
            duty.carry(a, y)
            key = stats.key(
                (
                    plan,
                    "scout",
                    "full" if name.endswith("main") else "ref",
                    x["q"]["level"],
                ),
                a,
            )
            start = previous.pop(visit_key(key), "absent")
            contact = b.get("open")
            retreat = y.get("retiring") or {}
            end = y["checks"][-1]
            bodies = v.op(x)["end"]["players"]
            shelter = visible = awake = 0
            if contact:
                receipt = contact["evidence"][-1]
                shelter = contact["at"] - retreat["at"]
                require(
                    shelter > 0
                    and receipt["order"] == end["order"]
                    and receipt["status"] == "contact-open"
                    and a["exit"]["at"] < retreat["at"],
                    "unpaid rescue",
                )
                for person in bodies:
                    pos = tuple(person["point"])
                    seen = (
                        proof.board.visible((11, 9), pos, True)
                        and proof.board.distance(key["grid"], (11, 9), pos) <= 60
                    )
                    visible += int(seen)
                    awake += int(seen and person["hp"] > 0)
            records.append(
                key
                | {
                    "previous": start,
                    "checkpoint": "contact-open"
                    if contact
                    else b["checks"][-1]["status"],
                    "visible": visible,
                    "standing": awake,
                    "paidMove": int(bool(retreat.get("at"))),
                    "relay": int("moves" in retreat),
                    "spare": shelter,
                    "after": end["status"],
                    "who": end["order"]["observer"],
                    "deadline": end["order"]["due"],
                    "delivered": end["reported"],
                    "before": int(a["delivered"]),
                    "afterHostage": int(y["delivered"]),
                    "trace": digest(y),
                    "compare": digest(b),
                }
            )
    return records, [
        {
            "arm": a,
            "side": b,
            "level": c,
            "grid": d,
            "seed": e,
            "face": f,
            "previous": g,
        }
        for (a, b, c, d, e, f), g in sorted(previous.items())
    ]


def table(rows):
    store = {}
    for r in rows:
        idx = r["side"], r["start"], r["ground"]
        t = store.setdefault(idx, Counter())
        t["n"] += 1
        for k in ("up", "won", "hostage"):
            t[k] += int(r[k])
        t["return"] += r["life"].count("V")
        t["deaths"] += r["life"].count("D")
        t["unknown"] += r["life"].count("?")
    return [
        dict(side=s, start=a, ground=b, **dict(t))
        for (s, a, b), t in sorted(store.items())
    ]
