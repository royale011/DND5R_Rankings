"""Area recipients after H2 and on renewed journeys, verified outside the simulation."""

import gzip
import json
import os
from collections import Counter, defaultdict
from pathlib import Path

from strength.adventure.chain_catalog import require
from strength.adventure.cordon_grants import roll
from strength.adventure.grid_policy import MODES, choose
from strength.adventure.validation import digest, encode

from acid_check import assess, references
from post_verify import movement, roster
from west_check import packet

home = Path(os.environ["LC"])
watch = Path(os.environ["WATCH_WORK"])
acid = "Acid Splash"


def pre_cut(road, leg, book):
    witnesses = [
        (i, t, m) for i, (t, a, m) in enumerate(leg["memo"]) if a == "before-cut"
    ]
    c = Counter()
    if not witnesses:
        return c
    ((i, t, event),) = witnesses
    lead, name, hp, before, dice, adj, amount, hp2, after, source = event
    require(
        name in ("Cure Wounds", "Healing Word")
        and len(leg["crew"]) == 3
        and lead != leg["driver"]
        and hp <= 6
        and leg["memo"][i - 1][1] == "snare"
        and leg["memo"][i - 1][2]["result"] == "caught"
        and leg["memo"][i - 1][0] + 6 == t
        and leg["memo"][i + 1][1] == "slice",
        "payment after cut",
    )
    actor = book[road["picks"][int(lead[-1])]]
    owner, sid, key = json.loads(source)
    require(
        owner == lead
        and actor["sourceId"] == sid
        and "slot" in actor["rules"][key]["families"]
        and json.loads(key)[-1] == name
        and actor["profile"]["prime"] == adj,
        "borrowed spell",
    )
    size = 8 if name == "Cure Wounds" else 4
    require(
        dice
        == [
            roll(road["seed"], size, "1A-road", "snare", "prevent", lead, name, q)
            for q in range(2)
        ]
        and sum(dice) + adj == amount
        and hp2 == min(actor["profile"]["hp"], hp + amount),
        "unknown healing",
    )
    require(
        before[0] > 0
        and after == [before[0] - 1, *before[1:]]
        and any(
            line[:9]
            == [
                t - 6 + road["arrival"],
                lead,
                lead,
                name,
                "slot",
                1,
                before,
                after,
                source,
            ]
            for line in leg["cost"]
        ),
        "omitted slot",
    )
    (landing,) = [v for n, what, v in leg["memo"] if what == "land"]
    require(
        landing
        == [
            lead,
            hp2,
            roll(road["seed"], 6, "1A-road", "snare", "drop"),
            max(0, hp2 - landing[2]),
        ],
        "unearned landing",
    )
    c["pre-heal"] += 1
    c["would-fall"] += int(hp <= landing[2])
    c["still-standing"] += int(landing[-1] > 0)
    return c


def post(z, rule, seed):
    c = Counter()
    paid = Counter(
        (rd, t, k, to) for rd, t, k, name, to in z.get("payments", []) if name == acid
    )
    log = z.get("history", [])
    if not paid and not any(t[3] == "area" for t in log):
        return c
    crew = {g["id"]: g["point"] for g in z["initial"]}
    foes = {q[0]: q[2] for q in z["firstGuards"]}
    if "animals" in z:
        from strength.adventure.kennel_audit import DOGS

        foes.update({k: list(v) for k, v in DOGS.items()})
    coords = crew | foes
    gone = set()
    travel = iter(z["places"])
    draws = {tuple(row[:5]): row[6] for row in z["dice"]}
    expected = {}
    damaged = {}
    for rd, time, k, act, *v in log:
        if act == "on-scene":
            coords[v[0]] = v[1]
        elif act == "move":
            movement(next(travel), k, rd, time, coords, gone, v, rule == "alternating")
        elif act == "over-edge":
            gone.add(v[0])
        elif act == "redirect":
            coords["watch-chief"], coords[v[0]] = coords[v[0]], coords["watch-chief"]
        elif act == "area":
            area, n = v
            targets = assess(area, 1, k, rule)
            require(
                coords[k] == area["origin"][:2]
                and all(coords[q] == p[:2] for q, p in area["enemies"] + area["avoid"]),
                "wrong scene",
            )
            require(
                k in crew
                and not any(q in gone for q, p in area["avoid"])
                and paid[rd, time, k, targets[0]] == 1,
                "unpaid area",
            )
            paid[rd, time, k, targets[0]] -= 1
            require(
                draws[rd, k, acid + "-damage", "pool", 0]
                == n
                == roll(seed, 6, "post-after", rd, k, acid + "-damage", "pool", 0),
                "wrong shared pool",
            )
            for target in targets:
                expected[rd, k, target] = n
            c["casts"] += 1
            c["several"] += int(len(targets) > 1)
            c["targets"] += len(targets)
            c["other"] += int(area["initial"] not in targets)
        elif act == "enemy-save" and v[1] == acid:
            foe, _, die, mod, dc, amount, ok = v
            require(
                expected.pop((rd, k, foe)) == amount
                and die == draws[rd, k, acid + "-save", foe, 0]
                and mod == 2
                and ok == (die + mod >= dc),
                "wrong burst save",
            )
            if not ok:
                damaged[rd, k, foe] = amount
        elif act == "impact" and v[1] == acid:
            require(damaged.pop((rd, k, v[0])) == v[3], "independent pool")
            c["damaged"] += 1
    require(
        not any(paid.values()) and not expected and not damaged, "missing post receipt"
    )
    return c


def run():
    records = defaultdict(Counter)
    exception = {}
    checked = []
    gear = roster()
    for side, root in (
        ("ranged", home),
        ("close", home / "history-first" / "near-travel"),
    ):
        for j in range(572):
            data = json.loads(
                gzip.decompress((root / "road-2" / f"{j}.gz").read_bytes())
            )["rows"]
            first, follow, alt = [
                packet(watch, name, side, j)
                for name in ("travel", "revisit", "symmetric")
            ]
            trail = json.loads(
                gzip.decompress((root / "to-entrance-3" / f"{j}.gz").read_bytes())
            )
            pairs = {k: {} for k in MODES}
            for i, r in enumerate(data):
                pairs[r["ruler"]][r["role"], r["edition"]] = i

            def audit(
                mode,
                k,
                i,
                side=side,
                j=j,
                first=first,
                follow=follow,
                alt=alt,
                trail=trail,
                data=data,
            ):
                later = follow[i] if alt[i]["same"] else alt[i]["visit"]
                key = side, mode, *k
                try:
                    c = records[key]
                    c["starts"] += 1
                    c.update(pre_cut(data[i], trail[i], gear))
                    for pos, z, seed in [
                        ("first", first[i], data[i]["seed"]),
                        ("return", later.get("next"), later.get("seed")),
                    ]:
                        if not z:
                            continue
                        stats = post(z, mode, seed)
                        if stats:
                            c.update({pos + "-" + n: v for n, v in stats.items()})
                except Exception:
                    print(side, j, i, flush=True)
                    raise

            result = choose(pairs, audit)
            if result["quarantined"]:
                exception[side + "-" + str(j)] = result["quarantined"]
            checked.append([side, j, digest(first), digest(follow), digest(alt)])
    require(
        len(records) == 16 and all(c["starts"] == 572 for c in records.values()),
        "incomplete",
    )
    out = dict(
        eligible=False,
        sources=references(),
        earlier=digest(json.loads((home / "acid-road.json").read_bytes())),
        seen=digest(checked),
        primary="alternating" if exception else "square",
        quarantined=exception,
        summary=[[*k, v] for k, v in records.items()],
    )
    print(sum(records.values(), Counter()), digest(out))
    (watch / "area-posts.json").write_bytes(encode(out))


if __name__ == "__main__":
    run()
