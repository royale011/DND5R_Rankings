"""Keep a protected withdrawal separate from the exposed H4 limit."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import responder_aid as aid
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import digest, verify_bundle

west = aid.west


def build(root, folder):
    files = opened(root)
    change = west.run.k.p.I.trial.ed.change
    change(
        files,
        "adventure/ambush.mjs",
        [
            (
                "  function goWest(){",
                (west.run.HERE / "responder_carry.js.inc").read_text() + "  function goWest(){",
            ),
            ("const edges=[", "const edges=[['threshold','trail-camp',120],['trail-camp','threshold',120],"),
            (
                "    if(!p.goWest())return stop('west-open');",
                """    if(!p.goWest()){
      if(!p.takeCover())return stop('west-open');
      if(!act('light'))return stop('no-light-after-cover');
      if(!p.goWest())return stop('second-west-open');
    }""",
            ),
            (
                "    trip.west=structuredClone(journal().west);",
                """    if(trip.west)trip.firstWest=trip.west;
    trip.west=structuredClone(journal().west);""",
            ),
            ("beforeDen,goWest,readyBody", "beforeDen,goWest,takeCover,readyBody"),
        ],
    )
    change(
        files,
        "adventure/ambush_turns.mjs",
        [
            (
                "    const priorWater=!!pressure.reporter?.water;",
                """    const earlier=observed.west;
    const priorWater=!!pressure.reporter?.water||!!earlier?.surge;""",
            ),
            ("    snake.e.hp=pressure.snakeHP;", "    if(!earlier)snake.e.hp=pressure.snakeHP;"),
            ("debris:pressure.debris,log:[]", "debris:earlier?.debris??pressure.debris,log:[]"),
            (
                "        if(confirm()&&!order())incoming.done=frame.now;",
                """        incoming.remainingSnake=snake.e.hp;incoming.remainingGuard=lookout.e.hp;
        incoming.positions=pc.map(p=>p.slice());incoming.people=day.party.map(health);
        if(confirm()&&!order())incoming.done=frame.now;""",
            ),
        ],
    )
    change(
        files,
        "adventure/well_practice.mjs",
        [
            (
                "  return {q,west:",
                "  return {q,withdraw:x.trip.cover??null,firstWest:x.trip.firstWest??null,west:",
            )
        ],
    )
    return seal(folder, files).name


def eligible(x):
    return (
        x["stop"] == "west-open"
        and not x["west"]["passed"]
        and not any(t[2] for t in x["crew"])
        and sum(t[1] == 0 for t in x["crew"]) == 1
    )


def programmes(parent, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external")
    folder = out / "programs"
    folder.mkdir(parents=True, exist_ok=True)
    codes = {k: build(parent / "programs" / v, folder) for k, v in load(parent, "links").items()}
    if not (out / "links.gz").exists():
        record(out, "links", codes)
    require(codes == load(out, "links"), "new cohort")
    return codes


def play(parent, out, n):
    require(1 <= n <= 16, "workers")
    codes = programmes(parent, out)
    for tag, side in west.tags():
        qs = [x["q"] for x in load(parent, tag) if eligible(x)]
        if not (out / (tag + ".gz")).exists():
            data = west.run.k.p.I.j.stage.ed.ed.grid.play(out, codes, qs, side, n) if qs else []
            record(out, tag, data)
        data = load(out, tag)
        require([x["q"] for x in data] == qs, "unmatched care")
        if data:
            print(
                tag,
                len(data),
                sum(bool(x["withdraw"]) for x in data),
                sum(t["delivered"] for t in data),
                digest(data),
                flush=True,
            )
    for code in codes.values():
        verify_bundle(out / "programs" / code, code)


if __name__ == "__main__":
    play(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
