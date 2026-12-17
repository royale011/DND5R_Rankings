"""A guard who saw visitors but no moving gem need not have taken custody."""

from . import grasp_audit as contest
from . import wing_count as sworn
from .field_profiles import require
from .perch_audit import A, B, D, G, H, W


def guard(m, q, v):
    first, post = v["first"], v["after"]
    src = first["prior"]
    f = first["after"]
    seed = q["world"]["seed"]
    key = ("field", src["initial"]["roster"][0], "guard", "reserve", seed)
    contest.earlier.fight(m, q, first)
    contest.earlier.paid(f)
    require(
        not contest.previous.knowledge(
            m, ("field", False, "walk", "secure", seed), q, v
        )
        and post["defender"]["plan"]["purpose"] == "guard"
        and not post["defender"]["owner"]
        and f["stage"] == "departed"
        and f["jumps"][-1]["ids"] == [B, G],
        "unobserved custody",
    )
    c = f["record"]["combat"]
    d = post["defender"]
    face = contest.earlier.old.face(seed, "guard")
    order = sorted(
        [
            *c["order"],
            {"index": 5, "role": "second", "face": face, "mod": 2, "total": face + 2},
        ],
        key=lambda a: (-a["total"], a["index"]),
    )
    roles = [a["role"] for a in order]
    pilot, boss, aid = map(roles.index, ("pilot", "Sablewing", "second"))
    start = f["end"]["at"]
    departed = post["departed"]
    end = (departed or post["end"])["at"]
    require(
        d["release"] == {"order": order, "start": pilot, "dragon": boss}
        and d["epoch"] == {"round": c["round"], "when": start}
        and [v["at"] for v in d["turns"]]
        == list(
            range(
                start + 6 * (boss < pilot), end + int(not departed or boss < pilot), 6
            )
        )
        and all(x["round"] == c["round"] + (x["at"] - start) // 6 for x in d["turns"]),
        "different defender clock",
    )
    where = contest.previous.guard(m, f, post)
    info = post["briefing"]
    facts = info["facts"]
    damage = max([0, *[x[6] - x[7] for x in c["tape"] if x[2:4] == ["hit", B]]])
    require(
        info["style"] == "usual"
        and facts["known"]
        and facts["room"]
        and facts["fit"]
        and facts["pilot"] == info["state"]["people"][2][2]
        and facts["loss"] == damage
        and facts["time"] == src["night"] - info["at"]
        and info["recommended"] == H
        and not facts["backup"]
        and facts["canPay"]
        and info["advice"]["usual"] == (facts["pilot"] > damage) == bool(departed),
        "wrong second crossing",
    )
    if departed:
        (a,) = [x for x in post["events"] if x["op"] == "ready"]
        require(
            post["ready"]["at"] == post["shore"]["at"] + 12 == end - 6
            and post["ready"]["willing"] == [B, H]
            and post["ready"]["carriers"] == [B]
            and a["at"] == end - 6 * (aid > pilot)
            and a["until"] == end
            and a["trigger"]
            == c["round"] + (end - start) // 6
            == a["local"] + (aid > pilot)
            and a["who"] == H,
            "unpaid wait",
        )
    contest.consume(key, m, q, f, post, H, "Guard")
    custody(f, post)
    contest.combat(m, key, f, post, where, H, "Guard")


def custody(f, p):
    stage = p["stage"]
    zone = f["end"]["gems"][1][1]
    entries = p["entries"]
    giver = [x for x in entries if x[2] == "give"]
    home = W if p["departed"] else H
    require(
        stage in ("installed", "stranded", "empty", "defer")
        and not p["collision"]
        and not p["rankEligible"]
        and all(x[2] or x[3] or x[4] for x in p["end"]["people"])
        and (stage in ("installed", "empty")) == bool(p["back"])
        and (stage == "defer") == (not p["departed"])
        and len(giver) == int(home == W)
        and all(
            x[0] == H
            and x[3] == "free"
            and x[4] < p["departed"]["at"]
            and x[-1] == [[A, "cove", "cove", H, W]]
            for x in giver
        ),
        "unproved handoff",
    )
    take = [e for e in p["events"] if e["op"] == "lift"]
    drop = [e for e in p["tape"] if e[2] == "dropped" and D in e[5]]
    require(
        len(take) == len(drop) + int(stage == "installed")
        and not any(e["op"] == "check" for e in p["events"])
        and len(take) == sum(x[2] == "vigil-lift" for x in entries),
        "unexplained pickup",
    )
    for i, e in enumerate(take):
        t = e["at"]
        who = e["who"]
        require(
            e["zone"] == zone
            and [
                who,
                e["id"],
                "vigil-lift",
                "free",
                t,
                t,
                D,
                [[D, zone, zone, None, who]],
            ]
            in entries
            and (i >= len(drop) or drop[i][3:5] == [who, zone]),
            "missing lift",
        )
    if stage != "installed":
        require(
            p["end"]["gems"] == [[A, "cove", home], [D, zone, None]]
            and not any(e[2] in ("journey", "install") for e in entries),
            "imaginary delivery",
        )
        return
    carrier = take[-1]["who"]
    trips = [t for t in entries if t[2] == "journey"]
    t = trips[0][4]
    require(
        p["back"]["at"] <= t < contest.earlier.old.NIGHT
        and all(q[4:7] == [t, t + 8400, "square"] for q in trips)
        and p["end"]["gems"] == [[A, "vane", None], [D, "vane", None]]
        and any(
            [D, zone, "cove", carrier, carrier] in e[-1] and e[1] == p["back"]["id"]
            for e in entries
        ),
        "lost traveller",
    )
    for gem, actor in ((A, home), (D, carrier)):
        trace = [(e[2], x[1:]) for e in entries for x in e[-1] if x[0] == gem]
        require(
            trace[-3:]
            == [
                ("journey", ["cove", "square", actor, actor]),
                ("move", ["square", "vane", actor, actor]),
                ("install", ["vane", "vane", actor, None]),
            ],
            "missing cargo",
        )


def resolve(m, seat, q, v):
    a = v.get("first", v)
    z = a["prior"]
    if z["next"].get("renewal"):
        a = {
            **a,
            "prior": {**z, "log": {**z["log"], "veil": z["next"]["renewal"]["active"]}},
        }
        v = {**v, "first": a} if "first" in v else a
    if "first" in v and seat == "Ref":
        short_of_slot(m, q, v)
    elif "first" in v and not v["after"]["defender"]["owner"]:
        require(z["last"]["stage"] == "guide-contact", "unknown guard branch")
        guard(m, q, v)
    else:
        sworn.settle(m, seat, q, v)


def short_of_slot(m, q, v):
    """The stand-in Bard has one slot left. Neither the Guard nor the Ref can bring them back."""
    first, p = v["first"], v["after"]
    f = first["after"]
    src = first["prior"]
    contest.earlier.fight(m, q, first)
    contest.earlier.paid(f)
    require(
        f["stage"] == "departed"
        and f["jumps"][-1]["ids"] == [B, G]
        and p["stage"] == "defer"
        and not p["back"]
        and not p["departed"]
        and not p["events"]
        and not p["rankEligible"]
        and not p["collision"],
        "unsupported reserve",
    )
    c = f["record"]["combat"]
    d = p["defender"]
    hand = src["last"]["stage"] == "hand-contact"
    if c["final"][2][-1][2] < 30:
        contest.previous.knowledge(
            m, ("field", True, "hand" if hand else "walk", "secure", src["seed"]), q, v
        )
    else:
        # A same-round exit before the dragon's first turn. The hidden
        # landing has full cover. Only the projecting guide can still be seen.
        require(
            m == "square"
            and not d["notices"]
            and c["final"][2][-1] == [100, 50, 40]
            and c["final"][0][-1] == [160, 90, 0]
            and c["final"][1][-1] == [165, 90 if hand else 95, 0]
            and (
                not f["reach"]["hand"]
                if not hand
                else f["reach"]["hand"]["signals"][0]["sight"]
            ),
            "unproved view from ledge",
        )
        pt = [150, 110, 0] if hand else [165, 95, 0]
        marks = [
            {
                "at": src["last"]["at"],
                "event": "grip" if hand else "guide",
                "point": pt,
                "kind": "gem" if hand else "visitor",
            }
        ]
        if not hand:
            marks.append(
                {
                    "at": f["end"]["at"],
                    "event": "last-seen",
                    "point": pt,
                    "kind": "visitor",
                }
            )
        require(
            d["seen"] == marks
            and d["plan"] == {"goal": pt, "purpose": "secure" if hand else "guard"}
            and d["truth"] == [150, 110, 0]
            and d["known"] == {"identification": True, "drew": False},
            "hidden party disclosed",
        )
    contest.previous.guard(m, f, p)
    facts = p["briefing"]["facts"]
    shore = p["shore"]
    require(
        p["briefing"]["at"] == shore["at"] + 6
        and p["briefing"]["recommended"] == H
        and sum(shore["people"][2][8][3:]) == 1
        and not facts["canPay"]
        and not facts["backup"]
        and not any(p["briefing"]["advice"].values())
        and p["end"]["gems"]
        == [
            [A, "cove", H],
            [D, "B13-hoard", "vigil-custody/B13-hoard" if hand else None],
        ]
        and not any(t[2] in ("install", "journey", "vigil-door") for t in p["entries"]),
        "unpaid second door",
    )
    contest.earlier.paid(
        {
            "actions": p["entries"],
            "debits": p["debits"],
            "initial": f["end"],
            "end": p["end"],
            "record": p,
        }
    )
