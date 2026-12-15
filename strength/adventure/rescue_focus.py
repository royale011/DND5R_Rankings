"""Change ties only. Allow the actual Mage Armor service if the spell is payable."""

import argparse
import json
from itertools import product
from pathlib import Path

from . import rescue_trials as trial
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha
from .validation import digest

PANELS = (("first", 93306001), ("second", 94889001))
ORDERS = ("rest", "ward", "force")


def source():
    pins = {}
    for suffix in ("cn", "src"):
        row = json.loads(
            (ROOT / f"5etools-{suffix}/data/spells/spells-xphb.json").read_bytes()
        )["spell"][216]
        require(
            row.get("ENG_name", row["name"]) == "Mage Armor"
            and row["level"] == 1
            and row["duration"][0]["duration"] == {"type": "hour", "amount": 8},
            "changed defense",
        )
        pins[suffix] = digest(row)
    return pins


def inputs(pilot=False):
    for block, start in ([("pilot", 94512561)] if pilot else PANELS):
        for seed, mode, control, name, reverse, armor in product(
            range(start, start + (1 if pilot else 32)),
            trial.build.grid.MODES,
            (False, True),
            ORDERS,
            (False, True),
            (False, True),
        ):
            yield {
                "day": "4A",
                "mode": mode,
                "seed": seed,
                "style": "regular",
                "control": control,
                "plan": "care",
                "opening": "mass",
                "version": "both",
                "arm": "separate",
                "option": "restore",
                "block": block,
                "policy": name,
                "request": {
                    **trial.instructions("camp", name),
                    "reverse": reverse,
                    "armor": armor,
                },
            }


def build(root):
    versions = {}
    for key, base in trial.build.build(root).items():
        body = trial.build.earlier.native.files(base)
        trial.build.install(
            body,
            "adventure/icecrown_finish_policy.mjs",
            [
                (
                    "const p=pcTargets(e.id,120).sort((a,b)=>dist(e.id,a)-dist(e.id,b))[0];",
                    """const observed=pcTargets(e.id,120).map(t=>[t,dist(e.id,t)]);
          const order=api.arrangement.options.reverse?-1:1;
          const p=observed.slice().sort((a,b)=>a[1]-b[1]||order*(ids.indexOf(a[0])-ids.indexOf(b[0])))[0]?.[0];
          log('nearest',{id:e.id,observed,chosen:p??null});""",
                )
            ],
        )
        trial.build.install(
            body,
            "adventure/icecrown.mjs",
            [
                (
                    "start.prepare(h);",
                    """start.prepare(h);
          const mage=h.party.actors.find(m=>m.id==='Wizard').actor;
          const armor={at:h.session.now,before:mage.p.ac,first:mage.slots[0],proof:null};
          if(request.armor){
            const [quote]=h.session.quotes('Wizard',{adapterId:'self-mage-armor'});
            if(!quote||quote.cost.slotRank!==1||quote.cost.spell!=='Mage Armor')throw Error('not payable');
            armor.proof=h.session.start(quote);
          }
          h.session.advanceTo(armor.at+6);
          if(request.armor&&!h.session.audit().some(e=>e.actionId===armor.proof&&e.type==='completion'))throw Error('missing casting');
          Object.assign(armor,{entry:h.session.now,ac:mage.p.ac,remaining:mage.slots[0]});""",
                ),
                (
                    "return {...h,camp:start.state};",
                    "return {...h,camp:start.state,armor};",
                ),
            ],
        )
        versions[key] = trial.build.earlier.native.seal(base.parent, body)
    return versions


def scripts():
    files = trial.scripts()
    n = "aftermath_crown_probe.mjs"
    for a, b in [
        (b"begin,camp:h.camp,", b"begin,camp:h.camp,armor:h.armor,"),
        (b"h.camp.entry+180", b"h.armor.entry+180"),
        (b"'dragon-damage',", b"'dragon-damage','nearest','attack',"),
    ]:
        require(files[n].count(a) == 1, "different observer")
        files[n] = files[n].replace(a, b)
    return files


def label(pilot):
    return {
        "rankEligible": False,
        "pilot": pilot,
        "pins": source(),
        "rules": trial.build.sources(),
        "batches": PANELS,
        "inputs": digest(list(inputs(pilot))),
        "scripts": {k: sha(v) for k, v in scripts().items()},
        "core": {
            n: sha((HERE / n).read_bytes())
            for n in (
                "rescue_focus.py",
                "rescue_edition.py",
                "rescue_trials.py",
                "frontier_confirm.py",
                *trial.build.SCRIPTS,
            )
        },
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("path", type=Path)
    p.add_argument("--pilot", action="store_true")
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    trial.runner.execute(
        a.path.resolve(),
        a.workers,
        "4A",
        label(a.pilot),
        scripts(),
        build,
        lambda: inputs(a.pilot),
        trial.address,
    )
