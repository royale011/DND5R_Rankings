"""Keep hit-die draws independent across rest sites. Do not reroll a damaged character by changing earlier travel."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import junction_runs as stage
from .chain_catalog import require
from .continuity_edition import install, opened, seal
from .ritual_trials import load, record
from .validation import digest, verify_bundle

REPORT = stage.report
UPSTREAM = {"pursue": "return3", "deliver": "return3", "unled": "return3", "camp": "camp"}
ARMS = (*UPSTREAM, "regroup", "direct", "care", "late")


def build(dest, parent):
    dest.mkdir(exist_ok=True)
    files = opened(parent)
    path = stage.ed.DAY
    body = files[path].decode()
    # The site comes from the committed party ledger. Neither the seed nor
    # the chosen plan can name the site. The existing roadside draw is kept.
    old = "h.party.rests.begin(id,'short')"
    require(1 <= body.count(old) <= 3, "other resting mechanism")
    files[path] = body.replace(old, "h.party.rests.begin(id,'short',{site:at(id)})").encode()
    install(
        files,
        "adventure/rest.mjs",
        [
            ("begin(id,kind,{activity=", "begin(id,kind,{site=null,activity="),
            (
                "a.active={kind,startedAt:now",
                """if(kind==='short')check(['junction','pit','h6','village'].includes(site),'unbound recovery site');
    a.active={kind,site,startedAt:now""",
            ),
            (
                "this.#emit('period-finished',id,{kind:r.kind,rested:",
                "this.#emit('period-finished',id,{kind:r.kind,site:r.site,rested:",
            ),
        ],
    )
    install(
        files,
        "adventure/native_payments.mjs",
        [
            (
                "a.rest(r.kind==='long',labelled(dice,'rest',0,id,r.kind));",
                """const place=r.period.site;
    const scope=r.kind==='long'||place==='junction'?'rest':'rest/'+place;
    a.rest(r.kind==='long',labelled(dice,scope,0,id,r.kind));""",
            )
        ],
    )
    return seal(dest, files)


def source(verified, day, arm):
    return verified / UPSTREAM[arm] if arm in UPSTREAM else day / ("care" if arm == "late" else arm)


def rows(verified, day, arm, side, signed):
    if arm in UPSTREAM:
        if arm == "camp":
            values = load(verified / "camp", side)
            require(signed["runs"]["camp-" + side] == [len(values), digest(values)], "different camp")
            return values
        key = arm + "-" + side
        a = load(verified / "hauls", key)
        b = load(verified / "return3", key)
        for k, v in ((key, a), ("exit-" + key, b)):
            require(signed["runs"][k] == [len(v), digest(v)], "source drift")
        continued = {stage.run.TRIAL.addr(x): x for x in b}
        return [continued.get(stage.run.TRIAL.addr(x), x) for x in a]
    if arm == "regroup":
        return load(day / arm, side) + load(day / arm, "extra-" + side)
    if arm == "late":
        return load(day / "care", "late-" + side)
    a = load(day / arm, side)
    if arm == "direct":
        newer = {stage.run.TRIAL.addr(x) for x in load(day / "care", side)}
        return [x for x in a if stage.run.TRIAL.addr(x) not in newer]
    return a


def needed(x):
    # Every possible later short recovery is included, not just the spells
    # or deaths that ultimately changed. The roadside-only roll is unchanged.
    return any(t["type"] == "short-rest" for t in x["log"]) or bool(x["haul"].get("pitCare", {}).get("to"))


def run(root, day, out, n):
    require(1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()), "external only")
    out.mkdir(exist_ok=True)
    signed = REPORT.public()
    for arm in ARMS:
        parent = source(root, day, arm)
        codes = {
            k: build(out / "programs", parent / "programs" / v).name for k, v in load(parent, "links").items()
        }
        if (out / (arm + "-links.gz")).exists():
            require(codes == load(out, arm + "-links"), "other program")
        else:
            record(out, arm + "-links", codes)
        for side in stage.run.SIDES:
            key = arm + "-" + side
            q = [x["q"] for x in rows(root, day, arm, side, signed) if needed(x)]
            print(key, len(q), flush=True)
            if (out / (key + ".gz")).exists():
                require([x["q"] for x in load(out, key)] == q, "wrong set")
                continue
            fresh = stage.ed.ed.grid.play(out, codes, q, side, n)
            record(out, key, fresh)
        for v in codes.values():
            verify_bundle(out / "programs" / v, v)


if __name__ == "__main__":
    run(*(Path(k) for k in sys.argv[1:4]), int(sys.argv[4]))
