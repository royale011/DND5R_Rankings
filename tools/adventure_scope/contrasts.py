"""Separately evaluated pressure tests. A refusal to spend an option is itself a decision."""

import sys
from collections import Counter, defaultdict
from math import ceil
from pathlib import Path

import observations as obs
import play
import reconcile

from strength.adventure.chain_catalog import require
from strength.adventure.grid_policy import choose, consistent
from strength.adventure.validation import encode
from strength.storage import ROOT


def validate_fire(mode, key, z):
    cast = z[0]
    if not cast:
        return
    c = cast[0]
    area = c["area"]
    point = area["centre"]
    origin = c["observed"]["origin"]
    x, y = sorted(ceil(abs(a - b) / 5) * 5 for a, b in zip(origin, point, strict=True))
    price = y + (x // 10 * 5 if mode == "alternating" else 0)
    consistent(
        area["point"] == point and area["cost"] == price <= 150, "invalid fire range"
    )

    def touch(target):
        a, b = (
            max(0, abs(r - s) - (target["width"] - 5) / 2)
            for r, s in zip(target["xy"], point, strict=True)
        )
        return a * a + b * b + 6.25 <= 400

    seen = c["observed"]
    consistent(
        not any(map(touch, seen["allies"] + seen["tents"])), "unsafe observable aim"
    )
    consistent(
        sorted(p["id"] for p in seen["foes"] if touch(p)) == area["expected"],
        "different targets",
    )
    consistent(
        all(p["team"] == "raiders" and touch(p) for p in c["snapshot"]),
        "actual occupants",
    )
    require(
        sum(p["kind"] in ("Orog", "Orc") and touch(p) for p in seen["foes"]) >= 2,
        "wrong cue",
    )
    require(
        sorted(a["id"] for a in c["rolls"]) == sorted(t["id"] for t in c["snapshot"]),
        "missing save",
    )


def check_cast(z, card, extra):
    logs = z["spells"]["events"]
    offers = [e for e in logs if e["action"] == "offer"]
    casts = [e for e in logs if e["action"] == "cast"]
    actor = "cleric" if card[1] in (1, 3) else "warlock"
    require(
        len(casts) <= 1 and all(e["actor"] == actor for e in offers),
        "different caster or new spell",
    )
    actual = [(t, q) for t, _, paid in z["paid"] for q in paid if q[1] == "Fireball"]
    require(len(casts) == len(actual), "unpaid area")
    if actor == "warlock" and not extra:
        require(not any(o["ok"] for o in offers) and not actual, "unfunded materials")
    for shot in casts:
        require(
            shot["who"] == actor
            and shot["name"] == "Fireball"
            and shot["seat"] == (1 if actor == "cleric" else 2)
            and any(
                e["ok"] and e["at"] == shot["at"] and e["available"] == shot["prior"][2]
                for e in offers
            )
            and actual == [(shot["at"], [actor, "Fireball", 3])]
            and len(shot["dice"]) == 8
            and all(1 <= n <= 6 for n in shot["dice"])
            and shot["prior"][2] > 0
            and shot["after"] == [n - int(i == 2) for i, n in enumerate(shot["prior"])],
            "spell or slot drift",
        )
        hits = [e for e in logs if e["action"] == "fire"]
        require(
            len(hits) == len(shot["rolls"])
            and all(
                hit["id"] == saving["id"]
                and hit["raw"] == sum(shot["dice"]) // (2 if saving["passed"] else 1)
                for saving, hit in zip(shot["rolls"], hits, strict=True)
            ),
            "unverified damage",
        )
    return casts, [
        len(offers),
        sum(o["ok"] for o in offers),
        len(casts),
        sum(e["amount"] for e in logs if e["action"] == "fire"),
    ]


def collect(cache, root):
    folder = root / "controls"
    req = play.read(cache / "catalog.json")
    branches = defaultdict(dict)
    out = {}
    for k in ("fire", "pouch", "independent", "parent", "orders", "fixed"):
        sea = k in ("parent", "orders", "fixed")
        name = "3A" if sea else "2A"
        policy = k if sea else "spend" if k == "independent" else "brief"
        snapshots = []
        for path in sorted((folder / k).glob("*.gz")):
            a, h = path.stem.split("-")
            i = int(a)
            c = tuple(map(int, h))
            z = play.data(path)
            r = obs.measure(z, i, c, name, policy, req)
            if k in ("fire", "pouch"):
                shots, info = check_cast(z["value"]["record"], c, k == "pouch")
                mode = req[i]["request"]["mode"]
                branches[mode][k, i % 48, c] = (shots, info)
                r.append(info)
            elif sea:
                decision = z["value"]["journal"]["tests"][0]
                require(
                    decision[0] == "cover-two-roads"
                    and decision[2]["knows"]
                    and decision[3][k] == r[6][0],
                    "unjustified decision",
                )
            snapshots.append(r)
        out[k] = sorted(snapshots)
        print(k, len(snapshots), flush=True)
    grid = choose(branches, validate_fire)
    require(not grid["quarantined"], "quarantine and replay under validated ruler")
    return out


def analyze(out, banks):
    look = {k: {(r[0], tuple(r[1])): r for r in rows} for k, rows in out.items()}
    require(
        all(len(values) == len(out[k]) for k, values in look.items()),
        "duplicate contrasts",
    )
    grid = lambda i: "square" if i % 96 >= 48 else "alternating"
    expected = {((i), (0, 0 if i < 96 else 2, 0, 0)) for i in range(192)}
    changed = {k for k, r in banks["2A"].items() if r[6][1]}
    require(set(look["independent"]) == expected | changed, "missing causal contrast")
    independent = []
    for tag, condition in [("cleric", False), ("replacement", True)]:
        for mode in ("square", "alternating"):
            q = Counter()
            for key in sorted(changed):
                i, _card = key
                if (i < 96) != condition or grid(i) != mode:
                    continue
                left = look["independent"][key]
                right = banks["2A"][key]
                require(not left[6][1] and right[6][1], "no change of spell")
                q.update(
                    positions=1,
                    missiles=right[6][5] - left[6][5],
                    defenses=right[6][6] - left[6][6],
                    noPayment=int(not condition and not left[6][3] and not right[6][3]),
                    noOrder=int(not left[6][4] and not right[6][4]),
                    delivery=int(
                        left[5][:4] != right[5][:4] or left[5][7:9] != right[5][7:9]
                    ),
                    deaths=right[5][6] - left[5][6],
                )
            independent.append(
                dict(
                    party=tag,
                    ruler=mode,
                    **{
                        k: q[k]
                        for k in (
                            "positions",
                            "missiles",
                            "defenses",
                            "noPayment",
                            "noOrder",
                            "delivery",
                            "deaths",
                        )
                    },
                    rankEligible=False,
                )
            )
    compare = []
    for mode in ("square", "alternating"):
        for label, k, cards in [
            ("cleric", "fire", [(0, 1, 0, 0), (0, 3, 0, 0)]),
            ("noPouch", "fire", [(0, 0, 1, 0), (0, 2, 1, 0)]),
            ("pouch", "pouch", [(0, 0, 1, 0), (0, 2, 1, 0)]),
        ]:
            q = Counter()
            for i in range(96, 192):
                if grid(i) != mode:
                    continue
                for c in cards:
                    old = banks["2A"][i, c]
                    new = look[k][i, c]
                    stats = new[-1]
                    require(
                        0 <= stats[2] <= 1 and stats[2] <= stats[1] <= stats[0],
                        "unsupported spell",
                    )
                    q.update(
                        n=1,
                        offer=int(stats[0] > 0),
                        legal=int(stats[1] > 0),
                        cast=stats[2],
                        damage=stats[3],
                        deliveries=int(
                            new[5][:4] != old[5][:4] or new[5][7:9] != old[5][7:9]
                        ),
                        deaths=new[5][6] - old[5][6],
                        low=new[5][0] - old[5][0],
                        high=new[5][1] - old[5][1],
                    )
                    if label == "noPouch":
                        require(
                            not stats[2] and old[5:7] == new[5:7], "free components"
                        )
            compare.append(dict(team=label, ruler=mode, **q, rankEligible=False))
    require(len(out["pouch"]) == 192 and len(out["fire"]) == 384, "missing alternate")
    roads = []
    previous = reconcile.unpack(ROOT / "docs/work-notes/options-20261228/cases.json.xz")
    signed = {(r[0], r[2]): r for r in previous["road"] if r[1] == "reach"}
    require(
        all(len(out[m]) == 32 for m in ("parent", "orders", "fixed")),
        "wrong deployment groups",
    )
    for i in (*range(500, 516), *range(556, 572)):
        four = {}
        for m in ("parent", "orders", "fixed", "team"):
            r = four[m] = (banks["3A"] if m == "team" else look[m])[i, (0, 0, 0, 0)]
            prior = signed[i, m]
            require(
                r[5] == prior[7] and r[6][1:4] == prior[8], "different previous episode"
            )
        if i < 556:
            continue
        a, b, c, d = (four[m] for m in ("parent", "orders", "fixed", "team"))
        require(
            a[6][0] == c[6][0] == "rotate" and b[6][0] == d[6][0] == "posts",
            "wrong positions",
        )
        roads.append(
            {
                "slot": i,
                "untouched": not (c[6][1] or d[6][1]),
                "initialLow": c[5][3],
                "initialHigh": c[5][4],
                "assignedLow": d[5][3],
                "assignedHigh": d[5][4],
                "deadInitially": c[5][2],
                "deadAssigned": d[5][2],
                "matchedParent": c[5] == a[5],
                "matchedOrders": d[5] == b[5],
                "rankEligible": False,
            }
        )
    return independent, compare, roads


if __name__ == "__main__":
    cache, root = map(Path, sys.argv[1:])
    out = collect(cache, root)
    (root / "contrasts.xz").write_bytes(__import__("lzma").compress(encode(out)))
    print("complete")
