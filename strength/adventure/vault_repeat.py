"""Conditional repeat of one observed patrol. No changes to the opening, stock or table."""

import sys
from pathlib import Path

from . import rejoin
from . import vault_response as prior
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest

PARENT = "63d46208ef029dd23b585858efb0aef69647362f1eea82b27bfce42351fadd9d"
COUNT = 16
# Same current response: a late arrival may spend an unused action.
# Only the listed recognition, warning and resource limits change.
SETS = {
    "ordinary": (False, False, False, "focus", False),
    "alerted": (True, False, False, "focus", False),
    "called": (True, True, False, "focus", False),
    "rested": (True, True, True, "focus", False),
    "disperse": (True, True, True, "focus", True),
    "press": (True, True, True, "press", False),
}


def build(root):
    p = root / "vault" / PARENT
    if not p.exists():
        p = prior.build(root)
    require(p.name == PARENT, "changed west controls")
    f = opened(p)
    change(
        f,
        "doomvault.mjs",
        [
            (
                "    const tag=JSON.stringify(['vault/approach/v2',seed,level,...key]);",
                """    // Only random choices about the arriving patrol. No private roll is
    // available to a controller; the ordinary encounter remains repeat zero.
    const external=key.some(k=>typeof k==='string'&&k.startsWith('west-'));
    const scope=external&&proposal.retry?['west-contact',proposal.retry]:[];
    const tag=JSON.stringify(['vault/approach/v2',seed,level,...scope,...key]);""",
            ),
            (
                "    while(!stop()&&clock()<prior+14400&&clock()+6<horizon)advance(clock()+6);",
                """    // Advance to the next recorded change, retaining original six-second
    // observation boundaries. Never jump past an unprocessed alert.
    while(!stop()&&clock()<prior+14400&&clock()+6<horizon){
      const left=Math.min(prior+14400-clock(),14400-insideSeconds,(session.nextEventAt()??horizon)-clock(),horizon-clock()-1);
      const steps=Math.max(1,Math.floor(left/6));
      advance(clock()+6*steps);
    }""",
            ),
        ],
    )
    change(
        f,
        "doomvault_approach.mjs",
        [
            (
                "JSON.stringify([w.opening,id,serial,strike])",
                "JSON.stringify([w.opening,id,serial,strike,...(incoming.includes(id)&&opt.retry?['west-contact',opt.retry]:[])])",
            )
        ],
    )
    return seal(root / "vault", f)


def driver():
    return prior.driver().replace("proposal:{split:", "proposal:{retry:q.retry,split:")


def cases(records):
    templates = [
        q
        for q in prior.cases(records)
        if q["shield"] == "hidden"
        and q["priority"] == "focus"
        and not q["split"]
        and not q["hears"]
        and not q["watchRest"]
    ]
    require(len(templates) == 2, "two rulers")
    for retry in range(COUNT + 1):
        for chosen, (identify, hears, rest, priority, split) in SETS.items():
            for q in templates:
                yield q | {
                    "retry": retry,
                    "chosen": chosen,
                    "identify": identify,
                    "hears": hears,
                    "watchRest": rest,
                    "priority": priority,
                    "split": split,
                }


if __name__ == "__main__":
    root = Path(sys.argv[1])
    p = build(root)
    print(p.name, digest(driver()), flush=True)
    rejoin.execute(
        root, int(sys.argv[2]), p, driver(), "repeats", list(cases(rejoin.frozen()))
    )
