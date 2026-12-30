"""Read the actual distribution, charges, added weapon damage and rescue in the same encounter."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from pathlib import Path

from strength.adventure import opening_review as prior
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

if __package__:
    from . import expedition_road as play
else:
    import expedition_road as play

PUBLIC = ROOT / "docs/work-notes/expedition-20261225"
TAPE = "supplies.jsonl.xz"
gear = play.gear
K = gear.kit.forge.kits


def assemble(src, raw, out):
    stock, (deck, *_) = gear.config(src)
    cards = [
        [
            list(k),
            [
                [
                    p.kit.apply().hand.armor,
                    p.kit.apply().hand.entry.seat.speed,
                    amt,
                    list(pack),
                ]
                for p, amt, pack in hands
            ],
        ]
        for k, hands in deck
    ]
    stamp = digest(stock)
    with lzma.open(out / TAPE, "wb", preset=3) as f:
        f.write(encode([stock, cards]) + b"\n")
        for j in range(572):
            pin, row = json.loads((raw / f"{j}.json").read_bytes())
            require(pin == stamp, "changed travel pack")
            f.write(encode(row) + b"\n")


def debit(cls, identity, arm, cap, fields):
    cost = Counter(dict(zip(play.FIELDS, fields, strict=True)))
    require(
        all(type(n) is int and n >= 0 for n in fields)
        and arm in play.rules(cls)
        and cap in (6, 40),
        "invalid bill",
    )
    expected = cap if arm != "legacy" else 20 if cap == 40 else 1
    require(
        cost["issued"] == expected
        and cost["used"] <= expected
        and cost["empty"] == int(cost["used"] == expected),
        "missing ammunition",
    )
    require(
        cost["contact"] <= cost["punch"]
        and (arm == "action" and cls == gear.FISTS or not cost["punch"]),
        "free extra attack",
    )
    paid = cost["rite"]
    hits = cost["hits"]
    require(
        paid <= 1
        and paid <= cost["cost"] <= 8 * paid
        and cost["raw"] == cost["reduced"] + cost["rider"]
        and hits <= cost["raw"] <= 16 * hits
        and (paid or not hits)
        and (arm == "action" and cls == gear.BLOOD or not paid),
        "rite charge",
    )
    if identity.startswith("Blood Hunter/Order of the Ghostslayer/"):
        require(not cost["reduced"], "radiant resistance")
    else:
        require(
            2 * cost["rider"] <= cost["raw"] <= 2 * cost["rider"] + hits,
            "fire resistance",
        )
    return cost


def verify_cards(stock, cards):
    sources = gear.source()[0]
    inventory = []
    pending = Counter()
    known = defaultdict(list)
    distinct = Counter()
    for k, j, name, m, close, far, status, ammo, raw in stock:
        identity, role, variant = k
        require(
            name in sources and gear.guard(name) == status and m > 0, "missing class"
        )
        require(j == distinct[tuple(k)], "repeated alternative")
        distinct[tuple(k)] += 1
        pending[tuple(k)] += m
        if status == "priced":
            require(
                ammo == (40 if far == "Longbow" else 6)
                and raw["load"] <= raw["capacity"] == 1500 * raw["strength"],
                "missing stock",
            )
            things = dict(raw["supply"])
            require(
                things.get("Arrows (20)", 0) * 20 == ammo
                if far == "Longbow"
                else things[far] == ammo,
                "incorrect count",
            )
            cost = weight = 0
            for label, n in things.items():
                item = (
                    gear.gear.item(label)
                    if label != "Brass Knuckles"
                    else {"cp": 100, "hundredths": 100}
                )
                cost += n * item["cp"]
                weight += n * item["hundredths"]
            require(
                cost == raw["price"] <= gear.LIMIT and weight == raw["load"],
                "duplicated or unpaid",
            )
            known[tuple(k)].append((m, ammo, raw))
        else:
            require(not raw and not ammo, "unresolved selection")
        inventory.append(
            {
                "identity": identity,
                "role": role,
                "variant": variant,
                "hand": j,
                "class": name,
                "mass": m,
                "oldNear": close,
                "oldFar": far,
                "status": status,
                "ammunition": ammo or "",
                "price": raw.get("price", ""),
                "load": raw.get("load", ""),
                "capacity": raw.get("capacity", ""),
                "items": " ".join(f"{n}×{x}" for x, n in raw.get("supply", [])),
                "rankEligible": False,
            }
        )
    require(
        len(pending) == 85
        and all(n == 10**12 for n in pending.values())
        and len(stock) == 165
        and len(known) == len(cards) == 41,
        "wrong expansion",
    )
    deck = []
    for (k, hand), expected in zip(cards, known, strict=True):
        require(tuple(k) == expected, "changed route")
        items = []
        for (ac, speed, m, b), (ticket, ammo, raw) in zip(
            hand, known[expected], strict=True
        ):
            pack = prior.pack(b)
            require(
                ac == raw["ac"]
                and ticket == m
                and pack.capacity == raw["capacity"]
                and pack.load == raw["load"]
                and pack.price == gear.LIMIT - raw["price"],
                "wrong activation",
            )
            items.append(((ac, speed, ammo), m, pack))
        require(sum(x[1] for x in items) == 10**12, "wrong family weight")
        deck.append((tuple(k), items))
    return inventory, deck


def readback(folder):
    counts = defaultdict(Counter)
    pairs = defaultdict(Counter)
    drawn = Counter()
    with (
        lzma.open(folder / TAPE) as stream,
        lzma.open(prior.PUBLIC / prior.TAPE) as old,
    ):
        existing, _, team, _ = json.loads(next(old))
        stock, cards = json.loads(next(stream))
        unresolved = [
            [t["identity"], t["hand"], t["mass"]] for t in existing if not t["priced"]
        ]
        require(
            unresolved == [[k[0], h, m] for k, h, _, m, *_ in stock],
            "lost unpriced positions",
        )
        inventory, deck = verify_cards(stock, cards)
        for j, (seed, order, _) in enumerate(prior.probe.draws()):
            tag, slot, rows = json.loads(next(stream))
            earlier, b, crew = team[j]
            require(
                earlier == tag == seed and slot == b == order.index(0),
                "different opening",
            )
            previous = {}
            trials = []
            for i, (key, hands) in enumerate(deck):
                h = prior.probe.choice(hands, seed, slot)
                cls = hands[h][-1].name
                trials.extend((i, h, k) for k in play.rules(cls))
                drawn[i, h] += 1
            for (i, h, mode, costs, capacity, both), expected in zip(
                rows, trials, strict=True
            ):
                require((i, h, mode) == expected, "outcome-dependent selection")
                key, opts = deck[i]
                (ac, feet, ammo), _, kit = opts[h]
                travel = K.provision(tuple(prior.pack(p) if p else kit for p in crew))
                require(
                    list(prior.probe.pack_info(travel)) == capacity, "unpaid supplies"
                )
                for (grid, live, stamp, status, events, first), ruler, fields in zip(
                    both, prior.GRIDS, costs, strict=True
                ):
                    require(
                        grid == ruler and live == [ac, feet, []] and len(stamp) == 64,
                        "unfunded defense",
                    )
                    charge = debit(kit.name, key[0], mode, ammo, fields)
                    observed = prior.gate.admit("new-loadout", status, events, False)
                    require(first == observed["first"], "unverified rescue")
                    prev = previous.get((i, grid))
                    for batch in ("all", "ab"[j // 286]):
                        a = counts[grid, batch, i, mode]
                        a.update(
                            n=1,
                            first=first,
                            dead=observed["dead"],
                            unknown=observed["unknown"],
                            moved=observed["carried"],
                            travel=observed["transfer"],
                            shortage=int(charge["used"] > (1 if ammo == 6 else 20)),
                        )
                        a.update(charge)
                        if prev:
                            arm, seen = prev
                            pair = pairs[grid, batch, i, arm, mode]
                            pair["n"] += 1
                            for k in ("first", "dead", "unknown"):
                                diff = observed[k] - seen[k]
                                pair[k + "Plus"] += max(0, diff)
                                pair[k + "Minus"] += max(0, -diff)
                    previous[i, grid] = mode, observed
        require(not stream.read(1), "surplus")
    keys = Counter()
    for v in inventory:
        if v["status"] != "priced":
            continue
        index = next(i for i, (k, _) in enumerate(deck) if k[0] == v["identity"])
        keys[index] += drawn[index, v["hand"]]
    require(set(keys.values()) == {572}, "unreviewed seat")
    refs = {
        (r["grid"], r["batch"]): int(r["first"])
        for r in data(prior.gate.prior.OUTPUT / "groups.csv")
        if r["index"] == "0" and r["arm"] == "respond"
    }
    groups = []
    for (g, b, i, m), c in sorted(counts.items()):
        require(
            c["n"] == (572 if b == "all" else 286)
            and c["first"] + c["dead"] + c["unknown"] == 3 * c["n"],
            "incomplete day",
        )
        groups.append(
            dict(
                grid=g,
                batch=b,
                identity=deck[i][0][0],
                arm=m,
                **c,
                firstNet=c["first"] - refs[g, b],
                rankEligible=False,
            )
        )
    return {
        "inventory": inventory,
        "groups": groups,
        "change": [
            dict(grid=g, batch=b, identity=deck[i][0][0], left=x, right=y, **c)
            for (g, b, i, x, y), c in sorted(pairs.items())
        ],
    }


def meta(root):
    return {
        "schema": "trip-gear-v1",
        "rankEligible": False,
        "sources": gear.source()[0],
        "checks": {
            p.name: sha(p.read_bytes())
            for p in map(Path, (__file__, play.__file__, gear.__file__, prior.__file__))
        },
        "control": sha((prior.PUBLIC / prior.TAPE).read_bytes()),
        "claims": sha((root / TAPE).read_bytes()),
    }


def publish(src, raw, out):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "external",
    )
    out.mkdir()
    assemble(src, raw, out)
    report = meta(out)
    report["files"] = [save(out, k, v) for k, v in readback(out).items()]
    (out / "evidence.json").write_bytes(encode(report) + b"\n")


def verify(root=PUBLIC):
    header = json.loads((root / "evidence.json").read_bytes())
    tables = header.pop("files")
    require(header == meta(root), "different supplies")
    results = readback(root)
    for (k, rows), (file, n, pin) in zip(results.items(), tables, strict=True):
        require(
            file.split(".")[0] == k
            and n == len(rows)
            and sha((root / file).read_bytes()) == pin
            and [{p: str(v) for p, v in x.items()} for x in rows] == data(root / file),
            "recheck " + k,
        )
    return len(results["groups"])


if __name__ == "__main__":
    argv = list(map(Path, sys.argv[1:]))
    if len(argv) == 3:
        publish(*argv)
    else:
        print(verify(*argv))
