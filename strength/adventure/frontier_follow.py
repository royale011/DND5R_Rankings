"""Matched supplementary runs. Revisit every historic street return; test paid F2 Wish separately."""

import argparse
import json
from pathlib import Path

from strength.physical_workers import Job, run_jobs

from . import aftermath_edition as native
from . import draw_edition as aligned
from . import draw_trials as draws
from . import frontier_crown as crown
from . import frontier_town as town
from . import street_report as street
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha
from .validation import digest, encode, verify_bundle

PINS = {
    "src": (
        "e4ec2d1164e5b6d5d0d049ecd2ac2c2977c8dc9b8134ce83ca4c31bb380b8d61",
        "e827fecd686541889a3680e81c040c0911de632185cf8aa609e3b042c2528977",
    ),
    "cn": (
        "b86dda69ff84a8251ba53cc3eeb3b07627d0810c436e23d35e960eb3f656abed",
        "f8c697e49a62468a8cb208a206c92418c4cb9d82f02bef17ff7a63ba31a110a6",
    ),
}
REGIMES = ("copy", "restore", "standby")
DAYS = ("4A", "2A")


def source():
    for key, pins in PINS.items():
        db = json.loads(
            (ROOT / f"5etools-{key}/data/spells/spells-xphb.json").read_bytes()
        )["spell"]
        require(
            tuple(digest(db[i]) for i in (384, 179)) == pins
            and db[384]["level"] == 9
            and db[179]["level"] == 6,
            "changed wish or heal",
        )
    return PINS


def bind(base, option):
    require(option in REGIMES, "unknown wish")
    body = native.files(base)
    native.add(body, "frontier_wish.mjs")
    name = "adventure/icecrown_finish_policy.mjs"
    body[name] = b"import {backup} from './frontier_wish.mjs';\n" + body[name]
    install(
        body,
        name,
        [
            (
                "const ranks=[9,8,7,6,5,4,3,2,1];",
                "const ranks=[9,8,7,6,5,4,3,2,1].filter(n=>n!==9||!wish.keepNinth());",
            ),
            (
                "const care=tend({...api,ids});",
                "const wish=backup({...api,D,ids},'"
                + option
                + "');const care=tend({...api,ids});",
            ),
            (
                "if(ctx.choice&&ctx.choice",
                "if(wish.tryCast(id,ctx))return;\n    if(ctx.choice&&ctx.choice",
            ),
            (
                "return {foeIds:foes,initiative()",
                "return {observed:wish.observed,resting:wish.resting,foeIds:foes,initiative()",
            ),
        ],
    )
    # Native eligibility is still checked by canonical actor IO on this
    # turn. The spell being duplicated is Heal, the resource paid is Wish.
    install(
        body,
        "adventure/icecrown_npcs.mjs",
        [
            (
                "if(stopped(id)){if(bonus)a.bonus=false;",
                "extra?.observed(id,spell);if(stopped(id)){if(bonus)a.bonus=false;",
            ),
            (
                "function ticket(id,spell,rank){",
                """function ticket(id,spell,rank,route='slot'){
          if(extra?.resting(id))return null;
          if(route!=='slot'&&!(route==='wish'&&spell==='Heal'&&rank===6&&id==='Wizard'))
            throw Error('unsupported duplicate');""",
            ),
            (
                "g.resource===spell&&g.families.includes('slot')",
                "g.resource===spell&&g.families.includes(route)",
            ),
            ("spell,route:'slot',...(rank&&{rank})", "spell,route,...(rank&&{rank})"),
            (
                "log('source-payment',{id,spell:q.t.cost.spell,rank:q.t.cost.rank,",
                """log('source-payment',{id,spell:q.t.cost.route==='wish'?'Wish':q.t.cost.spell,
          rank:q.t.cost.slotRank,effect:q.t.cost.spell,effectRank:q.t.cost.rank,route:q.t.cost.route,""",
            ),
        ],
    )
    return native.seal(base.parent, body)


def inputs(day, pilot):
    require(day in DAYS, "unregistered scenario")
    if day == "4A":
        for q in crown.inputs():
            if (
                q["block"] == "prior"
                or q["version"] != "both"
                or q["style"] != "regular"
            ):
                continue
            if pilot and q["seed"] not in (61012001, 61012004):
                continue
            for option in REGIMES:
                yield {**q, "option": option}
    else:
        for q in street.scenarios():
            if pilot and q["seed"] != 31912101:
                continue
            yield {
                **q,
                "priority": "reference" if q["control"] else "without",
                "style": next(n for n, x in town.PLANS.items() if x == q["plan"]),
            }


def address(q):
    if q["day"] == "4A":
        return (q["mode"], q["control"], q["option"])
    return street.turn(q)


def geometry_only(parent):
    """Change the approach point in the old street edition. No new spell menu."""
    old = native.files(parent)
    file = "adventure/giants_policy.mjs"
    donor = town.build(parent, "without")
    old[file] = native.files(donor)[file]
    install(
        old,
        "adventure/giants_turns.mjs",
        [
            (
                "creature:true,point:[...r.xy],distance:range(pc,r)",
                "creature:true,point:[...r.xy],width:r.width,z:r.z??0,distance:range(pc,r)",
            ),
            (
                "move(pc,choice.goal,budget,",
                "move(pc,choice.approach??choice.goal,budget,",
            ),
            (
                "note({action:'damage',id:target.id,cause,parts:applied,",
                "note({action:'damage',id:target.id,maxHP:a.p.hp,cause,parts:applied,",
            ),
        ],
    )
    require("adventure/frontier_aid.mjs" not in old, "extra action in historical check")
    return native.seal(parent.parent, old)


def actors(root, day, keys):
    versions = {}
    bases = {}
    for k in sorted(keys):
        *prior, selector = k
        key = tuple(prior)
        if day == "4A":
            if key not in bases:
                bases[key] = crown.build(root, *key, "both", "regular")
            versions[k] = bind(bases[key], selector)
        else:
            if key not in bases:
                parent = street.party.bind(aligned.build(root, "2A", *key))
                bases[key] = geometry_only(parent)
            versions[k] = (
                street.residents.augment(bases[key], selector)
                if selector
                else bases[key]
            )
    return versions


def scripts(day):
    if day == "2A":
        return {
            "run.mjs": town.script().replace(
                b"'visible-return',", b"'visible-return', 'carried-resident',"
            )
        }
    files = crown.scripts()
    key = "aftermath_crown_probe.mjs"
    files[key] = (
        files[key]
        .replace(
            b"'early-care',",
            b"'early-care','wish-attempt','noticed-treatment','reserve-Wish',",
        )
        .replace(
            b"    views,",
            b"""    wishPayments:log.filter(e=>e.kind==='source-payment'&&e.spell==='Wish')
    .map(e=>[e.round,e.owner,e.id,e.route,e.effect,e.effectRank,e.rank,e.channel]),
    views,""",
        )
    )
    return files


def label(day, pilot):
    return {
        "rankEligible": False,
        "pilot": pilot,
        "day": day,
        "source": source() if day == "4A" else town.source(),
        "design": digest(list(inputs(day, pilot))),
        "observers": {n: sha(b) for n, b in scripts(day).items()},
        "code": {
            k: sha((HERE / k).read_bytes())
            for k in (
                "frontier_follow.py",
                "frontier_wish.mjs",
                "frontier_crown.py",
                "frontier_town.py",
                "street_residents.py",
                "frontier_walk.mjs",
                "frontier_aid.mjs",
            )
        },
    }


def run(root, day, workers, pilot):
    require(not root.is_relative_to(ROOT), "use an external workspace")
    dest = root / (day + "-pilot" if pilot else day)
    dest.mkdir(mode=0o700, parents=True, exist_ok=True)
    info = label(day, pilot)
    draws.keep(dest / "design.json", encode(info))
    for n, b in scripts(day).items():
        draws.keep(dest / n, b)
    jobs = list(inputs(day, pilot))
    versions = actors(root / "bases", day, {address(q) for q in jobs})
    draws.keep(
        dest / "programs.json", encode([[*k, p.name] for k, p in versions.items()])
    )
    print(len(jobs), digest(info), flush=True)
    records = []
    for i in range(0, len(jobs), 64):
        batch = []
        items = []
        for q in jobs[i : i + 64]:
            k = digest(q)
            folder = versions[address(q)]
            p = dest / (k + ".json.gz")
            part = dest / (k + ".part")
            items.append((q, p, part, folder.name))
            if p.exists() or part.exists():
                continue
            spec = [{**q, "where": str(part)}]
            batch.append(
                Job(
                    k,
                    [
                        "node",
                        "--v8-pool-size=1",
                        str(dest / "run.mjs"),
                        str(folder),
                        day,
                        json.dumps(spec),
                    ],
                    timeout=180,
                    env={
                        "DRAW_CHECK": "clean",
                        "DRAW_RULE": "separate",
                        "UV_THREADPOOL_SIZE": "1",
                    },
                )
            )
        if batch:
            for r in run_jobs(batch, workers):
                require(
                    r.exitcode == 0 and not r.error and not r.timed_out,
                    r.key + " " + r.stderr.decode(errors="replace")[-1450:],
                )
        for q, p, part, v in items:
            result = draws.old.load(p if p.exists() else part)
            records.append(crown.validate(q, result, v))
            if not p.exists():
                part.replace(p)
        print("recorded", len(records), flush=True)
    for p in versions.values():
        verify_bundle(p, p.name)
    draws.keep(
        dest / "complete.json", encode({"label": digest(info), "records": records})
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("work", type=Path)
    p.add_argument("day", choices=DAYS)
    p.add_argument("--pilot", action="store_true")
    p.add_argument("--workers", type=int, default=1)
    args = p.parse_args()
    run(args.work.resolve(), args.day, args.workers, args.pilot)
