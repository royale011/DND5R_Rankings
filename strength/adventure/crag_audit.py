"""Independent checks for the H6 continuations. Unknown branches never become losses."""

import itertools
from collections import Counter
from functools import lru_cache

from . import crag_records, grid_policy
from .chain_catalog import require
from .cordon_grants import roll

IDS = ("wizard", "cleric", "warlock", "rogue")
LIMITS = {
    "Morningstar": 5,
    "Bite": 5,
    "Scimitar": 5,
    "Rapier": 5,
    "Javelin": 120,
    "Shortbow": 80,
    "Sacred Flame": 60,
    "Eldritch Blast": 120,
    "Magic Missile": 120,
    "Ray of Frost": 60,
}
ARRIVAL = (19, 11)


@lru_cache(maxsize=1)
def floors():
    return {zone: set(map(tuple, points)) for zone, points in crag_records.shape().items()}


def walk(mode, room, path):
    cells = floors()[room]
    check = grid_policy.consistent
    check(all(tuple(a) in cells for a in path), "outside room")
    diag = 0
    for (x, y), (i, j) in itertools.pairwise(path):
        check(max(abs(x - i), abs(y - j)) == 1, "non-neighbour")
        if x != i and y != j:
            diag += 1
            check((x, j) in cells and (i, y) in cells, "rock corner")
    return 5 * (len(path) - 1 + (diag // 2 if mode == "alternating" else 0))


def spatial(mode, key, x):
    check = grid_policy.consistent
    anchor = None
    for _, _, _, who, s, _ in x["steps"]:
        if not s or not s.get("action"):
            continue
        act = s["action"]
        if act == "inner-entry":
            anchor = s["room"]
            check(
                len(set(map(tuple, s["arrivals"]))) == 4
                and all(tuple(a) in floors()[anchor] for a in s["arrivals"]),
                "invalid entry",
            )
        elif act == "inner-move":
            check(
                len(s["path"]) >= 2 and walk(mode, s["room"], s["path"]) == s["feet"] <= s["budget"],
                "bad movement allowance",
            )
        elif act == "emerge":
            check(tuple(s["position"]) in floors()["h8"], "invalid reinforcement")
            if x["q"].get("queue"):
                check(
                    tuple(s["path"][0]) == ARRIVAL
                    and s["path"][-1] == s["position"]
                    and 10 * s["stage"] + walk(mode, "h8", s["path"]) == s["feet"] <= 2 * s["speed"],
                    "invalid shaft movement",
                )
        elif act in LIMITS and anchor:
            check(0 < s["range"] <= LIMITS[act], "weapon reach")


def willingness(mode, s):
    if not (s["chief"] and s["hostage"] and s["standing"]):
        return False
    if mode == "willing":
        return True
    if s["standing"] < 2 or s["seenLosses"] < 2:
        return False
    if mode == "strict":
        return s["standing"] >= 3 and s["recovered"] >= 2 and (s["seenLosses"] >= 3 or not s["refused"])
    return mode == "evidence"


def actions(x):
    q = x["q"]
    seed = q["seed"]
    for d in x["rolls"]:
        pool = d["candidates"]
        at = d["address"]
        r = roll(seed, len(pool), "target-tie", *at)
        require(
            len(pool) > 1
            and sorted(set(pool)) == pool
            and at[0] == "1A"
            and d["die"] == r
            and d["target"] == pool[r - 1],
            "unpaired target",
        )
    light = False
    entered = set()
    leader = None
    for _, _, _, who, s, paid in x["steps"]:
        if not s or not s.get("action"):
            continue
        action = s["action"]
        if action == "inner-entry":
            light = True
            leader = s
            line = s["line"]
            entered = set(line[:1] if s["flank"] and q["stagger"] else line)
            require(s["flank"] == (s["room"] == "h8" and q["path"] == "shaft"), "wrong approach")
            require(
                s["warned"]
                == (s["room"] == "h8" and bool(q["alert"] or any(v["type"] == "warning" for v in x["log"]))),
                "unearned warning",
            )
            require(
                ("courier" in s["active"])
                == (s["room"] == "h7" or any(v["type"] == "warning" for v in x["log"])),
                "runner lost",
            )
        elif action == "inner-initiative":
            require(
                leader and s["room"] == leader["room"] and len(s["faces"]) == 1 + int(s["disadvantage"]),
                "extra initiative",
            )
            require(
                s["faces"]
                == [
                    roll(seed, 20, "den", s["room"], s["round"], "initiative", s["id"], j)
                    for j in range(len(s["faces"]))
                ],
                "initiative draw",
            )
        elif action == "emerge":
            stage = s["stage"]
            require(s["id"] not in entered and s["id"] == line[stage], "double arrival")
            if q.get("queue"):
                require(s["prior"] == line[stage - 1] and s["prior"] in entered, "passed a climber")
                if s["feet"] > s["speed"]:
                    require(s["dashed"] or s["id"] == "rogue" and q["level"] == 2, "missing Dash")
            else:
                require(s["round"] >= stage + 1, "premature entry")
            entered.add(s["id"])
        elif action == "Dash":
            require(paid and (not s["bonus"] or who == "rogue" and q["level"] == 2), "unsupported Dash")
        elif action in LIMITS and light:
            require(
                paid
                and (who not in IDS or who in entered)
                and (s["target"] not in IDS or s["target"] in entered),
                "acted inside shaft",
            )
    before = [v for v in x["log"] if v["type"] == "contact"]
    after = [v for v in x["log"] if v["type"] == "exchange"]
    for b, a in zip(before, after, strict=True):
        require(a["room"] == b["room"] and a["time"] > b["time"], "wrong battle")
        pays = Counter(w for t, w, _, rank, _ in x["pays"] if rank and b["time"] <= t < a["time"])
        for who, now, last in zip(IDS, b["group"], a["group"], strict=True):
            require(sum(now[3]) - sum(last[3]) == pays[who], "unpaid slot")
        require(
            a["stock"]["arrows"] >= 0
            and b["stock"]["arrows"] - a["stock"]["arrows"]
            == sum(
                1
                for t, _, _, _, v, _ in x["steps"]
                if b["time"] <= t < a["time"] and (v or {}).get("action") == "Shortbow"
            ),
            "missing arrow",
        )
    return len(before)


def audit(x, old, available):
    q = x["q"]
    seed = q["seed"]
    post = q["post"]
    o = old["a" if post else "b"]
    require(
        x["asked"] == o["answer"]
        and x["first"] == o["end"]
        and x["reply"] == o["answerState"]
        and x["began"] >= o["last"],
        "changed checkpoint",
    )
    log = x["log"]
    tags = [r["type"] for r in log]
    require(
        tags[0] == "opening"
        and tags[-1] == "finish"
        and log[0]["time"] == x["began"]
        and log[-1]["time"] == x["spent"] + x["began"] <= x["at"] == 86400
        and not x["rankEligible"],
        "clock or release",
    )
    require(all(a["time"] <= b["time"] for a, b in itertools.pairwise(log)), "time inversion")
    require(
        x["goals"][1] is not True or (x["guide"]["at"] == "village" and not x["guide"]["dead"]),
        "not delivered",
    )
    require(
        (x["goals"][1] is True) == x["delivered"]
        and x["delivered"] == (x["reason"] == "delivered" or (post and old["a"]["guide"] is True)),
        "double count",
    )

    def get(k):
        return next((e for e in log if e["type"] == k), None)

    late = get("reconsider")
    require(bool(late) == (post and available), "ineligible reconsideration")
    if late:
        signs = late["signs"]
        require(
            x["lost"]
            and x["chief"]
            and not x["guideBefore"]["dead"]
            and signs["refused"] == x["answered"]
            and signs["standing"] == sum(a[0] > 0 for a in late["group"])
            and signs["seenLosses"] == log[0]["signs"]["seenLosses"]
            and late["approved"] == willingness(q["review"], signs) == ("terms" in tags),
            "offer without evidence",
        )
    elif post:
        require("terms" not in tags, "unearned late intervention")
    if not post and "terms" in tags:
        require(x["answered"] and not x["lost"], "bypassed hostage")
    for h in log:
        if h["type"] == "short-rest":
            require(
                q["shelter"]
                and h["time"] - h["then"] == 3600
                and all(n[2] <= b[2] for n, b in zip(h["group"], h["before"], strict=True)),
                "rest reset",
            )
        if h["type"] == "shaft":
            who = h["who"]
            n = h["attempt"]
            direction = h["direction"]
            die = roll(seed, 20, "crag-deal", "shaft", direction, who, n)
            total = die + h["bonus"]
            damage = roll(seed, 6, "crag-deal", "fall", direction, who, n) if total <= 5 else 0
            require(
                die == h["die"]
                and h["damage"] == damage
                and h["result"] == ("advance" if total >= 10 else "slow" if total >= 6 else "fall")
                and 1 <= n <= 1 + q["retries"],
                "invalid climb",
            )
    count = actions(x)
    ransom = get("ransom")
    if ransom:
        charge = q["demand"]
        amount = ransom["coins"] + 4000 * int(ransom["statue"])
        if ransom["attempt"]:
            v = ransom["roll"]
            who = ransom["who"]
            faces = [
                roll(seed, 20, "crag-deal", "offer", who, i) for i in range(1 + (q["stance"] == "hostile"))
            ]
            require(
                v["faces"] == faces
                and min(faces) + v["bonus"] == v["total"]
                and charge > 7200
                and q["stance"] != "firm",
                "wrong counteroffer",
            )
        require(
            ransom["accepted"] == (charge <= 7200 or (ransom["attempt"] and ransom["roll"]["total"] >= 15))
            and amount == (min(7200, charge) if ransom["accepted"] else 0),
            "wrong payment",
        )
        objects = {
            item for _, _, verb, item, _, to in x["moves"] if verb == "agree-payment" and to == "Yeemik"
        }
        require(
            objects
            == (
                {k for k in ["jade"] if ransom["statue"]}
                | {i for i, v in (("coin1", 1000), ("coin2", 2000), ("coin3", 3200)) if ransom["coins"] >= v}
            ),
            "missing transfer",
        )
    if "presented" in tags:
        order = [
            "terms",
            "allowed-kit",
            "evidence",
            "chest",
            "presented",
            "ransom" if q["demand"] else "promise",
        ]
        require(
            all(tags.count(k) == 1 for k in order) and sorted(order, key=tags.index) == order,
            "unearned proof",
        )
        require(
            any(m[2:] == ["show-proof", "evidence", get("evidence")["holder"], "Yeemik"] for m in x["moves"]),
            "unverified proof",
        )
        require(
            any(e["type"] == "exchange" and e["room"] == "h8" and not e["interior"]["escaped"] for e in log),
            "escape treated as victory",
        )
    require(
        len([1 for t in tags if t == "drink"]) <= 2 and tags.count("loan-draught") <= int(q["potion"]),
        "invented healing",
    )
    if x["reason"] == "delivered":
        require(
            ("promise" in tags or ransom and ransom["accepted"])
            and not x["guide"]["bound"]
            and any(m[2] == "travel-party" and m[-1] == "village" and "guide" in m[3] for m in x["moves"]),
            "broken return",
        )
    return count
