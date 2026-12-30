"""Count real debits and match reactions to the incoming attacks, not to prepared lists."""

from collections import Counter

from .chain_catalog import require


def balance(event):
    require(
        event["rank"] == 1
        and event["id"] == "wizard"
        and event["before"][0] == event["after"][0] + 1 > 0
        and event["before"][1:] == event["after"][1:],
        "reaction slot receipt",
    )


def first_events(anchor):
    responses = anchor["reactions"]
    costs = [(t, v) for t, v in responses if v["action"] == "reaction-cost"]
    effects = [(t, v) for t, v in responses if v["action"] == "defense"]
    require(len(costs) == len(effects) == len(anchor["shields"]), "missing early reaction")
    stopped = 0
    for (t, c), (at, p), payment in zip(costs, effects, anchor["shields"], strict=True):
        balance(c)
        require(
            c["spell"] == "Shield"
            and c["area"] == p["area"] in ("road", "h6")
            and at == t
            and payment == [t, "wizard", 1]
            and p["face"] not in (1, 20)
            and p["face"] + p["bonus"] >= p["ac"] - 5
            and p["hit"] == (p["face"] + p["bonus"] >= p["ac"]),
            "not triggered by hit",
        )
        stopped += not p["hit"]
    return len(effects), stopped


def combat(row, prior):
    q = row["q"]
    first, stop = first_events(prior["a" if q["post"] else "b"]) if q.get("guard") == "day" else (0, 0)
    events = [(t, v) for t, _, _, _, v, _ in row["steps"] if v and v.get("action")]
    uses = [(t, v) for t, v in events if v["action"] == "reaction-cost"]
    for _, v in uses:
        balance(v)
        require(v["area"] == "h8" and v["spell"] in ("Shield", "Feather Fall"), "invalid second reaction")
    charges = Counter((t, v["spell"], v["rank"]) for t, v in uses)
    require(
        charges
        == Counter(
            (t, name, rank)
            for t, id, name, rank, _ in row["pays"]
            if name in ("Shield", "Feather Fall") and id == "wizard"
        ),
        "unpaired slot",
    )
    wards = 0
    saves = 0
    protected = 0
    targeted = 0
    knocked = 0
    inRoom = False
    for j, (t, v) in enumerate(events):
        k = v["action"]
        if k == "inner-entry":
            inRoom = True
        if k == "Shield":
            require(
                q["guard"] != "off" and charges[t, "Shield", v["rank"]] == 1 and v["id"] == "wizard",
                "false shield",
            )
            incoming = next(
                (
                    event
                    for at, event in events[j + 1 :]
                    if at == t
                    and event.get("actor") == v["target"]
                    and event.get("target") == "wizard"
                    and "faces" in event
                ),
                None,
            )
            require(
                incoming
                and not incoming["critical"]
                and incoming["ac"] == v["ac"]
                and max(incoming["faces"]) + incoming["bonus"] >= v["ac"] - 5,
                "missing trigger",
            )
            wards += 1
            saves += not incoming["hit"]
        if k == "late-climb" and v.get("paidFall"):
            require(
                charges[t, "Feather Fall", 1] and v["who"] == "wizard" and v["damage"] > 0,
                "not the falling caster",
            )
            protected += 1
        if inRoom and k in ("Bite", "Scimitar", "Javelin", "Morningstar") and v["target"] == "wizard":
            targeted += 1
            knocked += v["after"]["hp"] == 0
    require(wards + protected == len(uses), "unused reaction charge")
    for i, v in enumerate(row["log"]):
        if v["type"] != "self-arrest":
            continue
        balance(v)
        event = row["log"][i + 1]
        require(
            event["type"] == "shaft"
            and event["damage"] > 0
            and event["who"] == "wizard"
            and event["paidFall"]
            and event["time"] == v["time"],
            "no fall",
        )
        protected += 1
    require(not protected or q.get("fall") and q["level"] == 2, "unprepared reaction")
    return {
        "shieldEarly": first,
        "stopEarly": stop,
        "shield": wards,
        "stopped": saves,
        "feather": protected,
        "shotAt": targeted,
        "downed": knocked,
        "exposed": int(targeted > 0),
        "fellInFight": int(knocked > 0),
        "seatDead": int(row["remaining"][0][2]),
    }


def comparisons(history, current, tests):
    result = []
    for tag in tests:
        anchor = history["shelf" if tag in ("self", "cave", "combined") else tag]
        after = current[tag]
        for mode in ("square", "alternating"):
            for level in (1, 2):
                matched = [
                    (a, b)
                    for a, b in zip(anchor, after, strict=True)
                    if a["grid"] == mode and a["level"] == level
                ]
                require(
                    len(matched) == 96
                    and all(
                        a["seed"] == b["seed"] and a["grid"] == b["grid"] and a["level"] == b["level"]
                        for a, b in matched
                    ),
                    "misalignment",
                )
                data = {"group": tag, "grid": mode, "level": level, "starts": len(matched)}
                for k in ("overall", "delivered", "dead", "slots", "terms", "enter"):
                    data[k + "Before"] = sum(a[k] for a, b in matched)
                    data[k + "Now"] = sum(b[k] for a, b in matched)
                data.update(
                    gain=sum(b["delivered"] > a["delivered"] for a, b in matched),
                    loss=sum(b["delivered"] < a["delivered"] for a, b in matched),
                    changedStart=sum(a["before"] != b["before"] for a, b in matched),
                    anyReaction=sum(
                        any(b[k] for k in ("shieldEarly", "shield", "feather")) for a, b in matched
                    ),
                )
                for k in ("shieldEarly", "stopEarly", "shield", "stopped", "feather"):
                    data[k] = sum(b[k] for a, b in matched)
                result.append(data)
    return result
