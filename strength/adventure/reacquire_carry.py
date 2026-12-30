"""Two people retreat together. Begin at the first changed action, not at the old outcome."""

from . import night_grid as g
from . import watchhouse_street as street
from .chain_catalog import require
from .grid_policy import consistent
from .museum_floor import die
from .reacquire_sight import END, GROUND, SIDE


def follow(
    seed, n, alt, song, x, r, record, s, profile, hero, *, carrier_only=False, patrol=5
):
    require(
        record["result"] in ("move", "separate") and record["drag"] > 0, "no pickup"
    )
    when = record["time"]
    line = street.path(x)
    history = r["actions"]
    at = next(i for i, e in enumerate(history) if e[:3] == [when, "withdraw", 0])
    until = len(history) if s.late else at + 1
    # Do not read a future hold, fatigue save, signal or escape.
    if s.late:
        require(when == r["at"], "late snapshot")
    state = next(
        e[-1] for e in reversed(history[:until]) if e[1] in ("walk", "dash", "withdraw")
    )
    runner, guard = record["at"] + record["drag"] // 5, record["guard"]
    require(state[2] == 5 and record["cost"] <= profile["speed"], "unpaid rescue")
    loss = [0, state[3]]
    used = [0, state[1]]
    # The first helper action has been used to take a willing ally.
    available = 1 if not (x["spentV13"] or x["spent"]) and song else 0
    for e in history[:until]:
        if e[1] == "give":
            available = 2
        if e[1] == "spend":
            available = 0
    clock = when
    rows = []

    def done(why):
        return {
            "stop": why,
            "at": clock,
            "positions": [runner, runner + 1, guard],
            "rush": used,
            "wear": loss,
            "trace": rows,
        }

    def dash(w):
        used[w] += 1
        bonus = 1 if w else profile["conSave"]
        key = "aid/chase/1/con" if w else "trail/escort/save"
        roll = None
        if used[w] > 3 + (1 if w else profile["con"]):
            roll = die(seed, n, f"{key}/{used[w]}")
            loss[w] += int(roll + bonus - 2 * loss[w] < 10)
        rows.append([clock, "dash", w, used[w], roll, loss[w]])

    for k in range(END):
        if loss[1] >= 5:
            return done("guard-out" if runner - guard > 1 else "adjacent")
        if k or s.late:
            clock += 6
            pace = profile["speed"] - 5 * loss[0]
            cells = min(END - runner - 1, pace * 2 // 10)
            if cells <= 0:
                return done("route-end")
            prev = runner
            runner += cells
            consistent(
                g.cost(line[prev + 1 : runner + 2], alt) * 2 == 10 * cells
                and g.cost(line[prev : runner + 1], alt) == 5 * cells,
                "lost load",
            )
            rows.append([clock, "pull", prev, runner, cells * 10, pace])
            if cells * 10 > pace:
                dash(0)
            if loss[0] >= 5:
                return done("both-out")
        before = guard
        pace = 30 - 5 * loss[1]
        fee = 0
        while guard + 1 < runner:
            cost = g.cost(line[guard : guard + 2], alt)
            if fee + cost > pace * (1 + (loss[1] < patrol)):
                break
            guard += 1
            fee += cost
        rows.append([clock, "pursue", before, guard, fee, pace])
        if fee > pace:
            dash(1)
        if loss[1] >= 5:
            return done("guard-out" if runner - guard > 1 else "adjacent")
        if guard + 1 == runner and fee <= pace:
            if guard < GROUND:
                return done("on-line")
            j = (clock - r["release"]) // 6
            roll = die(seed, n, f"watch/rope/grab/{j}")
            total = roll + max(hero["saves"]) - 10
            gift = 0
            if total < 11 and available:
                gift = die(
                    seed,
                    n,
                    "night/bardic/three" if available == 1 else "trail/street/three",
                    6,
                )
                available = 0
            rows.append([clock, "grab", roll, gift, total + gift >= 11])
            if total + gift < 11:
                return done("caught")
        # The helper and runner remain together. A single success
        # cannot conceal a second visible person.
        if runner > guard + 1 and any(before < c < runner for c in SIDE):
            ok = True
            for who, bonus in (
                ("escort", profile["stealth"] - 2 * loss[0]),
                ("runner", hero["stealth"] - 10),
            ):
                if carrier_only and who == "runner":
                    continue
                label = "trail/escort/hide" if who == "escort" else "watch/hide"
                rolls = [die(seed, n, f"{label}/{clock}/{j}") for j in range(2)]
                value = min(rolls) + bonus
                rows.append([clock, "conceal", who, rolls, value])
                ok = ok and value > 12
            if ok:
                return done("concealed")
        if runner + 1 >= END:
            return done("route-end")
    raise ValueError("loop in finite retreat")
