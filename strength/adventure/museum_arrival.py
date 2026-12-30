"""Independent material, address and possession checks on the same four actors."""

from . import museum_outfit as outfit
from .chain_catalog import require
from .museum_floor import die

EGG = "murkmire-egg"
LADDER = ("survey-vent", "compare-exits", "stay-upstairs")


def prep(q, v, cards):
    x = q["expedition"]["prep"]
    money = x["resources"]
    runner, agent, street = outfit.roles(q, q["expedition"]["bird"], cards)
    require(
        (x["runner"], x["agent"], x["street"]) == (runner, agent, street)
        and len({runner, agent, street}) == 3,
        "wrong seats",
    )
    names = outfit.roster(q)
    actor = cards[names[agent]]
    require(
        money == outfit.budget(q, q["stock"], q["expedition"]["bird"])
        and money["spent"]
        == 200 + money["incense"] + 2500 * int(money["bought"])
        <= money["cash"],
        "overspend",
    )
    events = v["transitions"]

    def actions(k):
        return [e for e in events if e[2] == k]

    def action(k, id):
        (a,) = actions(k)
        require(a[1] == id and a[0] < 3600, "public time")
        return a

    a = action("survey-vent", runner)
    b = action("compare-exits", runner)
    c = action("stay-upstairs", agent)
    require(
        a[0] + 180 <= b[0] < c[0]
        and [agent, "V15", None] in c[-1]
        and any(t[1] == "investigate" and t[-1] for t in v["check"])
        and any([street, "street", None] in t[-1] for t in actions("public-visit")),
        "no public survey",
    )
    if money["kit"]:
        item = "kit-examined" if money["native"] else "bought-kit"
        require([item, "V15", agent] in c[-1], "unavailable kit")
        if money["native"] and agent != "examined":
            require(
                [item, "gallery", agent] in action("loan-kit", "examined")[-1],
                "lost tool handoff",
            )
    require(
        v["gate"]["rig"] == len(x["actions"]) == len(actions("prepare-exit"))
        and v["gate"]["briefed"]
        and v["gate"]["peered"],
        "wrong rig",
    )
    now = 7200
    expected = {
        "tie": (actor["sleight"], 10),
        "hook": (actor["acrobatics"], 13),
        "pick": (actor["dex"] + 2 * int(actor["tools"]), 14),
        "lift": (actor["athletics"], 12),
    }
    todo = [
        "unpack-rope",
        "unpack-hook",
        "walk-to-stairs",
        "ascend",
        "inspect-skylight",
        "tie",
        "hook",
        "climb",
        "pick",
        "lift",
        "prop",
    ]
    shots = {}
    for entry, pay in zip(x["actions"], actions("prepare-exit"), strict=True):
        at, k, *extras = entry
        now += 12 if k in ("ascend", "climb") else 6
        require(
            k == todo[0]
            and pay[:3] == [now, agent, "prepare-exit"]
            and now == at <= 7506,
            "clock or lock order",
        )
        if k.startswith("unpack-"):
            require([k[7:], "V15", agent] in pay[-1], "bag skipped")
        if k in expected:
            require(
                money["kit"] and money["catch"] and money["rope"] >= 30,
                "unsupported work",
            )
            mod, dc, rolls = extras
            j = shots.get(k, 0)
            require(
                (mod, dc) == expected[k]
                and rolls == [die(q["seed"], q["repeat"], f"attic/{k}/{j}/0")],
                "unpaid modifier",
            )
            shots[k] = j + 1
            if mod + max(rolls) < dc:
                continue
        todo.pop(0)
    require(
        x["at"] == now
        and (x["status"] == "open") == (not todo) == v["gate"]["clearance"],
        "invented readiness",
    )
    if not todo:
        require(
            v["gate"]["hook"]["at"] == "pane"
            and v["gate"]["rope"]["at"] == "loft"
            and v["gate"]["picked"]
            and v["gate"]["lifted"]
            and v["gate"]["fixed"],
            "missing climbing support",
        )


def check(q, v, cards, cast):
    from .museum_attic import route

    require(not v["dead"] and not v["rankEligible"], "fault")
    exp = q["expedition"]
    expected = route(q, q["repeat"], cards, q["method"], q["alternate"], q["stock"])
    if exp["bird"]:
        expected["casting"] = outfit.ritual(cast)
    require(exp == expected, "different contest")
    prep(q, v, cards)
    m = exp["prep"]
    runner = m["runner"]
    courier = m["street"]
    actor = "owl" if exp["bird"] else runner
    if exp["bird"]:
        require(
            q["team"] == "learned"
            and dict((b[0], b[3][0]) for b in v["body"] if b[3])[runner] == 2
            and m["resources"]["incense"] == 1000
            and exp["casting"]["turns"] == 700,
            "absent spell or unverified payment",
        )
    path = exp["path"]
    events = v["transitions"]
    turns = [e for e in events if e[2] == "roof-step"]
    require(len(turns) == v["gate"]["progress"] == len(path), "lost step")
    loc = "pocket" if exp["bird"] else "bay"
    where = "gallery"
    holder = None
    release = None
    last = 7500 if q["method"] == "fly" else 7506
    for (t, k, to), z, trace in zip(path, turns, v["gate"]["milestones"], strict=True):
        require(
            last <= t <= exp["cut"]
            and z[:3] == [t, None, "roof-step"]
            and trace == {"t": t, "key": k, "from": loc, "to": to},
            "crossing",
        )
        last = t
        changes = z[3]
        if k in ("step", "launch"):
            require(
                [actor, to, None] in changes
                and (to != "roof" or m["status"] == "open" and t >= m["at"]),
                "no real exit",
            )
            loc = to
            if holder == actor:
                require([EGG, to, actor] in changes, "missing load")
                where = to
        elif k == "take":
            require(
                loc == where == "gallery"
                and holder is None
                and [EGG, loc, actor] in changes,
                "unearned pickup",
            )
            holder = actor
        elif k == "lose":
            require(
                holder == actor == "owl"
                and [EGG, loc, None] in changes
                and ["owl", "vanished", None] in changes,
                "remote drop",
            )
            holder = None
        else:
            require(
                k == "release"
                and loc == "rim"
                and holder == actor
                and release is None
                and [EGG, "street", None] in changes
                and [r[2] for r in path if r[1] == "step" and r[2] != "gallery"]
                == [
                    "vent",
                    "east-aisle",
                    "upper-hall",
                    "stair",
                    "loft",
                    "pane",
                    "roof",
                    "rim",
                ],
                "skipped leg",
            )
            release = t
            where = "street"
            holder = None
    require((release is not None) == (exp["stop"] == "street"), "wrong terminal")
    post = [r for r in events if r[0] > exp["cut"]]
    if release and q.get("control") != "nobody":
        require(
            post[0]
            == [release + 6, courier, "recover-egg", [[EGG, "street", courier]]],
            "failed ground pickup",
        )
        holder = courier
        if "control" not in q:
            for idx, room in enumerate(("alley", "quill-entry", "quill-room")):
                w, o = post[2 * idx + 1 : 2 * idx + 3]
                require(
                    w[:3] == [release + 12 * (idx + 1), courier, "walk"]
                    and [courier, room, None] in w[3]
                    and [EGG, room, courier] in w[3]
                    and o[:3] == [w[0] + 6, courier, "observe"],
                    "unearned relocation",
                )
            require(
                len(post) == 8
                and post[-1]
                == [
                    release + 54,
                    courier,
                    "receipt",
                    [[EGG, "quill-room", "recipient"]],
                ]
                and v["at"] == release + 54 < 16200
                and v["box"]["holder"] == "recipient"
                and v["box"]["at"] == v["receiver"]["at"] == "quill-room",
                "false handoff",
            )
            where = "quill-room"
            holder = "recipient"
        else:
            require(len(post) == 1, "unobserved receipt")
    else:
        require(not post, "phantom courier")
    require((where, holder) == (v["stone"]["at"], v["stone"]["holder"]), "custody gap")
    pts = v["award"]
    require(
        pts["handoff"] == (75 if holder == "recipient" else None)
        and bool(pts["event"]) == (holder == "recipient")
        and pts["free"] is None
        and pts["total"] is None
        and not pts["rankEligible"],
        "unsupported points",
    )
    return dict(
        team=q["team"],
        subject=q["subject"],
        seed=q["seed"],
        repeat=q["repeat"],
        stock=q["stock"],
        rotate=int(q.get("rotate", False)),
        mode="alternating" if q["alternate"] else "square",
        strategy=q["method"],
        control=q.get("control"),
        helper=m["agent"],
        carrier=actor,
        who=m["street"],
        ready=m["status"],
        at=m["at"],
        end=exp["stop"],
        released=release,
        heldBy=holder,
        where=where,
        cut=v["at"],
        handoff=pts["handoff"],
        free=None,
        total=None,
    )
