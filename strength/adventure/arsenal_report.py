"""Check loading limits, resource-ledger changes and expiring granted attacks before comparing scores."""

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
    from . import command_presence as run
else:
    import command_presence as run

book = run.book
PUBLIC = ROOT / "docs/work-notes/arsenal-20261226"
TAPE = "parcels.jsonl.xz"
TECHNIQUES = (*book.STYLES, "grant")
FIELDS = (
    *run.first.KEYS,
    "orders",
    "expired",
    "unused",
    "unconfirmed",
    "late",
    "actual",
    "spentAmmo",
    "hit",
    "damage",
)


def check_order(order, slot, first):
    used = set()
    tallies = Counter()
    for event in order:
        i = event["id"]
        a, b = event["pos"], event["recipient"]
        tick = event["at"]
        require(
            0 < tick <= 60
            and tick not in used
            and a != b
            and a in range(10)
            and b in range(10)
            and i in range(4)
            and slot != i
            and event["line"] >= 5
            and event["priority"] > 0,
            "duplicate or unknown ally",
        )
        used.add(tick)
        end = event["end"]
        require(
            end
            in (
                "made",
                "expired",
                "no-further-turn",
                "loading-not-reviewed",
                "no-second-target",
            ),
            "unknown order status",
        )
        if "turn" in event:
            require(
                event["turn"] == tick + int(a > b)
                and end not in ("expired", "no-further-turn"),
                "incorrect initiative",
            )
        else:
            require(end in ("expired", "no-further-turn"), "new attack without a turn")
        tallies.update(
            orders=1,
            expired=int(end == "expired"),
            unused=int(end == "no-second-target"),
            unconfirmed=int(end in ("no-further-turn", "loading-not-reviewed")),
        )
        if end == "made":
            name = event["instrument"]
            require(
                event["dist"] <= event["limit"]
                and event["spent"] == int(event["limit"] > 5)
                and name
                not in (
                    "Light Crossbow",
                    "Heavy Crossbow",
                    "Hand Crossbow",
                    "Pistol",
                    "Musket",
                )
                and event["damage"] >= 0,
                "invalid extra attack",
            )
            tallies.update(
                actual=1,
                spentAmmo=event["spent"],
                hit=int(event["damage"] > 0),
                damage=event["damage"],
                late=int(a > b),
            )
    require(
        len(used) <= first["loaded"]
        and tallies["orders"]
        == sum(tallies[k] for k in ("actual", "expired", "unused", "unconfirmed")),
        "duplicate grant",
    )
    return tallies


def packs(entries, base):
    original = {(v["identity"], v["hand"]): v for v in base if not v["priced"]}
    all_cards = defaultdict(list)
    names = {}
    receipts = []
    for ix, h, k, arm, m, proof, v in entries:
        identity = k[0]
        cls = identity.split("/")[0].removeprefix("base:")
        prior_card = original[identity, h]
        require(
            arm in book.STYLES
            and ix in range(33)
            and names.setdefault(ix, identity) == identity
            and h == len(all_cards[arm, ix])
            and prior_card["mass"] == m
            and len(proof) == 64
            and cls in book.JOBS,
            "unpriced growth",
        )
        state = book.presence(identity) if cls == "Warlord" else ""
        shield = v["shield"]
        require(
            not shield
            or (cls == "Tamer" and arm == "issued")
            or (cls == "Warlord" and state in book.SHIELD),
            "no shield",
        )
        require(
            prior_card["ac"] == v["armor"] + 2 * int(cls == "Tamer" and arm == "bow"),
            "shield bonus",
        )
        close, far = v["close"], v["far"]
        bow = far[0] == "Shortbow"
        bolts = far[0] == "Light Crossbow"
        require(
            (bow or bolts) == (not shield)
            and (far[0] == "Dagger") == shield
            and close[0]
            == (
                "Rapier"
                if state in book.RAPIER
                else "Shortsword"
                if cls == "Kindred"
                else "Dagger"
            )
            and far[3:7]
            == [1, book.DICE[far[0]], 20 if shield else 80, 60 if shield else 320]
            and close[3:7] == [1, book.DICE[close[0]], 5, 5],
            "wrong weapon",
        )
        stuff = dict(v["goods"])
        require(
            stuff.get("Shield", 0) == int(shield)
            and stuff.get(close[0], 0) > 0
            and (
                stuff.get("Dagger", 0) == 6 + int(close[0] == "Dagger")
                if shield
                else stuff[far[0]] == 1
                and stuff["Bolts (20)" if bolts else "Arrows (20)"] == 2
                and stuff["Crossbow Bolt Case" if bolts else "Quiver"] == 2
            ),
            "unavailable ammunition",
        )
        require(
            v["price"]
            == sum(book.GEAR.item(p)["cp"] * n for p, n in stuff.items())
            <= book.old.LIMIT
            and v["load"]
            == sum(book.GEAR.item(p)["hundredths"] * n for p, n in stuff.items())
            <= v["capacity"]
            == 12000,
            "unaffordable",
        )
        bag = book.KIT.forge.kits.Pack(
            cls,
            12000,
            v["load"],
            book.old.LIMIT - v["price"],
            *book.KIT.forge.kits.contents(book.PACK),
            (),
        )
        all_cards[arm, ix].append((v, m, bag, prior_card["speed"]))
        receipts.append(
            {
                "identity": identity,
                "index": ix,
                "hand": h,
                "arm": arm,
                "mass": m,
                "close": close[0],
                "far": far[0],
                "shield": int(shield),
                "AC": v["armor"],
                "ammo": v["ammo"],
                "price": v["price"],
                "load": v["load"],
                "capacity": v["capacity"],
                "rankEligible": False,
            }
        )
    require(
        len(names) == 33
        and len(entries) == 96
        and len(all_cards) == 66
        and all(sum(p[1] for p in l) == 10**12 for l in all_cards.values()),
        "incomplete roster",
    )
    return all_cards, names, receipts


def observe(x, status, items, notes, slot):
    stats = Counter(dict(zip(run.first.KEYS, x, strict=True)))
    require(
        all(type(z) is int and z >= 0 for z in x)
        and stats["initial"] == items["ammo"] == (6 if items["shield"] else 40)
        and stats["initial"] - stats["after"] == stats["range"] == stats["used"]
        and stats["piercing"] == stats["melee"] + stats["range"]
        and stats["ranOut"] == int(stats["after"] == 0)
        and stats["loaded"]
        == (stats["range"] if items["far"][0] == "Light Crossbow" else 0)
        and stats["loaded"] >= stats["extraDenied"]
        and stats["offTurn"] <= stats["melee"],
        "negative action balance",
    )
    stats.update(check_order(notes, slot, stats))
    stats.update(
        n=1, first=status["first"], dead=status["dead"], unknown=status["unknown"]
    )
    return stats


def compute(folder):
    counts = defaultdict(Counter)
    with (
        lzma.open(prior.PUBLIC / prior.TAPE) as earlier,
        lzma.open(folder / TAPE) as tape,
    ):
        original, _, mates, _ = json.loads(next(earlier))
        manifest = json.loads(next(tape))
        cards, names, supplies = packs(manifest, original)
        for j, (seed, order, trio) in enumerate(prior.probe.draws()):
            tag, subject, active, grants = json.loads(next(tape))
            earlier_id, b, crew = mates[j]
            require(
                tag == earlier_id == seed
                and subject == b == order.index(0)
                and len(active) == 66,
                "wrong opening",
            )
            changed = {
                ix: (h, events, costs, shape, paths)
                for ix, h, events, costs, shape, paths in grants
            }
            require(len(changed) == len(grants), "duplicate controller")
            base = {}
            for order_id, (ix, h, arm, costs, shape, paths) in enumerate(active):
                require(
                    (ix, arm) == (order_id // 2, book.STYLES[order_id % 2]),
                    "unmatched entry",
                )
                group = cards[arm, ix]
                require(
                    prior.probe.choice([q[:3] for q in group], seed, subject) == h,
                    "different hand",
                )
                obj, _weight, pack, speed = group[h]
                plan = book.KIT.forge.kits.provision(
                    tuple(prior.pack(a) if a else pack for a in crew)
                )
                require(
                    list(prior.probe.pack_info(plan)) == shape, "unsupported baggage"
                )
                cases = [(arm, costs, paths, [[], []])]
                if arm == "issued" and pack.name == "Warlord":
                    if obj["far"][0] == "Light Crossbow":
                        h2, events, spent, load, rerun = changed.pop(ix)
                        require(
                            h2 == h and load == shape, "an extra attempt costs supplies"
                        )
                        cases.append(("grant", spent, rerun, events))
                    else:
                        cases.append(("grant", costs, paths, [[], []]))
                for label, charges, rounds, signals in cases:
                    for (g, live, stamp, reg, frame, num), limit, fee, notes in zip(
                        rounds, prior.GRIDS, charges, signals, strict=True
                    ):
                        require(
                            g == limit
                            and live == [obj["armor"], speed, []]
                            and len(stamp) == 64,
                            "unpaid defense",
                        )
                        status = prior.gate.admit("actual", reg, frame, False)
                        require(status["first"] == num, "unearned credit")
                        stats = observe(fee, status, obj, notes, subject)
                        if label == "issued":
                            base[g] = (num, stamp, obj, fee)
                        elif (label == "grant" and not stats["actual"]) or (
                            label == "bow" and obj == base[g][2]
                        ):
                            require(
                                stamp == base[g][1] and num == base[g][0],
                                "changed outcome without intervention",
                            )
                        delta = num - base[g][0]
                        for batch in ("all", "ab"[j // 286]):
                            t = counts[g, batch, ix, label]
                            t.update(stats)
                            t.update(
                                plus=max(0, delta),
                                minus=max(0, -delta),
                                orderCases=int(bool(notes)),
                                firedCases=int(bool(stats["actual"])),
                            )
            require(not changed, "foreign orders")
        require(not tape.read(1), "surplus results")
    refs = {
        (r["grid"], r["batch"]): int(r["first"])
        for r in data(prior.gate.prior.OUTPUT / "groups.csv")
        if r["index"] == "0" and r["arm"] == "respond"
    }
    rows = []
    for (g, batch, ix, k), v in sorted(counts.items()):
        require(
            v["n"] == (572 if batch == "all" else 286)
            and v["first"] + v["dead"] + v["unknown"] == v["n"] * 3
            and v["first"] - counts[g, batch, ix, "issued"]["first"]
            == v["plus"] - v["minus"],
            "uncovered treatment",
        )
        rows.append(
            dict(
                grid=g,
                batch=batch,
                identity=names[ix],
                arm=k,
                **{
                    name: v[name]
                    for name in (
                        "n",
                        "first",
                        "dead",
                        "unknown",
                        "plus",
                        "minus",
                        "orderCases",
                        "firedCases",
                        *FIELDS,
                    )
                },
                firstNet=v["first"] - refs[g, batch],
                rankEligible=False,
            )
        )
    require(len(rows) == 450, "incomplete results")
    return {"gear": supplies, "parties": rows}


def meta(folder):
    return {
        "rankEligible": False,
        "conditions": run.signature(),
        "rules": book.sources(),
        "proof": sha(Path(__file__).read_bytes()),
        "deck": sha((prior.PUBLIC / "evidence.json").read_bytes()),
        "tape": sha((folder / TAPE).read_bytes()),
    }


def publish(src, regular, order, out):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "external",
    )
    require(
        json.loads((regular / "inputs.txt").read_bytes()) == run.first.signature()
        and json.loads((order / "inputs.txt").read_bytes()) == run.signature(),
        "wrong programs",
    )
    manifest, _ = book.config(src)
    stamp = digest(manifest)
    out.mkdir()
    with lzma.open(out / TAPE, "wb", preset=4) as dst:
        dst.write(encode(manifest) + b"\n")
        for j in range(572):
            p, (seed, slot, main) = json.loads((regular / f"{j}.json").read_bytes())
            s, (n, i, extra) = json.loads((order / f"{j}.json").read_bytes())
            require(p == s == stamp and n == seed and slot == i, "different control")
            dst.write(encode([seed, slot, main, extra]) + b"\n")
    items = compute(out)
    (out / "evidence.json").write_bytes(
        encode(
            meta(out) | {"tables": [save(out, k, rows) for k, rows in items.items()]}
        )
        + b"\n"
    )


def verify(folder=PUBLIC):
    state = json.loads((folder / "evidence.json").read_bytes())
    files = state.pop("tables")
    require(state == meta(folder), "unverified data")
    tables = compute(folder)
    for (k, rows), (name, n, pin) in zip(tables.items(), files, strict=True):
        require(
            name == k + ".csv"
            and len(rows) == n
            and sha((folder / name).read_bytes()) == pin
            and data(folder / name)
            == [{k: str(t) for k, t in row.items()} for row in rows],
            "wrong report",
        )
    return len(tables["parties"])


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 4:
        publish(*args)
    else:
        print(verify(*args))
