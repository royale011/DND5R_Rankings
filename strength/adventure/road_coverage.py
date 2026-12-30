"""Check who is represented by the same on-road evidence. No equivalence between classes is implied."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

from strength.adventure import opening_review as read
from strength.adventure import roles_loadout as load
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

K = read.probe.forge.kits
PUBLIC = ROOT / "docs/work-notes/road-coverage-20261225"
RESERVES = (0, 100, 500, 1000)


@lru_cache(32768)
def reserve(bags):
    base = K.provision(bags)
    assignment = base.owners()
    require(assignment is not None, "no issued distribution")
    remaining = list(base.headroom)
    for p, weight in zip(assignment, K.climb.LUGGAGE, strict=True):
        remaining[p] -= weight
    marked = [i for i, b in enumerate(bags) if b.unknown]
    minimum = min((remaining[i] for i in marked), default=None)
    impossible = changed = 0
    # Reserve the TOTAL unprinted weight of each owner's items, not one
    # allowance per item. The object stays with its owner. Only provisions move.
    for j, extra in enumerate(RESERVES):
        if minimum is None or minimum >= extra:
            continue
        changed |= 1 << j
        cap = tuple(
            z - (extra if i in marked else 0) for i, z in enumerate(base.headroom)
        )
        if min(cap) < 0 or base._replace(headroom=cap).owners() is None:
            impossible |= 1 << j
    return minimum, changed, impossible


def loan(bags, actor, reserve_mass):
    """Try every single bearer of the existing Tinker's Tools. Keep all other kit on its owner."""
    require(
        len(bags) == 4
        and actor in range(4)
        and reserve_mass in RESERVES[1:]
        and bags[actor].name == "Artificer"
        and bags[actor].unknown,
        "unverified loan",
    )
    team = K.provision(bags)
    weight = K.gear.item("Tinker's Tools")["hundredths"]
    require(weight == 1000, "changed tool weight")
    required = tuple(
        w - reserve_mass * int(bool(p.unknown))
        for w, p in zip(team.headroom, bags, strict=True)
    )
    for bearer in (
        actor,
        *sorted(
            (p for p in range(4) if p != actor), key=required.__getitem__, reverse=True
        ),
    ):
        left = tuple(
            x + weight * int(i == actor) - weight * int(i == bearer)
            for i, x in enumerate(required)
        )
        require(sum(left) == sum(required), "lost tools")
        if min(left) < 0:
            continue
        distribution = team._replace(headroom=left).owners()
        if not distribution:
            continue
        slack = list(left)
        for who, weight_used in zip(distribution, K.climb.LUGGAGE, strict=True):
            slack[who] -= weight_used
        require(
            min(slack) >= 0 and sum(slack) == sum(required) - sum(K.climb.LUGGAGE),
            "overburden",
        )
        return bearer, distribution, slack
    return None


def tools(deck, crews):
    found = [h for k, h in deck if k[0] == read.supply.ARMORER]
    require(len(found) == 1 and len(found[0]) == 24, "wrong options")
    hands = found[0]
    suit = read.supply.gear.kit("Artificer", 13)
    require(
        any(n == "Tinker's Tools" and q == 1 for n, q, _ in suit["items"]), "not owned"
    )
    item = read.supply.forge.kits.gear.read("class/class-artificer.json")
    require(
        item["subclassFeature"][7]["name"] == "Arcane Armor"
        and "Spellcasting Focus" in str(item["subclassFeature"][7])
        and "Tinker's Tools" in str(item["classFeature"][2]),
        "need focus",
    )
    for seed, slot, bags in crews:
        actual = read.probe.choice(hands, seed, slot)
        for j, (_, _, bag) in enumerate(hands):
            group = tuple(read.pack(p) if p else bag for p in bags)
            for extra in RESERVES[1:]:
                allocation = loan(group, slot, extra)
                require(allocation is not None, "retain unknown packing")
                carrier, goods, left = allocation
                yield {
                    "seed": seed,
                    "slot": slot,
                    "hand": j,
                    "drawn": int(j == actual),
                    "reserve": extra,
                    "bearer": carrier,
                    "loaned": int(carrier != slot),
                    "luggage": "".join(map(str, goods)),
                    "margin": " ".join(map(str, left)),
                    "rankEligible": False,
                }


def group(evidence):
    # Independent keys across the two 286-crew batches, not 572 new campaigns.
    totals = defaultdict(Counter)
    same = defaultdict(Counter)
    with lzma.open(evidence / read.TAPE) as file:
        stock, cards, crews, _ = json.loads(next(file))
        deck, _ = read.unpack(stock, cards, crews)
        parent = {k[0]: i for i, (k, _) in enumerate(deck) if k[1] == "base"}
        require(len(parent) == 13, "missing chassis")
        for j, case in enumerate(read.probe.draws()):
            seed, rows, *_ = json.loads(next(file))
            crew_seed, slot, bags = crews[j]
            require(
                seed == crew_seed == case[0] and slot == case[1].index(0),
                "wrong opening",
            )
            original = [read.pack(b) if b else None for b in bags]
            seen = {}
            for row, spec in zip(rows, read.test.conditions(j, deck), strict=True):
                ticket, margins, body = row
                require(ticket == list(spec), "different seat")
                if spec[-1] != "base":
                    continue
                index, h = spec[1:3]
                _k, options = deck[index]
                team = original.copy()
                team[slot] = options[h][-1]
                m, c, d = reserve(tuple(team))
                require(
                    (m is None) == (margins[2] == 0) and (m is None or m >= margins[0]),
                    "owner mismatch",
                )
                t = totals[index]
                t.update(n=1, marked=int(m is not None))
                if m is not None:
                    t["slack"] = min(t.get("slack", m), m)
                for b, extra in enumerate(RESERVES[1:], 1):
                    t["change" + str(extra)] += int(c >> b & 1)
                    t["absent" + str(extra)] += int(d >> b & 1)
                seen[index] = body
            require(set(seen) == set(range(len(deck))), "unpaired seat")
            for i, body in seen.items():
                name, role, _ = deck[i][0]
                if role != "subclass":
                    continue
                other = seen[parent[name.split("/")[0]]]
                for g, (entry, v) in enumerate(zip(body, other, strict=True)):
                    # live (AC, speed, payment), end status, clocks, rescue.
                    effect = entry[3] - v[3]
                    for batch in ("all", "ab"[j // 286]):
                        same[i, read.GRIDS[g], batch].update(
                            n=1,
                            live=int(entry[0] != v[0]),
                            facts=int(entry[1:] != v[1:]),
                            witness=int(entry[1][0] != v[1][0]),
                            more=max(effect, 0),
                            less=max(-effect, 0),
                            different=int(effect != 0),
                        )
    cases = []
    for (index, g, batch), t in sorted(same.items()):
        name = deck[index][0][0]
        require(
            t["n"] == (572 if batch == "all" else 286)
            and t["different"] <= t["witness"] <= t["facts"] <= t["n"],
            "inconsistent witness",
        )
        cases.append(
            dict(
                identity=name,
                grid=g,
                batch=batch,
                mechanics=load.SUBS.get(name, ""),
                **t,
                rankEligible=False,
            )
        )
    receipts = []
    for i, t in sorted(totals.items()):
        key = deck[i][0]
        require(
            t["n"] == 572
            and 0 < t["marked"] <= 572
            and all(
                0 <= t["absent" + str(z)] <= t["change" + str(z)] <= t["marked"]
                for z in RESERVES[1:]
            ),
            "unverified inventory",
        )
        receipts.append(
            dict(identity=key[0], role=key[1], variant=key[2], **t, rankEligible=False)
        )
    return {"paired": cases, "reserves": receipts, "tools": list(tools(deck, crews))}


def meta():
    raw = read.PUBLIC
    tag = json.loads((raw / "evidence.json").read_bytes())
    require(
        tag["tape"] == sha((raw / read.TAPE).read_bytes())
        and tag["opportunities"] == read.test.signature(),
        "changed road",
    )
    return {
        "schema": "road-coincidences-v1",
        "rankEligible": False,
        "archive": digest(tag),
        "hooks": digest(load.SUBS),
        "supply": sha(Path(K.__file__).read_bytes()),
        "program": sha(Path(__file__).read_bytes()),
    }


def report(out=PUBLIC, write=False):
    expected = meta()
    if write:
        require(
            not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
            "new external output",
        )
        out.mkdir()
        expected["files"] = [
            save(out, k, v, compress=True) for k, v in group(read.PUBLIC).items()
        ]
        (out / "evidence.json").write_bytes(encode(expected) + b"\n")
        return
    summary = json.loads((out / "evidence.json").read_bytes())
    labels = summary.pop("files")
    require(summary == expected, "check coverage evidence")
    for (k, rows), (f, n, pin) in zip(group(read.PUBLIC).items(), labels, strict=True):
        require(
            f.split(".")[0] == k
            and len(rows) == n
            and pin == sha((out / f).read_bytes())
            and data(out / f) == [{a: str(v) for a, v in row.items()} for row in rows],
            "mismatch " + k,
        )
    return sum(p[1] for p in labels)


if __name__ == "__main__":
    print(
        report(Path(sys.argv[1]), len(sys.argv) > 2) if len(sys.argv) > 1 else report()
    )
