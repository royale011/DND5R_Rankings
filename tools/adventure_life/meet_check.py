"""Verify the same wagon, crew, acknowledged receipt and per-character watch shifts."""

import sys

from post_verify import (
    Counter,
    base,
    defaultdict,
    digest,
    encode,
    read,
    require,
    roll,
    rows,
    stamp,
    target,
)

H = 3600


def verify(raw, road, t, receipt, case):
    q = raw["key"]
    require(
        q == case["key"]
        and raw["parent"] == stamp(case)
        and raw["post"] == case["stop"]
        and not raw["eligible"],
        "wrong post exit",
    )
    early = receipt["actual"]
    require(
        raw["priorReceipt"] == (early["stamp"] if early else None)
        and t["mode"] == raw["mode"] == receipt["q"]["mode"],
        "wrong initial receipt",
    )
    prior = bool(early)
    require(prior == (raw["mode"] in ("split", "deliver")), "unpaid shipment")
    costs = Counter(starts=1, earlier=int(prior), signed=int(prior))
    costs[raw["status"]] += 1
    people = {z[0]: z for z in raw["before"]}
    after = {z[0]: z for z in raw["after"]}
    require(people.keys() == after.keys() and len(people) == 4, "wrong roster")
    if "final" in case:
        for c in case["final"]:
            v = people[c["id"]]
            require(
                v[1:6] == [c["hp"], c["dead"], c["hd"], c["slots"], c["ammo"]]
                and v[6] == c["gear"]
                and v[7] == c["lay"],
                "inherited a different survivor",
            )
    crew = [k for k in t["crew"] if not people[k][2]]
    completed = raw["status"] in (
        "returned-cargo",
        "whole-reunion",
        "survivor-reunion",
        "four-returned",
    )
    start = raw["start"]
    end = start
    by = defaultdict(list)
    for a, b, event, *fields in raw["steps"]:
        require(end == a <= b, "clock gap")
        end = b
        by[event].append([a, b, *fields])
    require(end == raw["at"], "end at wrong time")
    if not completed:
        require(
            not raw.get("wagon") and not by["signed"] and not by["reunion"],
            "fabricated outcome",
        )
        return costs
    require(
        case["stop"]
        in (
            "tending",
            "post-held",
            "out-of-sight",
            "survivors-out",
            "back-with-report",
        ),
        "still exposed",
    )
    if case["stop"] == "back-with-report":
        require(t["place"] == "threshold", "scout never arrived")
    a, b, ids, journey = by["junction"][0]
    require(
        crew == ids
        and journey == b - a == (5994 if case.get("enteredExit") else 6000)
        and raw["walked"] == t["mileage"] + journey <= 8 * H,
        "wrong return",
    )
    patients = {k for k in crew if people[k][1] == 0}
    for before, woke, who, started, hours, watcher in by["stable-recovery"]:
        require(
            who in patients
            and watcher in crew
            and people[watcher][1] > 0
            and hours == roll(road["seed"], 4, "1A-stable", who, started)
            and woke == started + hours * H
            and started <= start
            and woke <= a,
            "unconfirmed recovery",
        )
        patients.remove(who)
        costs["wakes"] += 1
    require(not patients, "left a stable ally")
    require(
        all(people[k][5:7] == after[k][5:7] for k in people),
        "ammunition reset or equipment transfer",
    )
    driver = t["driver"]
    if raw.get("camp"):
        starts = {w: (at, site) for _, at, w, site in by["began"]}
        finishes = {w: at for _, at, w, *_ in by["completed"]}
        require(
            set(starts) == set(finishes) == set(crew + ([driver] if driver else []))
            and len(starts) == len(by["completed"]) == len(by["began"]),
            "missing rest",
        )
        first = raw["camp"]["first"]
        next_slot = first
        require(first >= b and first >= 12 * H, "unsafe rest time")
        hours = Counter()
        for _, when, w, until in by["watch"]:
            require(
                w in crew and when == next_slot and until == when + 2 * H, "watch gap"
            )
            next_slot = until
            hours[w] += max(0, min(finishes[w], until) - max(when, starts[w][0]))
        require(
            first + raw["camp"]["night"] == next_slot == max(finishes[k] for k in crew),
            "uncovered camp",
        )
        for _, now, k, old, new, _ in by["completed"]:
            key, place = starts[k]
            require(
                now == finishes[k] == key + 8 * H
                and hours[k] <= 2 * H
                and old[1] > 0
                and not old[2]
                and old[0] == new[0] == k
                and new == after[k]
                and place == ("village" if k == driver else "junction"),
                "invalid night",
            )
        costs["night"] += 1
    if raw["status"] == "four-returned":
        require(
            not driver
            and t["mode"] in ("robbed", "deliver")
            and len(crew) == 4
            and "camp" in raw
            and "wagon" not in raw
            and end == next_slot,
            "invalid separate return",
        )
        return costs
    if driver:
        require(
            early["driver"] == driver
            and driver not in crew
            and "camp" in raw
            and starts[driver][0] >= early["finish"],
            "early meeting",
        )
        _, leaves, driver_id = by["driver-start"][0]
        require(
            driver_id == driver
            and raw["at"] == leaves + 4 * H
            and leaves == finishes[driver]
            and by["reunion"] == [[raw["at"], raw["at"], driver, crew]],
            "driver not here",
        )
        require(
            (raw["status"] == "whole-reunion") == (len(crew) == 3)
            and not raw.get("wagon"),
            "false full team",
        )
        costs["met"] += 1
    else:
        cart = raw["wagon"]
        require(
            not prior
            and not early
            and raw["mode"] in ("pursue", "regroup")
            and raw["status"] == "returned-cargo"
            and cart["team"] == crew
            and cart["driver"] in crew
            and any(x[1] == "tether" for x in t["memo"]),
            "no custody",
        )
        require(raw.get("camp") or raw["walked"] + 4 * H <= 8 * H, "extra march")
        depart = cart["depart"]
        arrival = cart["arrival"]
        finish = cart["finish"]
        require(
            by["untether"] == [[depart - 120, depart, crew]]
            and by["town"] == [[depart, arrival, crew]]
            and arrival == depart + 4 * H == cart["intake"]
            and by["signed"] == [[arrival, finish, cart["stamp"]]]
            and finish == arrival + 600 == end
            and (arrival + 7 * H) % (24 * H) + 600 <= 13 * H,
            "after closing",
        )
        require(
            cart["signatures"] == 1
            and cart["confirmed"]
            and cart["witness"] == "e4"
            and cart["goods"]["holder"] == cart["site"]["id"] == "supply-wagon"
            and cart["site"]["holder"] == "barthen"
            and cart["site"]["at"] == cart["goods"]["at"] == "village",
            "unsigned",
        )
        costs["signed"] += 1
    if raw["alert"] is not None:
        costs["reported"] += 1
        if not driver:
            costs["reportedLater"] += 1
    return costs


def run(label):
    totals = defaultdict(Counter)
    both = defaultdict(Counter)
    proofs = {}
    for mode, origin in (
        ("ranged", base),
        ("close", base / "history-first" / "near-travel"),
    ):
        checks = []
        for j in range(572):
            material = rows(target / label, mode, j)
            case = rows(target / "travel", mode, j)
            checks.append([j, digest(material)])
            road = rows(origin, "road-2", j)["rows"]
            trail = rows(origin, "to-entrance-3", j)
            ship = rows(origin, "intake-2", j)
            group = {}
            for r, t, prior, b, x in zip(
                road, trail, ship, case, material, strict=True
            ):
                try:
                    c = verify(x, r, t, prior, b)
                except Exception:
                    print(mode, x["key"], x["status"], flush=True)
                    raise
                coord = r["edition"], r["ruler"], r["role"]
                group[coord] = c
                for wave in ("all", 1 + j // 286):
                    totals[mode, *coord, wave].update(c)
            for (ed, grid, who), c in group.items():
                if who != "Cleric":
                    continue
                alt = group[ed, grid, "Ref"]
                for key in ("earlier", "returned-cargo", "signed", "whole-reunion"):
                    both[mode, ed, grid][key + "-" + str(c[key]) + str(alt[key])] += 1
        proofs[mode] = digest(checks)
        require(
            proofs[mode] == read(target / label / mode / "complete.json")["signature"],
            "changed inputs",
        )
    for k, c in totals.items():
        require(
            c["earlier"] + c["returned-cargo"] == c["signed"] <= c["starts"],
            "double counting",
        )
        if k[1:3] == ("XMM", "square") and k[-1] == "all":
            print(k, c)
    result = dict(
        eligible=False,
        receipts=proofs,
        source=digest(read(target / "travel-report.json")),
        groups=[[*k, v] for k, v in totals.items()],
        paired=[[*k, v] for k, v in both.items()],
    )
    print(digest(result))
    (target / (label + "-report.json")).write_bytes(encode(result))


if __name__ == "__main__":
    run(sys.argv[1])
