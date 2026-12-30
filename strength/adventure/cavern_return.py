"""An early rescue can consume the last spare Dimension Door before the second sortie."""

from . import dens_grid as board
from . import dens_survey as survey
from . import grasp_audit as hand
from . import grid_policy as grid
from . import perch_audit as entry
from . import signal_audit as earlier
from .field_profiles import require
from .perch_audit import B, G, H, W
from .wing_audit import spell


def verify(m, j, r):
    v = r["visit"]
    if not v or "first" not in v or sum(v["after"]["shore"]["people"][2][8][3:]) >= 2:
        return earlier.relay(m, j, r)
    base = v["first"]
    src = base["prior"]
    n = src["next"]
    q = j[-1]
    seed = q["world"]["seed"]
    team = r["final"]
    scout = team[0]
    pilot = team[2]
    source = r["later"] or r["escape"] or r["route"]
    report = source["picture"]["report"]
    book = source["course"]["book"]
    require(
        book["receipt"]["id"] == report["id"]
        and book["stamp"]["bearing"] == report["bearing"]
        and pilot["role"] == "Bard"
        and all(x["where"] == "cove" and x["hp"] for x in team)
        and src["seed"] == seed
        and not src["faults"],
        "unready handoff",
    )
    if r["later"]:
        require(
            r["escape"]["status"] == "down"
            and r["rescue"]["status"] == "safe"
            and report["when"] >= r["rescue"]["at"],
            "prepaid message",
        )
    slots, extra = earlier.renewal(m, r, report, n)
    packet = n["shared"]
    require(
        packet["speaker"] == W
        and packet["report"] == report["id"]
        and packet["at"] >= n["start"] + 6
        and n["start"] == report["when"] + extra
        and packet["feet"] == packet["offset"] == report["bearing"]
        and not n["relay"]
        and not n["eye"]["sensor"]
        and n["before"] == n["casterSlots"] == scout["slots"]
        and n["bardBefore"] == slots
        and src["last"]["stage"] == "hand-contact"
        and n["stage"] == "arrived",
        "unpaid coordinate",
    )
    (charge,) = n["charges"]
    (jump,) = n["jumps"]
    ops = n["actions"]
    require(
        charge[0] == B
        and charge[3]
        and charge[4] == slots
        and charge[5] == n["bardSlots"] == spell(slots, 4)
        and [x[2] for x in ops[:3]]
        == ["give", "compare-sapphire", "compare-directions"]
        and ops[-2][0] == G
        and ops[-2][2] == "offer-passage"
        and ops[-1][2] == "cast:Dimension Door"
        and ops[-1][7] == G
        and ops[-1][1] == charge[1],
        "unfunded return",
    )
    grid.consistent(
        jump["destination"] == list(survey.ENTRY)
        and board.span(m, jump["origin"], jump["destination"]) == jump["feet"] <= 500
        and jump["offset"] == board.delta(jump["origin"], jump["destination"]),
        "incorrect arrival",
    )
    f = base["after"]
    post = v["after"]
    a = f["initial"]["people"][0]
    require(
        a[:3] == [W, "cove", scout["hp"]]
        and a[7:] == [scout["con"], scout["slots"], scout["temp"]]
        and f["stage"] == "departed"
        and post["grasp"]["rider"] == H,
        "lost traveller",
    )
    if extra:
        src = {**src, "log": {**src["log"], "veil": n["renewal"]["active"]}}
    entry.fight(m, q, {**base, "prior": src})
    entry.paid(f)
    key = ("field", j[0], "guard", "reserve", seed)
    hand.previous.knowledge(m, ("field", False, "hand", "secure", seed), q, v)
    point = hand.timing(m, key, f, post, "Guard", H)
    info = post["briefing"]
    facts = info["facts"]
    losses = [
        x[6] - x[7] for x in f["record"]["combat"]["tape"] if x[2:4] == ["hit", B]
    ]
    require(
        info["style"] == "usual"
        and facts["known"]
        and facts["fit"]
        and facts["room"]
        and facts["loss"] == max([0, *losses])
        and info["recommended"] == H
        and not facts["backup"]
        and facts["pilot"] == info["state"]["people"][2][2]
        and facts["time"] == src["night"] - info["at"]
        and [c["portal"] for c in info["seats"]] == [False, False]
        and not facts["canPay"]
        and not any(info["advice"].values())
        and not post["departed"]
        and post["stage"] == "defer"
        and sum(info["state"]["people"][2][8][3:]) < 2,
        "second crossing is unaffordable",
    )
    # The legacy follow-up assumes the Bard can afford a round trip.
    # Its contingent self-heal cannot fire if that condition is false.
    entry.paid(
        {
            "actions": post["entries"],
            "debits": post["debits"],
            "initial": f["end"],
            "end": post["end"],
            "record": post,
        }
    )
    require(
        not post["events"]
        and not post["back"]
        and info["state"]["people"] == post["shore"]["people"] == post["end"]["people"]
        and info["at"] == post["shore"]["at"] + 6,
        "unsupported extra intervention",
    )
    check_aid(seed, f, post)
    hand.custody(f, post, H, "Guard")
    hand.combat(m, key, f, post, point, H, "Guard")


def check_aid(seed, f, post):
    from .grasp_audit import dice

    # A prior arrival at zero HP can require medical attention even
    # when a second crossing has already become impossible.
    visits = post["aid"]
    actions = {e[1]: e for e in post["entries"] if e[2] != "vigil-hold"}
    if not visits:
        require(not actions and not post["debits"], "treatment without a patient")
        return
    start, tag, order, condition = visits[0]
    require(
        start == f["end"]["at"]
        and tag == "arrival"
        and {person for person, _ in order} == {W, B, H, G}
        and [v for _, v in order] == sorted((v for _, v in order), reverse=True)
        and condition == f["end"]["people"][3][2:7]
        and not condition[0],
        "different patient",
    )
    counts = {}
    payments = iter(post["debits"])
    used = set()
    slots = f["end"]["people"][2][8]
    for step in visits[1:]:
        t, who, kind, *payload = step
        require(
            t >= start and t <= post["shore"]["at"] and (t - start) % 6 == 0,
            "out of turn",
        )
        if kind == "release":
            require(who == B and not payload, "extra concentration release")
            continue
        if kind == "save":
            val, n, before, after = payload
            require(
                before == condition
                and who == G
                and val == dice(seed, f"{n}/{G}/{G}/death", 1, 20),
                "wrong death save",
            )
            condition = after
            continue
        value, bonus, before, after, token = payload
        require(
            before == condition
            and not before[0]
            and not before[1]
            and token not in used
            and actions[token][0] == who
            and actions[token][4] == t,
            "unearned treatment",
        )
        used.add(token)
        if kind == "medicine":
            counts[who] = counts.get(who, 0) + 1
            require(
                actions[token][2:4] == ["perch-aid", "main"]
                and value == dice(seed, f"shore/medicine/{who}/{G}", counts[who], 20)
                and after
                == ([0, False, True, 0, 0] if value + bonus >= 10 else before),
                "false stabilization",
            )
        else:
            require(
                kind == "word"
                and who == B
                and actions[token][2:4] == ["perch-word", "bonus"]
                and value == [dice(seed, "perch/word", n, 4) for n in (1, 2)]
                and bonus == 5
                and after == [sum(value) + 5, False, False, 0, 0]
                and next(payments, None) == [B, token, t, True, slots, spell(slots, 1)],
                "unpaid healing",
            )
            slots = spell(slots, 1)
        condition = after
    require(
        set(actions) == used
        and next(payments, None) is None
        and post["shore"]["people"][3][2:7] == condition
        and post["shore"]["people"][2][8] == slots,
        "missing intervention",
    )
