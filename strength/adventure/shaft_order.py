"""Hold the same leader fixed, move only the observed seat. Never use these probes for a score."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import shaft_edition as source
from . import shaft_reference as control
from . import shaft_runs as sim
from .chain_catalog import require
from .continuity_edition import install, opened, seal
from .ritual_trials import load, record
from .validation import digest, verify_bundle

HERE = Path(__file__).parent
PLANS = {
    "second": ("shelf", "second"),
    "last": ("shelf", "last"),
    "short-second": ("grip", "second"),
    "short-last": ("grip", "last"),
    "leader": ("shelf", "leader"),
    "signal": ("shelf", "signal"),
}


def edition(work, base):
    require(not work.resolve().is_relative_to(ROOT.resolve()), "external order test")
    files = opened(base)
    work.mkdir(exist_ok=True)
    files["adventure/shaft_order.mjs"] = (HERE / "shaft_order.mjs").read_bytes()
    files[source.SCENE] = b"import {arrange} from './shaft_order.mjs';\n" + files[source.SCENE]
    install(
        files,
        source.SCENE,
        [
            (
                "const head=flame?lamp:order[0];",
                """const candidates=order.map(id=>{
        const index=ids.indexOf(id),a=actor(id),life=a.hp,profile=equipped(id);
        return {id,life,defense:profile.ac,stealth:profile.mod.Stealth,
          canHeal:index===1&&!!a.can('Healing Word',1,{adventureFamily:'slot'}),
          canStrike:index===0&&profile.cls==='Wizard'&&!!a.can('Magic Missile',1,{adventureFamily:'slot'}),
          canDash:index===3&&level>=2};
      });
      const chosen=arrange(deal.seats,candidates,deal.seed,flame?lamp:null);
      record('formation',{plan:deal.seats,candidates,chosen,forced:flame?lamp:null});
      order.splice(0,order.length,...chosen);
      const head=flame?lamp:order[0];""",
            )
        ],
    )
    return seal(work, files)


def run(work, n, keys):
    require(
        not work.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 16 and set(keys) <= PLANS.keys(),
        "external order jobs",
    )
    parents = {
        "full": work / "programs" / load(work, "package"),
        **{k: work / "refs" / v for k, v in load(work, "refs").items()},
    }
    if not (work / "order.gz").exists():
        record(work, "order", {k: edition(work / "offshoot", p).name for k, p in parents.items()})
    packs = {k: work / "offshoot" / v for k, v in load(work, "order").items()}
    for tag in keys or PLANS:
        root, mode = PLANS[tag]
        qs = [dict(q, seats=mode) for q in sim.cases(root)]
        for side in ("full", "ref"):
            label = "formation-" + side + "-" + tag
            runs = {}
            for k in ("full",) if side == "full" else ("1", "2"):
                p = packs[k]
                verify_bundle(p, p.name)
                rows = control.sim.work(p, [q for q in qs if k == "full" or q["level"] == int(k)], n)
                for x in rows:
                    q = x["q"]
                    runs[q["level"], q["seed"], q["grid"]] = x
            batch = [runs[q["level"], q["seed"], q["grid"]] for q in qs]
            record(work, label, batch)
            print(
                label, len(batch), sum(x["reason"] == "delivered" for x in batch), digest(batch), flush=True
            )


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3:])
