"""Reconstruct the actual traversed gallery, not a distance through rock."""

from functools import lru_cache
from itertools import pairwise, product

from . import bearing_defense as posts
from . import dens_grid as board
from . import grid_policy as grid
from . import lookout_clock as watch
from .field_profiles import require
from .grasp_audit import dice


def cost(m, path):
    lengths = [
        sorted((abs(x - y) // 5 for x, y in zip(a, b, strict=True)), reverse=True)
        for a, b in pairwise(path)
    ]
    return 5 * (
        sum(d[0] for d in lengths)
        + (sum(d[1] for d in lengths) // 2 if m == "alternating" else 0)
    )


@lru_cache(maxsize=256)
def coverage(m, i, z):
    grid.consistent(2 <= i <= 45 and z in (5, 10), "off-route speaker")
    vertical = [[*board.TRACK[i][:2], v] for v in range(z, 0, -5)]

    def along(j):
        return vertical + board.TRACK[i : j + 1]

    paths = []
    home = cost(m, along(board.COVE))
    for name, (points, _) in posts.PROFILES.items():
        for k, pt in enumerate(points):
            if name.startswith("vault-"):
                leg = watch.distances(m, tuple(pt))[0]
                total = cost(m, along(board.WEST) + leg[:-1][::-1])
            else:
                total = min(
                    cost(m, [*along(j), pt])
                    for j in range(80, 102)
                    if posts.lane(pt, board.TRACK[j])
                )
            paths.append([name + "/" + str(k), total])
    return home, paths


def sound(m, seed, i, when, up):
    z = 10 if up and 18 <= i <= 35 else 5
    home, paths = coverage(m, i, z)
    ds = [dice(seed, "tabletop/deep-call", k, 6) for k in (1, 2)]
    return {
        "at": when,
        "i": i,
        "source": [*board.TRACK[i][:2], z],
        "ds": ds,
        "range": 50 * sum(ds),
        "home": home,
        "guards": paths,
    }


def heard(cry, who):
    return bool(
        cry
        and (cry["home"] if who == "home" else dict(cry["guards"])[who]) <= cry["range"]
    )


def chances(m, idx, z):
    home, paths = coverage(m, idx, z)
    threshold = min(d for name, d in paths if name.startswith("vault-"))
    cave = min(
        d for name, d in paths if name.startswith("cave-") and "crocodile" not in name
    )
    ranges = [(a + b) * 50 for a, b in product(range(1, 7), repeat=2)]
    return {
        "grid": m,
        "square": idx,
        "height": z,
        "home": home,
        "B6": threshold,
        "B2": cave,
        "toShore": sum(s >= home for s in ranges),
        "toVault": sum(s >= threshold for s in ranges),
        "toB2": sum(s >= cave for s in ranges),
        "vaultOnlyVsShore": sum(home > s >= threshold for s in ranges),
        "n": len(ranges),
    }


def responder(m, j, r):
    flight = r["route"]
    f = flight["contact"]
    relay = flight["deep"]["call"]
    w = j[-1]["world"]["situation"]["signal"]
    slot = w["responder"]
    available = next(x for x in r["released"] if x["id"] == slot)
    when = flight["join"]["at"]
    sent = heard(relay, "home")
    obs = [{"kind": "battle", "at": when, "public": True}]
    if sent:
        obs.append({"kind": "request", "at": relay["at"], "public": False})
    info = f["news"]
    require(
        info["observations"] == obs and f["at"] == when and not info["events"],
        "remote coordinates or early alarm",
    )
    limit = flight["told"]["at"] - 6 + 300
    start = min(
        [limit] + [q["at"] + 6 for q in obs if not q["public"] or w["style"] == "open"]
    )
    aid = f["aid"]
    payer = available["slots"][:]
    saw = False
    for order in info["orders"]:
        t = order["at"]
        require(
            start <= t
            and order["canGo"]
            and order["start"] == start
            and all(q["at"] <= t for q in obs[: order["knowledge"]]),
            "premature decision",
        )
    jumps = [e for e in aid["bark"] if e["op"] == "jump"]
    require(len(jumps) <= 1, "unearned departure")
    costs = [x for x in flight["spells"] if x[2] > when]
    require(len(costs) == len(jumps), "lost payment on first leg")
    if jumps:
        a = jumps[0]
        require(
            a["passengers"] == [slot]
            and a["to"] == 111
            and a["from"] == board.COVE
            and available["role"] == "Bard"
            and a["at"] >= start
            and "Dimension Door" in available["prepared"]
            and payer[3] >= 2
            and info["orders"][0]["jump"],
            "unfunded help",
        )
        grid.consistent(
            board.span(m, board.TRACK[-1], board.TRACK[111]) <= 500,
            "unreachable appointment",
        )
        before = payer[:]
        payer[3] -= 1
        require(
            costs == [[a["id"], slot, a["at"], True, before, payer]],
            "first rescue not paid",
        )
    for a in aid["bark"]:
        require(a["at"] >= start, "contact before information")
        if a["op"] == "moving":
            from .signal_audit import can_see

            grid.consistent(can_see(a["from"], a["found"]), "blind rendezvous")
            saw = True
        if a["op"] == "step":
            require(
                a["who"] == slot
                and min(a["from"], a["to"]) >= 111
                and (a["to"] < a["from"] or saw),
                "unannounced search",
            )
    require(
        payer == f["slots"] and bool(info["orders"]) == bool(aid["joined"]),
        "early charge not carried",
    )
    if not r["rescue"]:
        person = next(x for x in r["final"] if x["id"] == slot)
        require(
            person["slots"] == payer and person["where"] == f["site"],
            "refunded companion",
        )
    return start
