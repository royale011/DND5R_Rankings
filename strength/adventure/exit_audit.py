"""Separate the state before a decision from the state after the last required payment."""

from . import aftermath_audit as field
from . import aftermath_scores
from .exit_trials import NAMES
from .field_profiles import require

SAFE = "retreat-safe"
ROUND = (
    (2, ("early", "base")),
    (3, ("base", "advance", "hold", "insist", "signal")),
    (4, ("hold", "insist")),
)
WORK = ("work", "work-and-walk", "work-and-listen")


def signature(x):
    return type(x) is str and len(x) == 64 and set(x) <= set("0123456789abcdef")


def paired_openings(branches):
    require(set(branches) == set(NAMES), "missing strategy")
    start = branches["base"]["observation"]["begin"]
    require(
        all(x["observation"]["begin"] == start for x in branches.values()),
        "different starting roster",
    )
    for tick, plans in ROUND:
        snapshots = [
            [x for x in branches[name]["statuses"] if x["round"] <= tick]
            for name in plans
        ]
        require(
            all(x == snapshots[0] for x in snapshots), "different state before fork"
        )
        for name in plans:
            obs = branches[name]["observation"]
            require(
                all(
                    z["at"] == 6 * z["round"]
                    and signature(z["checksum"])
                    and z["n"] == sum(a[0] < z["round"] for a in obs["orders"])
                    for z in branches[name]["statuses"]
                ),
                "mismatched checkpoint",
            )
    require(
        branches["conserve"]["statuses"][:2] == branches["joint"]["statuses"][:2],
        "conservation prefix",
    )
    # Joint is a real itinerary decided by local observations. Replaying it
    # independently must also agree with the common path up to each switch.
    first = branches["base"]["observation"]["withdrawal"]["workshopDisabledAt"]
    source = "conserve" if first is not None and first < 18 else "signal"
    require(
        branches["joint"]["observation"] == branches[source]["observation"],
        "incompatible joint history",
    )
    for name in NAMES:
        branch = branches[name]
        obs = branch["observation"]
        statuses = branch["statuses"]
        require(
            [s["round"] for s in statuses]
            == [t for t in (2, 3, 4) if t <= obs["round"]],
            "missing clock checkpoint",
        )


def orders_for(name, point):
    t = point["t"]
    all_active = point["mask"] == "111"
    if point["carry"]:
        return "carry"
    if t < (2 if name == "early" else 3):
        return "exit" if name in ("conserve", "joint") and not all_active else "work"
    if point["rank"] and all_active:
        if t == 3:
            if name in ("joint", "signal"):
                return "work-and-listen"
            if name == "advance":
                return "work-and-walk"
            if name in ("hold", "insist"):
                return "work"
        if t == 4 and name == "insist":
            return "work-and-walk"
    return "exit"


def check_branch(q, name, branch):
    r = branch["observation"]
    field.check(q, r)
    table = {row[2]: row for row in r["orders"]}
    require(
        len(table) == len(r["orders"])
        and r["stop"] in ("withdrawn", "observation-limit"),
        "unknown endpoint",
    )
    if q["blocked"]:
        require(not r["withdrawal"]["all"], "walked through closed door")
    results = {x["actionId"]: x for x in r["checks"]}
    countered = {x[0] for x in r["reactions"] if x[2] == "countered"}
    passed = {}
    for uid, t in results.items():
        require(
            uid in table
            and table[uid][1:4] == [t["actor"], uid, "dispel-pillar"]
            and table[uid][4:] == [t["target"], t["rank"]]
            and table[uid][0] * 6 == t["at"]
            and 1 <= t["face"] <= 20
            and t["face"] + t["modifier"] == t["total"]
            and t["dc"] == 19
            and t["success"] == (t["total"] >= 19),
            "incorrect pillar check",
        )
        if t["success"]:
            passed[table[uid][4]] = t["at"]
    require(
        r["withdrawal"]["workshopDisabledAt"] == min(passed.values(), default=None)
        and r["objective"]["disabled"] == bool(passed),
        "unproved objective",
    )
    records = []
    seen = set()
    for p in branch["points"]:
        t, id0, n = p["t"], p["id"], p["n"]
        require(
            (t, id0) not in seen
            and 0 <= t < 5
            and id0 in field.NAMES
            and 0 <= n <= len(table)
            and len(p["mask"]) == 3
            and set(p["mask"]) <= set("01")
            and "1" in p["mask"],
            "invented or repeated observation",
        )
        seen.add((t, id0))
        prior = {
            x[4]
            for x in r["orders"][:n]
            if x[3] == "dispel-pillar" and results.get(x[2], {}).get("success")
        }
        mask = "".join(
            "0" if "pillar-" + k in prior else "1" for k in ("west", "east", "south")
        )
        require(
            p["mask"] == mask and p["decision"] == orders_for(name, p),
            "used hidden or stale pillar",
        )
        if t <= 2 or (p["rank"] and p["mask"] == "111"):
            require(signature(p.get("pre")), "missing decision evidence")
        following = []
        for act in r["orders"][n:]:
            if act[:2] != [t, id0]:
                break
            following.append(act)
        if p["decision"] not in WORK or not p["rank"]:
            require(
                "post" not in p and not any(x[3] == "dispel-pillar" for x in following),
                "unavailable work",
            )
            continue
        require(
            following
            and following[0][3] == "dispel-pillar"
            and following[0][5] == p["rank"],
            "missing paid decision",
        )
        uid = following[0][2]
        require((uid in countered) != (uid in results), "unresolved or duplicated cast")
        success = results.get(uid, {}).get("success", False)
        if p.get("pre"):
            post = p.get("post", {})
            require(
                signature(post.get("checksum"))
                and post.get("stopped") == bool(prior or success)
                and post.get("dash") is False,
                "wrong state after declaration",
            )
            should_walk = (
                p["decision"] == "work-and-walk"
                or p["decision"] == "work-and-listen"
                and post["stopped"]
            )
            moves = any(x[3] == "withdraw-walk" for x in following)
            require(
                moves == (should_walk and post["move"])
                and not any(x[3] == "withdraw-dash" for x in following),
                "double action or skipped movement",
            )
        records.append(uid)
    require(
        records == [row[2] for row in r["orders"] if row[3] == "dispel-pillar"],
        "lost actual attempt",
    )
    return aftermath_scores.observation(q, r)


def evidence(branches):
    """Compare after the same successful spell, and separately before the risky last cast."""
    held = branches["hold"]
    signal = branches["signal"]
    late = branches["insist"]

    def first(branch, t, success=False):
        return next(
            (
                p
                for p in branch["points"]
                if p["t"] == t
                and p["mask"] == "111"
                and p.get("post")
                and (not success or p["post"]["stopped"])
            ),
            None,
        )

    def point_match(branch, point):
        other = next(
            (
                p
                for p in branch["points"]
                if (p["t"], p["id"]) == (point["t"], point["id"])
            ),
            None,
        )
        require(
            other
            and all(
                other[k] == point[k]
                for k in ("pre", "mask", "rank", "n", "id", "carry", "t")
            ),
            "different turn before payment",
        )
        return other

    def compare(left, right, p):
        a = left["observation"]
        b = right["observation"]
        require(
            a["orders"][: p["n"]] == b["orders"][: p["n"]], "different action prefix"
        )

    fourth = first(held, 3, True)
    if fourth:
        same = point_match(signal, fourth)
        compare(held, signal, fourth)
        require(
            same.get("post") == fourth["post"]
            and same["decision"] == "work-and-listen"
            and fourth["post"]["move"]
            and held["observation"]["orders"][fourth["n"]]
            == signal["observation"]["orders"][same["n"]],
            "borrowed work or movement",
        )
        require(
            all(
                x["observation"]["withdrawal"]["workshopDisabledAt"] == 18
                for x in (held, signal)
            ),
            "changed fourth-round result",
        )
    else:
        require(
            held["observation"] == signal["observation"],
            "changed without a local signal",
        )
    fifth = first(late, 4)
    if fifth:
        same = point_match(held, fifth)
        compare(held, late, fifth)
        require(
            same["decision"] == "exit"
            and not held["observation"]["objective"]["disabled"],
            "late fork after success",
        )
    else:
        require(
            held["observation"] == late["observation"], "changed without a final offer"
        )
    return fourth, fifth


def flags(b):
    r = b["observation"]
    w = r["withdrawal"]
    return r["objective"]["disabled"], w["all"]


def tradeoffs(branches):
    fourth, fifth = evidence(branches)
    before, after, last = [flags(branches[k]) for k in ("hold", "signal", "insist")]
    finished = [name for name in NAMES if all(flags(branches[name]))]
    split = (
        any(flags(b)[0] for b in branches.values())
        and any(flags(b)[1] for b in branches.values())
        and not finished
    )

    def lost(r):
        return sum(x[3] for x in r["observation"]["end"])

    a, b, c = [branches[n] for n in ("hold", "signal", "insist")]

    def alters(x, y):
        return any(
            u[7] != v[7]
            for u, v in zip(
                x["observation"]["end"], y["observation"]["end"], strict=True
            )
        )

    saved = bool(fourth and after[1] and not before[1])
    return {
        "anyTogether": bool(finished),
        "separateOnly": split,
        "postStop": bool(fourth),
        "postExit": bool(fourth and after[1]),
        "missedExit": saved,
        "alsoLessDeath": saved and lost(b) < lost(a),
        "alsoSlotsDiffer": saved and alters(a, b),
        "stopButLate": bool(fourth and not after[1]),
        "reverse": bool(fourth and not after[1] and before[1]),
        "lateOffer": bool(fifth),
        "lateSlotsDiffer": bool(fifth and alters(a, c)),
        "lateStop": bool(fifth and last[0]),
        "firstLateStop": bool(fifth and fifth["post"]["stopped"]),
        "lostExit": bool(fifth and before[1] and not last[1]),
        "trade": bool(fifth and before[1] and last[0] and not last[1]),
        "lateBoth": bool(fifth and all(last)),
    }
