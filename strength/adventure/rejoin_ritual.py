"""Dead in Thay 31. Separate manipulation, Help, and the spellcaster's own payment."""

import json
import lzma
from fractions import Fraction as F
from itertools import product

from . import soul_compare
from . import soul_report as source
from . import soul_ritual as rules
from . import soul_seats as seats
from .chain_catalog import require
from .live_pilot import sha
from .validation import digest

C = seats.C
OPTIONS = ("self", "outside", "hands", "no-hands")


def first(team, mode, hands=(), *, knowledge=True, seconds=1200):
    """One attempt, after access was established. Hands are explicitly available by seat."""
    require(
        mode in OPTIONS
        and set(hands) <= team.keys()
        and isinstance(seconds, int)
        and seconds >= 0,
        "table options",
    )
    if not (
        team[C].ready and team[C].where == "table" and knowledge and seconds >= 1200
    ):
        return None
    choices = []
    for who, p in team.items():
        if not (
            p.can_cast
            and p.ready
            and p.where == "table"
            and len(p.slots) >= 3
            and p.slots[2]
        ):
            continue
        if who == C and mode == "outside":
            continue
        peers = [
            id for id, a in team.items() if a.ready and a.where == "table" and who != id
        ]
        physical = [None]
        if who == C and mode in ("hands", "no-hands"):
            physical = [id for id in peers if mode == "hands" and id in hands]
        # Physical aid here occupies the helper through the final check. Handing
        # over a component earlier would not reserve this person for twenty minutes.
        helpers = [None] + [id for id in peers if team[id].trained]
        guides = [None] + [id for id in peers if team[id].guidance]
        for hold, helper, guide in product(physical, helpers, guides):
            roles = [k for k in (who, hold, helper, guide) if k]
            if len(set(roles)) != len(roles):
                continue
            chance = rules.odds(p.arc, bool(helper), bool(guide))
            choices.append(
                {
                    "operator": who,
                    "hands": hold,
                    "help": helper,
                    "guidance": guide,
                    "chance": chance,
                    "third": p.slots[2],
                    "after": p.pay(3).slots[2],
                    "seconds": 1200,
                }
            )
    if not choices:
        return None
    return min(
        choices,
        key=lambda x: (-x["chance"], x["operator"], str(x["hands"]), str(x["help"])),
    )


def starts():
    # Reconstruct paid scene and actual attendance, including the warlock who
    # starts unconscious in one seed. No substitution inherits Healing Word.
    summary = json.loads((source.PUBLIC / "evidence.json").read_bytes())
    tape = source.PUBLIC / source.TAPE
    require(sha(tape.read_bytes()) == summary["tape"], "changed table")
    with lzma.open(tape) as f:
        records = {
            (tag, k): v
            for tag, k, v in map(json.loads, f)
            if tag in ("soul", "at-table")
        }
    calls = source.snap.calls()
    for q in source.site.cases(calls):
        if q["group"] != "aid":
            continue
        key = q["level"], q["seed"]
        header, before = calls[key]
        doc = records["soul", digest(header)]["summary"]
        visit = records["at-table", digest(q)] | {"q": q, "summary": doc}
        require(
            visit["transfer"]["at"] + 1200 < 14412 and q["site"] and q["willing"],
            "incomplete access",
        )
        actual = source.audit.at_table(visit, seats.seats(key[0], before, doc))
        require(
            all(
                p["at"] == "area31" and p["hp"] > 0
                for p in actual.values()
                if p["id"] in source.snap.NAMES
            ),
            "missing crew",
        )
        for swap in seats.SWAPS:
            team = soul_compare.prep(seats.seats(key[0], before, doc, swap), visit)
            yield key, swap, team


def rows():
    out = []
    for (level, seed), swap, initial in starts():
        at = seats.restored(initial)
        # The rogue's bow can be set down before starting. Other seats may
        # be free, too. This stress model asks for one extra sustained duty.
        for mode in OPTIONS:
            best = first(at, mode, tuple(at))
            p = best["chance"] if best else F(0)
            if mode in ("self", "outside"):
                v = rules.simulate(initial, rules.Rule(self_cast=mode == "self"))
                require(v["chance"] == p, "prior condition diverged")
            fields = {
                k: best[k] if best else None
                for k in (
                    "operator",
                    "hands",
                    "help",
                    "guidance",
                    "third",
                    "after",
                    "seconds",
                )
            }
            out.append(
                dict(
                    level=level,
                    seed=seed,
                    removed=swap,
                    mode=mode,
                    eligible=int(bool(best)),
                    **fields,
                    chance=str(p),
                    hitDiceIfSuccess=0 if best else None,
                )
            )
    original = {
        (x["level"], x["seed"], x["mode"]): F(x["chance"])
        for x in out
        if x["removed"] == "party"
    }
    for x in out:
        x["party"] = str(original[x["level"], x["seed"], x["mode"]])
        x["delta"] = str(F(x["party"]) - F(x["chance"]))
    require(len(original) == 16 and len(out) == 80, "incomplete hands")
    return out
