"""B12 timing diagnostic, not an imagined successful transmission or rescue."""

from .dens_grid import TRACK
from .field_profiles import require
from .grasp_audit import dice
from .signal_audit import trace


def chance(m, j, r):
    f = r["route"]
    if not f or not f["join"]:
        return None
    hits = [a for a in f["watch"] if a["hit"]]
    if not hits:
        return None
    first = hits[0]["at"]
    end = next((x["at"] for x in hits if not x["hit"]["after"]), None)
    # The scout can decide to call after the first observed blast, on
    # its next recorded turn. Count only a witnessed, surviving start.
    early = f["join"]["first"]
    options = [
        (t, i)
        for t, i, _, _, _ in f["turns"]
        if (t > first or t == first and not early)
        and (end is None or t < end or t == end and early)
        and i <= 45
    ]
    seed = r["seed"]
    # A route projection on the horizontal map is a lower bound. Do not
    # promote a possible cry to an actual call, even if the roll suffices.
    when, idx = options[0] if options else ("", "")
    length = trace(m, TRACK[idx:]) if options else ""
    shortest = min(trace(m, TRACK[h["i"] :]) for h in hits)
    require(
        shortest > 120 and all(h["i"] <= 45 for h in hits),
        "nearer post requires an ordinary hearing test",
    )
    reach = 50 * sum(dice(seed, "tabletop/deep-call", a, 6) for a in (1, 2))
    return {
        "grid": m,
        "seat": j[0],
        "team": j[3],
        "plan": j[1],
        "seed": seed,
        "at": first,
        "down": int(end is not None),
        "fall": end if end is not None else "",
        "shortest": shortest,
        "firstTurn": when,
        "square": idx,
        "feetAtLeast": length,
        "potentialRange": reach if options else "",
        "couldReach": int(bool(options) and length <= reach),
        "couldEverReach": int(bool(options) and length <= 600),
        "beforeLookout": int(bool(f["lookout"]["alarm"])),
    }
