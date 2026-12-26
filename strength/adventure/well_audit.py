"""Reconstruct the paid vertical movement and the consequences of falling.
Horizontal costs and positions are independently checked by the preceding verifier.
"""

from collections import Counter

from . import grid_policy, lane_audit
from .chain_catalog import require
from .cordon_grants import roll
from .validation import digest

TOP = lane_audit.old.prior.ARRIVAL
IDS = lane_audit.old.prior.IDS
WEAPONS = {"Rapier", "Ref Dagger", "Unarmed Strike", "Magic Missile", "Eldritch Blast", "Ray of Frost"}
FOES = lane_audit.old.FOES


def surface(mode, key, x):
    steps = []
    positions = dict(FOES)
    contact = {}
    defense = None
    check = grid_policy.consistent
    for item in x["steps"]:
        at, _, _, actor, v, _ = item
        v = v or {}
        action = v.get("action")
        if action == "inner-move":
            positions[v["id"]] = tuple(v["path"][-1])
        if action == "lip-contact":
            check(positions[v["enemy"]] == TOP and v["depth"] == 5, "reach through side wall")
            contact[v["id"]] = v["enemy"]
        if v.get("well") and action in WEAPONS:
            check(
                contact[actor] == v["enemy"]
                and positions[v["enemy"]] == TOP
                and v["depth"] == 5
                and v.get("range", 5) == 5,
                "wrong upwards reach",
            )
        if action == "lip-defense":
            # The engine commits the attack after its nested effects.
            # Record geometry at impact, before the target drops away.
            check(
                defense is None and positions[v["guard"]] == TOP and v["id"] in contact and v["depth"] == 5,
                "guard outside the lip",
            )
            defense = (at, v["guard"], v["id"])
        if v.get("below"):
            check(defense == (at, actor, v["target"]) and v["range"] == 5, "wrong downwards reach")
            defense = None
        if action == "emerge":
            contact.pop(v["id"], None)
        if action == "shaft-impact" or v.get("retreat"):
            contact.pop(v["id"], None)
        if not v.get("well") and not v.get("below"):
            steps.append(item)
    require(defense is None, "incomplete impact")
    lane_audit.geometry(mode, key, dict(x, steps=steps))


def collision(seed, c):
    need = c["automatic"]
    die = None if need else roll(seed, 20, "shaft-contact", c["kind"], c["id"], c["other"], c["depth"])
    require(
        c["id"] != c["other"] and c["die"] == die and c["hit"] == (need or die + c["bonus"] < 15),
        "collision save",
    )


def impact(seed, start, end):
    depth = start["depth"]
    height = 30 - depth
    dice = 1 if start["why"] == "missed-descent" else height // 10
    ds = [roll(seed, 6, "shaft-impact", start["id"], depth, i) for i in range(dice)]
    paid = 0 if start["slow"] else sum(ds)
    require(
        0 < depth < 30
        and depth % 5 == 0
        and depth == end["depth"]
        and height == end["height"]
        and start["id"] == end["id"]
        and start["slow"] == end["slow"]
        and ds == end["faces"]
        and sum(ds) == end["raw"]
        and paid == end["amount"],
        "wrong height or fall damage",
    )
    contact = end["contact"]
    if contact:
        collision(seed, contact)
        require(
            not start["slow"]
            and contact["kind"] == "landing"
            and contact["depth"] == 30
            and contact["id"] == start["id"],
            "unrelated landing",
        )
    hit = bool(contact and contact["hit"])
    direct = end["ownLoss"]
    require(
        direct["id"] == start["id"] and direct["amount"] == (paid // 2 if hit else paid), "double landing"
    )
    other = end["victim"]
    require(
        bool(other) == hit and (not hit or other["amount"] == paid // 2 and other["id"] == contact["other"]),
        "wrong share",
    )
    for part in (direct, other):
        if not part:
            continue
        a, b = part["before"], part["after"]
        require(a["hp"] >= b["hp"] >= max(a["hp"] - part["amount"], 0), "lost HP")
        if not part["amount"] or a["dead"]:
            require(a == b, "unearned damage")
        if not a["hp"] and not a["dead"] and part["amount"]:
            require(b["failures"] == (0 if a["stable"] else a["failures"]) + 1, "wrong death save count")
    return int(hit)


def check_roll(q, v):
    if v["action"] == "Magic Missile":
        ds = [
            roll(
                q["seed"], 4, "den", "h8", v["rd"], "well/" + v["id"] + "/" + v["enemy"] + "/dart", v["id"], i
            )
            + 1
            for i in range(v["rank"] + 2)
        ]
        require(ds == v["darts"] and v["amount"] == sum(ds), "missiles")
        return
    tag = "guard-at-lip" if v.get("below") else "well/" + v["actor"] + "/" + v["enemy"] + "/" + v["action"]
    ds = [roll(q["seed"], 20, "den", "h8", v["rd"], tag, v["actor"], v["target"], n) for n in range(2)]
    faces = v["faces"]
    require(len(faces) in (1, 2) and ds[: len(faces)] == faces, "shifted attack")
    if v.get("below"):
        require(len(faces) == 1 + int(v["adv"] != v["penalty"]), "wrong guard dice")
        natural = (max if v["adv"] else min)(faces)
    elif v["action"] in ("Ray of Frost", "Eldritch Blast"):
        natural = min(faces)
    else:
        natural = max(faces)
    require(
        (natural == 20 or natural != 1 and natural + v["bonus"] >= v["ac"]) == v["hit"]
        and (natural == 20) == v["critical"],
        "attack against wrong AC",
    )


FIELDS = (
    "entered",
    "contact",
    "contacts",
    "struck",
    "kills",
    "guard",
    "guardHit",
    "opens",
    "rose",
    "retreat",
    "falls",
    "downed",
    "proneLoss",
    "saveTests",
    "knocked",
    "onFloor",
    "landHit",
    "shared",
    "groundDamage",
    "addedFailure",
    "seen",
    "feather",
    "helpStart",
    "slow",
    "failedDescent",
    "helpReached",
    "aid",
    "stable",
    "escaped",
    "split",
    "blocked",
    "delivered",
    "dead",
    "safe",
    "missing",
    "seatSafe",
    "otherSafe",
    "open",
    "slots",
    "fallingDay",
    "collateral",
)


def inspect(x, side, tag):
    q = x["q"]
    seed = q["seed"]
    opt = q["well"]
    s = Counter()
    facts = []
    edge = {}
    foot = set()
    depths = {}
    pending = {}
    taken = set()
    audit = []
    active = None
    last_guard = None
    ready = set()
    forced = set()
    reacted = set()
    opening = None
    falling = {}
    last_pay = None
    for t, _, _, who, v, paid in x["steps"]:
        if not v or not v.get("action"):
            continue
        k = v["action"]
        id = v.get("id")
        if k == "inner-entry":
            s["entered"] += 1
            ready.add(v["line"][0])
            start = next(r for r in x["log"] if r["type"] == "breach")
            depths = {i: row["depth"] for i, row in start["below"].items()}
        if not s["entered"]:
            continue
        if k == "own-movement":
            active = id
            reacted.discard(id)
            taken.clear()
            speed = v["speed"]
        if k == "reaction-ready":
            active = None
        if k == "reaction-cost":
            require(
                id not in reacted
                and side == "full"
                and id == "wizard"
                and v["selfTurn"] == (active == id)
                and v["before"][v["rank"] - 1] > 0
                and [n - int(i == v["rank"]) for i, n in enumerate(v["before"], 1)] == v["after"],
                "reused reaction or slot",
            )
            reacted.add(id)
            if v["spell"] == "Feather Fall":
                last_pay = t
        if k in ("late-climb", "still-climbing") and v.get("due") is not None:
            pending[v.get("who", id)] = v["due"]
        if k in ("blocked-shaft", "close-gap"):
            if id in pending:
                require(t >= pending.pop(id), "early climber")
                depths[id] = 5
            require(
                active == id
                and v["spent"] % 10 == 0
                and v["spent"] + v["rise"] <= speed
                and depths[id] - v["spent"] // 2 == v["depth"] >= 5,
                "different approach",
            )
            depths[id] = v["depth"]
            opening = v
        if k == "emerge":
            require(id not in foot and id not in ready and active == id, "impossible upper arrival")
            if v.get("afterStrike"):
                require(
                    "main" in taken and v["debt"] == opening["spent"] + 10, "second action or uncharged climb"
                )
            ready.add(id)
            depths[id] = 0
            edge.pop(id, None)
        if k == "lip-contact":
            require(
                id == active == opening["id"]
                and v["spent"] == opening["spent"]
                and v["left"] == speed - v["rise"] - v["spent"] >= 0
                and v["enemy"] in opening["atMouth"]
                and id not in ready | foot
                and depths[id] == 5,
                "false contact",
            )
            edge[id] = v
            s["contacts"] += 1
        if (
            who in IDS
            and paid
            and (
                k in lane_audit.old.LIMITS
                or k in WEAPONS
                or k in ("Disengage", "Dash", "Dodge")
                or v.get("baseAid")
            )
        ):
            channel = v.get("channel", "bonus" if k == "Dash" and v.get("bonus") else "main")
            require(
                who == active
                and channel not in taken
                and (channel == "main" or (who == "rogue" and q["level"] >= 2)),
                "repeated move/action",
            )
            taken.add(channel)
        if v.get("well") and k in WEAPONS:
            require(
                id == who
                and paid
                and edge[id]["hand"]
                and edge[id]["visible"]
                and opt["mode"] == "fight"
                and v["enemy"] == edge[id]["enemy"]
                and v["hpBefore"] == edge[id]["guard"]
                and v["after"] == v["hpAfter"] == max(0, v["hpBefore"] - v["amount"]),
                "weapon or action",
            )
            check_roll(q, v)
            s["struck"] += 1
            s["kills"] += v["after"] == 0
        if v.get("retreat"):
            require(
                paid
                and who == id
                and v["price"] == 10
                and v["free"] >= 10
                and v["from"] == 5
                and v["to"] == 10,
                "retreat",
            )
            depths[id] = 10
            edge.pop(id, None)
            s["retreat"] += 1
        if k == "lip-opening":
            require(
                "main" in taken
                and v["price"] == 10
                and v["available"] == speed - v["spent"] - v["rise"]
                and v["step"] == (opt.get("advance", False) and v["possible"] and v["clear"]),
                "unpaid advance",
            )
            s["opens"] += 1
            s["rose"] += v["step"]
        if k == "lip-defense":
            require(id in edge and depths[id] == 5 and v["guard"] in FOES, "unseen defender")
            last_guard = v
        if v.get("below"):
            require(
                paid
                and last_guard
                and last_guard["guard"] == who == v["actor"]
                and v["target"] == last_guard["id"]
                and last_guard["hp"] == v["after"]["hp"],
                "missing guard strike",
            )
            check_roll(q, v)
            last_guard = None
            s["guard"] += 1
            s["guardHit"] += v["hit"]
        if k == "base-choice":
            d = roll(seed, 20, "aid-shaft", id)
            require(
                opt["aid"]
                and d == v["die"]
                and 0 < v["feet"] == 2 * (30 - v["depth"]) <= v["speed"]
                and id in forced,
                "impossible aid",
            )
            s["helpStart"] += 1
            s["slow"] += 6 <= d + v["bonus"] < 10
            s["failedDescent"] += d + v["bonus"] < 6
        if k == "fall-seen":
            forced.update(v["observers"])
        if k == "reached-base":
            foot.add(id)
            depths[id] = 30
            s["helpReached"] += 1
        if k == "lost-grip":
            require(
                id not in foot | ready and depths[id] == v["depth"] and id not in falling,
                "repeated or unlocated fall",
            )
            if v["why"] == "unconscious":
                require(last_guard and not last_guard["hp"], "unsupported knockout")
            if v["why"] == "prone":
                require(
                    last_guard and last_guard["prone"] and last_guard["hp"] and not opt["brace"],
                    "unsupported slip",
                )
            if v["slow"]:
                require(
                    last_pay == t
                    and opt["feather"]
                    and v["seen"]
                    and side == "full"
                    and not (id == "wizard" and v["why"] == "unconscious"),
                    "unsupported feather fall",
                )
                last_pay = None
            s["seen"] += v["seen"]
            s["feather"] += v["slow"]
            s["downed"] += v["why"] == "unconscious"
            s["proneLoss"] += v["why"] == "prone"
            falling[id] = v
        if k == "crossing-climber":
            collision(seed, v)
            require(
                opt["bump"] == "column"
                and id in falling
                and not falling[id]["slow"]
                and falling[id]["depth"] < v["depth"] == depths[v["other"]] < 30
                and v["other"] not in foot | ready,
                "wrong climber",
            )
            s["saveTests"] += 1
            s["knocked"] += v["hit"]
        if k == "shaft-impact":
            start = falling.pop(id)
            require(
                not v["contact"] or (opt["bump"] != "clear" and v["contact"]["other"] in foot), "no one below"
            )
            s["landHit"] += impact(seed, start, v)
            s["onFloor"] += bool(v["contact"])
            s["falls"] += 1
            s["groundDamage"] += v["ownLoss"]["amount"]
            s["shared"] += (v["victim"] or {}).get("amount", 0)
            for b in (v["ownLoss"], v["victim"]):
                if b and not b["before"]["dead"] and not b["before"]["hp"] and b["amount"] > 0:
                    s["addedFailure"] += 1
            foot.add(id)
            depths[id] = 30
            edge.pop(id, None)
            facts.append(
                {
                    "t": t,
                    "actor": id,
                    "cause": start["why"],
                    "height": v["height"],
                    "feetBelow": start["depth"],
                    "slow": int(v["slow"]),
                    "raw": v["raw"],
                    "own": v["ownLoss"]["amount"],
                    "hit": (v["victim"] or {}).get("id", ""),
                    "other": (v["victim"] or {}).get("amount", 0),
                    "hp": v["ownLoss"]["after"]["hp"],
                    "dead": int(v["ownLoss"]["after"]["dead"]),
                }
            )
        if v.get("baseAid"):
            require(
                who == id and paid and id in foot and v["patient"] in foot and id != v["patient"],
                "remote aid",
            )
            if v.get("test") is not None:
                require(
                    v["test"]
                    == roll(seed, 20, "den", "h8", next_round(x, t, id), "foot-medicine", id, v["patient"])
                    and v["ok"] == (v["test"] + v["bonus"] >= 10),
                    "medicine",
                )
            s["aid"] += 1
            s["stable"] += v.get("ok", False)
        if (
            k
            in (
                "lip-contact",
                "lip-opening",
                "lip-defense",
                "crossing-climber",
                "lost-grip",
                "shaft-impact",
                "base-choice",
                "clear-base",
                "slow-rescue",
                "fall-seen",
                "reached-base",
            )
            or v.get("well")
            or v.get("below")
        ):
            audit.append([t, who, k, id or v.get("target"), int(paid)])
    require(
        not falling and not last_guard and s["guard"] == sum(v[2] == "lip-defense" for v in audit),
        "unaccounted trigger",
    )
    require(
        x["rankEligible"] is False
        and x["delivered"] == (x["goals"][1] is True)
        and x["delivered"] == (x["guide"]["at"] == "village" and not x["guide"]["dead"]),
        "false receipt",
    )
    if x["delivered"]:
        require(any(v["type"] == "presented" for v in x["log"]), "proof never returned")
        if foot:
            require(any(v["type"] == "joined-base" for v in x["log"]), "abandoned foot")
    s["contact"] = int(bool(s["contacts"]))
    s["fallingDay"] = int(s["falls"] > 0)
    s["collateral"] = int(bool(s["knocked"] or s["landHit"]))
    s["escaped"] = int(x["reason"] == "chief-escaped")
    s["split"] = int(x["reason"] == "split-open")
    s["blocked"] = int(x["reason"] == "mouth-open")
    s["open"] = int(
        x["goals"][1] is None and not x["guide"]["dead"] and not all(p[2] for p in x["remaining"])
    )
    s["delivered"] = int(x["delivered"])
    s["dead"] = sum(p[2] for p in x["remaining"])
    s["slots"] = sum(r[3] > 0 for r in x["pays"])
    saved = {
        k
        for (k, zone), person in zip(x["final"], x["remaining"], strict=True)
        if zone == "village" and not person[2]
    }
    s["safe"] = len(saved)
    s["seatSafe"] = int("wizard" in saved)
    s["otherSafe"] = len(saved) - s["seatSafe"]
    s["missing"] = 4 - len(saved) - s["dead"]
    require(0 <= s["missing"] <= 4 and s["entered"] <= 1, "invalid party")
    head = {"seed": seed, "level": q["level"], "grid": q["grid"], "side": side, "arm": tag}
    return {
        **head,
        **{k: s[k] for k in FIELDS},
        "reason": x["reason"],
        "witness": digest(x),
        "trace": digest(audit),
    }, [{**head, **r} for r in facts]


def next_round(x, t, id):
    return next(
        s[4]["round"]
        for s in x["steps"]
        if s[0] == t and (s[4] or {}).get("action") == "own-movement" and s[4]["id"] == id
    )
