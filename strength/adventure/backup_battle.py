"""Reconstruct participation when a fifth initiative entry is still outside the cave."""

from . import contest_audit as raid
from .field_profiles import require
from .grid_policy import consistent

WIZ = "wizard"
GUIDE = "rogue"
BARD = "warlock"
PAD = raid.PADS["second"]


def initial(row, mode):
    fight = row["battle"]["combat"]
    expected = raid.first_order(row)
    face = raid.face(row["seed"], "second")
    expected.append(
        {"role": "second", "index": 4, "face": face, "mod": 3, "total": face + 3}
    )
    expected.sort(key=lambda e: (-e["total"], e["index"]))
    require(
        fight["order"] == expected and 1 <= fight["round"] <= 30,
        "wrong reserve initiative",
    )
    names = {WIZ, GUIDE, BARD, *raid.MONSTERS}
    actors = fight["initial"]
    require(
        len(actors) == len(names)
        and {v[0] for v in actors} == names
        and all(
            v[1] > 0 and not v[2] and not v[3] and v[4] == (v[0] == WIZ) for v in actors
        ),
        "missing reserve",
    )
    health = {v[0]: v[1] for v in actors}
    require(all(health[k] == v for k, v in raid.MONSTERS.items()), "changed foes")
    pos = {v[0]: v[6] for v in actors}
    consistent(
        tuple(pos[BARD]) == raid.PADS["pilot"]
        and tuple(pos[GUIDE]) == raid.PADS["guide"]
        and tuple(pos[WIZ]) == PAD,
        "changed arrival positions",
    )
    return health, pos


def cells(name, pos):
    x, y, z = pos[name]
    shift = (-5, 0, 5) if name == raid.DRAGON else (0,)
    return [[x + i, y + j, z] for i in shift for j in shift]


def inspect(mode, r, proof, *, collapse=False, gesture=False, casualty=None):
    """Only the isolated Wizard arm needs this variant of the occupancy rules.
    Shared payment, initiative, flight and cargo checks run on unmodified facts.
    """
    b = r["battle"]
    fight = b["combat"]
    health, positions = initial(r, mode)
    away = {WIZ}
    dead = set()
    # Fixed level-ten field roster. Damage overflowing current HP by at
    # least the maximum kills outright before any death save.
    maximum = {GUIDE: 64, BARD: 73, WIZ: 62}
    require(
        all(health[k] == v for k, v in maximum.items()),
        "different maximum HP or starting damage",
    )
    fees = []
    shields = []
    channels = set()
    resists = 4
    arrivals = list(proof["jumps"])
    collisions = {}
    active = None
    turn = 0
    opportunities = []
    messages = list(r["gestures"]) if gesture else []
    approvals = [v for v in r["relief"]["ledger"] if v["key"] == "accept"]

    def distance(a, b):
        return min(
            raid.distance(p, q, mode)
            for p in cells(a, positions)
            for q in cells(b, positions)
        )

    def spend(n, actor, channel="main"):
        k = (n, actor, channel)
        require(k not in channels, "action reused")
        channels.add(k)

    def reconcile(until):
        # Only a separately audited shore sequence may update somebody who
        # has actually left B13. Its events cannot change an earlier turn.
        if casualty is None or casualty.name not in away:
            return
        hp, lost = casualty.health_at(until)
        health[casualty.name] = hp
        if lost:
            dead.add(casualty.name)

    def may_leave(who, at):
        if who in away or who in dead:
            return False
        if health[who] > 0:
            return True
        return casualty is not None and who == casualty.name and casualty.at == at

    for index, (n, owner, kind, *args) in enumerate(fight["tape"]):
        if kind == "round":
            reconcile(b["started"]["at"] + 6 * (n - 1))
            number, before = args
            require(
                n == number == turn + 1
                and {x[0] for x in before} == set(health)
                and all(
                    x[1] == health[x[0]] and not x[2] and x[4] == (x[0] in away)
                    for x in before
                ),
                "reset at round start",
            )
            consistent(
                all(x[6] == positions[x[0]] for x in before), "shift on round boundary"
            )
            turn = n
            continue
        at = b["started"]["at"] + 6 * (turn - 1)
        require(turn == n and owner in health, "unbound turn")
        if kind == "split":
            require(arrivals and owner == WIZ, "unbound reserve jump")
            j = arrivals.pop(0)
            out = j["to"] == "cove"
            ids = j["ids"]
            require(
                at == j["at"]
                and args == [j["to"], ids, j["obstructed"]]
                and (WIZ not in away) == out,
                "wrong jump time or direction",
            )
            spend(n, WIZ)
            if not out:
                participants = {
                    key
                    for key in health
                    if key not in away
                    and (health[key] or key not in dead and key not in raid.MONSTERS)
                }
                occupied = {key: loc for key, loc, form in j["occupants"] if not form}
                consistent(
                    occupied == {key: positions[key] for key in participants},
                    "changed occupants",
                )
                if j["obstructed"]:
                    collisions[n] = sum(j["rolls"])
                else:
                    active = n
            elif len(ids) > 1:
                friend = ids[1]
                consistent(
                    may_leave(friend, at)
                    and j["distance"] == distance(WIZ, friend) <= 5,
                    "invalid passenger",
                )
        elif kind == "rejoined":
            require(
                owner == args[0] == WIZ and WIZ in away and n == active, "unpaid entry"
            )
            consistent(tuple(args[1]) == PAD, "changed reinforcements")
            away.remove(WIZ)
            active = None
        elif kind == "left":
            for person in args[0]:
                require(
                    may_leave(person, at)
                    and (
                        any(
                            t == at and to == "cove" and person in [caster, friend]
                            for t, caster, friend, to, *_ in r["travel"]
                        )
                        or any(
                            t["at"] == at and t["to"] == "cove" and person in t["ids"]
                            for t in proof["jumps"]
                        )
                    ),
                    "unfunded escape",
                )
                away.add(person)
        elif kind == "action":
            actor, spell, target, rank = args
            require(
                owner == actor and actor not in away and health[actor], "absent caster"
            )
            channel = "bonus" if spell == "Healing Word" else "main"
            spend(n, actor, channel)
            if rank is not None:
                fees.append([at, actor, spell, rank, channel])
            if spell in ("Magic Missile", "Vicious Mockery", "Healing Word"):
                consistent(
                    target not in away
                    and distance(actor, target)
                    <= (120 if spell == "Magic Missile" else 60),
                    "invalid cast",
                )
        elif kind == "flight":
            actor, path = args
            positions[actor] = raid.check_flight(path, positions[actor], mode)
        elif kind == "shield":
            require(
                args[0] == WIZ and WIZ not in away and args[2] == args[1] + 5,
                "unearned defense",
            )
            shields.append([at, WIZ])
        elif kind == "attack":
            attacker, target, method, faces, bias, total, ac, hit = args
            face = (max if bias > 0 else min)(faces)
            require(
                len(faces) == 1 + int(bool(bias))
                and all(1 <= v <= 20 for v in faces)
                and hit == (face == 20 or face != 1 and total >= ac)
                and health[attacker] > 0
                and health[target] > 0,
                "invalid attack",
            )
            consistent(
                not away.intersection([attacker, target])
                and distance(attacker, target)
                <= {"basic": 80, "rend": 10, "crush": 5}[method],
                "remote attack",
            )
        elif kind == "breath":
            ray, victims, rolls = args
            require(
                owner == raid.DRAGON
                and len(rolls) == 12
                and all(1 <= v <= 8 for v in rolls),
                "invalid breath",
            )
            consistent(
                not away.intersection(victims)
                and all(
                    raid.distance(ray["start"], p, mode) <= 60 for p in ray["cells"]
                ),
                "remote breath target",
            )
            for who, hp in health.items():
                if who == raid.DRAGON or hp <= 0 or who in away:
                    continue
                consistent(
                    (who in victims)
                    == any(p in ray["cells"] for p in cells(who, positions)),
                    "ray membership",
                )
        elif kind == "burst":
            name, centre, victims, _ = args
            expected = {
                k
                for k, hp in health.items()
                if hp
                and k not in away
                and min(raid.distance(centre, p, mode) for p in cells(k, positions))
                <= 20
            }
            consistent(
                set(victims) == expected
                and raid.distance(positions[owner], centre, mode)
                <= (120 if name == "Synaptic Static" else 150),
                "area victims",
            )
        elif kind == "save":
            target, _, _, ds, mod, minus, dc, ok, used, bias = args
            require(
                target not in away
                and len(ds) == 1 + bool(bias)
                and ((max if bias > 0 else min)(ds) + mod - minus >= dc) == ok
                and used == (target == raid.DRAGON and not ok and resists > 0),
                "invalid save",
            )
            resists -= int(used)
        elif kind == "attach":
            creature, target, _ = args
            consistent(
                target not in away and distance(creature, target) <= 5,
                "remote attachment",
            )
            positions[creature] = positions[target]
        elif kind == "detach":
            target, creature, die, mod, ok = args
            require(
                ok == (die + mod >= 13) and target == owner and owner not in away,
                "invalid detach",
            )
            if ok:
                x, y, z = positions[target]
                z += 5
                while any(
                    pos == [x, y, z]
                    and key != creature
                    and health[key] > 0
                    and key not in away
                    for key, pos in positions.items()
                ):
                    z += 5
                positions[creature] = [x, y, z]
        elif kind == "darkness":
            require(args[0] == owner and health[owner] > 0, "invalid darkness")
        elif kind == "hit":
            target, source, damage, hp, left, shield, remains = args
            require(
                health[target] == hp > 0
                and left == max(0, hp - damage)
                and damage >= 0
                and shield == remains == 0,
                "wrong HP after damage",
            )
            if source == "occupied":
                require(
                    target == WIZ and collisions.pop(n, None) == damage,
                    "unverified obstruction",
                )
            else:
                consistent(target not in away, "off-field casualty")
            health[target] = left
            if target in maximum and damage - hp >= maximum[target]:
                dead.add(target)
            if target in (BARD, GUIDE) and damage > 0 and not collapse:
                opportunities.append((index, at, target))
        elif kind == "down" and collapse:
            require(
                health[args[0]] == 0
                and index > 0
                and fight["tape"][index - 1][2:4] == ["hit", args[0]],
                "fabricated collapse",
            )
            if args[0] in (BARD, GUIDE):
                opportunities.append((index, at, args[0]))
        elif kind == "death":
            target, face, hp, _passed, failed, lost, *_ = args
            require(
                target == owner
                and not health[target]
                and target not in away | dead
                and hp == int(face == 20)
                and (not lost or failed >= 3),
                "wrong death save",
            )
            health[target] = hp
            if lost:
                dead.add(target)
        elif kind == "heal":
            target, _, hp, new = args
            require(
                target not in away | dead and health[target] == hp < new,
                "remote healing",
            )
            health[target] = new
        elif kind == "injury":
            if args[-1]:
                dead.add(args[0])
        elif kind == "air":
            if args[1] == 6:
                health[args[0]] = 0
                dead.add(args[0])
        elif kind in ("volunteer", "rescue-check", "handover"):
            require(
                args[0] == owner and owner not in away and health[owner] > 0,
                "ineligible assistance",
            )
            if kind == "volunteer":
                require(
                    approvals and WIZ not in away and health[WIZ] > 0, "receiver absent"
                )
                proof0 = approvals.pop(0)
                consistent(distance(owner, WIZ) <= 5, "nonadjacent volunteer")
                if gesture:
                    require(
                        proof0.get("channel") == "free"
                        and messages
                        and messages.pop(0)
                        == [
                            owner,
                            at,
                            proof0["action"],
                            "free",
                            health[owner],
                            health[owner],
                        ],
                        "unwitnessed assent",
                    )
            spend(n, owner, "gesture" if gesture and kind == "volunteer" else "main")
            if kind != "volunteer":
                consistent(
                    args[1] not in away
                    and not health[args[1]]
                    and distance(owner, args[1]) <= 5,
                    "ineligible patient",
                )
        elif kind not in (
            "legend",
            "recharge",
            "dice",
            "down",
            "concentration",
            "resist",
        ):
            raise ValueError("unknown battle event " + kind)
    require(
        not arrivals
        and not messages
        and not approvals
        and active is None
        and not collisions
        and turn == fight["round"],
        "incomplete turn data",
    )
    require(
        not b["aid"]
        and [x[:5] for x in b["charges"]] == fees
        and [x[:2] for x in b["shields"]] == shields,
        "different costs",
    )
    reconcile(r["worldAt"] + 1)
    final = fight["final"]
    require(
        {t[0] for t in final} == set(health)
        and all(
            hp == health[name]
            and not temp
            and gone == (name in away)
            and lost == (name in dead)
            for name, hp, temp, lost, gone, *_ in final
        ),
        "different final state",
    )
    consistent(all(positions[t[0]] == t[6] for t in final), "end positions")
    require(
        all(t[2] == health[t[0]] for t in r["slots"] if t[0] in health)
        and fight["slain"] == (health[raid.DRAGON] == 0)
        and fight["victory"] == all(health[x] == 0 for x in raid.MONSTERS),
        "changed combat outcome",
    )
    return opportunities
