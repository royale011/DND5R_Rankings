"""Checks that are specific to the frozen 11c contact and two-room comparison."""

from functools import lru_cache
from hashlib import sha256

from . import passage_matched as paired
from . import passage_score as score
from .field_profiles import require

ORDER = ("wizard", "Trobriand", "ordinary-shell", "cleric", "warlock", "rogue")


@lru_cache(maxsize=32768)
def slot(seed, round0, actor):
    return int.from_bytes(
        sha256(f"4D/window/{seed}/{round0}/{actor}".encode()).digest()[:4], "little"
    )


@lru_cache(maxsize=8192)
def rolls(seed, t, n):
    dice = []
    i = 0
    while len(dice) < n:
        data = sha256(f"4D/11c/{seed}/{t}/{i}".encode()).digest()
        dice.extend(v % 6 + 1 for v in data if v < 252)
        i += 1
    return tuple(dice[:n])


def clock(q, arm, r):
    windows = [e for e in r["events"] if e["type"] == "initiative-dice"]
    if arm not in paired.ARMS:
        require(not windows, "mixed sampling")
        return
    require(
        windows
        and len(windows) <= 60
        and windows[-1]["round"] == r["round"] - (r["now"] == 60),
        "unobserved turn",
    )
    for i, e in enumerate(windows):
        t, j = divmod(i, 6)
        require(
            e["round"] == t
            and e["at"] == t * 6
            and e["id"] == ORDER[j]
            and e["slot"] == slot(q["seed"], t, ORDER[j]),
            "changed initiative stream",
        )


def vessel(q, arm, r):
    clock(q, arm, r)
    hp = 99
    stop = r["withdrawal"]["workshopDisabledAt"]
    swung = []
    actions = set()
    side = "-"
    assisted = 0
    count = 0
    stood = False
    for e in r["events"]:
        if e["type"] == "mage-stands":
            stood = True
        if e["type"] == "mage-spell":
            for target in e["effect"].get("targets", []):
                if target.get("id") == "Trobriand":
                    hp = max(0, hp - target["amount"])
                    if not hp:
                        side = "area"
        if e["type"] != "vessel-test":
            continue
        t = e["round"]
        require(
            arm != "plain"
            and e["id"] == "rogue"
            and e["room"] == "11c"
            and e["at"] == t * 6
            and t not in actions
            and 0 <= t < 3
            and e["hp"] == hp
            and hp > 0,
            "unbound role action",
        )
        actions.add(t)
        swung.append(e["action"])
        asleep = stop is None or stop > e["at"]
        require(
            e["asleep"] == asleep
            and e["stage"] == ("shell" if asleep else "body")
            and e["prone"] == (not stood),
            "wrong body state",
        )
        high = asleep or not stood
        low = e["down"]
        allies = e["allies"]
        require(
            not allies
            or (
                q["layout"] == "apart"
                and allies == ["cleric"]
                and not any(
                    v["id"] == "cleric" and v["at"] <= e["at"]
                    for v in r["withdrawal"]["arrivals"]
                )
            ),
            "borrowed ally",
        )
        faces = e["faces"]
        require(
            len(faces) == (2 if high != low else 1)
            and all(1 <= v <= 20 for v in faces),
            "wrong roll",
        )
        face = (max if high else min)(faces)
        # This packet's level 17 Rogue has Dex +5, proficiency +6.
        hit = face != 1 and face + 11 >= 12
        crit = hit and (face == 20 or asleep)
        require(
            (
                e["adv"],
                e["disadvantage"],
                e["face"],
                e["mod"],
                e["total"],
                e["hit"],
                e["critical"],
            )
            == (high and not low, low and not high, face, 5, face + 11, hit, crit),
            "wrong attack resolution",
        )
        base = e["baseDamage"]
        require(
            (7 <= base <= 13 if crit else 6 <= base <= 9) if hit else base == 0,
            "wrong basic damage",
        )
        double = 2 if crit else 1
        applies = (
            arm in ("with", "vessel")
            and hit
            and (e["adv"] or (bool(allies) and not e["disadvantage"]))
        )
        extras = rolls(q["seed"], t, 9 * double if applies else 0)
        hp = max(0, hp - base - sum(extras))
        require(
            tuple(e["extra"]) == extras
            and e["damage"] == base + sum(extras)
            and e["after"] == hp,
            "invented or lost feature dice",
        )
        if applies:
            count += 1
            assisted += int(not e["adv"])
        if not hp:
            side = e["stage"]
    main = [a[2] for a in r["orders"] if a[3] == "dagger-body"]
    require((not swung if arm == "plain" else swung == main), "missing 11c turn")
    if arm == "plain":
        require(r["objective"]["mageFree"] is True, "changed old outcome")
    else:
        # Destroying a vessel while its owner can still act elsewhere does
        # not stop the caster. No timed control is applied in these arms.
        stopped = stop is not None and not hp
        require(
            stopped
            == (not r["objective"]["mageFree"])
            == (r["freedom"]["freedom"] == "prevented")
            and (stop is None or r["freedom"]["hp"] == hp),
            "unearned or omitted mage goal",
        )
    return side, count, assisted


def before_stop(r):
    stop = r["withdrawal"]["workshopDisabledAt"]
    taken = []
    for x in r["checks"]:
        taken.append(
            tuple(
                x[k]
                for k in ("at", "actor", "target", "rank", "face", "total", "success")
            )
        )
        if x["success"]:
            break
    return stop, taken


def compare(left, right, matched):
    require(left["begin"] == right["begin"], "changed prep or personnel")
    if matched:
        require(before_stop(left) == before_stop(right), "unrelated work changed in 13")
    if not any(x.get("extra") for x in right["events"] if x["type"] == "vessel-test"):

        def ordinary(r):
            return {
                **r,
                "tape": None,
                "events": [x for x in r["events"] if x["type"] != "vessel-test"],
            }

        require(ordinary(left) == ordinary(right), "changed without using the ability")


def check_scope(q, name, main, alt):
    p = score.trials.anchor(name, main)
    if not p:
        return
    # A paid miss does not confer any suppression. It can witness the
    # separate access goal only after an attempt in the announced round.
    require(
        p["post"]["stopped"] or p["t"] == score.trials.LAST[name],
        "retrospective last turn",
    )
    a = main["observation"]
    b = alt["observation"]
    require(all(row["at"] < 30 for row in a["checks"] + b["checks"]), "expired check")
    if q["blocked"]:
        require(not b["withdrawal"]["all"], "closed control crossed")
