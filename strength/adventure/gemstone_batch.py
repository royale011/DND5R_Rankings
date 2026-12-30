"""The V13 continuation preserves the time the real stone left the display."""

import sys
from pathlib import Path

from . import gemstone_room as room
from . import outrun_stride as edge
from . import reacquire_batch as parent
from . import reacquire_native as native
from . import reacquire_replay as street
from . import reacquire_sight as sight
from . import support_gate as gate
from . import watchhouse_batch as earlier
from . import watchhouse_gate as old
from . import watchhouse_rules as rules
from . import watchhouse_scene as hall
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest

HERE = Path(__file__).parent


def build(root, plan):
    music = plan == "grasp"
    p = native.build(root, music)
    require(p.name == parent.CODE[plan], "old release")
    f = opened(p)
    entry = "  timed(firstEntry[0],'roof-step',CARD);"
    if not music:
        change(
            f,
            "museum.mjs",
            [
                (
                    "  for(const [t]of rr.path)timed(t,'roof-step',CARD);",
                    "  const [firstEntry,...restOfTrip]=rr.path;\n"
                    + entry
                    + "\n  for(const [t]of restOfTrip)timed(t,'roof-step',CARD);",
                )
            ],
        )
    change(
        f,
        "museum.mjs",
        [
            (entry, entry + "\n" + (HERE / "gemstone_contact.js.inc").read_text()),
            ("foot:balance(),watchDuty:", "galleryHits,foot:balance(),watchDuty:"),
        ],
    )
    return seal(root / "museum-code", f)


def driver(plan):
    s = native.driver(plan == "grasp")
    return s.replace("foot:r.foot,", "galleryHits:r.galleryHits,foot:r.foot,").replace(
        "night:r.night,transitions,route,",
        "night:r.night,transitions:transitions.filter(y=>['roof-step','receipt','recover-egg','augment'].includes(y[2])),route,",
    )


def inside(base, n, alt, plan, history, cards, subject):
    q = base | {"subject": subject}
    prep = gate.gear.prepare(q, n, cards, "class", False)
    line = gate.rig.rope(q, n, cards, prep)
    require(prep["runner"] == "three" and line["status"] == "ready", "bad party")
    path = [[7506, "launch", "gallery"]]
    if history["owner"]:
        path.append([history["owner"], "take", "gallery"])
    sig = digest(history)
    night = {
        "steps": gate.earlier.guide_steps(prep["agent"], line, alt),
        "until": history["at"],
        "response": "unfinished",
        "trace": sig,
        "cost": line["paid"],
        "line": line["spans"] * (line["length"] - line["allowance"]),
        "feet": None,
        "vacant": False,
    }
    e = {
        "prep": prep,
        "bird": False,
        "path": path,
        "cut": history["at"],
        "trace": sig,
        "stop": history["stop"],
        "night": night,
        "assist": None,
        "orders": [],
        "later": False,
        "pulseRoom": "gallery",
    }
    if plan == "grasp":
        rolls = [r for r in history["events"] if r[1] == "inspire"]
        require(len(rolls) <= 1, "extra die")
        e["song"] = {"start": 5400, "plan": plan, "roll": rolls[0] if rolls else None}
    return q | {
        "repeat": n,
        "alternate": alt,
        "method": "brush",
        "stock": "class",
        "expedition": e,
    }


def handover(v, alt):
    if v["stop"] != "knocked-out" or v["loc"]["tail"] != (-1, 4, 0):
        return v
    src = v["at"]
    require(
        v["loc"].get("post") == (-1, 3, 0) and src in ((-2, 3, 0), (-1, 2, 0)),
        "undocumented turn",
    )
    start = v["loc"]["tail"]
    path = (
        room.grid.steps(start, (-1, 2, 0), (-2, 2, 0))
        if src == (-2, 3, 0)
        else room.grid.steps(start, (-2, 4, 0), (-2, 3, 0))
    )
    fee = room.grid.cost(path, alt)
    room.ruler.consistent(
        src not in path
        and path[-1] not in v["loc"].values()
        and fee <= 30
        and room.lane.span(path[-1], src, alt) == 5,
        "no approach for new escort",
    )
    return v | {
        "handover": (v["end"] + 6, path, fee),
        "loc": v["loc"] | {"tail": path[-1]},
    }


def request(base, n, alt, plan, cards, subject, history, v, r, access):
    q = (
        inside(base, n, alt, plan, history, cards, subject)
        if not v
        else old.bind(base, n, alt, plan, history, handover(v, alt), cards, subject)
    )
    if r:
        q = native.bind(q, v, r)
    else:
        q["expedition"]["effort"] = {"start": [0] * 4, "events": []}
    e = q["expedition"]
    if history["owner"]:
        require(e["path"][1][1] == "take", "no pickup")
        e["path"][1][0] = history["owner"]
    arrival = next((row for row in history["log"] if row[1] == "arrival"), None)
    names = room.NAMES.copy()
    if arrival:
        moment, _, post, first, _cell, _charge, closed = arrival
        names["relief"] = room.reinforcements.watch.NAMES[post]
        e["relief"] = [moment, names["relief"], first, closed, access == "pass"]
    tests = [z for z in history["log"] if z[1] == "force"]
    if tests:
        e["tests"] = tests
        if not arrival:
            e["relief"] = [
                None,
                room.reinforcements.watch.NAMES[tests[0][2]],
                tests[0][3],
                True,
                False,
            ]
    e["intercept"] = [
        [t, names[name], list(a), list(b), *tail]
        for t, kind, name, a, b, *tail in (
            row for row in history["log"] if row[1] == "strike"
        )
    ]
    return q


def starts(cards):
    for plan in ("grasp", "none"):
        for alt in (False, True):
            for base in gate.seat.candidates():
                for n in range(gate.seat.batch.RUNS):
                    v = gate.prefix.trial(base, n, cards, alt, climbs=64, inspire=plan)
                    if gate.run.boundary(v):
                        continue
                    yield (
                        (base["seed"], n, "alternating" if alt else "square", plan),
                        base,
                        v,
                    )


def groups(cards, policies=("ordinary",)):
    for key, q, s in starts(cards):
        seed, n, mode, plan = key
        alt = mode == "alternating"
        for name in policies:
            h = room.resume(seed, n, alt, plan, s, room.PLANS[name])
            v = r = None
            if h["stop"] == "through":
                ready = cards | {"Ranger": cards["Ranger"] | {"hp": h["hp"]}}
                v = hall.run(seed, n, alt, h, plan, ready, rules.VARIANTS["relief"])
                if v["reached"]:
                    r = street.chase(
                        seed, n, alt, plan, v, cards["Ranger"], sight.RULES["follow"]
                    )
                    r = edge.project(key, v, r, sight.RULES["follow"], "paid")
            request_pair = (
                {
                    seat: request(q, n, alt, plan, cards, seat, h, v, r, name)
                    for seat in ("Ref", "Wizard")
                }
                if name in ("ordinary", "lock", "pass", "force")
                else {}
            )
            yield key, name, s, h, v, r, request_pair


def run(root, workers):
    earlier.prepare(root, workers)
    jobs = {"grasp": [], "none": []}
    for key, _, _, _, _, _, pair in groups(earlier.party()):
        jobs[key[-1]].extend(pair.values())
    for plan, qs in jobs.items():
        gate.receipt.execute(
            root, workers, build(root, plan), "gallery-" + plan, driver(plan), qs
        )


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]))
