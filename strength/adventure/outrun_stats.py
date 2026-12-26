"""Summaries separate a paid receipt from a bound on future contact."""

from . import night_grid as g
from . import outrun_bounds as limits
from . import outrun_stride as action
from . import reacquire_replay as known
from . import reacquire_sight as sight
from .chain_catalog import require


def check(key, x, phase):
    line, corners = known.segment(x, 1, "open")
    i, j = phase["runner"], phase["guard"]
    effort = phase["rush"]
    levels = phase["wear"]
    active = phase["stop"] == "street-contact"
    events = phase["actions"]
    grab = next(
        (e for e in reversed(events) if e[1] == "grab" and e[0] == phase["at"]), None
    )
    held = bool(grab and grab[3])
    route = g.cost(line[j : i + 1], key[2] == "alternating")
    project = 5 * (line[i][0] - line[j][0])
    require(route >= project >= 0 and (not held or route == 5), "missing lane")
    result = limits.assess(route, project, levels, effort, held=held, active=active)
    # Can an otherwise eligible spear user still reach on their next
    # action? This is a range check, never a granted attack or a KO.
    ranged = None
    if active and not held and sight.visible(j, i, sight.RULES["follow"]):
        ranged = max(5, route + result["pace"] - result["maximum"] // 2)
    return result | {
        "thrown": ranged,
        "grab": int(grab is not None),
        "gripped": int(held),
        "shielded": int(
            result["secure"] and project + result["pace"] - result["maximum"] // 2 > 60
        ),
        "effort": effort[0],
        "chaser": effort[1],
        "runnerLevel": levels[0],
        "guardLevel": levels[1],
        "exposure": int(j >= corners[-1]),
    }


def row(key, k, label, arm, x, old, r):
    status = check(key, x, r)
    before = old["actions"][action.boundary(old)]
    now = r["actions"][action.boundary(r)]
    require(before[:4] == now[:4], "new start")
    return dict(
        seed=key[0],
        repeat=key[1],
        mode=key[2],
        plan=key[3],
        variant=k,
        decision=label,
        finish=arm,
        previous=old["stop"],
        result=r["stop"],
        clock=before[0],
        charged=before[5],
        normal=limits.speed(before[-1][2]),
        spare=before[6] - before[5],
        extra=now[5] - before[5],
        additional=int(old["rush"][0] < r["rush"][0]),
        **status,
    )
