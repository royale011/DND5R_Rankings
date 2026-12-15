"""Use the verified, unaltered F1 + F2 ledger. A conditional wait never enters the main result."""

from . import joined_archive as store
from . import joined_limits as previous
from . import joined_report as hall
from . import joined_tail_report as tail
from .attempt_score import Checkpoint, Goal, Member, decide
from .field_profiles import require
from .joined_audit import PARTY


def outcome(q, r):
    end = r["end"]
    loc = dict(r["loc"])
    read = r["views"][-1]
    foes = [t for t in r["foes"] if t["hp"] > 0]
    clear = not foes
    require(
        q["day"] == "4A"
        and tuple(t[0] for t in end) == PARTY
        and len(loc) == len(r["loc"]) == 10
        and read["now"] == r["now"]
        and read["team"] == end
        and read["cleared"] == clear
        and read["delivered"] == r["delivered"]
        and read["dragon"] == r["dragon"],
        "wrong party checkpoint",
    )
    placed = {t["id"] for t in r["foes"]}
    require(
        len(placed) == len(r["foes"]) == 5
        and all(t["zone"] == loc[t["id"]]["zone"] for t in r["foes"]),
        "foe location mismatch",
    )
    f = r["dragon"]
    ally = f["alive"] and f["bonds"] == "unbound"
    # The witnessed control is over the uncompleted mission, not over the
    # body of each PC. An empty room is not a guaranteed four-hour shelter.
    team = tuple(
        Member(
            t[0],
            loc[t[0]]["zone"],
            t[2],
            t[3],
            t[4],
            t[2] > 0,
            bool(clear and (t[2] > 0 or t[4])),
        )
        for t in end
    )
    unprotected = {t["zone"] for t in foes}
    other = (
        sum(not m.dead and m.location not in unprotected for m in team) if foes else 0
    )
    terminal = [e for e in r["events"] if e["kind"] == "terminal"]
    require(
        len(terminal) <= 1 and (not terminal or terminal[0]["at"] == r["now"]),
        "different end event",
    )
    cause = terminal[0]["reason"] if terminal else "observation"
    gap = (
        None
        if cause in ("settled", "stranded") and not r["gap"] and not read["paused"]
        else "stopped-before-settlement"
    )
    delivery = r["delivered"]
    living = any(not t.dead for t in team)
    require(not delivery or clear and ally, "unearned item")
    if delivery:
        transfers = [
            e for e in r["events"] if e["kind"] in ("crystal-gift", "crystal-handoff")
        ]
        require(
            transfers
            and len(r["custody"]) == 4
            and transfers[-1]["to"] in r["witnesses"]
            and all(v["holder"] == transfers[-1]["to"] for v in r["custody"]),
            "lost custody",
        )
    wait = r["later"]
    require(not wait or clear and ally and not delivery, "unexpected wait")
    # No unspent spell, stable casualty, or later DM intervention is an
    # automatic action. Under this loadout the released dragon can act.
    checkpoint = Checkpoint(
        r["now"],
        PARTY,
        team,
        not clear,
        ally and not clear,
        False,
        False,
        bool(wait and living),
        gap,
    )

    def term(met):
        if met:
            return Goal(1, 1, False)
        if not living and not gap and not (ally and not clear):
            return Goal(0, 0, False)
        return Goal(0, 1, True)

    result = decide(
        "4A",
        {
            "dragon": term(clear and ally),
            "threat": term(clear),
            "quest-item": term(delivery),
        },
        checkpoint,
    )
    require(
        result.survival
        == (25 * sum(t.safe for t in team), 25 * sum(not t.dead for t in team)),
        "changed survival",
    )
    return result, other


def cases():
    for path in (hall.PUBLIC, tail.PUBLIC, previous.PUBLIC):
        meta = previous.catalogue(path)
        require(
            meta["rankEligible"] is False
            and (
                path == previous.PUBLIC
                or meta["grid"] == {"primary": "square", "quarantined": {}}
            ),
            "uncertified source",
        )
    extra = {
        (e["grid"], e["seed"], e["variant"]): e
        for e in previous.rows(tail.PUBLIC / "cases.csv")
        if e["duration"] == "14460" and e["willing"] == "1"
    }
    inputs, records = store.restore(hall.PUBLIC)
    prior = previous.rows(hall.PUBLIC / "cases.csv")
    index = {
        (r["grid"], r["seat"] == "Ref", int(r["seed"]), r["variant"]): r for r in prior
    }
    require(len(index) == len(prior), "duplicate case")
    for q, x in store.validate_paths(inputs, records):
        signed = index.pop((q["mode"], q["control"], q["seed"], q["variant"]))
        r = x["observation"]
        expected = hall.observe(q, r)
        require(
            {k: "" if v is None else str(v) for k, v in expected.items()} == signed,
            "unmatched field record",
        )
        result, other = outcome(q, r)
        require(
            result.extended == (expected["low"], expected["high"])
            and result.survival == (25 * expected["secure"], 25 * expected["alive"]),
            "damaged envelope",
        )
        conditional = expected["lowWithWatch"]
        if expected["pendingDelivery"]:
            require(not q["control"], "unrecorded counterpart")
            record = extra.pop((q["mode"], str(q["seed"]), q["variant"]))
            require(record["start"] == str(r["now"]), "different episode")
            conditional = int(record["conditional"])
        require(
            result.attempt[0] <= conditional <= result.attempt[1], "unaccounted rescue"
        )
        yield (
            q["mode"],
            expected["panel"],
            q["seed"],
            q["variant"],
            q["control"],
        ), result, {
            "at": r["now"],
            "seat": expected["seat"],
            "secure": expected["secure"],
            "alive": expected["alive"],
            "active": expected["positive"],
            "splitStable": other,
            "quiet": conditional,
            "slots": expected["slots"],
            "diedAfterRelease": expected["sawReleaseThenLoss"],
            "trace": r["tape"],
        }
    require(not index and not extra, "lost path")
