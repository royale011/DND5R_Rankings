"""Real return draws. Different approaches to the same table entry stay separate."""

from collections import Counter

from . import roving as source
from . import roving_alert as table
from . import roving_audit as earlier
from .chain_catalog import require
from .validation import digest


def die(q, index, faces):
    # Same v1 domain as the recorded table. Reject a short last bucket on d3 and d6.
    require(faces in (3, 4, 6) and index >= 0, "unregistered die")
    if faces == 4:
        return source.face(q, index)
    base = ["2E/roam/v1", q["level"], q["seed"], "party", "g31-g33", 1, index]
    for i in range(16):
        n = int(digest(base + ([i] if i else []))[:8], 16)
        if n < 2**32 - 2**32 % faces:
            return 1 + n % faces
    raise ValueError("unresolved rejection")


def draw(q, e):
    if not e:
        return "before", ()
    if not e.rolls("vacant"):
        return "posted", ()
    row = table.draw(e, q["level"], q["seed"])
    require(
        e.alert == 0
        and e.reasons == ("reentry",)
        and row["a"] == die(q, 0, 4)
        and row["b"] == die(q, 1, 4),
        "different table",
    )
    group = row["detail"]
    dice = ()
    if group == "thayan":
        sub = tuple(die(q, i, 4) for i in (2, 3))
        require(sum(sub) in (3, 4), "new Thayan patrol")
        dice = (*sub, die(q, 6, 3))
    if group in ("thayan", "undead", "escort", "Gnoll", "Orc", "link"):
        dice += tuple(die(q, i, 6 if group == "link" else 4) for i in (4, 5))
    return group, dice


def column(group, dice, variant="standard"):
    require(
        variant == "standard"
        or variant == "slow"
        and group == "undead"
        or variant == "apart"
        and group == "escort",
        "unpaired formation",
    )
    n = sum(dice[-2:])
    if group in ("Gnoll", "Orc"):
        types = [group] * n
    elif group in ("Troll", "Wight"):
        types = [group]
    elif group == "escort":
        types = ["Thayan Apprentice"] + ["Thayan Warrior"] * 4 + ["Commoner"] * n
    elif group == "link":
        types = ["Dread Warrior"] + ["Zombie"] * n
    elif group == "undead":
        types = ["Wight"] + ["Zombie" if variant == "slow" else "Skeleton"] * n
    elif group == "thayan":
        types = (
            ["Deathlock Wight"]
            + ["Thayan Apprentice"] * dice[2]
            + ["Thayan Warrior"] * n
        )
    else:
        require(group in ("before", "none", "posted"), "unknown patrol")
        return []
    roster = []
    counts = Counter()
    for name in types:
        counts[name] += 1
        roster.append(
            {"id": f"roaming-{name.replace(' ', '-')}-{counts[name]}", "type": name}
        )
    return roster


def cases(base):
    for (mode, level, seed), v in sorted(base.items()):
        e = earlier.crossing(v)
        group, dice = draw(v["q"], e)
        variants = ["standard"]
        if group == "undead":
            variants.append("slow")
        if group == "escort":
            variants.append("apart")
        for variation in variants:
            people = column(group, dice, variation)
            spec = {
                "rule": "vacant",
                "kind": group,
                "formation": variation,
                "people": people,
            }
            yield (
                (mode, level, seed, variation),
                e,
                group,
                dice,
                (
                    v["q"]
                    | {"lag": 3600, "dispatch": mode, "detail": spec, "aim": True}
                    if e
                    else None
                ),
            )
