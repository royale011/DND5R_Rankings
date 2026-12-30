"""Audit a zero-lookahead pace bound, the measured action and its two-team witness."""

from . import grid_policy as grid
from . import outrun_bounds as proof
from . import reacquire_audit as gate
from . import reacquire_replay as replay
from . import reacquire_sight as sight
from .chain_catalog import require
from .museum_floor import die


def bounds():
    count = 0
    for d in range(5, 250, 5):
        for runner in range(5, 65, 5):
            for guard in range(5, 65, 5):
                for reach in (5, 10, 15):
                    for first in (False, True):
                        x = proof.Lead(d, runner, guard, reach)
                        grid.consistent(
                            proof.arrival(x, moves_first=first)
                            == proof.witness(x, moves_first=first),
                            "initiative bound",
                        )
                        count += 1
    return count


def stride(key, x, r, arm, rule, cards):
    gate.check(key, x, r, rule, extra=1, layout="open")
    if arm != "stride":
        return
    seed, n, mode, song = key
    # An independent extended replay is a check only. Verify the
    # frozen prefix; do not use its next turn or random outcomes.
    other = replay.chase(
        seed,
        n,
        mode == "alternating",
        song,
        x,
        cards["Ranger"],
        rule,
        extra=1,
        layout="open",
    )
    before = [e for e in other["actions"] if e[0] <= r["at"] and e[1] != "seek"]
    require(
        before == [e for e in r["actions"] if e[1] != "seek"]
        and r["ticks"] == [e for e in other["ticks"] if e[0] <= r["at"]],
        "stride mismatch",
    )


def local(key, x, r, c, candidate):
    seed, n, _mode, _song = key
    p = [r["runner"], r["guard"]]
    wear = r["wear"].copy()
    busy = set()
    rolls = set()
    hp = x["hp"]
    slots = 2 - x["heals"]
    charge = None
    used = False
    last = r["at"]
    out = False
    for when, verb, *v in c["events"]:
        require(
            not out and last <= when <= last + 6 and (when - last) % 6 == 0,
            "incorrect turn",
        )
        if verb in ("strike", "heal", "escape", "grasp", "dash"):
            actor = 1 if verb in ("strike", "grasp") else 0 if verb != "dash" else v[0]
            require((when, actor) not in busy, "extra action")
            busy.add((when, actor))
        if verb == "walk":
            actor, a, b, paid, budget = v
            require(b >= a == p[actor] and (when, actor) not in rolls, "bad mover")
            steps = sum(
                0 if candidate.release and j == 65 else 10 if j < 66 else 5
                for j in range(a, b)
            )
            grid.consistent(
                paid == steps and paid <= budget <= 2 * proof.speed(wear[actor]),
                "climbing cost",
            )
            rolls.add((when, actor))
            p[actor] = b
            grid.consistent(p[1] < p[0], "overlap")
        elif verb == "grasp":
            grid.consistent(
                v[1:] == [p[1], p[0]] and p[1] + 1 == p[0], "remote contact"
            )
            require(candidate.brace or p[1] >= sight.GROUND, "third hand")
        elif verb == "strike":
            j, face, dmg, hp2, knocked = v
            require(p[1] >= 66 and p[0] == p[1] + 1, "unpaid attack")
            k = f"outrun/strike/{j}"
            amt = (
                (1 + sum(die(seed, n, f"{k}/{u}", 6) for u in range(1 + (face == 20))))
                if candidate.spear
                else 2
            )
            if face != 20 and face + 3 - 2 * wear[1] < 13:
                amt = 0
            require(
                face == die(seed, n, k)
                and dmg == amt
                and hp2 == max(1, hp - amt)
                and knocked == (amt >= hp),
                "changed strike",
            )
            out, hp = knocked, hp2
        elif verb == "heal":
            require(
                candidate.restore
                and slots > 0
                and hp <= 6
                and p[1] >= 66
                and v[0]
                == [die(seed, n, f"watch/cure/{2 - slots}/{j}", 8) for j in range(2)]
                and v[1] == min(12, hp + sum(v[0]) + 3)
                and v[2] == slots - 1,
                "unpaid healing",
            )
            slots -= 1
            hp = v[1]
        elif verb == "dash":
            w, j, face, level = v
            if w and j > 4:
                require(die(seed, n, f"aid/chase/1/con/{j}") == face, "new endurance")
            require(wear[w] <= level <= 5 and wear[w] < 5, "chase after dropout")
            wear[w] = level
        elif verb == "spend":
            require(
                not used
                and charge is None
                and v[1]
                == die(
                    seed,
                    n,
                    "night/bardic/three" if v[0] == 1 else "trail/street/three",
                    6,
                ),
                "double die",
            )
            used = True
            charge = v[1]
        elif verb in ("escape", "save", "endurance"):
            require(
                die(seed, n, v[0]) == v[1]
                and v[2] == {"escape": 3, "save": 5, "endurance": 2}[verb] - 2 * wear[0]
                and (charge or 0) == v[3],
                "wrong test",
            )
            charge = None
        else:
            require(
                verb in ("hang", "need-hands", "release-guard"), "unknown grip event"
            )
        last = when
    require(
        hp == c["hp"]
        and slots == c["slots"]
        and wear == c["wear"]
        and out == (c["stop"] == "knockout")
        and last == c["at"]
        and charge is None,
        "wrong outcome",
    )
