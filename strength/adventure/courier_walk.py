"""Give the same guide or guard one overland attempt, without the Druid or Bard."""

import argparse
import json
from pathlib import Path

from . import courier_edition as flight
from . import courier_limit
from . import courier_trials as air
from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE, sha
from .validation import digest, verify_bundle

PARENT = HERE / "courier_foot_parent.json"
TYPES = (
    ("rogue", "working"),
    ("cleric", "working"),
    ("rogue", "watched"),
    ("cleric", "watched"),
)


def apply(files, bank=False):
    flight.apply(files)
    courier_limit.constrain(files)
    install(
        files,
        "dens_foes.mjs",
        [("random('dens/join', 20)", "random('inbound/foe', 20)")],
    )
    files["courier_foot.mjs"] = (HERE / "courier_foot.mjs").read_bytes()
    install(
        files,
        "contest_day.mjs",
        [
            (
                "import {continuation}",
                "import {overland} from './courier_foot.mjs';\nimport {continuation}",
            ),
            (
                "  const returning=rescue(h,world);",
                "  const walk=overland(h,world); const returning=rescue(h,world);",
            ),
            (
                "{adapters:[],active:()=>false,observedMove:()=>{},run:()=>null};const wingCare",
                "walk.marker;const wingCare",
            ),
            (
                "    mend:wingCare.run,wingFlight,",
                "    walk,mend:wingCare.run,wingFlight,",
            ),
            (
                "adapters: [...wingCare.adapters",
                "adapters: [...walk.adapters,...wingCare.adapters",
            ),
        ],
    )
    install(
        files,
        "storm.mjs",
        [
            (
                "    if(situation.haul&&id==='wizard'&&zone.includes('B13-'))return;",
                "    if(situation.walker===id&&zone.includes('B13-'))return;",
            ),
            (
                "  const store={stock",
                "  equipment.push({id:'west-light',kind:'item',zone:'dens/51'});physical['west-light']={name:'Torch',lb:1};\n  const store={stock",
            ),
            ("'vigil-lift','haul-pick'", "'vigil-lift','haul-pick','road-torch'"),
        ],
    )
    key = "cove_west_run.mjs"
    v = files[key].decode()
    v = (
        v[: v.index("  const route=first.stop")]
        + """  const route=s.league.walk.run(s);
  const takeout=s.league.walk.deliver.snapshot();
  const escape=null,rescue=null;
"""
        + v[v.index("  const pos=id=>s.session.position(id);") :]
    )
    files[key] = v.encode()
    if bank:
        install(
            files,
            "courier_foot.mjs",
            [
                (
                    "        if (sentries.held())",
                    """        if(!back&&i===40&&t().moved>0&&hasLight()&&acid(track[i-1])){
          stamp('pause',{i,paid:t().moved,budget:t().movement});
          return;
        }
        if (sentries.held())""",
                )
            ],
        )
    return files


def manifest(before, bank=False):
    (raw,) = flight.frames.values(flight.PARENT.read_bytes())
    (body,) = flight.frames.values(PARENT.read_bytes())
    raw.update(body)
    require(
        set(raw)
        == set(flight.EXISTING)
        | {"contest_day.mjs", "dens_foes.mjs", "contest_space.mjs"}
        and all(sha(v.encode()) == before[n] for n, v in raw.items()),
        "wrong parent",
    )
    return {
        **before,
        **{
            n: sha(v)
            for n, v in apply({n: v.encode() for n, v in raw.items()}, bank).items()
        },
    }


def active():
    items = flight.posts.trial.PUBLIC.with_name("tabletop-20261216")
    from . import tabletop_archive as history

    plain = history.read(items, "plain")
    expected = json.loads((items / "summary.json").read_bytes())["files"]
    require(all(sha(b) == expected[n] for n, b in plain.items()), "changed substitute")
    for m, j, r in history.restore(plain, "plain", None):
        if r["first"]["stop"] == "returned":
            yield m, j, r


def schedule(bank=False):
    starts = list(active())
    for m, _, native, uid, _ in air.prior.edition.info():
        before = air.prior.edition.manifest(air.prior.edition.prior()[uid])
        batch = []
        from copy import deepcopy

        for grid, j, r in starts:
            if m != grid:
                continue
            for actor, light in TYPES:
                if bank and light != "working":
                    continue
                q = deepcopy(j[-1])
                q["world"]["situation"].update(
                    haul="match" if bank == "match" else "search",
                    walker=actor,
                    torch=light,
                    dens={"fungi": "spores"},
                )
                batch.append(
                    (
                        (
                            m,
                            actor,
                            "match" if bank == "match" else "bank" if bank else light,
                            r["seed"],
                        ),
                        (*j[:-1], q),
                    )
                )
        yield m, native, digest(before), digest(manifest(before, bank)), batch


def build(source, out, uid, bank=False):
    before = verify_bundle(source / uid, uid)
    return seal(out, apply({k: (source / uid / k).read_bytes() for k in before}, bank))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--bank", action="store_true")
    p.add_argument("--match", action="store_true")
    a = p.parse_args()
    air.run(
        a.source.resolve(),
        a.out.resolve(),
        a.workers,
        walking="match" if a.match else "bank" if a.bank else True,
    )
