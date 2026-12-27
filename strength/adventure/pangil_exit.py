"""Continue the round after the fourth blister. Exit, death and open are distinct."""

import copy
import json
import sys
from collections import Counter
from fractions import Fraction as F
from itertools import product
from pathlib import Path

from strength.adventure import pangil_clash as clash
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import read, require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

PUBLIC = ROOT / "docs/work-notes/pangil-exit-20261227"
SOURCE = clash.base
CASES = (
    "watch",
    "revive",
    "early",
    "revivePause",
    "reviveDirect",
    "stand",
    "wall",
    "split",
    "wallPause",
    "wallDirect",
)
ARMS = ("cease", "known", "sky", "appeal", "release", "door")


class After(clash.Fight):
    def action(self, i):
        super().action(i)
        self.last = i


def trace(m, seed, role, key, *, edition="XMM"):
    at, wait, hold, strong, stun, arcs, inspect, *extra = clash.SCENES[key]
    state = After(
        m,
        seed,
        role,
        potent=strong,
        stance=SOURCE.Stand(at, wait, hold),
        stun=stun,
        breath=arcs,
        study=inspect,
        intervene=extra[2] if extra else "stop",
        covered=extra[3] if len(extra) > 3 else 0,
        edition=edition,
    )
    return state, state.finish()


def recovery(state, s, tag):
    if s.dying:
        d = state.draw.number(tag, 20)
        if s is state.boss and d < 10 and state.resistance:
            state.resistance -= 1
            d = 10
        s.death_save(d)


def cleared(s):
    return bool(s.hp or s.stable) and not s.dead


def continue_turn(first, option):
    require(
        option in ARMS and not any(first.root) and not first.boss.dead, "missing rescue"
    )
    # No access to later events during selection. Simultaneous controls
    # each start with their own copy; no shared consumption or decision.
    state = copy.copy(first)
    state.team = {i: copy.copy(z) for i, z in first.team.items()}
    state.boss = copy.copy(first.boss)
    state.slots = {k: list(v) for k, v in first.slots.items()}
    state.counter = first.counter.copy()
    state.swallowed = set(first.swallowed)
    state.place = first.place.copy()
    state.reactions = first.reactions.copy()
    body = state.boss
    sky = option in ("sky", "appeal", "release", "door")
    # 'known' tests no safe route beyond the recorded footprint. We
    # do not run extra shots against a mobile dragon with an unknown exit.
    cease = (
        state.truce
        or option == "cease"
        or state.stance.hold == "hold"
        and state.stance.warning
    )
    can_speak = not state.asked
    second = option in ("appeal", "release", "door")
    altitude = 0
    shot = words = helped = hands = out = lost = 0
    fallen = protected = jump = 0
    goal = "open"
    # The actor destroying the last blister has just finished a turn.
    if (
        sky
        and not cease
        and body.hp
        and not body.prone
        and not state.stunned
        and state.legendary
        and not (option == "release" and state.swallowed)
        and option != "door"
    ):
        altitude += 30
        state.legendary -= 1
    remaining = state.order[state.order.index(state.last) + 1 :]
    # Six rounds covers a straight climb. Passing 400 ft is required,
    # not just leaving normal range. No gained height for a fallen dragon.
    for offset in range(7):
        state.round = first.round + offset
        actors = state.order if offset else remaining
        for i in actors:
            if body.dead:
                goal = "dead"
                break
            if cease and cleared(body):
                goal = "safe"
                break
            if not sky and not cease and body.hp:
                break
            if i == 4 and state.round < state.stance.arrived:
                continue
            if i < 4 and state.team[i].dead:
                continue
            if i == 5:
                state.legendary = 3
                recovery(state, body, f"{state.round}/dragonSave")
                for j in sorted(state.swallowed):
                    person = state.team[j]
                    if not person.dead:
                        state.damage(
                            j, state.draw.dice(f"{state.round}/inside/{j}", 3, 6)
                        )
                        lost += int(person.dead)
                if body.dead:
                    goal = "dead"
                    break
                if body.hp and not state.stunned:
                    if not sky and not cease:
                        # No flight corridor measured. Do not grant or
                        # deny escape on the basis of the map edge.
                        break
                    using = option == "release" and state.swallowed and not altitude
                    if using:
                        out += sum(not state.team[k].dead for k in state.swallowed)
                        state.swallowed.clear()
                    altitude += 60 + 60 * int(not using) - 30 * int(body.prone)
                    body.prone = False
                state.stunned = False
            elif i == 4:
                if not cease:
                    shots = state.counter["volley"]
                    state.hunters()
                    shot += state.counter["volley"] - shots
                    if altitude and not body.hp:
                        fallen += 1
                        # Check only the wizard's own current reaction and slot.
                        # No help from the far side of total cover.
                        wizard = next(
                            (
                                j
                                for j, n in enumerate(state.names)
                                if n == "Wizard" and state.seen(j)
                            ),
                            None,
                        )
                        if (
                            not body.dead
                            and altitude <= 60
                            and wizard is not None
                            and state.reactions[wizard]
                            and state.pay("Wizard", 1)
                        ):
                            state.reactions[wizard] = False
                            protected += 1
                        elif not body.dead:
                            body.harm(
                                state.draw.dice(
                                    f"fall/{state.round}", min(20, altitude // 10), 6
                                )
                            )
                        altitude = 0
            else:
                p = state.team[i]
                state.reactions[i] = True
                recovery(state, p, f"{state.round}/person/{i}/save")
                if not p.hp:
                    continue
                n = state.names[i]
                if i in state.swallowed:
                    # After takeoff no new side route is presumed safe.
                    if (
                        n == "Wizard"
                        and state.escape != "blocked"
                        and altitude <= 450
                        and state.pay(n, 4)
                    ):
                        state.teleport(i, None, f"exit/{state.round}/{i}")
                        out += int(i not in state.swallowed)
                    continue
                if (
                    option == "door"
                    and n == "Wizard"
                    and not cease
                    and not altitude
                    and body.hp
                    and not state.swallowed
                    and not state.stunned
                    and clash.gap(state.mode, state.dragon, state.place[i]) <= 5
                    and state.pay(n, 4)
                ):
                    # A separate control: the dragon actually agrees and
                    # both destination spaces have already been verified.
                    # Adjacent at cast. No ally is left in its gullet.
                    clash.grid.consistent(
                        clash.gap(state.mode, state.dragon, state.place[i]) <= 5,
                        "out of approach range",
                    )
                    jump = 1
                    goal = "beyond"
                    break
                if n == "Druid" and not body.hp and not body.dead:
                    # Healing Word has no willingness restriction. The
                    # dragon is on the ground and in sight in this test.
                    slot = state.pay(n, 1)
                    if slot:
                        helped += 1
                        body.heal(
                            5 + state.draw.dice(f"after/{state.round}/aid", 2 * slot, 4)
                        )
                # A paid, separate address after visible relief; no new
                # words justify a retry without a meaningful change.
                if (
                    not cease
                    and state.round >= state.stance.arrived
                    and not state.wall
                    and (can_speak or second)
                    and body.hp
                    and state.linked
                ):
                    speakers = [k for k in range(4) if state.seen(k)]
                    if not speakers:
                        continue
                    mods = {
                        "Rogue": 4,
                        "Ref": 2,
                        "Fighter": -1,
                        "Wizard": -1,
                        "Druid": 0,
                    }
                    lead = max(speakers, key=lambda x: (mods[state.names[x]], -x))
                    if i == lead:
                        tag = f"after/{n}/persuade"
                        die = state.draw.number(tag, 20)
                        total = (max(10, die) if n == "Rogue" else die) + mods[n]
                        words += 1
                        cease = total >= 20
                        can_speak = second = False
                elif (
                    not body.hp
                    and not body.dead
                    and body.dying
                    and clash.gap(state.mode, state.dragon, state.place[i]) <= 5
                ):
                    # A character can stabilize a down rescue target. No
                    # HP for first aid; no instantaneous getaway.
                    hands += 1
                    if (
                        state.draw.number(f"after/{state.round}/{i}/medicine", 20)
                        + {"Rogue": 2, "Wizard": 1, "Fighter": 3, "Ref": 2, "Druid": 5}[
                            n
                        ]
                        >= 10
                    ):
                        body.stabilize()
            if body.dead:
                goal = "dead"
                break
            if cease and cleared(body):
                goal = "safe"
                break
            if (
                i != 5
                and sky
                and body.hp
                and not body.prone
                and not state.stunned
                and state.legendary
                and not (option == "release" and state.swallowed and not altitude)
                and not (
                    option == "door"
                    and not altitude
                    and not state.swallowed
                    and any(
                        n == "Wizard" and state.seen(j)
                        for j, n in enumerate(state.names)
                    )
                    and any(state.slots["Wizard"][3:])
                )
            ):
                # The dragon can use Nimble Glide only after another
                # creature's turn. Do not grant flight before an optional
                # voluntary release on its first turn after recovery.
                altitude += 30
                state.legendary -= 1
            if altitude > 400:
                goal = "beyond"
                break
        else:
            continue
        break
    if goal == "open" and cease and cleared(body):
        goal = "safe"
    return {
        "safe": int(goal == "safe"),
        "flew": int(goal == "beyond" and not jump),
        "transport": jump,
        "fell": fallen,
        "protected": protected,
        "openAfter": int(goal == "open"),
        "lostAfter": int(goal == "dead"),
        "wake": helped,
        "hands": hands,
        "shots": shot,
        "again": words,
        "inside": sum(not state.team[i].dead for i in state.swallowed),
        "out": out,
        "digestion": lost,
    }


def replay(edition="XMM"):
    require(edition in SOURCE.monsters.BOOKS, "unreviewed hunters")
    records = data(
        clash.PUBLIC / ("contact.csv" if edition == "XMM" else "contact-2014.csv")
    )
    frozen = {
        (q["mode"], q["plan"], q["replaced"], int(q["batch"])): q for q in records
    }
    out = []
    for mode, scenario, role in product(
        clash.grid.MODES, CASES, ("none", *SOURCE.TEAM)
    ):
        before = [Counter() for _ in range(3)]
        terminal = {(option, b): Counter() for option, b in product(ARMS, range(3))}
        for t, seed in enumerate(SOURCE.SEEDS):
            state, stop = trace(mode, seed, role, scenario, edition=edition)
            for b in (t // 512, 2):
                before[b].update(stop)
            if not stop["cleared"]:
                continue
            for option in ARMS:
                row = continue_turn(state, option)
                for b in (t // 512, 2):
                    terminal[option, b].update(row)
        for (option, b), v in terminal.items():
            base = before[b]
            expected = frozen[mode, scenario, role, b]
            require(
                all(int(expected[k]) == z for k, z in base.items())
                and v["safe"]
                + v["flew"]
                + v["transport"]
                + v["openAfter"]
                + v["lostAfter"]
                == base["cleared"],
                "different initial fight",
            )
            out.append(
                dict(
                    mode=mode,
                    case=scenario,
                    replaced=role,
                    batch=b,
                    policy=option,
                    n=base["n"],
                    cleared=base["cleared"],
                    settled=v["safe"] + v["flew"] + v["transport"],
                    dead=base["deadDragon"] + v["lostAfter"],
                    unknown=base["separated"] + base["late"] + v["openAfter"],
                    **v,
                    rankEligible=False,
                )
            )
    return out


def credit(rows):
    """The confirmed 1/4 and two controls within the rescue half only.
    No arrival at town or accepted report is inferred."""
    task = SOURCE.current(10, "pangil")
    require(
        dict(task.parts) == {"report": F(1, 2), "cleared": F(1, 8), "saved": F(3, 8)},
        "unreviewed rescue terms",
    )
    table = {
        (q["mode"], q["case"], q["replaced"], q["batch"], q["policy"]): q for q in rows
    }
    require(len(table) == len(rows), "reused result")
    out = []
    for (m, day, role, b, policy), q in table.items():
        if role == "none":
            continue
        team = table[m, day, "none", b, policy]
        n = q["n"]
        for portion in (F(0), F(1, 4), F(1)):

            def score(z, f=portion, size=n):
                # When the dragon was alive at release, earlier progress
                # survives an actual later death in proportion to its share.
                lower = F(z["settled"] + f * (z["cleared"] - z["settled"]), 2 * size)
                upper = F(z["settled"] + z["unknown"] + f * z["lostAfter"], 2 * size)
                require(0 <= lower <= upper <= F(1, 2), "unbalanced trial")
                return lower, upper

            a, h = score(team)
            c, k = score(q)
            out.append(
                {
                    "mode": m,
                    "case": day,
                    "removed": role,
                    "batch": b,
                    "policy": policy,
                    "n": n,
                    "earlyShare": portion,
                    "primary": portion == F(1, 4),
                    "known": a,
                    "control": c,
                    "observed": a - c,
                    "minimum": a - k,
                    "maximum": h - c,
                    "rankEligible": False,
                }
            )
    return out


def build(out=None):
    previous = clash.PUBLIC / "evidence.json"
    c = json.loads(previous.read_bytes())
    require(
        c["code"] == sha(Path(clash.__file__).read_bytes())
        and c["reference"][2] == sha((clash.PUBLIC / "contact-2014.csv").read_bytes())
        and c["table"][2] == sha((clash.PUBLIC / "contact.csv").read_bytes()),
        "stale fight",
    )
    stat = [
        read("bestiary/bestiary-xmm.json", "/monster/465"),
        read("bestiary/bestiary-mm.json", "/monster/405"),
    ]
    require(all("100/400" in str(s["action"][-1]) for s in stat), "crossbow reach")
    meta = {
        "rankEligible": False,
        "previous": sha(previous.read_bytes()),
        "source": digest(stat),
        "code": sha(Path(__file__).read_bytes()),
    }
    if out is None:
        saved = json.loads((PUBLIC / "evidence.json").read_bytes())
        for (name, n, h), (target, count) in zip(
            saved.pop("reference"),
            (("flight-2014.csv", 1800), ("early-2014.csv.gz", 4320)),
            strict=True,
        ):
            require(
                name == target
                and n == count
                and sha((PUBLIC / name).read_bytes()) == h
                and len(data(PUBLIC / name)) == n,
                "changed legacy record",
            )
        name, n, h = saved.pop("table")
        extra, amount, stamp = saved.pop("control")
        require(
            extra == "early.csv.gz"
            and amount == 4320
            and sha((PUBLIC / extra).read_bytes()) == stamp
            and len(data(PUBLIC / extra)) == amount,
            "changed control",
        )
        require(
            saved == meta
            and name == "flight.csv"
            and n == 1800
            and h == sha((PUBLIC / name).read_bytes())
            and n == len(data(PUBLIC / name)),
            "escape changed",
        )
    else:
        require(
            not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
            "outside only",
        )
        rows = replay()
        require(
            all(z["n"] == z["settled"] + z["dead"] + z["unknown"] for z in rows),
            "missing rescue",
        )
        out.mkdir()
        meta["table"] = save(out, "flight", rows)
        meta["control"] = save(out, "early", credit(rows), compress=True)
        old = replay("MM")
        meta["reference"] = [
            save(out, "flight-2014", old),
            save(out, "early-2014", credit(old), compress=True),
        ]
        (out / "evidence.json").write_bytes(encode(meta))
        print(meta["table"])


if __name__ == "__main__":
    build(Path(sys.argv[1]) if len(sys.argv) > 1 else None)
