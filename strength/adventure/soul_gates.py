"""Continue selected starts. A first-gate observation alone is never credit."""

import json
import sys
from pathlib import Path

from strength import physical_workers

from . import handoff_door, roving, roving_alert
from . import legion_court as prior
from . import legion_stock as stock
from . import soul_court as base
from . import soul_finish as ceremony
from . import soul_troll as fire
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest

PARENT = "567bf3c3243282c68d48d36ccad26d7aeec80674c835c24e617a5f14ce6c00f8"


def build(root):
    src = root / "vault" / PARENT
    if not src.exists():
        src = fire.build(root)
    require(src.name == PARENT, "unverified opportunity")
    f = opened(src)
    change(
        f,
        "doomvault_approach.mjs",
        [
            (
                "const herald=column.find(id=>kind(id)==='Dread Warrior');",
                "const heralds=column.filter(id=>kind(id)==='Dread Warrior');",
            ),
            (
                "    if(herald&&contactAt",
                """    const accompanied=column.some(i=>kind(i)==='Evoker'&&able(i)&&area(i)==='33');
    const herald=heralds.find(able);
    if(!accompanied&&herald&&contactAt""",
            ),
        ],
    )
    return seal(root / "vault", f)


def driver():
    s = prior.driver().replace(
        "proposal:{aim:", "proposal:{lane:q.lane,preferFire:q.fire,aim:"
    )
    return s.replace(
        " const phases=[];",
        """ const aims=day.result().history.filter(e=>e.kind==='open-space');
 const phases=[];""",
    ).replace("return {q,court,", "return {q,aims,court,")


def request(q):
    table = roving_alert.draw(
        roving_alert.Occasion("party", "g31-g33", 0, "hall", "outpost", 0, 0, True),
        q["level"],
        q["seed"],
    )
    if table["kind"] == "thayan" and sum(roving.face(q, k) for k in (2, 3)) in (5, 6):
        people = [
            {"id": "roaming-Evoker-1", "type": "Evoker"},
            {"id": "roaming-Thayan-Apprentice-1", "type": "Thayan Apprentice"},
        ]
        people.extend(
            {"id": f"roaming-Dread-Warrior-{i + 1}", "type": "Dread Warrior"}
            for i in range(roving.face(q, 4))
        )
        spec = {
            "people": people,
            "kind": "led",
            "rule": "vacant",
            "formation": "standard",
            "tactic": "ending",
        }
    else:
        spec = ceremony.patrol(q)
    return stock.refill(q | {"detail": spec})


def selected(rows, get):
    for q in base.cases(rows):
        if q["lane"] == "previous":
            continue
        k = q["level"], q["seed"]
        old = get("scope", q)
        require(
            old["code"] == fire.PARENT
            and old["q"] == q
            and old["driver"] == digest(base.driver()),
            "wrong control",
        )
        label = "locked" if q["lane"].startswith("locked") else "space"
        for aim in (False, True):
            v = (
                get("heat", q | {"fire": aim})
                if aim or old["stop"] == "courtyard"
                else old
            )
            if v is not old:
                require(
                    v["code"] == PARENT
                    and v["driver"] == digest(fire.driver())
                    and v["q"] == q | {"fire": aim},
                    "wrong approach",
                )
            name = label if not aim else ("cover" if label == "space" else "focus")
            mode = q["lane"].split("-")[-1]
            yield (
                (*k, mode, name),
                v,
                request(q | {"fire": aim}) if v["stop"] is None else None,
            )


def execute(root, n, code, tag, jobs):
    # Use in a dedicated CLI process. Full casts plus both court and gate audits
    # can exceed the physical worker's 64 KiB diagnostic prefix.
    old = physical_workers.OUTPUT_LIMIT
    try:
        physical_workers.OUTPUT_LIMIT = max(old, 512 * 1024)
        handoff_door.execute(root, n, code, driver(), tag, jobs)
    finally:
        physical_workers.OUTPUT_LIMIT = old


if __name__ == "__main__":
    root = Path(sys.argv[1])
    code = build(root)
    print(code.name, digest(driver()), flush=True)

    def earlier(tag, q):
        return json.loads((root / tag / (digest(q) + ".json")).read_bytes())

    jobs = [p for k, v, p in selected(roving.sources(), earlier) if p]
    execute(root, int(sys.argv[2]), code, "journeys", jobs)
