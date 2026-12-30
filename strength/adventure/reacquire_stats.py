"""Opening-level comparisons with the same pre-declared route in each seat."""

from collections import Counter, defaultdict

from . import reacquire_carry as carry
from . import reacquire_relay as relay
from .chain_catalog import require
from .reacquire_sight import HATCH, SIDE
from .validation import digest

LENGTHS = ((1, "blocks"), (2, "blocks"), (2, "open"), (2, "bend"))
CONTRAST = ("follow", "guard", "last", "two", "aid", "guard-aid", "two-aid")


def case(key, arm, name):
    return {
        "seed": key[0],
        "repeat": key[1],
        "mode": key[2],
        "plan": key[3],
        "arm": arm,
        "policy": name,
    }


def result(key, arm, name, r, proof):
    log = r["actions"]
    lost = next(
        (
            e
            for e in log
            if e[1] == "break" and e[7] != "pursuit" and e[0] < r["release"]
        ),
        None,
    )
    found = next((e for e in log if e[1] == "found"), None)
    sight = next((e for e in log if e[1] == "give"), None)
    aid = r["help"]
    free = int(r["stop"] == "clear")
    return case(key, arm, name) | {
        "outcome": r["stop"],
        "free": free,
        "observed": r["trail"],
        "roof": int(bool(lost)),
        "search": int(bool(lost and lost[3] == HATCH)),
        "back": r["regained"],
        "guardAt": found[2] if found else None,
        "heroAt": found[3] if found else None,
        "runnerDash": r["rush"][0],
        "guardDash": r["rush"][1],
        "exhaustion": r["wear"][0],
        "watch": r["wear"][1],
        "quit": int(r["wear"][0] == 5),
        "first": int(r["wear"][1] == 5 and free),
        "hidden": int(r["trail"] == "cold" and free),
        "grant": r["grants"],
        "range": sight[3] if sight else None,
        "onLine": int(bool(sight and sight[2] < 66)),
        "used": len(aid),
        "changed": sum(u[-1] for u in aid),
        "spend": " ".join(z[3] for z in aid),
        "seconds": r["at"] - r["release"],
        "trace": digest(r),
        "paired": proof,
    }


def rescues(key, name, x, r, arrived, cards):
    seed, n, mode, plan = key
    if r["wear"][0] != 5:
        return
    for spot in SIDE:
        for late, pull in ((False, False), (True, False), (True, True)):
            posts = relay.Support(spot, late, pull)
            summary = case(key, "relief", name) | {
                "slot": (spot - 66) * 5,
                "order": "pull" if pull else "after" if late else "before",
            }
            for seat in ("Ref", "Wizard"):
                record = relay.opportunity(
                    r, x, arrived[seat], mode == "alternating", posts
                )
                for f in ("ready", "result", "drag", "held", "time", "cost"):
                    summary[seat + f] = record[f]
                for assumption in (False, True):
                    tag = seat + ("One" if assumption else "Both")
                    if record["drag"]:
                        t = carry.follow(
                            seed,
                            n,
                            mode == "alternating",
                            plan == "grasp",
                            x,
                            r,
                            record,
                            posts,
                            cards[seat],
                            cards["Ranger"],
                            carrier_only=assumption,
                            patrol=4 if name == "guard" else 5,
                        )
                        summary[tag] = t["stop"]
                        summary[tag + "Id"] = digest(t)
                    else:
                        summary[tag] = summary[tag + "Id"] = None
            yield summary


def opening(records):
    groups = defaultdict(Counter)
    pairs = defaultdict(dict)
    for x in records:
        if x["arm"] != "relief":
            continue
        key = x["seed"], x["repeat"], x["mode"], x["plan"]
        pairs[key][x["policy"]] = x
    bases = {
        "aid": "early",
        "foot": "early",
        "late": "early",
        "rescue": "reserve",
        "divert": "corner",
        "two-aid": "two",
        "guard-aid": "guard",
        "guard": "follow",
        "last": "follow",
        "two": "follow",
        "early": "follow",
    }
    for (seed, _, mode, plan), arms in pairs.items():
        for name, r in arms.items():
            t = groups[mode, plan, name, seed]
            t["deliveries"] += 1
            for f in (
                "free",
                "roof",
                "search",
                "back",
                "runnerDash",
                "guardDash",
                "quit",
                "hidden",
                "first",
                "grant",
                "used",
                "changed",
            ):
                t[f] += r[f]
            t["confirmed"] = int(bool(r["paired"]))
            t["exposed"] += int(r["outcome"] == "street-contact")
            t["close"] += int(
                not r["quit"] and r["outcome"] in ("contested", "rope-contact")
            )
            t["lineAtFive"] += int(r["quit"] and r["outcome"] == "rope-contact")
            t["held"] += int(r["outcome"] == "held-after-stop")
            t["both"] += int(r["outcome"] == "both-stopped")
            t["giveOnLine"] += r["onLine"]
            t["extraDie"] += int(r["used"] == 2)
            t["gain"] += max(0, r["free"] - arms[bases.get(name, "follow")]["free"])
            t["loss"] += max(0, arms[bases.get(name, "follow")]["free"] - r["free"])
    result = []
    for (mode, plan, name, seed), row in sorted(groups.items()):
        require(
            row["free"] == row["hidden"] + row["first"]
            and row["deliveries"]
            == row["free"] + row["quit"] + row["exposed"] + row["close"],
            "missing stop",
        )
        result.append(
            dict(
                mode=mode,
                plan=plan,
                policy=name,
                seed=seed,
                base=bases.get(name, "follow"),
                **row,
            )
        )
    return result
