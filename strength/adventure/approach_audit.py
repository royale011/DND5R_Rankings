"""Check actual legal time and people at each transition of the 1A expedition."""

from collections import Counter

from . import approach_runs as run
from . import convoy_audit as old
from .chain_catalog import require
from .cordon_grants import roll
from .validation import digest

I = run.I
j = I.j
H = 3600


def timing(r, arm, driver, post):
    c = r["checkpoint"]
    h = r["haul"]
    q = r["q"]
    sight = h["look"]
    t = sight["at"]
    group = [i for i in I.PEOPLE if i != driver]
    join = arm != "urgent"
    require(
        q["window"] == (None if join else run.WINDOW)
        and q["freight"]["watch"] == ("alarm" if arm == "alert" else "report"),
        "unbound assignment",
    )
    require(
        sight["crew"] == group
        and sight["who"] in group
        and t == sight["start"] + 60
        and c["arrival"]["at"] <= sight["start"]
        and c["arrival"]["body"] == sight["body"]
        and sight["light"] <= t
        and sight["sight"] == {"event": "clear", "canLeave": True, "guardsSeen": False}
        and sight["actions"][0] == ["look-outside", sight["who"], t],
        "remote observation",
    )
    verdict = h["verdict"]
    expected = {
        "firstAction": t,
        "now": t,
        "withTeam": 92400,
        "safeMeeting": True,
        "canHelp": True,
        "deadline": q["window"],
        "withdraw": True,
    }
    require(
        verdict["conditions"] == expected
        and t < run.WINDOW
        and verdict["decision"] == ("meet" if join else "intervene"),
        "retrospective or unaffordable plan",
    )
    require(
        all(leg["spent"] <= 8 * H for leg in h["legs"]) and h["legs"][3]["spent"] == 20400, "first approach"
    )
    alarm = c.get("alarm")
    if alarm:
        require(
            c["bolted"] == [alarm["id"]]
            and alarm["post"] + 60 == alarm["reached"] == alarm["heard"] - 6
            and alarm["departed"] == alarm["heard"] + 60 <= h["h6"],
            "premature or invented warning",
        )
    else:
        require(not c["bolted"], "missing warning")
    require(
        h["threat"] == ("report" if alarm else "on-guard" if arm == "alert" else "routine"),
        "unknown vigilance",
    )
    require(
        r["atEnd"] == 72 * H
        and h["received"] <= 6 * H
        and h["settled"][0][:3] == ["cargo", [75, 1], True]
        and h["settled"][1][:3] == ["guide", [25, 1], r["goals"][1]],
        "wrong intake or time horizon",
    )
    if not join:
        require(
            "meeting" not in h
            and "lodging" not in h
            and h["h6"] == t + 6
            and h["legs"][4]["roster"] == group
            and len(sight["actions"]) == 1,
            "phantom reinforcement",
        )
        old.isolation(r, driver)
        return
    everyone = list(I.PEOPLE)
    m = h["meeting"]
    camp = h["rests"][0]
    driver_rest = h["lodging"]
    crew = group + ["bearer1", "bearer2"]
    walk, outward, last = h["legs"][4:7]
    require(
        walk["from"] == "threshold"
        and walk["to"] == "junction"
        and walk["roster"] == crew
        and walk["seconds"] in (6000, 6003)
        and walk["at"] == t + walk["seconds"] <= 12 * H
        and walk["spent"] == 26400,
        "camp at a watched entrance or free withdrawal",
    )
    require(
        driver_rest["who"] == driver
        and driver_rest["from"] == camp["from"] == 43200
        and driver_rest["to"] == camp["to"] == 72000
        and camp["place"] == "junction"
        and camp["crew"] == group
        and camp["rotations"] == crew[:4]
        and camp["before"] == driver_rest["before"] == sight["body"]
        and driver_rest["after"] == m["body"] == h["ready"]
        and m["stock"] == sight["stock"] == h["resources"],
        "unpaid rest or inventory refill",
    )
    require(
        all(h["restored"].count([i, 20 * H, "long-rest"]) == 1 for i in everyone)
        and all(v[0] == post["members"][i]["max"] and not v[1] for i, v in enumerate(m["body"])),
        "unverified recovery",
    )
    require(
        m["member"] == driver
        and m["start"] == 72000
        and m["at"] == 86400
        and m["seconds"] == 14400
        and m["from"] == "village"
        and m["to"] == "junction"
        and sight["actions"][1:] == [["join-at-fork", driver, m["at"]]]
        and not h["split"]["native"],
        "false rendezvous",
    )
    require(
        outward["from"] == "junction"
        and outward["to"] == "threshold"
        and outward["at"] == 92400
        and outward["seconds"] == outward["delta"] == 6000
        and outward["spent"] == 20400
        and outward["roster"] == everyone + ["bearer1", "bearer2"]
        and last["from"] == "threshold"
        and last["to"] == "h6"
        and last["roster"] == everyone
        and h["h6"] == 92406
        and c["entered"] == last["at"] >= h["h6"] + last["seconds"],
        "remote cave entrance",
    )
    for leg in h["legs"][7:]:
        if leg["to"] == "junction":
            living = driver in leg["roster"]
            require(
                bool(m.get("survivorsOnly")) != living and leg["spent"] == (26400 if living else 12000),
                "return time charged to someone else",
            )
        if leg["to"] == "village":
            require(
                not set(leg["roster"]) & old.a.audit.TEAM
                and leg["driver"] is None
                and leg["spent"] == (14400 if driver in leg["roster"] else 26400),
                "cart was already delivered",
            )
            if driver in leg["roster"]:
                require(
                    len(h["rests"]) == 2
                    and h["rests"][-1]["from"] >= 36 * H
                    and h["rests"][-1]["to"] <= leg["at"] - leg["seconds"],
                    "forced march",
                )
    if r["delivered"]:
        require(
            h["safe"] == h["legs"][-1]["at"]
            and "guide" in h["legs"][-1]["roster"]
            and h["safe"] <= r["atEnd"]
            and r["guide"]["rescuedAt"] <= h["safe"],
            "undelivered hostage",
        )


def verify(x, obs, side, arm, profile):
    c = x["checkpoint"]
    h = x["haul"]
    q = x["q"]
    driver = q["driver"]
    require(
        obs["won"]
        and driver in I.PEOPLE
        and c["openH6"]
        and c["clear"] is not None
        and all(obs[k] == c.get(k) for k in ("location", "escort", "tracks"))
        and x["addressed"][: len(obs["dice"])] == obs["dice"],
        "changed pre-branch facts",
    )
    old.a.audit.base.contact(x, side)
    times = Counter((t, i, k) for t, i, k, s, *_ in c["actions"] if s == "completion")

    def die(n, *key):
        return roll(q["seed"], n, "1A-road", *key)

    old.a.audit.base.interview(c, q["captive"], die, times)
    old.a.audit.base.well_streams.check_draws(x, "event")
    old.a.audit.base.geo.care_dice(x)
    summary, _ = old.a.audit.base.geo.audit.inspect(x, side, "wagon")
    old.check_delivery(h, driver, obs["rested"])
    old.verify_trail(x, obs, [k for k in I.PEOPLE if k != driver], profile, die, times)
    timing(x, arm, driver, obs["rested"])
    r = j.parent.project(x, side, "pursue", summary)
    require(
        r["total"] + r["uncertain"] <= 4 and r["cargo"] and r["safe"] + r["dead"] + r["unknown"] == 4,
        "invalid outcome",
    )
    finish = x["log"][-1]
    return {
        **{k: r[k] for k in ("seed", "level", "grid", "side", *j.FIELDS, "execution")},
        "model": arm,
        "driver": driver,
        "plan": driver,
        "look": h["look"]["at"],
        "signed": h["received"],
        "meet": h.get("meeting", {}).get("at"),
        "alarm": c.get("alarm", {}).get("heard"),
        "status": h["threat"],
        "entered": c["entered"],
        "safeAt": h.get("safe"),
        "release": r["release"],
        "rescued8": int(r["release"] is not None and r["release"] <= run.WINDOW),
        "restCount": len(h["rests"]),
        "reason": x["reason"],
        "stop": finish["time"],
        "noActor": int(
            all(v[0] == 0 for i, v in enumerate(finish["group"]) if arm != "urgent" or I.PEOPLE[i] != driver)
        ),
        "crew": digest(h["ready"]),
        "stock": digest(h["resources"]),
        "cave": digest([t for t in x["combat"] if t[0] == "h6"]),
        "last": digest([x["remaining"], x["final"], x["reason"], x["goals"]]),
        "fork": digest(
            [
                # The return receipt is appended to this log later. It is
                # checked above but cannot be part of the original choice.
                {**h["look"], "actions": h["look"]["actions"][:1]},
                h["split"]["from"],
                h["legs"][:4],
                c["arrival"],
                c.get("location", None),
            ]
        ),
    }
