"""Pair station observations, including first clearances and evacuation controls."""

import json
import sys
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from . import afterguard_cases as cases
from . import afterguard_combat as battle
from . import afterguard_exact, afterguard_word
from . import afterguard_finish as finish
from . import afterguard_trace as trace
from . import pyarados_followup as followup
from .chain_catalog import require
from .station_trials import dispatch


def observe(key, tag, args, source):
    packet, first = source
    return_test = None
    if isinstance(packet, dict):
        # An earlier constitutional save changed (or may have changed)
        # the approach. Require the entire revised receipt before reuse.
        observed = []
        original = trace.before_wait

        def capture(saved):
            observed.append((saved[0], deepcopy(saved[1]), saved[2]))
            return original(saved)

        with patch.object(trace, "before_wait", capture):
            new, _ = battle.replay(args, key[1] in cases.trial.more.PACKAGES)
        require(new == packet and len(observed) == 1, "changed revised clearance")
        saved = observed[0]
        away = bool(new["out"])
        if away:
            # Check the *actual* second payment path, not the first carrier.
            with afterguard_word.combat():
                split = cases.source.recover(args, "hold", extra=key[1] in cases.trial.more.PACKAGES)
                require(
                    split.evacuated and split.home.logbook["spentScroll"] and not split.data["available"],
                    "same-day resource requires replay",
                )
                return_test = followup.delayed(split)
                require(
                    not return_test["handed"]
                    or (
                        return_test["restCast"]
                        and return_test["reached"]
                        and return_test["delay"] >= 24 * 600
                    ),
                    "unpaid later visit",
                )
        paid = new["met"]
        deaths = new["dead"]
        exposure = ("home" if away else "late") if hasattr(saved[1], "boss") else "first"
        # Reconstruct the side state, not the already resolved copy.
        if not away and exposure == "first":
            require(not saved[0].committed_trip, "missing transfer")
    else:
        saved = trace.reproduce(args, key, "hold", source)
        away = bool(packet and packet[4])
        paid = first[4] if not packet else packet[-1]["wait"]["met"]
        exposure = "first" if not packet else ("home" if away else "late")
        deaths = first[1] if not packet else packet[-1]["wait"]["dead"]
    prior, _, rolls = saved
    state, events = trace.before_wait(saved)
    wait = max(rolls.values(), default=0)
    before = {
        "stage": exposure,
        "before": paid,
        "priorTick": prior.tick,
        "priorHours": wait,
        "rolls": len(rolls),
        "deaths": deaths,
    }
    recoveries = afterguard_word.quiet(state, events)
    odds = afterguard_exact.distribution(state, events, away)
    alt = deepcopy(state) if state.party[state.courier].life.stable else None
    info = finish.earliest(state, events, away=away)
    strict = finish.earliest(alt, events, away=away, held=True) if alt else info
    require(info["canWait"] and odds["allDice"] == info["met"], "need separate unprotected or partial routes")
    require(info["met"] <= int(not away) and not (info["met"] and info["speaker"] < 0), "unproved delivery")
    deadlines = {f"limit{h}": ok for h, ok, _ in finish.limits(info)}
    return [
        key[0],
        tag,
        key[2],
        {
            **before,
            **({"restOnly": return_test} if return_test is not None else {}),
            "constitution": recoveries,
            **odds,
            **info,
            **deadlines,
            "keep": strict["met"],
            "keepTick": strict["finish"],
            "timeline": sorted([i, *e, int(i in rolls)] for i, e in events.items()),
        },
    ]


def part(args):
    *files, selection, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    result = []
    for key, tag, inputs, source in cases.available(files, selection, i, n):
        try:
            result.append(observe(key, tag, inputs, source))
        except Exception as e:
            raise ValueError((key, tag)) from e
    (out / f"{i}.json").write_text(json.dumps(result, separators=(",", ":")))


if __name__ == "__main__":
    if sys.argv[1] == "part":
        part(sys.argv[2:])
    else:
        dispatch("afterguard_trials", sys.argv[1:-1], int(sys.argv[-1]))
