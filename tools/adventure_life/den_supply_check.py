"""Verify transfer, actual fuel, crew movement and alternative food balances."""

import gzip
import json
import re
from collections import Counter, defaultdict
from math import ceil

from strength.adventure.grid_policy import MODES, choose, consistent

from den_check import chapter, span
from west_care_check import kits, people
from west_check import digest, encode, home, packet, read, require, source, stamp


def verify(raw, entry, old, prior, event, *, offered=None):
    require(
        event["key"] == entry["key"] == old["key"] == prior["key"]
        and event["from"] == stamp(prior)
        and not event["eligible"],
        "unidentified exit",
    )
    c = Counter(starts=1)
    c[event["reason"]] += 1
    if event["reason"] == "earlier-stop":
        require(prior["reason"] != "can-continue", "lost active party")
        return c
    require(
        event["before"] == prior["after"]
        and event["at"] == prior["at"]
        and event["western"] == stamp(old)
        and event["sent"] == old["alarm"]
        and event["remaining"] == prior["lightLeft"]
        and event["light"] == entry["source"],
        "different arrival",
    )
    require(
        event["wing"]["spent"] == entry["spent"]
        and event["wing"]["watch"] == old["battle"]["watch"],
        "invented guard",
    )
    if event["reason"] == "guard-obstruction":
        return c
    c["watch"] += int(event["wing"]["watch"] > 0)
    c["activePool"] += int(event["wing"]["watch"] > 0 and event["wing"]["spent"] < 2)
    ch = chapter()
    room = ch["floor"] + ch["entry"]
    grid = raw["ruler"]
    key = prior["speaker"]
    start = prior["at"]
    require(
        event["query"] == [key, start, "directions"] and len(event["exits"]) == 4,
        "free directions",
    )
    roster = {w["id"]: w for w in prior["after"]}
    current = people(raw)
    t = start + 6
    for k, speed, leg, time in event["exits"]:
        path = leg["path"]
        consistent(
            path[0] == roster[k]["point"]
            and path[-1] == [6, 5, 0]
            and all(q in room for q in path),
            "off map",
        )
        n = phase = 0
        for a, b in zip(path, path[1:]):
            d = [abs(i - j) for i, j in zip(a, b, strict=True)]
            consistent(
                max(d) == 1 and (d[2] == 0 or a[0] == b[0] == 3),
                "walking through ledge",
            )
            n += span(a, b, grid, phase)
            phase += sum(d) > 1
        consistent(
            speed == current[k]["profile"]["speed"]
            and leg["paid"] == n
            and time == 6 * ceil(n / speed),
            "short travel",
        )
        t += time
    if event.get("take"):
        obj = event["take"]
        point = obj["from"]
        route = next(q[2]["path"] for q in event["exits"] if q[0] == obj["id"])
        require(
            entry["source"]["object"]
            and prior["ground"] == point
            and route[obj["i"]] == obj["step"]
            and span(point, obj["step"], grid) <= 5
            and obj["paid"] == 6,
            "remote recovery",
        )
        t += 6
        c["retrieved"] += 1
    require(t == event["afterTravel"], "missing assembly")
    if event["reason"] == "light-needed":
        return c
    leader = entry["source"]["keeper"] if not event.get("take") else event["take"]["id"]
    method = entry["source"]["name"]
    expire = entry["source"]["until"]
    light = event.get("replacement")
    c["newLight"] += int(bool(light))
    bag = {owner: Counter(dict(v)) for owner, v in event["stock"]}
    if light:
        method = light["method"]
        leader = light["id"]
        expire = light["until"]
        dry = set(event["wet"])
        owner = roster[leader]
        if method in ("Light", "Produce Flame", "Dancing Lights"):
            if method == "Light":
                require(
                    dict(owner["gear"]).get(light["carried"], 0) > 0
                    and not event["invoice"],
                    "missing article",
                )
                grant = light["grant"]
            else:
                (invoice,) = event["invoice"]
                require(
                    invoice[:6]
                    == [t + entry["arrival"], leader, leader, method, "cantrip", None]
                    and invoice[6] == invoice[7],
                    "free illumination",
                )
                grant = invoice[8]
            by, identity, choice = json.loads(grant)
            require(
                by == leader
                and identity == current[leader]["sourceId"]
                and json.loads(choice)[-1] == method
                and "cantrip" in current[leader]["rules"][choice]["families"],
                "borrowed cantrip",
            )
            t += 6
        else:
            supply, pre, post = light["fuel"]
            donor = light.get("help", {}).get("donor", leader)
            bundle = light.get("help", {}).get("pack", light["carried"])
            text = (
                "Tinderbox"
                if bundle == "Torch"
                and dict(roster[donor]["gear"]).get("Torch") == 10
                and dict(roster[donor]["gear"]).get("Tinderbox")
                and supply == "Torch"
                else kits()[bundle]
            )
            n = (
                int(re.search(r"(\d+) flasks of \{@item Oil", text)[1])
                if supply == "Oil"
                else 10
            )
            require(
                dict(owner["gear"]).get(light["carried"], 0) > 0
                and dict(roster[donor]["gear"]).get(bundle, 0) > 0
                and donor not in dry
                and "Tinderbox" in text
                and pre == post + 1 == n - bag[donor][supply]
                and post >= 0
                and (supply == "Oil") == (method != "Torch"),
                "unconfirmed fuel",
            )
            bag[donor][supply] += 1
            t += 18 if "help" in light else 6 if method == "Torch" else 12
        require(
            t == light["from"]
            and expire
            == t
            + {
                "Light": 3600,
                "Torch": 3600,
                "Produce Flame": 600,
                "Dancing Lights": 60,
                "Lamp": 21600,
                "Hooded Lantern": 21600,
            }[method],
            "unpaid light",
        )
    if event.get("handover"):
        who, to, when, paid = event["handover"]
        require(
            who == leader and t == when and paid == 6 and to in roster and to != who,
            "handover",
        )
        t += 6
        leader = to
    if event["reason"] != "provisioned":
        require(
            event["reason"] in ("expired", "observation")
            and (t >= expire or t >= 259200),
            "missing traveler",
        )
        return c
    t += 6
    require(
        event["form"] == 6
        and event["now"] == t < min(259200, expire)
        and event["depart"]
        == dict(
            keeper=leader,
            name=method,
            until=expire,
            object=method in ("Lamp", "Torch", "Hooded Lantern"),
        ),
        "wrong clock",
    )
    c[method] += 1
    require(
        {k: Counter(dict(v)) for k, v in event["inventory"]} == bag, "changed stock"
    )
    require(len(event["line"]) == len(set(event["line"])) == 4, "four unique seats")
    for w in event["after"]:
        k = w["id"]
        require(
            all(
                w[f] == roster[k][f]
                for f in ("gear", "slots", "hp", "wind", "hd", "lay", "ammo", "rages")
            )
            and w["point"] == ch["entry"][event["line"].index(k)],
            "unpaid rest or relabel",
        )
    meal = event["food"]
    carried = []
    for k, v in roster.items():
        for name, amount in v["gear"]:
            if amount and name in kits():
                n = re.search(r"(\d+) days of \{@item Rations", kits()[name])
                if n:
                    carried.append([k, name, int(n[1])])
    require(
        meal.get("offered", []) == ([[offered, 1]] if offered is not None else []),
        "missing food payment",
    )
    total = sum(q[2] for q in carried) - int(offered is not None)
    require(
        sorted(carried) == sorted(meal["held"])
        and total == meal["total"]
        and len(meal["previous"]) == 4,
        "invented rations",
    )
    for elapsed, v in enumerate(meal["previous"], 2):
        days = ceil((t + raw["arrival"]) / 86400)
        keep = 4 * (days + elapsed)
        extra = max(0, total - keep)
        require(
            v
            == dict(
                daysBefore=elapsed,
                throughToday=days,
                kept=keep,
                left=extra,
                one=extra >= 1,
                three=extra >= 3,
            ),
            "food reserve",
        )
        c["three-" + str(elapsed)] += int(extra >= 3)
        c["one-" + str(elapsed)] += int(extra >= 1)
        c["notProved-" + str(elapsed)] += int(total < keep)
    return c


def run():
    totals = defaultdict(Counter)
    checks = {}
    conflict = {}
    history = read(home / "den-terms.json")
    for side, scope in [
        ("ranged", source),
        ("close", source / "history-first/near-travel"),
    ]:
        marks = defaultdict(list)
        for j in range(572):
            raw = json.loads(
                gzip.decompress((scope / "road-2" / f"{j}.gz").read_bytes())
            )["rows"]
            packs = {
                label: packet(home, label, side, j)
                for label in (
                    "den-ready",
                    "torches-rested",
                    "terms-after",
                    "terms-early",
                    "leave-den",
                    "leave-negotiation",
                )
            }
            for name, z in packs.items():
                require(len(z) == 8, "incomplete party")
                marks[name].append([j, digest(z)])
            matrix = {mode: {} for mode in MODES}
            for i, r in enumerate(raw):
                matrix[r["ruler"]][r["edition"], r["role"]] = i

            def audit(rule, key, i, j=j, raw=raw, packs=packs, side=side):
                for before, after in [
                    ("terms-after", "leave-den"),
                    ("terms-early", "leave-negotiation"),
                ]:
                    try:
                        v = verify(
                            raw[i],
                            packs["den-ready"][i],
                            packs["torches-rested"][i],
                            packs[before][i],
                            packs[after][i],
                        )
                    except Exception:
                        print(side, j, i, after, flush=True)
                        raise
                    for wave in ("all", 1 + j // 286):
                        totals[side, rule, *key, after, wave].update(v)

            output = choose(matrix, audit)
            if output["quarantined"]:
                conflict[side + str(j)] = output["quarantined"]
        for k, v in marks.items():
            t = side + "-" + k
            checks[t] = digest(v)
            f = read(home / k / side / "ready.json")
            require(
                f["proof"] == checks[t]
                and not f["eligible"]
                and f["variant"] == side
                and f["first"] == 0
                and f["last"] == 572,
                "wrong receipt",
            )
            if k.startswith("terms-"):
                require(history["observed"][t] == checks[t], "different earlier result")
    for k, c in totals.items():
        if k[1:3] == ("square", "XMM") and k[-1] == "all":
            print(k, c)
    out = dict(
        eligible=False,
        prior=digest(history),
        observed=checks,
        quarantined=conflict,
        primary="alternating" if conflict else "square",
        summary=[[*k, c] for k, c in totals.items()],
    )
    (home / "route-inventory.json").write_bytes(encode(out))
    print(digest(out))


if __name__ == "__main__":
    run()
