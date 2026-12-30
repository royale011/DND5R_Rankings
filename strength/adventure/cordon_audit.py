"""Independent receipts for the chamber, the old responses and the additional seven turns."""

import hashlib
import json
from functools import lru_cache

from . import grid_policy as grid
from . import recontact_watch as earlier
from .chain_catalog import require
from .escape_map import neighbors
from .lifeline_grid import feet
from .pursuit_audit import IDS, clock, expenses

CELLS = (
    (-4, 10),
    (-5, 9),
    (-6, 8),
    *((-6, y) for y in range(7, 2, -1)),
    (-5, 3),
    (-5, 2),
    (-5, 1),
    (-5, 0),
    (-5, -1),
    (-4, -2),
    (-3, -3),
    (-2, -4),
    (-1, -4),
)
PADS = dict(zip(IDS, ((-5, 2), (-5, 3), (-4, 3), (-4, 2)), strict=True))
BLOCKED = {(x, y) for x in range(-5, -2) for y in range(4, 7)}


@lru_cache(100000)
def die(seed, rank, turn, i, kind, j):
    # Same public draw address, separately reconstructed.
    for n in range(32):
        buf = json.dumps(["outpost", seed, "cordon", turn, i, kind, j, n], separators=(",", ":")).encode()
        raw = int.from_bytes(hashlib.sha256(buf).digest()[:4], "little")
        if raw < (2**32 // rank) * rank:
            return raw % rank + 1
    raise ValueError("exhausted draw")


def check_route(mode, path, previous):
    start, end = path["start"], path["place"]
    grid.consistent(start == previous and 0 <= end < len(CELLS), "flight discontinuity")
    step = 1 if end > start else -1
    moves = 0
    diagonals = 0
    for k in range(start, end, step):
        a, b = CELLS[k], CELLS[k + step]
        legal = [u for u, d, _ in neighbors(a, -4) if u == b]
        corners = {a, b, (a[0], b[1]), (b[0], a[1])}
        grid.consistent(legal and BLOCKED.isdisjoint(corners), "crossed blocked corner")
        diagonals += int(a[0] != b[0] and a[1] != b[1])
        moves += 1
    cost = 5 * (moves + (diagonals // 2 if mode == "alternating" else 0))
    grid.consistent(cost == path["cost"] <= 40, "wrong flight budget")
    return end


def visible(mode, pos, spots, door):
    # The scorpion is behind the four marked pads. A view to the slab
    # needs the northern aperture and a paid approach to its west face.
    out = {}
    for i, site in zip(IDS, spots, strict=True):
        if site == "11a" and 7 <= pos <= 10:
            out[i] = max(10, feet(mode, CELLS[pos], PADS[i]))
        elif i == "rogue" and pos == 16 and door and site == "11c":
            out[i] = feet(mode, CELLS[pos], (1, -3))
    return out


def geometry(mode, key, b):
    if "goal" not in b:
        require(b["prefix"]["reason"] in ("no-screen-caster", "fallen") and "air" not in b, "unbound loss")
        return earlier.check_lane(mode, key, b)
    # The parent checker knows only material-plane endpoints. Prove the
    # four intervening arrivals and the subsequent actual plane change.
    bridge = b
    shifted = b["air"]["crossed"]
    if shifted and shifted["round"] < 5:
        before = {r["id"]: r for r in b["withdrawal"]["arrivals"] if r["at"] <= shifted["round"] * 6}
        require(
            set(before) == set(IDS)
            and all(r["from"] in ("passage-11c", "13", "retreat-safe") for r in before.values())
            and b["goal"]["local"]["sites"] == ["border-north"] * 4
            and b["goal"]["at"] == shifted["round"] * 6,
            "crossing not supported by arrivals",
        )
        require(
            b["air"]["turns"][-1]["positions"] == ["11a"] * 4
            and all(h > 0 for h in b["air"]["turns"][-1]["after"]),
            "unavailable fellow traveller",
        )
        bridge = {**b, "goal": {**b["goal"], "local": {**b["goal"]["local"], "sites": ["11a"] * 4}}}
    earlier.check_lane(mode, key, bridge)
    grid.consistent(len(set(PADS.values())) == 4 and BLOCKED.isdisjoint(PADS.values()), "landing conflict")
    grid.consistent(all(feet(mode, a, z) <= 5 for a in PADS.values() for z in PADS.values()), "passenger")
    pos = 0
    for t in b["air"]["turns"]:
        pos = check_route(mode, t["path"], pos)
        allowed = visible(mode, pos, t["positions"], t["open"])
        died = {x[0] for attack in t["moves"] for x in attack["hit"] if x[5]}
        already = {k for k, v in zip(IDS, t["dead"], strict=True) if v} - died
        present = set(allowed) - already
        grid.consistent(present == set(t["seen"]), "saw through corner")
        for move in t["moves"]:
            target = move["id"]
            grid.consistent(
                target in present and allowed.get(target) == move["feet"] <= 30, "attack past wall"
            )
            grid.consistent(all(x[0] in present for x in move.get("react", [])), "blind response")
            if move["spell"] == "Fireball":
                grid.consistent(
                    7 <= pos <= 10 and (move["cancelled"] or {v[0] for v in move["hit"]} == present),
                    "partial blast",
                )
            if move["spell"] == "Fire Ray":
                grid.consistent(all(x[0] in present for x in move["shots"]), "unseen second ray")
            present.difference_update(x[0] for x in move["hit"] if x[5])


def audit_attack(b, turn, move, stock, used):
    seed = b["q"]["seed"]
    kind, i, target = move["spell"], move["i"], move["id"]

    def draw(n, key, j=0):
        return die(seed, n, turn["turn"], i, key, j)

    counter = False
    for who, action, cost, *info in move["react"]:
        require(who not in used, "two reactions during one enemy group")
        used.add(who)
        if action == "Counterspell":
            shots, dc, stopped = info
            require(
                cost >= 3
                and who in ("wizard", "warlock")
                and shots == [draw(20, "counter", j) for j in (0, 1)],
                "missed counter",
            )
            require(stopped == int(max(shots) + 2 < dc) and not counter, "wrong Magic Resistance")
            counter = bool(stopped)
        elif action == "Shield":
            require(who == "wizard" and cost >= 1 and kind != "Fireball", "illegal ward")
        else:
            require(
                action == "Uncanny Dodge" and not cost and who == "rogue" and kind == "Fire Ray",
                "invalid dodge",
            )
    if kind == "Fire Ray":
        require(0 < len(move["shots"]) <= 2, "excess rays")
        amounts = []
        for j, (who, face, ac, hit, dice, halve) in enumerate(move["shots"]):
            original = draw(20, "ray", j * 2)
            require(
                face in (original, min(original, draw(20, "ray", j * 2 + 1)))
                and hit == int(face == 20 or face != 1 and face + 5 >= ac),
                "ray accuracy",
            )
            require(
                len(dice) == (6 if face == 20 else 3) * hit
                and dice == [draw(6, f"fire{j}", k) for k in range(len(dice))],
                "ray damage",
            )
            require(not halve or [who, "Uncanny Dodge", 0] in move["react"], "unpaid dodge")
            if hit:
                amounts.append([who, sum(dice) // (2 if halve else 1)])
        require(amounts == [x[:2] for x in move["hit"]], "ray HP")
        return
    require(kind in ("Fireball", "Magic Missile") and move["cancelled"] == counter, "unregistered spell")
    slot = 2 if kind == "Fireball" else 0
    require(stock[i][slot] > 0, "spent spell twice")
    if counter:
        require(not move["hit"] and "dice" not in move, "interrupted damage")
        return
    stock[i][slot] -= 1
    if kind == "Magic Missile":
        if move["protected"]:
            require(not move["hit"] and "dice" not in move and target == "wizard", "unprotected")
            return
        darts = [1 + draw(4, "dart", j) for j in range(3)]
        expected = darts if b["q"]["volley"] == "darts" else [sum(darts)]
        hits = move["hit"]
        require(
            hits
            and darts == move["dice"]
            and expected[: len(hits)] == [x[1] for x in hits]
            and all(x[0] == target for x in hits)
            and (len(hits) == len(expected) or hits[-1][5]),
            "missile payment",
        )
    else:
        require(move["dice"] == [draw(6, "ball", j) for j in range(8)], "not 8d6")
        for (who, die1, die2, ok, evade), x in zip(move["saves"], move["hit"], strict=True):
            require(
                who == x[0]
                and (
                    not die1
                    and not x[2]
                    or die1 == draw(20, "dex/" + who)
                    and die2 in (die1, draw(20, "dex/" + who, 1))
                ),
                "different dexterity check",
            )
            require(not evade or who == "rogue" and x[2] > 0, "invalid Evasion")
            dmg = sum(move["dice"])
            require(x[1] == (0 if evade and ok else dmg // 2 if evade or ok else dmg), "blast damage")


def validate(b):
    q, air = b["q"], b["air"]
    loss = b["prefix"]["response"].get("loss")
    start = (loss["at"] - b["epoch"]) // 6 if loss else 5
    require(not air["crossed"] or loss, "escape without sign")
    verify_relay(b)
    require(
        [t["turn"] for t in air["turns"]]
        == list(range(start + 1, 6 if air["crossed"] is None else air["crossed"]["round"] + 1)),
        "replayed party window",
    )
    earlier.previous.doors(b) if q["gate"] == "two" else earlier.previous.base.parent.audit.prev.threshold(b)
    hold = min(earlier.previous.entry(q).values()) if q["gate"] == "two" else q["hold"]
    clock({**b, "q": {**q, "hold": hold}})
    inventory = [[3, 2, int(not e["slotSpent"])] for e in b["prefix"]["response"]["volley"]["log"]] + [
        [3, 2, 1]
    ]
    end = [[*r[:7], r[7].copy()] for r in b["end"]]
    for t in air["turns"]:
        require(
            [m["i"] for m in t["moves"]] == list(range(len(t["moves"]))) and len(t["moves"]) <= 7,
            "enemy group",
        )
        hp = dict(zip(IDS, t["before"], strict=True))
        used = set()
        for m in t["moves"]:
            require(hp[m["id"]] > 0, "attack on an unobserved unconscious target")
            audit_attack(b, t, m, inventory, used)
            for who, spell, rank, *_ in m["react"]:
                if not rank:
                    continue
                idx = IDS.index(who)
                require(spell in b["begin"]["prepared"][idx], "not prepared")
                end[idx][7][rank - 1] += 1
            for who, amount, previous, temp, remaining, dead, _ in m["hit"]:
                require(
                    hp[who] == previous
                    and remaining == max(0, previous - max(0, amount - temp))
                    and (not dead or not remaining),
                    "damage reset",
                )
                hp[who] = remaining
        require(list(hp.values()) == t["after"], "lost consequence")
        if t["turn"] == 5:
            require(
                t["before"] == [r[0] for r in b["goal"]["team"]]
                and t["positions"] == b["goal"]["local"]["sites"],
                "late action counted",
            )
    require((inventory if loss else None) == air["stock"] and b["end"] == b["final"], "stock mismatch")
    # The legacy expense checker receives the ending balance before the
    # additional off-turn reactions. Account each of those independently.
    require(
        all(
            all(v <= s for v, s in zip(a[7], b0[7], strict=True))
            for a, b0 in zip(end, b["begin"]["team"], strict=True)
        ),
        "ward overdraft",
    )
    expenses({**b, "before": b["begin"], "prepaid": [], "end": end, "final": end})
    if air["crossed"]:
        exit = air["crossed"]
        require(
            b["stop"] == "sheltered"
            and exit["at"] == b["epoch"] + exit["round"] * 6
            and all(p == "border-north" and hp > 0 and not dead for _, p, hp, dead, _ in air["trace"]),
            "phantom escape",
        )
        require(
            [exit["action"], "wizard", exit["round"] * 6, 9, "Etherealness"] in b["paid"],
            "missing plane cost",
        )
        require(all(x[1] == "border-north" for x in air["trace"]), "left passenger")
    return True


def verify_relay(b):
    q = b["q"]
    attempts = [o for o in b["orders"] if o[3] == "relay-north"]
    stopped = {r[0] for r in b["reactions"] if r[2] == "countered"}
    successful = None
    for r, caster, act, _, companion, rank in attempts:
        require(q.get("returnAt") in ("call", "last") and r < 5 and rank >= 4, "unplanned intervention")
        require(
            any(
                e["type"] == "pc-turn" and e["id"] == caster and e["round"] == r and e["room"] == "13"
                for e in b["effects"]
            ),
            "not in sight",
        )
        if caster == "wizard":
            require(companion == "cleric" and successful is None, "wrong passenger")
            if act not in stopped:
                successful = r
        else:
            require(
                caster == companion == "warlock" and successful is not None and 0 <= r - successful <= 1,
                "no visible departure",
            )
        ferried = [e for e in b["withdrawal"]["arrivals"] if e["actionId"] == act]
        expected = set() if act in stopped else {caster, companion}
        require(
            all(e["from"] == "13" and e["at"] == 6 * r for e in ferried)
            and {e["id"] for e in ferried} == expected
            and len(ferried) == len(expected),
            "ghost passenger",
        )
        require(
            ([act, caster, 6 * r, rank, "Dimension Door"] in b["paid"]) == (act not in stopped),
            "wrong relay payment",
        )
    for t, index, prompt, rooms, hp, slots, legal, quiet in b["prefix"]["response"].get("decisions", []):
        require(
            prompt == int(q["returnAt"] == "call" or q["returnAt"] == "last" and (t >= 3 or quiet)),
            "unobserved signal",
        )
        if legal:
            require(rooms[:3] == ["13"] * 3 and hp > 0 and slots > 0, "undocumented reserve")
        if prompt and legal:
            require(
                b["orders"][index][:2] == [t, "wizard"] and b["orders"][index][3] == "relay-north",
                "unused transmission",
            )
