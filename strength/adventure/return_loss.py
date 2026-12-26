"""Resolve only the source-backed walk to Phandalin after the wagon is robbed."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import return_ridge as ridge
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import verify_bundle


def patch(files):
    book = "adventure/ambush.mjs"
    turns = "adventure/ambush_turns.mjs"
    ridge.f.change(
        files,
        turns,
        [
            (
                "    knockout:id=>knocked.has(id),",
                "    collapseTimes:()=>ids.map(id=>knocked.get(id)?.startedAt??null),knockout:id=>knocked.has(id),",
            )
        ],
    )
    ridge.f.change(
        files,
        book,
        [
            (
                "const wagonStage=(from,to)=>!driver",
                "const wagonStage=(from,to)=>!trip.roadLoss&&!driver",
            ),
            (
                "    if(travel||unresolvedPosition)return [];",
                """    if(travel||unresolvedPosition)return [];
    if(trip.roadLoss)return z==='junction'&&trip.roadLoss.ready?[{to:'village'}]:[];""",
            ),
            (
                "  function overnight(place){",
                """  // The chapter allows the survivors to leave. The individual spoils
  // and their destination are unknown. Quarantine borrowed kit for this
  // trip; this is not an assertion that the robbers carry all the cargo.
  world('lost-access','road',ctx=>{
    const loss=trip.roadLoss;
    need(loss&&ctx.now===loss.hit+1&&ids.every(id=>npc.knockout(id)),'interrupted robbery');
    const changes=loss.sealed.filter(g=>g.holder!==null).map(g=>custody(g.id,g.holder,null,'junction'));
    return apply(changes,{at:ctx.now});
  },ctx=>{trip.roadLoss.removed=ctx.now;});
  function toTown(){
    const b=npc.status();
    need(b.road.finished&&b.road.lost&&b.active.length&&!s.nativeActive&&
      ids.every(id=>npc.knockout(id)&&!actor(id).dead&&actor(id).hp===1)&&whole('junction'),'not the robbery ending');
    const blocked=[...loans.map(g=>g.entityId),...entities.filter(e=>e.id==='spellbook').map(e=>e.id)];
    const loss=trip.roadLoss={hit:s.now,falls:npc.collapseTimes(),robbers:b.active,crew:body(),
      sealed:blocked.map(id=>({id,holder:held(id)})),loanCp:loans.reduce((n,g)=>n+g.replacementCp,0)};
    schedule('lost-access',s.now+1);
    while(s.now<loss.hit+3660&&!foot())wait(s.now+6);
    need(foot()&&ids.every(id=>!npc.knockout(id))&&blocked.every(k=>!held(k)),'unpaid recovery');
    loss.ready=s.now;
    mark('recovered');
    const id=mobile()[0],go=view(id).attempts.find(a=>a.adapterId==='travel-party'&&a.to==='village');
    need(go,'no unladen walk');
    const elapsed=start(id,go);
    wait(s.now+elapsed);
    need(lastAction(id)?.status==='completion'&&whole('junction')&&ids.every(k=>here(k,'village'))&&
        blocked.every(k=>at(k)==='junction')&&!trip.received,'distinguish persons and freight');
    loss.arrival=s.now;
    mark('town');
  }
  function overnight(place){""",
            ),
            (
                "player:Object.freeze({processCaptive,",
                "player:Object.freeze({toTown,processCaptive,",
            ),
        ],
    )
    ridge.f.change(
        files,
        "adventure/well_practice.mjs",
        [
            (
                "  const stop=head.controller.stopped;",
                """  const stop=head.controller.stopped;
  assert.equal(stop,'road-not-cleared');
  t.player.mark('robbed');
  t.player.toTown();""",
            ),
            ("  return {q,firstWest:", "  return {q,loss:trip.roadLoss,firstWest:"),
        ],
    )


def bind(prior, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external results only")
    dst = out / "programs"
    dst.mkdir(exist_ok=True, parents=True)
    codes = {}
    for tag, h in ridge.old.roads.anchor(prior).items():
        if not tag.startswith("aid-"):
            continue
        parent = prior / "pool" / "programs" / h
        verify_bundle(parent, h)
        files = opened(parent)
        patch(files)
        codes[tag] = seal(dst, files).name
    if not (out / "links.gz").exists():
        record(out, "links", codes)
    require(load(out, "links") == codes, "changed loss conditions")
    return codes


def eligible(x):
    return x["road"].get("lost") and x["stop"] == "road-not-cleared"


def run(prior, earlier, work, out, n):
    codes = bind(prior, out)
    for source in ("old", "fresh"):
        for tag, data in ridge.groups(prior, earlier, work, source):
            qs = [x["q"] for x in data if eligible(x)]
            if qs:
                ridge.control.launch(out, out, source + "-" + tag, codes[tag], qs, n)


if __name__ == "__main__":
    run(*(Path(i) for i in sys.argv[1:5]), int(sys.argv[5]))
