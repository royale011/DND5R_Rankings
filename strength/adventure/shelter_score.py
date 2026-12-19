"""Price a safe exit once. The original clock, spell charges and casualties never move."""

from . import pursuit_score as old
from .field_profiles import require
from .pursuit_audit import NORTH, SOUTH


def timely(b):
    # Read the terminal snapshot, never the caster's later willingness or
    # the final points. "Late" below only concerns the final transport.
    if "goal" not in b:
        return False
    g = b["goal"]
    return all(
        not dead and (hp > 0 or stable) for hp, dead, stable in g["team"]
    ) and all(
        p in (SOUTH, NORTH, "border-south", "border-north") for p in g["local"]["sites"]
    )


def final_cast(b):
    """At the cutoff only a guaranteed cast on the next own turn may remain."""
    if not timely(b):
        return ""
    g = b["goal"]
    loc = g["local"]
    end = b["withdrawal"]["deadline"]
    if loc.get("escaped") or b["at"] != end or b["q"]["initiative"][0] != "wizard":
        return ""
    actions = [o for o in b["orders"] if 6 * o[0] >= end]
    if len(actions) != 1:
        return ""
    t, owner, key, act, target, rank = actions[0]
    spells = {
        "corner-pair": ("Dimension Door", 4),
        "linked-return": ("Teleport", 7),
        "border-flight": ("Etherealness", 8),
    }
    if owner != "wizard" or 6 * t != end or act not in spells:
        return ""
    spell, base = spells[act]
    if rank < base or spell not in b["begin"]["prepared"][0] or not g["team"][0][0]:
        return ""
    if [r for r in b["paid"] if r[2] >= end] != [[key, owner, end, rank, spell]]:
        return ""
    if any(r[4] >= end for r in b["reactions"]):
        return ""
    if any(
        e["type"] not in ("initiative-dice", "pc-turn", "border-flight")
        for e in b["effects"]
        if e["at"] >= end
    ):
        return ""
    if [
        e["id"]
        for e in b["effects"]
        if e["at"] == end and e["type"] == "initiative-dice"
    ] != ["wizard"]:
        return ""
    if any(v[2:5] != v0 for v, v0 in zip(b["end"], g["team"], strict=True)):
        return ""
    # Existing proof of a reserved position at 11a. The live engine did
    # not roll an arrival or a save, perform any other action or borrow gear.
    if act != "border-flight":
        if not old.before_contact(b) or loc["spirit"] != "nowhere":
            return ""
        if loc["approach"] < 20 or loc["approach"] + 10 >= 20 + b["q"]["tail"]:
            return ""
        if act == "linked-return" and (
            "shard" not in b["prefix"] or b["prefix"]["shard"]["at"] >= b["epoch"]
        ):
            return ""
        if not all(p == NORTH for p in b["sites"].values()):
            return ""
        return spell
    shift = b["finishState"].get("escaped")
    if not shift or shift["action"] != key or shift["when"] != b["epoch"] + end:
        return ""
    if target == "north":
        # All are through the door; the warning was issued by the scout
        # while the mage remained on the far side of the closed panel.
        if (
            rank != 9
            or not loc["embodied"]
            or loc["offset"] != 0
            or not loc["warning"]
            or not all(v == NORTH for v in loc["sites"])
        ):
            return ""
        if not any(
            e["type"] == "panel"
            and e["closing"]
            and e["observedNorth"]
            and e["at"] < end
            for e in b["effects"]
        ):
            return ""
    elif target == "south":
        if rank != 8 or loc["embodied"] or loc["sites"] != [SOUTH] * 3 + [NORTH]:
            return ""
        if loc["following"] and loc["approach"] + 10 >= 20 + b["q"]["tail"]:
            return ""
    else:
        return ""
    return spell


def direct(b):
    if "goal" not in b:
        # A lost screen need not undo irreversible outcomes already
        # earned. Nothing about success after the interruption is assumed.
        r = b["prefix"].get("response", {})
        loss = r.get("loss", {})
        disabled = loss.get("disabledAt")
        stop = disabled is not None and disabled < r["start"] + 30
        body = loss.get("world") in ("dead-no-vessel", "dead-after-return")
        mask = ("Y" if stop else "?") + "?" + ("Y" if body else "?")
        return mask, mask, mask, ""
    loc = b["goal"]["local"]
    shifted = loc.get("escaped")
    strict, rally, _ = old.raw(b)
    if shifted:
        if shifted["side"] == "south":
            safety = ("?" if loc["embodied"] else "Y") if timely(b) else "-"
        else:
            safety = "Y" if timely(b) else "-"
        strict = strict[0] + safety + strict[2]
        met = b["post"]["meeting"]
        rally = (
            strict
            if met is not None and met - b["epoch"] < b["withdrawal"]["deadline"]
            else strict[0] + "-" + strict[2]
        )
    proof = final_cast(b)
    current = strict[0] + "Y" + strict[2] if proof else strict
    return current, strict, rally, proof


def compatible(real, alternate):
    return alternate[1] == "Y" and all(
        real[k] != "Y" or alternate[k] == "Y" for k in (0, 2)
    )


def report(b, alternate=None):
    current, strict, rally, proof = direct(b)
    choice = ""
    if (
        alternate is not None
        and current[1] != "Y"
        and alternate["finishState"]["escaped"]
    ):
        from .shelter_audit import branch

        branch(b, alternate)
        better = direct(alternate)[0]
        if compatible(current, better):
            choice = alternate["finishState"]["escaped"]["side"]
    main = current[0] + "Y" + current[2] if choice else current
    require(not (choice and proof), "double credit")
    return (
        {"main": main, "observed": current, "strict": strict, "rally": rally},
        proof,
        choice,
    )
