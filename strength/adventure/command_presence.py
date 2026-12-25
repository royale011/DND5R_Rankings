"""A Warlord can replace a blocked second bolt with a real ally's next attack."""

import json
import sys
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

if __package__:
    from . import arsenal_patrol as first
else:
    import arsenal_patrol as first

FIELD = first.FIELD
pilot = first.pilot
book = first.book


def license_rule():
    path = ROOT / book.sources()["Warlord"]["file"]
    data = json.loads(path.read_text(encoding="utf-8-sig"))["classFeature"]
    feature, attacks = data[65], data[71]
    require(
        feature["name"] == "Battlefield Presence"
        and all(
            t in str(feature["entries"])
            for t in (
                "see or hear you",
                "next time",
                "during their turn",
                "start of your next turn",
                "per round",
            )
        )
        and "either or both attacks" in str(attacks["entries"]),
        "unverified grant",
    )
    return digest([feature, attacks])


def potential(g, q):
    if not q.awake or not q.active or q.vanish is not None:
        return 0
    tools = []
    for foe in g.live():
        if g.dist(q, foe) <= 5 and g.sight(q, foe, 5):
            tools.append(q.card.close)
        elif (
            q.card.far and q.stock.get("ammo", 0) and g.sight(q, foe, q.card.far.limit)
        ):
            tools.append(q.card.far)
    # A visible, affordable strike is a reason to grant. It is not a
    # promise that the recipient will still choose the Attack action.
    return max((t.count * (1 + t.faces) + 2 * t.flat for t in tools if t), default=0)


@contextmanager
def available(slot, records):
    original = FIELD.play
    turn = FIELD.round_turn
    take = FIELD.weapon
    strike = FIELD.strike
    issued = None
    active = None
    pending = None
    roll = None

    def begin(g):
        nonlocal issued, pending, active, roll
        roll = None
        issued = []
        active = None
        pending = None
        records.append(issued)
        return original(g)

    def step(g, uid):
        nonlocal pending
        if uid == slot and pending is not None:
            pending["end"] = "expired"
            pending = None
        turn(g, uid)

    def invoke(g, p, q, tool, key, *, reaction=False):
        nonlocal pending, active, roll
        if p.i == slot and key == "attack/0" and tool.name == "Light Crossbow":
            before = p.stock["ammo"]
            z = take(g, p, q, tool, key, reaction=reaction)
            if p.stock["ammo"] == before - 1:
                roll = g.tick
            return z
        if (
            p.i == slot
            and key == "attack/1"
            and tool.name == "Light Crossbow"
            and roll == g.tick
            and g.dist(p, q) <= tool.limit
            and g.sight(p, q, tool.limit)
        ):
            require(
                p.level("Warlord") == 13
                and p.awake
                and not reaction
                and pending is None
                and g.owner == slot,
                "unpaid replacement",
            )
            allies = [
                (potential(g, h), -h.i, h)
                for h in g.party[:4]
                if h.i != slot and g.sight(h, p)
            ]
            remaining = [x for x in allies if x[0] > 0]
            if remaining:
                estimate, _, helper = max(remaining)
                pending = {
                    "at": g.tick,
                    "pos": g.queue.index(slot),
                    "id": helper.i,
                    "priority": estimate,
                    "recipient": g.queue.index(helper.i),
                    "line": g.dist(p, helper),
                    "end": "no-further-turn",
                }
                issued.append(pending)
                return True
            return take(g, p, q, tool, key, reaction=reaction)
        if (
            not reaction
            and pending is not None
            and p.i == pending["id"]
            and key == "attack/0"
        ):
            require(p.awake and g.owner == p.i, "late recipient")
            # Declining the Attack action does not consume the opportunity.
            # This actor actually used a legal weapon on their own turn.
            can = (tool.limit == 5 or bool(p.stock.get("ammo"))) and g.sight(
                p, q, tool.limit
            )
            z = take(g, p, q, tool, key, reaction=False)
            if not can:
                return z
            active = pending
            pending = None
            active.update(turn=g.tick, end="no-second-target")
            if p.awake and g.live():
                strike(g, p, "presence/" + str(slot))
            active = None
            return z
        if p.i != slot and key == "presence/" + str(slot):
            require(
                active
                and active["id"] == p.i
                and p.awake
                and not reaction
                and active["end"] == "no-second-target"
                and g.owner == p.i,
                "phantom strike",
            )
            if tool.limit != 5 and tool.name in (
                "Light Crossbow",
                "Heavy Crossbow",
                "Hand Crossbow",
                "Musket",
                "Pistol",
            ):
                active["end"] = "loading-not-reviewed"
                return False
            if not g.sight(p, q, tool.limit) or (
                tool.limit != 5 and not p.stock.get("ammo")
            ):
                return False
            before = p.stock.get("ammo", 0)
            distance = g.dist(p, q)
            previous = q.hp
            z = take(g, p, q, tool, key, reaction=False)
            used = before - p.stock.get("ammo", 0)
            require(used == int(tool.limit != 5), "wrong projectile")
            active.update(
                end="made",
                instrument=tool.name,
                enemy=q.i,
                dist=distance,
                limit=tool.limit,
                spent=used,
                damage=previous - q.hp,
            )
            return z
        return take(g, p, q, tool, key, reaction=reaction)

    with (
        patch.object(FIELD, "play", begin),
        patch.object(FIELD, "round_turn", step),
        patch.object(FIELD, "weapon", invoke),
    ):
        yield


def one(cfg, j):
    result = []
    seed, order, _ = pilot.draws()[j]
    slot = order.index(0)
    for i, (k, hands) in enumerate(cfg[0]):
        if hands[0][0].kit.apply().hand.cls != "Warlord":
            continue
        h = pilot.choice(hands, seed, slot)
        who = hands[h][0]
        if who.far.name != "Light Crossbow":
            continue
        offers = []
        cost = []
        with first.enter(who, slot, cost), available(slot, offers):
            z = pilot.attempt((j, i, h, False, "base"), cfg)
        require(len(offers) == len(cost) == 2, "wrong rulers")
        result.append(
            [i, h, offers, [[x[t] for t in first.KEYS] for x in cost], z[3], z[4]]
        )
    return [seed, slot, result]


def signature():
    return [license_rule(), sha(Path(__file__).read_bytes()), first.signature()]


def run(src, out, n):
    require(
        not out.exists()
        and not out.resolve().is_relative_to(ROOT.resolve())
        and 1 <= n <= 16,
        "external",
    )
    out.mkdir()
    (out / "inputs.txt").write_bytes(encode(signature()))
    jobs = [
        Job(
            str(i),
            [sys.executable, "-B", __file__, str(src), str(out), str(n), str(i)],
            timeout=2600,
        )
        for i in range(n)
    ]
    errors = []
    for t in run_jobs(jobs, n):
        if t.exitcode or t.error or t.timed_out:
            errors.append(t.stderr.decode()[-966:])
    require(not errors and len(list(out.glob("*.json"))) == 572, str(errors[:1]))


if __name__ == "__main__":
    src, out = map(Path, sys.argv[1:3])
    n = int(sys.argv[3])
    if len(sys.argv) == 4:
        run(src, out, n)
    else:
        stock, settings = book.config(src)
        pin = digest(stock)
        for idx in range(int(sys.argv[4]), 572, n):
            (out / f"{idx}.json").write_bytes(
                encode([pin, one(settings["issued"], idx)])
            )
