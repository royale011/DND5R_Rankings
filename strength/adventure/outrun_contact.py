"""Resolution of a physical contact. No inference from a grab to an arrest or a safe exit."""

from dataclasses import dataclass

from . import reacquire_sight as sight
from .chain_catalog import require
from .grid_policy import consistent
from .museum_floor import die
from .outrun_bounds import speed
from .watchhouse_rules import melee


@dataclass(frozen=True)
class Approach:
    brace: bool = False
    release: bool = False
    restore: bool = False
    spear: bool = True


CASES = {
    "both": Approach(),
    "brace": Approach(brace=True),
    "step": Approach(release=True),
    "cure": Approach(restore=True),
    "unarmed": Approach(spear=False),
}
FLOOR = sight.GROUND


def due(phase):
    return phase["stop"] in ("contested", "held-after-stop", "rope-contact") or (
        phase["stop"] == "street-contact"
        and any(
            e[0] == phase["at"] and e[1] == "grab" and e[3] for e in phase["actions"]
        )
    )


def clock(key, x, phase, choice, *, policy):
    """Play from the unspent action. Stop once a real follow-up attempt
    has succeeded or failed to keep contact, or a new route is needed.
    """
    require(due(phase), "no open grip")
    seed, n, _mode, song = key
    t = phase["at"]
    runner = phase["runner"]
    sentry = phase["guard"]
    consistent(sentry + 1 == runner and sentry >= sight.RIM, "initial separation")
    wear = phase["wear"].copy()
    rush = phase["rush"].copy()
    left = int(song == "grasp" and not (x["spent"] or x["spentV13"]))
    for e in phase["actions"]:
        if e[1] == "give":
            left = 2
        if e[1] == "spend":
            left = 0
    hp = x["hp"]
    slots = 2 - x["heals"]
    tries = phase["holds"]
    shots = 0
    events = []
    danger = any(e[1] == "escape" for e in x["steps"] + phase["actions"])
    held = phase["stop"] != "rope-contact"

    def emit(verb, *args):
        events.append([t, verb, *args])

    def finish(why):
        return {
            "stop": why,
            "events": events,
            "runner": runner,
            "guard": sentry,
            "hp": hp,
            "wear": wear,
            "dashes": rush,
            "slots": slots,
            "at": t,
            "spent": tries - phase["holds"],
            "strikes": shots,
            "grip": held,
        }

    def test(kind, label, mod, dc):
        nonlocal left
        roll = die(seed, n, label)
        bonus = mod - 2 * wear[0]
        add = 0
        if (
            roll + bonus < dc
            and left
            and (left != 1 or t < 9006)
            and (kind in ("escape", "save") or policy.gift in ("early", "save"))
        ):
            add = die(
                seed, n, "night/bardic/three" if left == 1 else "trail/street/three", 6
            )
            emit("spend", left, add)
            left = 0
        emit(kind, label, roll, bonus, add, dc)
        return roll + bonus + add >= dc

    def catch():
        nonlocal held
        consistent(sentry + 1 == runner, "not adjacent")
        if sentry < FLOOR and not choice.brace:
            emit("need-hands", sentry)
            return
        # A lantern can be set down at the lip. One hand for the
        # support and one for a stopped grab in the braced comparison.
        phase_no = (t - phase["release"]) // 6
        held = not test("save", f"watch/rope/grab/{phase_no}", 5, 11)
        emit("grasp", held, sentry, runner)

    def subdue():
        nonlocal hp, shots
        require(
            danger and held and runner - 1 == sentry and sentry >= FLOOR,
            "no ground contact",
        )
        shots += 1
        key = f"outrun/strike/{shots}"
        face = die(seed, n, key)
        hit = face == 20 or face != 1 and face + 3 - 2 * wear[1] >= 13
        damage = 0
        if hit:
            damage = (
                1 + sum(die(seed, n, f"{key}/{i}", 6) for i in range(1 + (face == 20)))
                if choice.spear
                else 2
            )
        hp, out = melee(hp, damage, nonlethal=True)
        emit("strike", shots, face, damage, hp, out)
        return out

    def advance(i, start, limit, allowance):
        here = start
        paid = 0
        while here < limit:
            cost = (
                0 if choice.release and here == FLOOR - 1 else 10 if here < FLOOR else 5
            )
            if paid + cost > allowance:
                break
            paid += cost
            here += 1
        emit("walk", i, start, here, paid, allowance)
        if paid > speed(wear[i]):
            require(wear[i] < 5, "new Dash after dropping out")
            rush[i] += 1
            r = None
            if rush[i] > (4 if i else 5):
                label = f"aid/chase/{i}/con/{rush[i]}"
                if not i:
                    passed = test("endurance", label, 2, 10)
                else:
                    r = die(seed, n, label)
                    passed = r + 1 - 2 * wear[1] >= 10
                wear[i] += int(not passed)
            emit("dash", i, rush[i], r, wear[i])
        return here, paid

    # In contested, the last runner action was already an unsuccessful
    # escape, but the guard has not had its action yet.
    if phase["stop"] == "rope-contact":
        last = phase["actions"][-1]
        require(
            last[1:3] == ["walk", 1]
            and last[5] <= speed(wear[1])
            and last[7] == "move",
            "no hand or action",
        )
        catch()
    elif phase["stop"] == "contested":
        require(
            phase["actions"][-1][1] == "escape" and not phase["actions"][-1][-1],
            "not resistance",
        )
        danger = True
        if subdue():
            return finish("knockout")

    while t + 6 < 21600:
        t += 6
        ready = not held
        if held:
            if sentry >= FLOOR and choice.restore and slots and hp <= 6:
                # This is only tested on the pavement, with both hands
                # free after the hand-off and a real remaining slot.
                slots -= 1
                rolls = [
                    die(seed, n, f"watch/cure/{1 - slots}/{j}", 8) for j in range(2)
                ]
                hp = min(12, hp + sum(rolls) + 3)
                emit("heal", rolls, hp, slots)
            else:
                tries += 1
                held = not test("escape", f"watch/rope/free/{tries}", 3, 11)
                danger = True
        if held:
            if sentry < FLOOR:
                # Maintaining both grips does not grant a third hand.
                # A guard can instead release and keep following.
                if runner >= FLOOR:
                    emit("release-guard", sentry)
                    held = False
                else:
                    emit("hang", sentry)
            elif danger and subdue():
                return finish("knockout")
            if held:
                continue
            # Voluntary release at the end of the sentry's turn.
            continue
        if runner == sight.END:
            return finish("street-limit")
        pace = speed(wear[0])
        run = ready and wear[0] < policy.pace
        old = runner
        runner, _paid = advance(0, runner, sight.END, pace * (1 + run))
        if runner == old and runner < FLOOR:
            return finish("still-on-line")
        cap = speed(wear[1])
        if wear[1] >= 5:
            return finish("guard-out")
        sentry, spent = advance(
            1, sentry, runner - 1, cap * (1 + (wear[1] < policy.patrol))
        )
        if wear[1] >= 5:
            return finish("guard-out")
        if sentry + 1 == runner and spent <= cap:
            catch()
        if held:
            continue
        if sentry >= FLOOR or runner > FLOOR:
            return finish("separated" if runner > sentry + 1 else "adjacent")
    return finish("time-open")
