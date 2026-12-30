"""Verify a return above the screened entrance. Range alone cannot certify sight."""

from . import grasp_audit as account
from . import grid_policy as grid
from . import lookout_clock as observe
from . import perch_audit as arrival
from . import vigil_audit as vigil
from . import wing_audit as trip
from .field_profiles import require
from .perch_audit import SPOT, B, G, H
from .treasury_account import LOOT, range_to


def screened(source):
    x, _, z = source
    return (x <= 130 and z >= 30) or z >= 60


def applies(r):
    v = r["visit"]
    if not v or "first" not in v:
        return False
    f = v["first"]["after"]
    dragon = next(e[-1] for e in f["record"]["combat"]["final"] if e[0] == vigil.BOSS)
    return screened(dragon)


def evidence(m, eye, visitors, at):
    seen = []
    for point in visitors:
        feet = range_to(m, eye, point)
        if screened(eye):
            continue
        grid.consistent(feet <= 60, "unproved distant visitor")
        seen.append({"event": "last-seen", "at": at, "kind": "visitor", "point": point})
    return seen


def verify(m, job, r):
    role, _, _, q = job
    w = q["world"]
    s = w["situation"]
    seed = w["seed"]
    src = r["source"]
    f = src["probe"]
    ret = src["retreat"]
    require(
        role == "Ref"
        and src["first"]["initial"]["roster"] == [role, "Guard", "Bard", "Guide"]
        and src["first"]["stop"] == "returned"
        and not src["first"]["faults"]
        and f["after"] == trip.spell(f["before"], 4)
        and not f["rankEligible"]
        and f["join"]
        and ret["jump"]
        and ret["after"] == trip.spell(f["after"], 4)
        and not observe.windows(m, job, src["first"], f, True),
        "unfunded visit",
    )
    trip.trip(m, seed, q, r)
    v = r["visit"]
    a = v["first"]
    p = v["after"]
    orig = a["prior"]
    last = orig["last"]
    state = a["after"]
    t = r["trip"]
    c = state["record"]["combat"]
    people = state["initial"]["people"]
    require(
        orig["next"] == t
        and orig["seed"] == seed
        and orig["night"] == src["first"]["night"]
        and not t["halt"]
        and t["veil"]
        and last["stage"] == "hand-contact"
        and last["at"] == t["at"] + 12
        and [x[2] for x in last["completed"]]
        == ["offer-passage", "inspect-hoard", "cast:Mage Hand"]
        and [
            [k, site, hp, slots, con, temp]
            for k, site, hp, _, _, _, _, con, slots, temp in people
        ]
        == t["after"]
        and state["initial"]["gems"] == last["places"][4:]
        and state["fire"] == last["party"],
        "lost party",
    )
    arrival.fight(m, q, a)
    arrival.paid(state)
    require(
        state["stage"] == "departed"
        and len(state["jumps"]) == 1
        and state["jumps"][0]["ids"] == [B, G]
        and state["jumps"][0]["destination"] == vigil.BANK
        and all(h["at"] == SPOT for h in state["record"]["started"]["actors"])
        and not s.get("entryOpen"),
        "not a screened departure",
    )
    end = {x[0]: x[-1] for x in c["final"]}
    eye = end[vigil.BOSS]
    d = p["defender"]
    hand = state["reach"]["hand"]
    require(
        screened(eye)
        and state["reach"]["discovery"]["finding"] == "loose"
        and not hand.get("control")
        and hand["signals"][0]["blind"]
        and not state["falls"]
        and not d["notices"]
        and s["vigil"] == "secure"
        and d["known"] == {"identification": True, "drew": False}
        and d["target"] == vigil.PILE
        and d["truth"] == LOOT
        and state["end"]["gems"] == [[vigil.A, "cove", H], [vigil.D, vigil.PILE, None]],
        "not a static hoard",
    )
    grid.consistent(
        range_to(m, eye, LOOT) == hand["signals"][0]["target"] <= 60
        and [e[-1] for e in c["initial"][:3]] == [end[B], end[G], eye],
        "moved before initial recall",
    )
    expected = [{"at": hand["at"], "kind": "gem", "event": "grip", "point": LOOT}]
    expected.extend(evidence(m, eye, [end[B], end[G]], state["end"]["at"]))
    require(
        d["seen"] == expected and d["plan"] == {"goal": LOOT, "purpose": "secure"},
        "saw through cover",
    )
    vigil.guard(m, state, p)
    arrival.paid(
        {
            "actions": p["entries"],
            "debits": p["debits"],
            "initial": state["end"],
            "end": p["end"],
            "record": p,
        }
    )
    account.custody(state, p, H, "Guard")
    brief = p["briefing"]
    facts = brief["facts"]
    lost = max([0] + [z[6] - z[7] for z in c["tape"] if z[2:4] == ["hit", B]])
    require(
        sum(p["shore"]["people"][2][8][3:]) == 1
        and not facts["backup"]
        and brief["recommended"] == H
        and brief["at"] == p["shore"]["at"] + 6
        and not facts["canPay"]
        and facts["pilot"] == brief["state"]["people"][2][2]
        and facts["loss"] == lost
        and facts["known"]
        and facts["room"]
        and facts["time"] == orig["night"] - brief["at"]
        and brief["advice"] == {"urgent": False, "careful": False, "usual": False}
        and not p["departed"]
        and not p["back"]
        and p["stage"] == "defer",
        "free re-entry",
    )
