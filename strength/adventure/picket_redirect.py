"""Replay every first scimitar knockout with a possible adjacent second target."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import picket_relief as treatment
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import digest, verify_bundle

p = treatment.first


def build(work, base):
    files = opened(base)
    p.I.trial.ed.change(
        files,
        "adventure/ambush_turns.mjs",
        [
            ("const person=peer(r.id,rd,'picket-target',", "let person=peer(r.id,rd,'picket-target',"),
            ("const i=ids.indexOf(person),a=hero(person);", "let i=ids.indexOf(person),a=hero(person);"),
            ("const reach=dist(here(),spot(person));", "let reach=dist(here(),spot(person));"),
            (
                "for(let j=0;j<count&&able(a)&&r.e.hp>0;j++){",
                """for(let j=0;j<count&&r.e.hp>0;j++){
          if(!able(a)){
            need(j===1&&boss&&melee,'second attack only');
            const options=up().filter(w=>dist(here(),spot(w))<=5&&board.line(here(),spot(w),true,true));
            if(!options.length)break;
            const victim=peer(r.id,rd,'second-blade',options,w=>w,w=>Number(!tempers.has(w)));
            log('retarget',{id:r.id,previous:person,target:victim,options});
            person=victim;i=ids.indexOf(person);a=hero(person);reach=dist(here(),spot(person));
          }""",
            ),
        ],
    )
    return seal(work, files)


def versions(prior, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "no staging in project")
    root = out / "programs"
    root.mkdir(parents=True, exist_ok=True)
    codes = {k: build(root, prior / "programs" / v).name for k, v in load(prior, "links").items()}
    if not (out / "links.gz").exists():
        record(out, "links", codes)
    require(codes == load(out, "links"), "changed exchange")
    return codes


def opportunity(x):
    # Inclusive screen. Even a possibly unconscious adjacent ally is replayed.
    # In both rulers only orthogonal or single diagonal steps are within 5 ft.
    w = x["contact"]
    points = {m["id"]: m["point"] for m in w["party"] + w["guards"]}
    for n, e in enumerate(w["operation"]["log"]):
        k = e["type"]
        if k == "move":
            points[e["id"]] = e["end"]
        if k == "redirect":
            points[e["id"]], points[e["other"]] = e["to"], e["from"]
        if (
            k == "attack"
            and e["id"] == "watch-chief"
            and e["weapon"] == "Scimitar"
            and not e["j"]
            and not e["after"]
            and any(
                m["id"] != e["target"]
                and max(abs(a - b) for a, b in zip(points[m["id"]], points[e["id"]], strict=True)) <= 1
                for m in w["party"]
            )
        ):
            return n
    return None


def baseline(home, care, key):
    data = load(home, key)
    alt = load(care, key)
    require(
        [x["q"] for x in alt] == [x["q"] for x in data if treatment.eligible(x)], "unverified first revision"
    )
    lookup = {p.I.a.addr(x): x for x in alt}
    return [lookup.get(p.I.a.addr(r), r) for r in data]


def run(home, care, out, n, partial):
    require(1 <= n <= 16, "physical")
    codes = versions(care, out)
    for style, case, side in treatment.batches():
        name = treatment.key(style, case, side)
        if partial and not (care / (name + ".gz")).exists():
            continue
        if (out / (name + ".gz")).exists():
            continue
        rows = baseline(home, care, name)
        queries = [t["q"] for t in rows if opportunity(t) is not None]
        replay = p.I.j.stage.ed.ed.grid.play(out, codes, queries, side, n) if queries else []
        require([x["q"] for x in replay] == queries, "incomplete replay")
        record(out, name, replay)
        print(
            name,
            len(queries),
            sum(any(y["type"] == "retarget" for y in v["contact"]["operation"]["log"]) for v in replay),
            digest(replay),
            flush=True,
        )
    for code in codes.values():
        verify_bundle(out / "programs" / code, code)


if __name__ == "__main__":
    run(*(Path(x) for x in sys.argv[1:4]), int(sys.argv[4]), "--partial" in sys.argv)
