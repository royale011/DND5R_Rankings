"""Communication opportunities only. No new information enters the recorded combat."""

from . import dens_grid as board
from . import wing_staff
from .field_profiles import require
from .grasp_audit import dice


def shore(m, route):
    return board.travel(m, route, terrain=False)[0]


def cues(m, job, r):
    seat, _, _, q = job
    bard = "source" in r
    src = r.get("source", r)
    flight = src.get("probe") if bard else src["route"]
    warning = flight and flight["lookout"]["alarm"]
    if not warning:
        return None
    scout = src["retreat"] if bard else r["escape"]
    log = (scout["alarm"] if bard else scout)["log"]
    cry = warning["call"]
    direct = board.span(m, cry["from"], board.TRACK[-1])
    length = shore(m, cry["path"] + board.TRACK[67:])
    require(direct <= length, "route shorter than displacement")
    fell = not scout["hp"]
    final = log[-1] if fell else None
    cell = final["i"] if fell else None
    distance = board.span(m, board.TRACK[cell], board.TRACK[-1]) if fell else None
    line = bool(not bard and seat != wing_staff.AU and scout["trail"])
    # Paired capability bound: use the very first own turn AFTER the
    # warning, either before moving or at the last paid step of that
    # turn. No choosing a later turn with the benefit of hindsight.
    first = scout["trail"][0] if line else None
    if first:
        require(
            first[1] == flight["i"]
            and first[0] >= warning["at"]
            and first[2] > first[1]
            and (not fell or first[0] <= final["at"]),
            "lost own turn",
        )
    ds = (
        [dice(q["world"]["seed"], "lookout/own-signal", i, 6) for i in (1, 2)]
        if line
        else []
    )
    radius = 50 * sum(ds)
    before = shore(m, board.TRACK[first[1] :]) if line else None
    after = shore(m, board.TRACK[first[2] :]) if line else None
    return {
        "alarmAt": warning["at"],
        "alarmFeet": cry["radius"],
        "direct": direct,
        "around": length,
        "withinDirect": int(cry["radius"] >= direct),
        "withinPassage": int(cry["radius"] >= length),
        "downHere": int(fell),
        "downCell": cell,
        "downAt": final["at"] if fell else None,
        "rangeFromShore": distance,
        "within60": int(fell and distance <= 60),
        "within120": int(fell and distance <= 120),
        "canCall": int(line),
        "ownTurn": first[0] if first else None,
        "start": first[1] if first else None,
        "end": first[2] if first else None,
        "loud": radius if line else None,
        "priorDistance": before,
        "laterDistance": after,
        "priorReach": int(line and before <= radius),
        "laterReach": int(line and after <= radius),
    }
