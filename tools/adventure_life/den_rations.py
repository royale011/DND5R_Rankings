"""Conditional rations budget at departure. No meal is restored by viewing a route."""

import re
from collections import Counter, defaultdict
from functools import cache

from strength.adventure.burden_sheets import kit
from strength.adventure.chain_catalog import read as source_row
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode

from west_care_check import kits
from west_check import home, packet, read, source


@cache
def market():
    (r,) = [
        v
        for v in source_row("items.json", "/item")
        if v.get("source") == "XPHB" and v["name"] == "Rations"
    ]
    require((r["value"], r["weight"]) == (50, 2), "new market price")
    return r


def purchase(base, days):
    require(type(days) is int and days in (0, 6, 8, 10), "different target")
    r = market()
    owned = 0
    packages = []
    for name, n, _ in base["items"]:
        if name not in kits():
            continue
        match = re.search(r"(\d+) days of \{@item Rations", kits()[name])
        packages.append(name)
        if match:
            owned += int(match[1]) * n
    require(
        len(packages) == 1
        and sum(t[2] for t in base["items"]) + base["coins"] * 2 == base["load100"],
        "unknown baseline or cash",
    )
    ask = max(0, days - owned)
    money = base["coins"] * 100
    n = 0
    load = base["load100"]
    left = money
    # Pay at the departure town. A half GP of change is five silver pieces.
    # No future wages, stolen goods, or NPC loans.
    for qty in range(ask, 0, -1):
        price = qty * r["value"]
        if price > money:
            continue
        gold, silver = divmod(money - price, 100)
        paid = (
            sum(t[2] for t in base["items"])
            + qty * r["weight"] * 100
            + 2 * (gold + silver // 10)
        )
        if paid <= base["normal100"]:
            n, load, left = qty, paid, money - price
            break
    return dict(
        kit=packages[0],
        owned=owned,
        bought=n,
        paid=money - left,
        before=money,
        cash=left,
        load100=load,
        margin100=base["normal100"] - load,
        fulfilled=n == ask,
    )


def stock(opening, prices):
    total = 0
    available = 0
    remaining = []
    for w in opening["after"]:
        price = prices[w["job"]]
        still = dict(w["gear"]).get(price["kit"], 0)
        require(still in (0, 1), "duplicated pack")
        total += still * (price["owned"] + price["bought"])
        available += price["bought"] * still
        remaining.append((w["id"], still, price["cash"] * still))
    total -= sum(n for _, n in opening["food"].get("offered", []))
    require(total - available == opening["food"]["total"], "recovered other stock")
    return total, remaining


def inventory(journeys, purchases):
    records = defaultdict(Counter)
    for stage, costs in purchases.items():
        for x in journeys:
            if x["reason"] != "provisioned":
                continue
            total, coins = stock(x, costs)
            require(len(coins) == 4, "lost owner")
            for row in x["food"]["previous"]:
                n = row["daysBefore"]
                days = n + row["throughToday"]
                key = stage, n
                r = records[key]
                r["present"] += 1
                reserve = 4 * days
                available = max(0, total - reserve)
                r["unproved"] += int(total < reserve)
                r["one"] += int(available >= 1)
                r["three"] += int(available >= 3)
                r["oneEachAndTomorrow"] += int(available >= 7)
                if not stage:
                    require(available == row["left"], "shifted first visit")
    return records


def certify():
    previous = read(home / "route-inventory.json")
    require(
        not previous["eligible"]
        and previous["primary"] == "square"
        and not previous["quarantined"],
        "unknown inventory",
    )
    base = source / "level-one"
    compiled = read(base / (base / "address").read_text() / "adventure/supplies.json")[
        "kits"
    ]
    require(len(compiled) == 14, "classes")
    for name, k in compiled.items():
        require(kit(name, 1) == k, "starting equipment drift")
    prepared = {
        n: {name: purchase(v, n) for name, v in compiled.items()} for n in (0, 6, 8, 10)
    }
    # The earlier carrying tests only inspect a possible extra cutter. A new
    # purchase can only be applied to those branches after this bound passes.
    blades = [
        x["weight"]
        for x in source_row("items-base.json", "/baseitem")
        if x.get("source") == "XPHB"
        and x["name"] in ("Scimitar", "Sickle", "Handaxe", "Greataxe", "Longsword")
    ]
    require(len(blades) == 5 and max(blades) == 7, "changed earlier load")
    require(
        min(q["margin100"] for m in prepared.values() for q in m.values())
        >= 100 * max(blades),
        "earlier encumbrance may change",
    )
    rows = []
    for side in ("ranged", "close"):
        for k in ("leave-den", "leave-negotiation"):
            raw = [packet(home, k, side, j) for j in range(572)]
            require(
                previous["observed"][side + "-" + k]
                == digest([[j, digest(r)] for j, r in enumerate(raw)]),
                "stale route",
            )
            for idx in range(8):
                group = [r[idx] for r in raw]
                _, _, _, role, rule, edition, _ = group[0]["key"]
                require(
                    all(g["key"][3:6] == [role, rule, edition] for g in group),
                    "different member",
                )
                matrix = inventory(group, prepared)
                for (n, before), v in matrix.items():
                    rows.append([side, k, rule, edition, role, n, before, v])
                    if (
                        rule == "square"
                        and side == "ranged"
                        and k == "leave-den"
                        and edition == "XMM"
                        and n in (0, 8)
                        and before in (2, 5)
                    ):
                        print(role, n, before, v)
    out = dict(
        eligible=False,
        tradeOnly=True,
        prior=digest(previous),
        price=digest(market()),
        offers=prepared,
        results=rows,
    )
    (home / "provisions.json").write_bytes(encode(out))
    print(len(rows), digest(out))


if __name__ == "__main__":
    certify()
