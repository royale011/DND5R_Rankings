"""Inventory, travel, combat and the party's actual return. Never award points for unused slots."""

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
    from . import spellshot_station as active
else:
    import spellshot_station as active

early = active.early
game = early.game
book = game.inventory
day = active.day
PUBLIC = ROOT / "docs/work-notes/companion-20261226"
TAPE = "travel.jsonl.xz"


def inventory(items, old):
    bank = defaultdict(list)
    rows = []
    names = {}
    lookup = {(v["identity"], v["hand"]): v for v in old if not v["priced"]}
    for i, h, key, arm, w, z in items:
        cls = key[0].removeprefix("base:").split("/")[0]
        require(
            key[1] in ("base", "subclass")
            and cls in book.CAREERS
            and i in range(11)
            and names.setdefault(i, key[0]) == key[0]
            and h == len(bank[i, arm])
            and arm in book.STYLES,
            "wrong exercise",
        )
        original = lookup[key[0], h]
        require(
            w == original["mass"]
            and z["old"] == original["ac"]
            and z["speed"] == original["speed"],
            "reweighted role",
        )
        goods = dict(z["goods"])
        cost = sum(book.cost(t)["cp"] * n for t, n in goods.items())
        load = sum(book.cost(t)["hundredths"] * n for t, n in goods.items())
        require(
            cost == z["price"] <= book.stock.LIMIT
            and load == z["load"] <= z["strength"] * 1500
            and (
                z["AC"] == z["old"]
                or z["body"] == "Noble"
                and (z["old"], z["AC"]) == (15, 16)
            ),
            "unverified suit",
        )
        name = z["body"]
        if name == "Wolf":
            require(
                not goods
                and z["far"] is None
                and z["near"][0] == "Bite"
                and z["speed"] == 40
                and not z["shield"],
                "wolf cannot equip",
            )
        elif name == "Gunslinger":
            wpn = "Musket" if arm == "contrast" else "Revolver"
            require(
                z["far"][0] == wpn
                and z["near"][0] == "Dagger"
                and goods[wpn] == 1
                and z["ammo"] == goods["Bullet"] == 50
                and z["far"][5:] == [40 if arm == "contrast" else 30, 120, 18],
                "wrong load",
            )
        elif name == "Guard":
            require(
                z["shield"] and z["far"][0] in ("Spear", "Javelin") and z["ammo"] == 6,
                "absent shield hand",
            )
        elif name == "Priest Acolyte":
            require(
                not z["ammo"] and z["far"][0] == "Radiant Flame", "imaginary arrows"
            )
        else:
            require(z["ammo"] == 40 and not z["shield"], "bow with shield")
        supplies = game.KITS.contents(book.stock.PACK) if goods else (0, 0, 0)
        bag = game.KITS.Pack(
            cls,
            z["strength"] * 1500,
            load,
            book.stock.LIMIT - cost if goods else 0,
            *supplies,
            (),
        )
        bank[i, arm].append((z, w, bag))
        rows.append(
            {
                "index": i,
                "identity": key[0],
                "hand": h,
                "arm": arm,
                "mass": w,
                "body": name,
                "role": z["role"],
                "capacity": z["strength"] * 1500,
                "carried": load,
                "price": cost,
                "old": z["old"],
                "ac": z["AC"],
                "shield": z["shield"],
                "near": z["near"][0],
                "far": z["far"][0] if z["far"] else "none",
                "stock": z["ammo"],
                "rankEligible": False,
            }
        )
    require(
        len(bank) == 22
        and len(items) == 48
        and all(sum(x[1] for x in s) == 10**12 for s in bank.values()),
        "missing hand",
    )
    return bank, rows, names


def actions(z, fields, *, previous=None):
    t = Counter(dict(zip(game.FIELDS, fields, strict=True)))
    who = z["body"]
    initial = z["ammo"] if previous is None else previous["left"]
    require(
        all(type(x) is int and x >= 0 for x in fields)
        and t["start"] == initial == t["fired"] + t["left"]
        and t["saved"] + (previous["saved"] if previous else 0) <= 1,
        "unpaid ammunition or second life",
    )
    if who == "Gunslinger":
        require(t["quick"] == 1 if previous is None else t["quick"] <= 1, "initiative")
        if z["far"][0] == "Revolver":
            old = 6 if previous is None else previous["loaded"]
            require(
                t["loaded"] == min(initial, old + 6 * t["reload"]) - t["fired"]
                and 0 <= t["loaded"] <= 6
                and not t["overkill"],
                "bad cylinder",
            )
        else:
            require(
                not (t["loaded"] or t["reload"] or t["recoil"]),
                "wrong weapon constraints",
            )
    elif who == "Wolf":
        require(
            t["pack"] <= t["melee"]
            and not (t["fired"] or t["free"] or t["quick"] or t["saved"]),
            "impossible wolf",
        )
    else:
        require(not (t["pack"] or t["reload"] or t["saved"]), "borrowed capability")
    return t


def effects(raw, live, mode):
    t = Counter(dict(zip(early.FIELDS, raw, strict=True)))
    require(
        0 <= t["reserve"] <= 9
        and t["missiles"] <= t["spent"] <= 9 - t["reserve"]
        and t["missiles"] <= t["rates"] <= 3 * t["missiles"]
        and t["guided"] == t["strike"] <= live["fired"]
        and t["bolt"] + t["guided"] <= t["offense"]
        and (not t["guided"] or mode == "guided")
        and (not t["bolt"] or mode in ("spellshot", "guided")),
        "unfunded spell",
    )
    return t


def compute(folder):
    table = defaultdict(Counter)
    actors = defaultdict(Counter)
    spells = defaultdict(Counter)
    carried = defaultdict(Counter)
    witness = []
    with lzma.open(prior.PUBLIC / prior.TAPE) as old, lzma.open(folder / TAPE) as f:
        profiles, _, team, _ = json.loads(next(old))
        bank, goods, names = inventory(json.loads(next(f)), profiles)
        for j, (seed, order, _group) in enumerate(prior.probe.draws()):
            hero = order.index(0)
            tag, slot, rows, powers, post = json.loads(next(f))
            require(
                tag == team[j][0] == seed and slot == team[j][1] == hero,
                "different allies",
            )
            batch = ("all", "ab"[j // 286])
            original = {}
            manifests = set()
            cohort = team[j][2]
            variants = {}
            for i, h, arm, costs, shape, paths in rows:
                require((i, arm) not in manifests, "duplicated opening")
                manifests.add((i, arm))
                hands = bank[i, arm]
                require(prior.probe.choice(hands, seed, slot) == h, "wrong loadout")
                z, _, package = hands[h]
                pack = game.KITS.provision(
                    tuple(prior.pack(u) if u else package for u in cohort)
                )
                if z["body"] == "Wolf":
                    pack = game.wolf_pack(pack)
                require(list(prior.probe.pack_info(pack)) == shape, "unchecked load")
                for (g, live, pin, status, frame, num), grid, prices in zip(
                    paths, prior.GRIDS, costs, strict=True
                ):
                    memo = prior.gate.admit("equipment", status, frame, False)
                    require(
                        g == grid
                        and num == memo["first"]
                        and len(pin) == 64
                        and live == [z["AC"], z["speed"], []],
                        "different board",
                    )
                    t = actions(z, prices)
                    t.update(n=1, first=num, dead=memo["dead"], unknown=memo["unknown"])
                    actors[i, g, h, arm].update(t)
                    variants[i, g, arm] = t
                    if names[i] == early.NAME:
                        original[g, arm] = [prices, [g, live, pin, status, frame, num]]
            for i in names:
                for g in prior.GRIDS:
                    current = variants[i, g, "ordinary"]
                    for arm in book.STYLES:
                        rec = variants.get((i, g, arm), current)
                        delta = rec["first"] - current["first"]
                        for b in batch:
                            group = table[g, i, b, arm]
                            group.update(rec)
                            group.update(
                                plus=max(delta, 0),
                                minus=max(-delta, 0),
                                direct=int((i, g, arm) in variants),
                            )
            estimates = {}
            for i, h, arm, mode, paid, casts, pairs in powers:
                require(
                    names[i] == early.NAME
                    and prior.probe.choice(bank[i, arm], seed, slot) == h,
                    "foreign caster",
                )
                for d, x, path, grid in zip(
                    paid, casts, pairs, prior.GRIDS, strict=True
                ):
                    g, initial, _pin, reg, frame, n = path
                    z = bank[i, arm][h][0]
                    require(
                        (g, mode, arm) not in estimates
                        and g == grid
                        and initial == [z["AC"], z["speed"], []]
                        and prior.gate.admit("option", reg, frame, False)["first"] == n
                        and (mode != "original" or [d, path] == original[g, arm]),
                        "unpaired opening",
                    )
                    charge = actions(z, d)
                    t = effects(x, charge, mode)
                    t.update(charge)
                    t.update(n=1, first=n)
                    estimates[g, mode, arm] = [z, reg, charge, t]
                    for b in batch:
                        spells[g, b, arm, mode].update(t)
            require(
                len(estimates) == 14 and [k for k, _ in post] == list(early.MODES),
                "missing scene",
            )
            first = {}
            for mode, sides in post:
                for (g, at, fees, row), grid in zip(sides, prior.GRIDS, strict=True):
                    z, state, prior_cost, _early_stats = estimates[g, mode, "ordinary"]
                    require(g == grid and row[0] == state, "different departure")
                    t = day.assess(*row[:2], slot)
                    if row[1] is not None:
                        day.contact(row, t, "respond")
                    require(
                        bool(at) == bool(fees) == bool(t["arrived"]), "missing arrival"
                    )
                    late = Counter()
                    if at:
                        late = actions(z, fees, previous=prior_cost)
                    available = int(bool(at) and at[2] and at[1] > 0)
                    resources = sum(at[3]) if available else 0
                    if mode == "original":
                        first[g] = (t, available, resources)
                    before, was, prior_slots = first[g]
                    common = int(available and was)
                    change = t["finish"] - before["finish"]
                    diff = t["first"] - before["first"]
                    if change or diff:
                        witness.append(
                            {
                                "seed": seed,
                                "grid": g,
                                "mode": mode,
                                "people": diff,
                                "hand": change,
                                "before": was,
                                "present": available,
                                "joint": common,
                                "oldSlots": prior_slots if common else "",
                                "slots": resources if common else "",
                                "rankEligible": False,
                            }
                        )
                    for b in batch:
                        totals = carried[g, b, mode]
                        totals.update(
                            n=1,
                            first=t["first"],
                            arrived=t["arrived"],
                            available=available,
                            slotsAt=resources,
                            allPresent=int(bool(t["arrived"] and before["arrived"])),
                            both=common,
                            us=int(available and not was),
                            them=int(was and not available),
                            lostNew=int(before["arrived"] and not t["arrived"]),
                            leftHere=common * resources,
                            leftPrior=common * prior_slots,
                            finish=t["finish"],
                            added=max(0, change),
                            lost=max(0, -change),
                            selfSafe=t["selfSafe"],
                            friends=t["friends"],
                            partyDead=t["dead"],
                            open=t["open"],
                            lateFire=late["fired"],
                            entrySame=int(common and resources == prior_slots),
                            change=diff,
                            principal=t["first"] + 9 * t["finish"],
                            tally12=diff + 9 * change,
                        )
        require(not f.read(1), "extra observations")
    group_rows = []
    for (g, i, b, k), t in sorted(table.items()):
        require(
            t["n"] == (572 if b == "all" else 286)
            and t["first"] + t["dead"] + t["unknown"] == 3 * t["n"]
            and t["first"] - table[g, i, b, "ordinary"]["first"]
            == t["plus"] - t["minus"],
            "wrong party count",
        )
        group_rows.append(
            dict(identity=names[i], grid=g, batch=b, arm=k, **t, rankEligible=False)
        )
    for (g, b, m), t in carried.items():
        require(
            t["n"] == spells[g, b, "ordinary", m]["n"]
            and t["selfSafe"] + t["friends"] + t["open"] + t["partyDead"] == 4 * t["n"]
            and t["tally12"] == t["change"] + 9 * (t["added"] - t["lost"]),
            "inconsistent downstream",
        )
    return {
        "gear": goods,
        "cohorts": group_rows,
        "profiles": [
            dict(identity=names[i], grid=g, hand=h, arm=arm, **t, rankEligible=False)
            for (i, g, h, arm), t in sorted(actors.items())
        ],
        "priorities": [
            dict(grid=g, batch=b, arm=arm, policy=m, **t, rankEligible=False)
            for (g, b, arm, m), t in sorted(spells.items())
        ],
        "continuations": [
            dict(grid=g, batch=b, policy=m, **t, rankEligible=False)
            for (g, b, m), t in sorted(carried.items())
        ],
        "changes": witness,
    }


def pins(folder):
    return {
        "rankEligible": False,
        "edition": active.stamp(),
        "templates": book.origins(),
        "source": sha(Path(__file__).read_bytes()),
        "prior": sha((prior.PUBLIC / "evidence.json").read_bytes()),
        "packets": sha((folder / TAPE).read_bytes()),
    }


def publish(src, a, b, c, out):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "external",
    )
    require(
        [json.loads((v / "inputs.txt").read_bytes()) for v in (a, b, c)]
        == [game.signature(), early.signature(), active.stamp()],
        "wrong conditions",
    )
    items, _ = book.config(src)
    token = digest(items)
    out.mkdir()
    with lzma.open(out / TAPE, "wb", preset=4) as f:
        f.write(encode(items) + b"\n")
        for j in range(572):
            (one, (seed, slot, rows)), (two, (seq, idx, plans)), (tag, end) = [
                json.loads((d / f"{j}.json").read_bytes()) for d in (a, b, c)
            ]
            require(
                seed == seq == tag and slot == idx and one == two == token,
                "another attempt",
            )
            f.write(encode([seed, slot, rows, plans, end]) + b"\n")
    tables = compute(out)
    (out / "evidence.json").write_bytes(
        encode(pins(out) | {"tables": [save(out, k, v) for k, v in tables.items()]})
        + b"\n"
    )


def verify(folder=PUBLIC):
    record = json.loads((folder / "evidence.json").read_bytes())
    files = record.pop("tables")
    require(record == pins(folder), "modified inputs")
    for (key, t), (name, n, h) in zip(compute(folder).items(), files, strict=True):
        require(
            key + ".csv" == name
            and len(t) == n
            and h == sha((folder / name).read_bytes())
            and data(folder / name)
            == [{k: str(v) for k, v in row.items()} for row in t],
            "modified evidence",
        )
    return sum(n for _, n, _ in files)


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 5:
        publish(*args)
    else:
        print(verify(*args))
