"""Commit street contact to the same actor, bonus and post-release recipient."""

from . import reacquire_batch as earlier
from . import reacquire_native as native
from . import reacquire_replay as replay
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest


def build(root, music):
    edition = native.build(root, music)
    plan = "grasp" if music else "none"
    require(edition.name == earlier.CODE[plan], "unknown ancestor")
    f = opened(edition)
    change(
        f,
        "museum.mjs",
        [
            (
                "a==='east-aisle'&&b==='upper-hall';",
                "a==='east-aisle'&&b==='upper-hall'||a==='street'&&b==='side';",
            ),
            (
                "(face+3>=ac)===(damage>0)",
                "(face===20||face!==1&&face+3-2*(arg[7]??0)>=ac)===(damage>0)",
            ),
            (
                "if(out){\n        need(item.holder===traveler",
                """if(arg.length===8){
        need(t>=rr.cut&&item.holder!==traveler&&[at(id),there].every(z=>['street','side'].includes(z))&&
          arg[7]===counts[3],'wrong guard contact');
      }else if(out){
        need(item.holder===traveler""",
            ),
            (
                "item.holder===traveler&&rolls.length===2",
                "(item.holder===traveler||t>=rr.cut&&['street','side'].includes(there))&&rolls.length===2",
            ),
        ],
    )
    return seal(root / "museum-code", f)


def extend(x, r, c, alt):
    """Convert the local continuation to world events, never to requested points."""
    line, _ = replay.segment(x, 1, "open")
    actions = list(r["actions"])
    ticks = list(r["ticks"])
    events = c["events"]
    orders = []
    hp = x["hp"]
    state = r["rush"] + r["wear"]
    who = [r["runner"], r["guard"]]
    for j, event in enumerate(events):
        t, k, *args = event
        if k == "walk":
            actor, start, end, fee, cap = args
            require(
                start == who[actor] and start <= end and 0 <= fee <= cap,
                "missing movement",
            )
            who[actor] = end
            for ix, place in ((66, "street"), (67, "side")):
                if start < ix <= end:
                    ticks.append(
                        [t, "predators-guard" if actor else "three", "move", place]
                    )
        if k == "spend":
            token, bonus = args
            tick, kind, key, roll, mod, extra, dc = events[j + 1]
            require(tick == t and bonus == extra, "wrong gift")
            actions.append(
                [
                    t,
                    "spend",
                    token,
                    "save" if kind == "endurance" else "grip",
                    key,
                    roll,
                    mod,
                    dc,
                    bonus,
                    roll + mod + bonus >= dc,
                ]
            )
        elif k == "dash":
            actor, count, roll, level = args
            state[actor] = count
            state[actor + 2] = level
            if actor == 0 and count > 5:
                roll = events[j - 1][3]
            actions.append([t, "dash", actor, roll, state.copy()])
        elif k == "strike":
            _, face, damage, hp, out = args
            orders.append(
                [
                    t,
                    "strike",
                    "predators-guard",
                    [
                        13,
                        face,
                        damage,
                        out,
                        hp,
                        list(line[who[1]]),
                        list(line[who[0]]),
                        state[3],
                    ],
                ]
            )
        elif k == "heal":
            rolls, new, _ = args
            orders.append([t, "heal", "three", [hp, new, rolls]])
            hp = new
    require(
        who == [c["runner"], c["guard"]]
        and state == c["dashes"] + c["wear"]
        and hp == c["hp"],
        "resource mismatch",
    )
    combined = r | {
        "at": c["at"],
        "actions": actions,
        "ticks": ticks,
        "stop": c["stop"],
        "runner": c["runner"],
        "guard": c["guard"],
        "wear": c["wear"],
        "rush": c["dashes"],
        "help": [e for e in actions if e[1] == "spend"],
    }
    return combined, orders


def bind(x, r, c, alt, base):
    together, extra = extend(x, r, c, alt)
    q = native.bind(base, x, together)
    e = q["expedition"]
    e["orders"] = e["orders"] + extra
    e["night"]["trace"] = digest([e["night"]["trace"], c])
    return q


def verify(x, r, c, alt, base, q, v, edition, driver):
    joined, extra = extend(x, r, c, alt)
    require(
        q["expedition"]["orders"] == base["expedition"]["orders"] + extra,
        "wrong orders",
    )
    native.verify(joined, q, v, edition, driver)
    body = next(b for b in v["body"] if b[0] == "three")
    require(
        body[2:4] == [c["hp"], [c["slots"], 0, 0, 0, 0]]
        and v["watchDuty"]["unconsciousRunner"] == (c["stop"] == "knockout")
        and [z[:4] for z in v["watchDuty"]["dutyLog"]] == q["expedition"]["orders"],
        "wrong owner",
    )
