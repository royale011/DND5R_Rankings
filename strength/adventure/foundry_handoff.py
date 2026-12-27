"""Only a witnessed handover earns Rosa's result. Keep travel, release and late care apart."""

import json
import sys
from collections import Counter
from fractions import Fraction as F
from itertools import pairwise, product
from pathlib import Path

from strength.adventure import foundry_landing as land
from strength.adventure import grid_policy as grid
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode

if __package__:
    from . import foundry_reprise as earlier
else:
    import foundry_reprise as earlier

PUBLIC = ROOT / "docs/work-notes/hollow-handoff-20261227"


# A ground-floor character remains with the unconscious host. The other
# two can attend to the injured party member or guard the body. No corpse
# movement, instant help or unopposed extra travel is presumed.
def stairs(mode):
    # Alternate directions on a 10 ft ladder. Use the occupied grappled
    # creature's rule; do not double count encumbrance.
    step = (1, 12, 2)
    bottom = (1, 12, 0)
    walk = (
        step,
        (1, 12, 1),
        bottom,
        (1, 11, 0),
        (1, 10, 0),
        (0, 10, 0),
        (0, 9, 0),
        (-1, 9, 0),
        (-2, 9, 0),
    )
    require(mode in grid.MODES, "unknown distance")
    price = 0
    for a, b in pairwise(walk):
        grid.consistent(
            sum(abs(x - y) for x, y in zip(a, b, strict=True)) == 1, "unpaid detour"
        )
        price += 15 if a[2] != b[2] else 10
    # Ten rounds after stabilization. Budget includes reaching the ladder,
    # grabbing the patient and a hand for the climb; no one takes a shortcut
    # through the railing or shares the passage at the same instant.
    grid.consistent(price == 90 and price + 40 <= 300, "insufficient carrying time")
    return price


def measure(trip, *, safe, available, closed, helped, seconds, command):
    require(
        type(trip) is int
        and trip >= 0
        and type(seconds) is int
        and seconds >= 0
        and all(type(q) is bool for q in (safe, available, closed, helped, command)),
        "unproved travel",
    )
    # At least 1 HP throughout this particular transport. A stationary
    # handoff under supervision is separate from carrying someone else.
    if not safe or not available or not closed or not command or seconds + trip >= 3600:
        return None
    arrived = land.Commission(0, 0, delivered=seconds + trip, help_only=True).report(
        seconds + trip
    )
    # Later, independent confirmation. No guessed timestamp for the archmages.
    if not helped:
        return arrived
    return land.terms.prices(ends=True, defeated=False, delivered=True)


def evaluate(arrivals, turns):
    entry = {(t["entry"], t["seed"]): t for t in arrivals}
    require(len(entry) == 3072, "wrong opening")
    active = [x for x in turns if x["policy"] == "reserve"]
    totals = []
    for a, mode, batch in product(("ranged", "shielded"), grid.MODES, (0, 1, 2)):
        fresh = [
            t
            for t in active
            if t["entry"] == a and t["mode"] == mode and batch in (int(t["batch"]), 2)
        ]
        require(
            len(fresh) == len({t["seed"] for t in fresh})
            and len(fresh)
            == sum(
                int(t["asleep"])
                for t in arrivals
                if t["entry"] == a and batch in (2, int(t["batch"]))
            ),
            "an interruption is not a free transfer",
        )
        for label, travel, open_route, receive, completed in (
            ("near", 1800, True, True, True),
            ("pending", 1800, True, True, False),
            ("noPromise", 1800, True, False, False),
            ("late", 3600, True, True, False),
            ("blocked", 1800, False, True, False),
        ):
            sums = Counter()
            for t in fresh:
                e = entry[a, t["seed"]]
                require(
                    e["joined"]
                    and t["joined"] == e["joined"]
                    and int(e["atRisk"]) == 0,
                    "no actual transition",
                )
                # Waiting to heal an ally is paid separately. The escort
                # stays with the captive, moves to the side door and checks it.
                elapsed = int(e["handoffSeconds"]) + 120
                short = not int(e["complete"])
                value = measure(
                    travel,
                    safe=open_route,
                    available=receive,
                    closed=True,
                    helped=completed,
                    seconds=elapsed,
                    command=True,
                )
                sums["short"] += int(short)
                sums["full"] += int(not short)
                sums["delivered"] += int(value is not None)
                sums["late"] += int(elapsed + travel >= 3600)
                sums["escortedLow"] += value.low if value else F()
                sums["escortedHigh"] += value.high if value else F(1)
                for name, hp in earlier.RULINGS:
                    victory = int(t[name + "_victory"])
                    # Crossed the west wall but not automatically delivered.
                    # The fiend's witnessed destruction ends the curse.
                    confirmed = F(victory, 2)
                    sums[name + "Only"] += confirmed
                    # A later completed delivery after victory is possible in a
                    # clear, independently confirmed handover control. Reserve
                    # the full separation window for the duel and a minute for
                    # contact. Do not infer safety for unresolved fighting.
                    reunion = int(
                        victory
                        and receive
                        and open_route
                        and int(t[name + "_secondsBefore"]) + 360 + travel < 3600
                    )
                    issued = confirmed + F(reunion, 2)
                    sums[name + "AfterWin"] += issued
                    sums[name + "MedicalLow"] += (
                        value.low if short and value is not None else issued
                    )
                    sums[name + "ReturnCount"] += reunion
                    sums[name + "ShortReturn"] += reunion * int(short)
                    sums[name + "ShortWin"] += int(short and victory)
                    sums[name + "Loss"] += int(t[name + "_dead"]) * int(short)
                    sums[name + "FullLoss"] += int(t[name + "_dead"]) * int(not short)
                    sums[name + "FullWin"] += victory * int(not short)
                    sums[name + "SamePlanLow"] += (
                        value.low if short and value is not None else confirmed
                    )
                    sums[name + "SamePlanHigh"] += (
                        value.high if short and value is not None else 1
                    )
            totals.append(
                dict(
                    entry=a,
                    mode=mode,
                    batch=batch,
                    window=label,
                    starts=1024 if batch == 2 else 512,
                    tripSeconds=travel,
                    eligible=len(fresh),
                    **sums,
                    rankEligible=False,
                )
            )
    return totals


def compute(folder=earlier.PUBLIC):
    require(stairs("square") == stairs("alternating"), "mismatched cost")
    return evaluate(data(folder / "arrival.csv.gz"), data(folder / "paired.csv.gz"))


def build(out=None, *, previous=earlier.PUBLIC):
    totals = compute(previous)
    proof = {
        "rankEligible": False,
        "source": sha(Path(__file__).read_bytes()),
        "previous": sha((previous / "evidence.json").read_bytes()),
    }
    if out is None:
        m = json.loads((PUBLIC / "evidence.json").read_bytes())
        p, n, h = m.pop("receipt")
        require(
            m == proof
            and n == 60
            and p == "transfer.csv"
            and h == sha((PUBLIC / p).read_bytes())
            and data(PUBLIC / p) == [{k: str(v) for k, v in t.items()} for t in totals],
            "changed contact",
        )
    else:
        require(
            not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
            "new external output",
        )
        out.mkdir()
        proof["receipt"] = save(out, "transfer", totals)
        (out / "evidence.json").write_bytes(encode(proof))


if __name__ == "__main__":
    build(Path(sys.argv[1]) if len(sys.argv) > 1 else None)
