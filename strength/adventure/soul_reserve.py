"""Only the last available 3rd/4th-level slot. No knowledge of the later encounter."""

import json
import sys
from pathlib import Path

from . import roving
from . import soul_gates as gates
from . import soul_troll as posture
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest

PARENT = "9a8184a0e3d96aa0c6fa1b44c27bcec213bddba6edbd19ec7e472794ae83181d"


def build(root, strict=False):
    p = root / "vault" / PARENT
    if not p.exists():
        p = gates.build(root)
    require(p.name == PARENT, "old reaction")
    f = opened(p)
    change(
        f,
        "doomvault_approach_policy.mjs",
        [
            (
                "      for(const {point} of v.visible.spaces){",
                """      for(const {point,count} of v.visible.spaces){
        const available=v.own.state.slots;
        // For two opponents in the added lanes only. Prioritize the
        // immediate threat if three or more could be caught together.
        if(id==='wizard'&&count===2&&available[2]+available[3]<=1)continue;""",
            )
        ],
    )
    if strict:
        change(
            f,
            "doomvault_approach_policy.mjs",
            [("&&count===2&&available[2]", "&&count>=2&&available[2]")],
        )
    return seal(root / "vault", f)


def decision(early, strict=False):
    # Only queue cases whose actual trace reaches the only new decision.
    # The actor sees current spell slots, not this selection predicate.
    available = [3, 3]
    opening = None
    for at, actor, op, rank, route, target in early["spells"]:
        if actor != "wizard" or rank not in (3, 4) or route != "slot":
            continue
        if (
            op == "cast-fireball"
            and target in ("gap32", "far32")
            and sum(available) == 1
        ):
            (a,) = [e for e in early["aims"] if e["at"] == at and e["aim"] == target]
            if strict or a["choices"][0]["count"] == 2:
                opening = at
        available[rank - 3] -= 1
    require(available == early["actors"][0][2][2:4], "different preparation")
    return opening


def candidates(rows, get, strict=False):
    for q in gates.base.cases(rows):
        if q["lane"] not in ("square", "alternating"):
            continue
        item = q | {"fire": True}
        v = get("heat", item)
        require(
            v["q"] == item
            and v["code"] == gates.PARENT
            and v["driver"] == digest(posture.driver()),
            "changed tactics",
        )
        if decision(v, strict) is not None:
            yield gates.request(item)


if __name__ == "__main__":
    root = Path(sys.argv[1])
    strict = len(sys.argv) > 3
    program = build(root, strict)
    print(program.name, digest(gates.driver()), flush=True)

    def earlier(tag, q):
        return json.loads((root / tag / (digest(q) + ".json")).read_bytes())

    rows = list(candidates(roving.sources(), earlier, strict))
    gates.execute(root, int(sys.argv[2]), program, "last" if strict else "bank", rows)
