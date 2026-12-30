"""Independent H2 outcomes, action-bound payments and per-turn motion."""

import gzip
import json
import os
import sys
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path

from strength.adventure.chain_catalog import require
from strength.adventure.cordon_grants import roll
from strength.adventure.validation import digest, encode, verify_bundle

base = Path(os.environ["LC"])
target = Path(os.environ["WATCH_WORK"])


def read(path):
    return json.loads(path.read_bytes())


def rows(home, label, j):
    return json.loads(gzip.decompress((home / label / f"{j}.gz").read_bytes()))


def stamp(obj):
    return sha256(
        json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode()
    ).hexdigest()


def roster():
    p = base / "level-one"
    addr = (p / "address").read_text()
    verify_bundle(p / addr, addr)
    menu = read(p / addr / "packet.json")
    return menu["selections"] | {"Ref": menu["control"]}


def draws(o, seed):
    result = {}
    for rd, by, part, other, i, n, v in o["dice"]:
        k = rd, by, part, other, i
        require(
            k not in result and roll(seed, n, "post-after", *k) == v,
            "reused draw or wrong stream",
        )
        result[k] = v
    for stream, i, prior, next_state, initial, value, *key in o["native"]:
        require(
            key[0] == "post" and roll(seed, key[-2], "one-a", *key) == value,
            "different native draw",
        )
    for x in o["peers"]:
        ids = x["candidates"]
        die = roll(seed, len(ids), "target-tie", *x["address"])
        require(
            sorted(set(ids)) == ids and die == x["die"] and ids[die - 1] == x["target"],
            "unknown choice",
        )
    return result


def money(o, original, team, final, actors, sec, c):
    balance = {k: w["slots"][:] for k, w in team.items()}
    commits = Counter()
    defense = Counter()
    aid = Counter()
    for rd, t, w, spell, to in o["payments"]:
        require(t == sec(rd, w) and w in team, "cast time")
        commits[w, t, spell, stamp(to)] += 1
    channels = set()
    t0 = -1
    for t, w, to, spell, path, rank, was, left, grant, ch in o["bill"]:
        t -= original["arrival"]
        owner, uid, ref = json.loads(grant)
        require(w in actors, "absent caster")
        sheet = actors[w]
        require(
            t0 <= t <= o["at"]
            and o["start"] <= t
            and uid == sheet["sourceId"]
            and w == owner
            and ref in sheet["rules"]
            and path in sheet["rules"][ref]["families"]
            and json.loads(ref)[-1] == spell,
            "cast outside authority",
        )
        t0 = t
        require(
            was == balance[w] and (t, w, ch) not in channels, "wrong action or balance"
        )
        channels.add((t, w, ch))
        if path == "slot":
            require(rank == 1 and was[0] > 0, "bad rank")
            balance[w][0] -= 1
            c["spent"] += 1
            if w == "seat" + str(original["slot"]):
                c["ownSlots"] += 1
        else:
            require(path == "cantrip" and rank is None, "unbound source")
        require(left == balance[w], "unpaid")
        if spell == "Shield":
            require(ch == "reaction" and to == w, "shield source")
            defense[w, t] += 1
        else:
            k = w, t, spell, stamp(to)
            require(commits[k] == 1, "no cast")
            commits[k] -= 1
            if spell in ("Cure Wounds", "Healing Word"):
                aid[w, t, to, spell] += 1
    require(
        not +commits and all(final[k]["slots"] == v for k, v in balance.items()),
        "end balance",
    )
    return defense, aid


def movement(e, by, rd, t, positions, flags, data, alt):
    n, at, key, why, m, step, left, after, factor, carried = e
    require(
        [n, at, key, why, m["end"], after] == [rd, t, by, *data]
        and factor == (2 if carried else 1),
        "unobserved move",
    )
    loc = positions[by]
    cost = 0
    require(m["path"] and loc == m["start"], "foreign origin")
    for joint in m["path"]:
        prev = loc
        loc = joint["point"]
        dx, dy = [abs(a - b) for a, b in zip(prev, loc, strict=True)]
        require(max(dx, dy) == 1, "discontinuous path")
        extra = loc in ([11, 13], [11, 14]) or bool(joint.get("body"))
        want = 5 * (1 + int(extra) + int(alt and dx * dy and step % 2))
        require(joint["step"] == want, "diagonal")
        cost += want
        step += dx * dy
    require(
        m["end"] == loc
        and factor * cost == left - after
        and cost == m["paid"]
        and after >= 0,
        "overspent",
    )
    if carried:
        require(carried not in flags and prev != loc, "lost patient")
        positions[carried] = prev
    positions[by] = loc


def examine(r, idx, old, leg, look, o, inputs, *, wolves=None):
    seat = "seat" + str(r["slot"])
    require(
        o["key"]
        == [
            r["index"],
            idx,
            r["seed"],
            r["role"],
            r["ruler"],
            r["edition"],
            stamp(old),
        ],
        "different arrival",
    )
    initial = old["result"]
    c = Counter(starts=1)
    c[o["stop"]] += 1
    if initial["stop"] != "turn-two":
        require(initial["stop"] == o["stop"] and len(o) == 2, "invented turn")
        return c
    team = {v["id"]: v for v in o["initial"]}
    final = {v["id"]: v for v in o["final"]}
    require(
        set(leg["crew"]) == set(team) == set(final) and leg["driver"] not in team,
        "wrong crew",
    )
    require(
        initial["at"] == o["start"] <= o["at"]
        and o["round"] <= (36 if wolves is None else max(36, wolves["round"] + 12))
        and o["order"] == [q[0] for q in initial["entry"]],
        "bad clock",
    )
    c["entered"] = 1
    c["here"] = int(seat in team)
    c["split"] = int(leg["mode"] == "split")
    c["forced"] = int(look["origin"] != "chosen")
    c["robbed"] = int(leg["mode"] == "robbed")
    positions = {k: i for i, k in enumerate(o["order"])}

    width = len(positions)
    animals = {}
    entrants = set()
    relayed = {}
    if wolves is not None:
        from strength.adventure.kennel_audit import DOGS

        animals = {k: list(v) for k, v in DOGS.items()}
        face = roll(r["seed"], 20, "post-kennel", "order")
        insert = sum(t[2] >= face + 2 for t in initial["entry"])
        when = max(0, 6 * (insert - 1) // width)
        require(
            o["pack"]["initiative"] == dict(face=face, index=insert, second=when),
            "wrong animal initiative",
        )
        for n, k in enumerate(sorted(animals)):
            positions[k] = insert - 0.75 + n * 0.25

    if o.get("reinforcements"):
        info = o["reinforcements"]
        aide = roll(r["seed"], 20, "post-kennel", "support")
        point = sum(t[2] >= aide + 2 for t in initial["entry"])
        stampAt = max(0, 6 * (point - 1) // width)
        require(
            info["band"] == dict(face=aide, index=point, second=stampAt),
            "wrong reserve initiative",
        )
        for i, (k, _, _, _, _) in enumerate(info["diverted"]):
            require(k not in positions, "duplicate guard")
            positions[k] = point + (-0.99 if aide > face else -0.2) + i * 0.04
            relayed[k] = stampAt

    def sec(rd, w):
        return (
            o["start"]
            + 6 * (rd - 2)
            + (
                relayed[w]
                if w in relayed
                else when
                if w in animals
                else 6 * positions[w] // width
            )
        )

    actors = {}
    for q in initial["after"]:
        w = q[0]
        require(
            q[1:]
            == [
                team[w][k]
                for k in (
                    "hp",
                    "dead",
                    "stable",
                    "bad",
                    "good",
                    "slots",
                    "lay",
                    "point",
                    "dodge",
                    "prone",
                )
            ],
            "arrival changed",
        )
        p = r["picks"][int(w[-1])]
        actors[w] = inputs["Ref" if p.startswith("Ref:") else p]
        require(
            actors[w]["profile"]["cls"] == team[w]["cls"]
            and team[w]["hd"] == final[w]["hd"],
            "wrong role",
        )
    evidence = draws(o, r["seed"])
    defense, aid = money(o, r, team, final, actors, sec, c)

    def dist(a, b):
        x, y = sorted(abs(i - j) for i, j in zip(a, b, strict=True))
        return 5 * (y + int(r["ruler"] == "alternating") * (x // 2))

    hp = {k: v["hp"] for k, v in team.items()}
    coords = {k: v["point"] for k, v in team.items()}
    ammo = {k: v["ammo"] for k, v in team.items()}
    gear = {k: dict(v["gear"]) for k, v in team.items()}
    lay = {k: v["lay"] for k, v in team.items()}
    expiry = {k: 2 if v["shield"] else 0 for k, v in team.items()}
    rage = {k: 0 for k in team}
    foes = {g[0]: g[1] for g in o["firstGuards"]}
    coords.update({g[0]: g[2] for g in o["firstGuards"]})
    coords.update(animals)
    foes.update({k: 11 for k in animals})
    shots = {g[0]: g[-1] for g in o["firstGuards"]}
    supply = {g[0]: g[3] for g in o["firstGuards"]}
    transfers = iter(o["places"])
    last = (1, 0)
    absent = set()
    raised = set()
    carried_to_edge = set()
    for rd, t, w, kind, *v in o["history"]:
        require(
            (rd, positions[w]) >= last
            and t == sec(rd, w)
            and (
                w not in absent
                or (kind == "over-edge" and (rd, w, v[0]) in carried_to_edge)
            ),
            "turn sequence",
        )
        last = rd, positions[w]
        if w in relayed:
            require(w in entrants and foes[w] > 0, "absent guard")
        if kind == "on-scene":
            who, point, n, prone = v
            require(
                who not in entrants and who in relayed and n > 0, "wrong reinforcement"
            )
            entrants.add(who)
            coords[who] = point
            foes[who] = n
            supply[who] = None if r["edition"] == "XMM" else 20
            shots[who] = 0
        elif kind == "move":
            step = next(transfers)
            movement(step, w, rd, t, coords, absent, v, r["ruler"] == "alternating")
            if step[-1] and coords[step[-1]][1] >= 24:
                require(coords[w][1] >= 25 and hp[step[-1]] == 0, "abandoned passenger")
                carried_to_edge.add((rd, w, step[-1]))
        elif kind == "over-edge":
            u, d, h = v
            require(
                u not in absent and coords[u] == d and hp[u] == h and d[1] >= 24,
                "early escape",
            )
            absent.add(u)
        elif kind == "redirect":
            ally, a, b = v
            require(
                coords[ally] == a and coords["watch-chief"] == b and dist(a, b) <= 5,
                "redirection",
            )
            coords[ally] = b
            coords["watch-chief"] = a
        elif kind == "decision":
            require(hp[w] > 0, "unconscious choice")
            if w in raised:
                c["laterAction"] += 1
                raised.remove(w)
        elif kind == "arrow":
            require(gear[w][v[0]] > 0, "missing bow")
            ammo[w] -= 1
            require(ammo[w] == v[1] >= 0, "arrows")
        elif kind == "throw":
            item, pre, post = v
            require(gear[w][item] == pre == post + 1 > 0, "lost thrown weapon")
            gear[w][item] = post
        elif kind == "impact":
            opponent, weapon, before, n, after = v
            require(
                foes[opponent] == before and after == max(0, before - n),
                "wrong combat target",
            )
            foes[opponent] = after
        elif kind == "rage":
            require(team[w]["cls"] == "Barbarian", "no Rage")
            rage[w] = t + 7
        elif kind == "swing":
            if rage[w] > t:
                rage[w] = t + 7
        elif kind == "incoming":
            (
                k,
                num,
                weapon,
                gap,
                edge,
                faces,
                total,
                ac,
                base_hit,
                active,
                landed,
                n,
                before,
                after,
                temp,
                remain,
                dead,
            ) = v
            require(
                hp[k] == before > 0
                and k not in absent
                and foes[w] > 0
                and dist(coords[k], coords[w]) == gap,
                "wrong reach or dead target",
            )
            require(
                faces
                == [evidence[rd, w, str(num) + "-hit", k, i] for i in range(len(faces))]
                and len(faces) == 1 + abs(edge),
                "wrong dice",
            )
            natural = max(faces) if edge > 0 else min(faces)
            require(total == natural + (2 if weapon == "Javelin" else 4), "attack")

            def hits(on, natural=natural, total=total, ac=ac):
                return natural == 20 or natural != 1 and total >= ac + 5 * int(on)

            phase = rd + int(positions[w] > positions[k])
            before_shield = expiry[k] >= phase
            require(base_hit == hits(before_shield), "expired shield")
            if active and not before_shield:
                require(
                    defense[k, t] > 0 and natural != 20 and base_hit, "unproved shield"
                )
                defense[k, t] -= 1
                expiry[k] = phase
            require(
                active == (expiry[k] >= phase) and landed == hits(active), "bad guard"
            )
            if w in animals:
                require(weapon == "Bite" and gap == 5, "distant bite")
            else:
                require(weapon != "Bite", "not a wolf")
            if weapon not in ("Scimitar", "Bite"):
                shots[w] += 1
                if supply[w] is not None:
                    supply[w] -= 1
                    require(supply[w] >= 0, "empty quiver")
            hurt = n // 2 if rage[k] > t else n
            require(
                (n > 0) == landed
                and after == max(0, before - max(0, hurt - temp))
                and remain == max(0, temp - hurt),
                "wrong harm",
            )
            hp[k] = after
            if not after:
                c["down"] += 1
                raised.discard(k)
                rage[k] = 0
        elif kind == "death-check":
            require(not hp[w], "death check at positive HP")
            hp[w] = v[1]
        elif kind == "wind":
            receipt, end, stock = v
            require(
                receipt["actorId"] == w
                and receipt["hpBefore"] == hp[w]
                and receipt["hpAfter"] == end
                and receipt["spent"] == 1,
                "wind",
            )
            hp[w] = end
        elif kind == "heal":
            k, way, before, n, end, left = v
            require(
                hp[k] == before == 0
                and k not in absent
                and min(n, team[k]["max"]) == end
                and dist(coords[k], coords[w]) <= (60 if way == "Healing Word" else 5),
                "illegal aid",
            )
            if way == "Lay on Hands":
                require(lay[w] == left + n and left >= 0, "lay pool")
                lay[w] = left
            else:
                require(aid[w, t, k, way] == 1, "free care")
                aid[w, t, k, way] -= 1
            hp[k] = end
            raised.add(k)
            c["aid"] += 1
            c[way] += 1
            c["ours"] += int(w == seat)
    require(
        next(transfers, None) is None and not +aid and not +defense, "unresolved action"
    )
    require(
        all(
            v["hp"] == hp[k]
            and v["point"] == coords[k]
            and v["lay"] == lay[k]
            and v["ammo"] == ammo[k]
            and dict(v["gear"]) == gear[k]
            and v["out"] == (k in absent)
            for k, v in final.items()
        ),
        "end ledger",
    )
    require(
        all(
            foes[g[0]] == g[1]
            and coords[g[0]] == g[2]
            and shots[g[0]] == g[6]
            and supply[g[0]] == g[3]
            for g in o["guard"]
        ),
        "lost guard",
    )
    if relayed:
        for name, life, point, ammoLeft, used, delay, here, prone in info["remaining"]:
            require(
                here == (name in entrants)
                and (
                    not here
                    or (life, point, ammoLeft, used)
                    == (foes[name], coords[name], supply[name], shots[name])
                ),
                "reserve changed",
            )
    if wolves is not None:
        require(
            len(o["animals"]) == 3
            and all(
                foes[k] == hp and coords[k] == point
                for k, hp, free, point in o["animals"]
            ),
            "lost wolf",
        )
        for k, hp, free, point in o["animals"]:
            if not free or o["pack"]["calm"] is not None:
                foes.pop(k)
    if o["stop"] == "post-held":
        require(
            not any(foes.values())
            and any(t["hp"] and t["point"][0] > 10 for t in final.values()),
            "unsupported hold",
        )
    if o["stop"] == "out-of-sight":
        require(
            absent == set(team) and all(not g["dead"] for g in final.values()),
            "false evacuation",
        )
    if o["stop"] == "wolf-released":
        require(o["release"] and foes["watch-chief"] == 0, "no release")
    c["dead"] = sum(v["dead"] for v in final.values())
    c["people"] = len(team)
    c["anyDeath"] = int(c["dead"] > 0)
    return c


def summary(folder):
    hands = roster()
    footprints = {}
    stats = defaultdict(Counter)
    pairs = defaultdict(Counter)
    effects = defaultdict(Counter)
    witnesses = {}
    for mode, home in (
        ("ranged", base),
        ("close", base / "history-first" / "near-travel"),
    ):
        stamps = []
        for j in range(572):
            road = rows(home, "road-2", j)["rows"]
            trail = rows(home, "to-entrance-3", j)
            views = rows(home, "scouting-2", j)
            start = rows(target / "expiry", mode, j)
            episodes = rows(target / folder, mode, j)
            stamps.append([j, digest(episodes)])
            case = {}
            for i, (r, s, t, v, item) in enumerate(
                zip(road, start, trail, views, episodes, strict=True)
            ):
                try:
                    c = examine(r, i, s, t, v, item, hands)
                except Exception:
                    print(
                        "failed",
                        j,
                        i,
                        mode,
                        r["edition"],
                        r["ruler"],
                        r["role"],
                        flush=True,
                    )
                    raise
                row = r["edition"], r["ruler"], r["role"]
                for wave in ("all", 1 + j // 286):
                    stats[mode, *row, wave].update(c)
                case[row] = (c, len(t["crew"]), t["mode"])
                prev = footprints.get((j, row))
                if prev:
                    earlier, size, prior = prev
                    group = effects[row]
                    z = int(c["post-held"]) - int(earlier["post-held"])
                    group["newHeld"] += int(z > 0)
                    group["oldHeld"] += int(z < 0)
                    if z:
                        group[str(size) + "to" + str(len(t["crew"]))] += z
                    if t["mode"] == prior:
                        require(c == earlier, "unnecessary change")
                else:
                    footprints[j, row] = case[row]
            for (e, g, n), (c, size, plan) in case.items():
                if n != "Cleric":
                    continue
                ref, l, alt = case[e, g, "Ref"]
                for kind in ("all", str(size) + str(l)):
                    tally = pairs[mode, e, g, kind]
                    tally["starts"] += 1
                    for tag in (
                        "entered",
                        "post-held",
                        "out-of-sight",
                        "anyDeath",
                        "no-actor",
                    ):
                        tally[
                            tag + "-" + str(int(c[tag] > 0)) + str(int(ref[tag] > 0))
                        ] += 1
        mark = read(target / folder / mode / "complete.json")
        require(
            mark["signature"] == digest(stamps) and len(stamps) == 572,
            "incomplete scan",
        )
        witnesses[mode] = mark["signature"]
    doc = dict(
        eligible=False,
        source=witnesses,
        rows=[[*k, v] for k, v in stats.items()],
        pairs=[[*k, v] for k, v in pairs.items()],
        changes=[[*k, v] for k, v in effects.items()],
    )
    (target / (folder + "-report.json")).write_bytes(encode(doc))
    print(digest(doc))
    for k, v in stats.items():
        if k[1:3] == ("XMM", "square") and k[-1] == "all":
            print(k, dict(v))


if __name__ == "__main__":
    summary(sys.argv[1])
