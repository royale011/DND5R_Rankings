"""Verify every funded seat, all actually sampled allies and both rulers. No rating export."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from pathlib import Path

from strength.adventure import road_safety as gate
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

if __package__:
    from . import opening_rotation as test
else:
    import opening_rotation as test

probe = test.probe
supply = probe.supply
prior = gate.prior
HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/field-kits-20261225"
TAPE = "march.jsonl.xz"
ARMS = ("base", "mobile")
GRIDS = prior.play.MODES


def rollcall(inputs):
    stock, cfg = supply.deck(inputs)
    deck = cfg[0]
    cards = []
    for ix, (k, hands) in enumerate(deck):
        for h, (p, mass, b) in enumerate(hands):
            sheet = p.kit.apply().hand
            require(
                not b.unknown or k[0].startswith("Artificer") or k[1] == "build",
                "unexpected artifact",
            )
            charge = (
                sheet.cls in ("Wizard", "Sorcerer")
                and p.school != "Draconic"
                and sheet.armor == 13 + sheet.dex
                and "Mage Armor" in p.spells
            )
            cards.append(
                [
                    ix,
                    h,
                    list(k),
                    [
                        mass,
                        sheet.armor,
                        sheet.entry.seat.speed,
                        int(charge),
                        list(b[:-1]) + [list(b.unknown)],
                    ],
                ]
            )
    names = []
    for case in probe.draws():
        _team, slot, bags = probe.assign(case, cfg[1])
        names.append(
            [
                case[0],
                slot,
                [None if p is None else list(p[:-1]) + [list(p.unknown)] for p in bags],
            ]
        )
    return stock, cards, names


def pack(fields):
    return probe.forge.kits.Pack(*fields[:-1], tuple(fields[-1]))


def unpack(stock, cards, names):
    party = {}
    initial = defaultdict(Counter)
    for r in stock:
        key = r["identity"], r["role"], r["variant"]
        initial[key][r["initial"]] += int(r["mass"])
        party[key, int(r["hand"])] = r
    book = []
    for index, h, k, detail in cards:
        key = tuple(k)
        if index == len(book):
            book.append((key, []))
        require(
            index == len(book) - 1
            and book[index][0] == key
            and len(book[index][1]) == h,
            "disordered profile",
        )
        m, ac, feet, debit, raw = detail
        row = party[key, h]
        require(
            int(row["priced"]) == 1
            and int(row["now"]) == ac
            and int(row["speed"]) == feet
            and m == int(row["mass"])
            and debit in (0, 1)
            and int(row["load"]) == raw[2]
            and int(row["cash"]) == raw[3],
            "missing armor",
        )
        book[index][1].append(((ac, feet, debit), m, pack(raw)))
    require(
        len(initial) == 548
        and len(stock) == len(party) == 3277
        and all(c.total() == 10**12 for c in initial.values())
        and len(book) == len({k for k, h in book}) == 463
        and len(cards) == 3112
        and all(sum(m for t, m, b in h) == 10**12 for k, h in book),
        "partial kit mass",
    )
    require(len(names) == 572, "wrong starting sheets")
    return book, initial


def summarize_stock(initial):
    rows = []
    for (key, role, branch), types in initial.items():
        ready = types["accepted"]
        rows.append(
            {
                "identity": key,
                "role": role,
                "variant": branch,
                "already": ready,
                "repriced": types["growth"] + types["defense"],
                "unmapped": types["unlisted-class"],
                "allHands": int(not types["unlisted-class"]),
                "rankEligible": False,
            }
        )
    return rows


def slim(entry):
    # Keep all health, clocks, portable payment and item checks. Store one joint
    # digest of the full, unprojected original logs for each pre-paired opening.
    rawrows = []
    hashes = []
    for spec, seed, slot, space, both in entry:
        bodies = []
        for (g, live, old, status, frame, n), name in zip(both, GRIDS, strict=True):
            require(name == g, "wrong ruler")
            hashes.append(old)
            bodies.append([live, status, frame, n])
        rawrows.append([spec, space, bodies])
    return rawrows, digest(hashes)


def bind(seed, slot, entry, nominal):
    previous = []
    for x in entry:
        spec, s, j, _, b = x
        require(s == seed and j == slot, "different ally")
        key = nominal.get(spec[1])
        if key is not None and spec[4] == "base" and not spec[3]:
            previous.extend([(key, z[0], z[2]) for z in b])
    return digest(sorted(previous))


def store(src, small, wide, out):
    stock, cards, names = rollcall(src)
    deck, _ = unpack(stock, cards, names)
    samples = {}
    for f in small.glob("*.jsonl"):
        with f.open("rb") as stream:
            for line in stream:
                v = json.loads(line)
                k = tuple(v[0])
                require(k not in samples, "duplicate test")
                samples[k] = v
    require(set(samples) == set(probe.schedule(deck)), "partial acceptance")
    nom = {
        tuple(k): ix
        for ix, (k, _) in enumerate(
            json.loads(
                (prior.play.archived.checks.PUBLIC / "receipts.json").read_bytes()
            )["deck"]
        )
    }
    mapped = {j: nom[k] for j, (k, hands) in enumerate(deck) if k in nom}
    require(len(mapped) == 41, "missing prior hands")
    pins = digest(stock)
    require(
        json.loads((wide / "inputs.json").read_bytes())[0] == test.signature(),
        "wallet changed",
    )
    with lzma.open(out / TAPE, "wb", preset=3) as f:
        f.write(encode([stock, cards, names, mapped]) + b"\n")
        for j, (seed, order, _) in enumerate(probe.draws()):
            slot = order.index(0)
            with (wide / f"{seed}.jsonl").open("rb") as file:
                require(json.loads(next(file)) == [pins, seed], "different order")
                rows = list(map(json.loads, file))
            require(
                [tuple(row[0]) for row in rows] == list(test.conditions(j, deck)),
                "wrong count",
            )
            if j < probe.N:
                for value in rows:
                    require(value == samples.pop(tuple(value[0])), "pilot drift")
            f.write(encode([seed, *slim(rows), bind(seed, slot, rows, mapped)]) + b"\n")
        require(all(q[3] for q in samples), "missing pilots")
        f.write(encode(slim([samples[k] for k in sorted(samples)])) + b"\n")


def check_run(raw, spec, deck, party):
    shown, seen, both = raw
    require(shown == list(spec) and len(both) == 2, "reordered probe")
    _j, ix, h, extra, choice = spec
    space = party.copy()
    key, procedures = deck[ix]
    (ac, feet, paid), _, bag = procedures[h]
    if choice == "mobile":
        require(
            key[0] in supply.PLATE and not extra and feet == 20, "unknown alternative"
        )
        ac -= 3 if key[0] == "Cleric/Forge Domain/XGE" else 2
        feet = 30
        bag = bag._replace(load=bag.load - 4500, price=bag.price + 150000)
    space[space.index(None)] = bag
    allocation = probe.forge.kits.provision(tuple(space))
    require(seen == list(probe.pack_info(allocation)), "unpaid pack")
    result = []
    for live, status, trace, n in both:
        require(
            live == [ac, feet, [["Mage Armor", 1]] if paid else []],
            "unpaid defense or speed",
        )
        item = gate.admit("road", status, trace, False)
        require(item["first"] == n, "wrong rescue")
        for k in ("low", "high", "finish", "stationDeath"):
            del item[k]
        result.append((item, status))
    return result


def inspect_tape(out):
    sums = defaultdict(Counter)
    held = Counter()
    match = defaultdict(Counter)
    minimum = {}
    with (
        lzma.open(out / TAPE) as trace,
        lzma.open(prior.SOURCE / prior.play.archived.TAPE) as original,
    ):
        stock, cards, names, lookup = json.loads(next(trace))
        deck, initial = unpack(stock, cards, names)
        require(
            len(lookup) == 41 and sorted(lookup.values()) == list(range(41)),
            "wrong reference",
        )
        for j, case in enumerate(probe.draws()):
            seed, rows, check, history = json.loads(next(trace))
            old, earlier, _, _ = json.loads(next(original))
            tag, slot, equipment = names[j]
            require(
                seed == tag == old == case[0]
                and slot == case[1].index(0)
                and equipment[slot] is None,
                "broken pairing",
            )
            parties = [pack(p) if p else None for p in equipment]
            previous = digest(
                sorted(
                    [
                        (i // 2, mode, digest(raw[0]))
                        for i, (_, mode, raw) in enumerate(earlier)
                    ]
                )
            )
            require(
                previous == history and len(check) == 64, "prior trajectory changed"
            )
            base = {}
            for row, spec in zip(rows, test.conditions(j, deck), strict=True):
                _, ix, h, _, order = spec
                held[ix, h] += 1
                for g, (s, t) in zip(
                    GRIDS, check_run(row, spec, deck, parties), strict=True
                ):
                    if order == "base":
                        base[ix, g] = s
                        if str(ix) in lookup:
                            item = earlier[lookup[str(ix)] * 2 + int(g == "square")]
                            require(
                                [h, g] == item[:2] and t == item[2][0][:11],
                                "changed existing rescue",
                            )
                    a = sums[g, ix, order]
                    a.update(s)
                    a["conditional"] += int(bool(row[1][2]))
                    cost = g, ix, order
                    minimum[cost] = min(row[1][0], minimum.get(cost, row[1][0]))
                    if order == "mobile":
                        source = base[ix, g]
                        for k in ("first", "dead", "unknown", "transfer"):
                            diff = s[k] - source[k]
                            match[g, ix][k + "plus"] += max(0, diff)
                            match[g, ix][k + "minus"] += max(0, -diff)
        extras, _ = json.loads(next(trace))
        for spec, row in zip(
            (q for q in probe.schedule(deck) if q[3]), extras, strict=True
        ):
            j, ix, h = spec[:3]
            held[ix, h] += 1
            check_run(row, spec, deck, [pack(p) if p else None for p in names[j][2]])
        require(
            len(held) == len(cards) and not trace.read(1) and not original.read(1),
            "missing or surplus",
        )
    lines = []
    for (g, i, kind), c in sorted(sums.items()):
        (name, slot, variant), _ = deck[i]
        require(
            c["n"] == 572 and c["first"] + c["dead"] + c["unknown"] == 1716,
            "partial day",
        )
        lines.append(
            dict(
                grid=g,
                role=slot,
                identity=name,
                variant=variant,
                kit=kind,
                margin=minimum[g, i, kind],
                **c,
                rankEligible=False,
            )
        )
    changes = [
        dict(grid=g, identity=deck[ix][0][0], **stats)
        for (g, ix), stats in sorted(match.items())
    ]
    return {
        "inventory": stock,
        "admission": summarize_stock(initial),
        "road": lines,
        "armor": changes,
    }


def meta(out):
    return {
        "schema": "L13-kits-v1",
        "rankEligible": False,
        "opportunities": test.signature(),
        "gear": supply.sources(),
        "program": sha(Path(__file__).read_bytes()),
        "rulers": prior.measurement(),
        "prior": sha((prior.SOURCE / "evidence.json").read_bytes()),
        "tape": sha((out / TAPE).read_bytes()),
    }


def publish(src, pilot, wide, out):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "external",
    )
    out.mkdir()
    store(src, pilot, wide, out)
    h = meta(out)
    h["files"] = [
        save(out, k, t, compress=k in ("inventory", "road"))
        for k, t in inspect_tape(out).items()
    ]
    (out / "evidence.json").write_bytes(encode(h) + b"\n")


def verify(out=PUBLIC):
    h = json.loads((out / "evidence.json").read_bytes())
    labels = h.pop("files")
    require(
        h == meta(out)
        and {p.name for p in out.iterdir()}
        == {TAPE, "evidence.json", *(r[0] for r in labels)},
        "unreviewed results",
    )
    for (k, rows), (f, n, code) in zip(inspect_tape(out).items(), labels, strict=True):
        require(
            f.split(".")[0] == k
            and len(rows) == n
            and sha((out / f).read_bytes()) == code
            and [{q: str(v) for q, v in t.items()} for t in rows] == data(out / f),
            "recheck " + k,
        )
    return len(labels)


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 4:
        publish(*args)
    else:
        print(verify(*args))
