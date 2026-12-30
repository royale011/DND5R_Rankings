"""Derive one sealed roster for paired local and full-count investigations."""

import sys
from itertools import product
from pathlib import Path

from strength.storage import ROOT

from . import kennel_report as prior
from . import kennel_runs as k
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import digest, verify_bundle

HERE = Path(__file__).parent
CASES = prior.CASES
SIDES = prior.I.SIDES
RULES = ("local", "fill")
POLICIES = ("call", "listen", "barracks", "pools", "avoid", "delay")


def build(path, folder):
    files = opened(path)
    board = "adventure/picket_board.mjs"
    arena = "adventure/ambush_turns.mjs"
    book = "adventure/ambush.mjs"
    setup = "adventure/well_practice.mjs"
    files["adventure/responder_paths.mjs"] = (HERE / "responder_paths.mjs").read_bytes()
    for key in (arena, board):
        files[key] = b"import * as roads from './responder_paths.mjs';\n" + files[key]
    change = k.p.I.trial.ed.change
    change(
        files,
        board,
        [
            (
                "export const tiles=",
                """for(let y=8;y<=10;y++)for(const x of [11,12])put('stream',x,y);
let active=false;
export const activate=()=>{active=true;};
export const reset=()=>{active=false;};
export const tiles=""",
            ),
            (
                "  if(left===right)return true;",
                "  if(left==='stream'||right==='stream')return roads.link(p,q);\n  if(left===right)return true;",
            ),
            (
                "  if(inside(q)==='kennel'||inside(p)==='kennel'){",
                "  if(roads.approach(p)||roads.approach(q))return roads.sight(p,q,light||sun);\n  if(inside(q)==='kennel'||inside(p)==='kennel'){",
            ),
            (
                "if(walls.has(pos(n))||!allowed(n))continue;",
                "if(!active&&roads.approach(n)||walls.has(pos(n))||!allowed(n))continue;",
            ),
        ],
    )
    change(
        files,
        book,
        [
            (
                "const edges=[['junction','cart-road',264]",
                """const edges=[...['h6','h7','h8','patrol'].flatMap(k=>[[k,'responding',5],[k,'threshold',5]]).filter(([k,v])=>!(v==='threshold'&&['h6','h8'].includes(k))),
    ['responding','threshold',5],['threshold','report-route',5],['report-route','h7',5],['junction','cart-road',264]""",
            )
        ],
    )
    plug = "".join((HERE / ("responder_" + k + ".js.inc")).read_text() for k in ("wave", "news"))
    change(
        files,
        arena,
        [
            (
                "  function watch(which,zone,now,positions){",
                """  const extras=[1,2,3,4].map(i=>make('Goblin','patrol-'+i,'patrol',[...roads.posts['patrol-'+i],0]));
  const reinforcements=[...den.slice(0,5),...rear.filter(r=>r.name==='Goblin'),...extras];
  for(const r of reinforcements)r.relay=true;
  function watch(which,zone,now,positions){
    board.reset();""",
            ),
            ("actors:[...wolves.map", "actors:[...extras.map(t=>t.actor),...wolves.map"),
            (
                "const orderSeats=[...sentries,...wolves];",
                "const orderSeats=[...sentries,...wolves,...reinforcements];",
            ),
            (
                "const living=()=>sentries.filter(q=>q.e.hp>0).concat(activeWolves());",
                "const living=()=>sentries.filter(q=>q.e.hp>0).concat(activeWolves(),assigned());",
            ),
            ("    const rule=kennel.facts", plug + "    const rule=kennel.facts"),
            (
                "      log('fight',{id,target,order:placeInRound()});",
                "      log('fight',{id,target,order:placeInRound()});muster();",
            ),
            (
                files[arena]
                .decode()
                .split("    function arrive(b){")[1]
                .split("    function handle(id,i,view)")[0],
                "newArrival(b);if(pack.arrival)board.activate();}\n",
            ),
            (
                "      const r=sentries.find(g=>g.id===id);",
                "      const r=sentries.concat(reinforcements).find(g=>g.id===id);",
            ),
            ("...teeth()].filter(r=>r.id!==exclude)", "...teeth(),...assigned()].filter(r=>r.id!==exclude)"),
            (
                "if(!boss&&note.chiefAt!==null&&chained().length){",
                "if(!boss&&!r.relay&&note.chiefAt!==null&&chained().length){",
            ),
            (
                "      const targets=up().filter(id=>board.line(here(),spot(id),true,true));",
                """      if(pack.arrival&&!r.relay&&cave(here())&&!up().some(id=>board.line(here(),spot(id),true,true))){
        const move=route(here(),speed,p=>board.mouth(p)||board.stairs(p),false,r.id);
        if(move.paid){
          own(idx,r.id,'Disengage',ref('Goblin'),()=>({id:r.id}),'bonus');
          travel(r.id,move,speed,'search',{disengage:true});
        }
      }
      const targets=up().filter(id=>board.line(here(),spot(id),true,true)&&(!r.relay||dist(here(),spot(id))<=60));""",
            ),
            (
                "const disadvantage=!!j||defending.has(person)||!melee&&(prone.has(person)||reach>(bow?80:30));",
                """const unseen=Boolean(r.relay)&&!see(person,here());
          const disadvantage=!!j||!unseen&&defending.has(person)||!melee&&(prone.has(person)||reach>(bow?80:30)||!!r.relay&&up().some(k=>dist(here(),spot(k))<=5));""",
            ),
            (
                "const advantage=melee&&prone.has(person);",
                "const advantage=unseen||melee&&prone.has(person);",
            ),
            (
                "      if(pack.alarm)return; // keep the scheduled investigation even after the last bite",
                "      if(pack.alarm&&!pack.arrival)return;",
            ),
            ("      if(h>=3){", "      if(h>=6)return observeGuard(orderSeats[h],rd);\n      if(h>=3){"),
            ("turnOffset:kennel.turnClock()", "turnOffset:roads.clock()"),
            (
                "        if(kind==='enemy'&&i>=3){",
                """        if(kind==='enemy'&&i>=6){
          relief.init??=dice(20,'relay','initiative');
          return relief.init;
        }
        if(kind==='enemy'&&i>=3){""",
            ),
            (
                "          pack.turns.push([boundary.round,boundary.ordinal,who,t]);",
                """          if(boundary.ordinal===0)sequence=0;
          if(boundary.index>=22){
            relief.clock.push([boundary.round,boundary.ordinal,who,t]);return;
          }
          boundary={...boundary,ordinal:sequence++};frame.boundary=boundary;
          pack.turns.push([boundary.round,boundary.ordinal,who,t]);""",
            ),
            ("    const limit=20;", "    const limit=36;"),
            ("        pack.end=wolves.map", "        relief.end=describe();\n        pack.end=wolves.map"),
            (
                "const local=()=>current==='road'?road:den.concat",
                "const local=()=>current==='road'?road:den.filter(t=>t.zone==='h6').concat",
            ),
            ("den.filter(x=>x.e.hp<=0).length", "den.filter(x=>x.zone==='h6'&&x.e.hp<=0).length", 2),
            (
                "seenLosses:den.filter(r=>r.e.hp===0).length",
                "seenLosses:den.filter(r=>r.zone==='h6'&&r.e.hp<=0).length",
            ),
        ],
    )
    change(
        files,
        arena,
        [
            (
                "    function second(i,rd){",
                (HERE / "responder_defense.js.inc").read_text() + "    function second(i,rd){",
            ),
            (
                "      if(intercept(i,rd,movement))return true;",
                """      if(pack.arrival&&!pack.provoked)hiss.delete(id);
      if(intercept(i,rd,movement))return true;
      if(answerThreat(i,rd)||seekThreat(i,rd,movement))return true;""",
            ),
            (
                "          log('attack',{id:r.id,target:person,weapon,reach",
                """          if(pack.arrival){attackers.add(r.id);lastReport=rd;}
          log('attack',{id:r.id,target:person,weapon,reach""",
            ),
            (
                "      if(!living().length){\n        if(!squad().every",
                """      if(pack.arrival&&relief.reporter&&!relief.reporter.delivered&&unit(relief.runner).zone==='report-route')return;
      if(pack.arrival&&[...waiting.values()].some(v=>!v.finished))return;
      if(!living().length){
        if(!squad().every""",
            ),
            (
                "        if(note.held!==null&&up().some(k=>board.atPost(spot(k))))endNow('controlled');",
                """        if(note.held!==null&&up().some(k=>board.atPost(spot(k))))endNow('controlled');
        else if(pack.arrival&&living().length===0&&up().length===1&&squad().length>1)endNow('tend');""",
            ),
        ],
    )
    change(
        files,
        book,
        [
            (
                "    while(s.nativeActive)wait(s.now+1);\n    return decision;",
                """    while(s.nativeActive)wait(s.now+1);
    const state=journal().post.operation;
    trip.exit={at:s.now,stop:state.stop,body:body(),stock:{...stock},driver};
    if(!['controlled','tend'].includes(state.stop))return 'stop';
    trip.verdict.decision='meet';
    return 'meet';""",
            ),
            (
                "    if(p.checkMouth()==='contact')return stop('response');",
                """    if(p.checkMouth()==='stop')return stop('response');
    if(!recoverParty())return;
    retrieve(false);""",
            ),
            (
                "seconds:seconds+npc.standingDelay(atWork())",
                "seconds:seconds+npc.standingDelay(roster.filter(id=>ids.includes(id)))",
            ),
            (
                "    trip.h6=s.now;",
                """    trip.beforeH6=npc.status().enemies.filter(v=>v.zone==='h6'&&v.alive&&!v.escaped).map(v=>v.id);
    trip.h6=s.now;""",
            ),
        ],
    )
    files[setup] = (HERE / "responder_day.mjs").read_bytes()
    return seal(folder, files).name


def programmes(parent, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external")
    dest = out / "programs"
    dest.mkdir(exist_ok=True, parents=True)
    codes = {k: build(parent / "programs" / v, dest) for k, v in load(parent, "links").items()}
    if not (out / "links.gz").exists():
        record(out, "links", codes)
    require(load(out, "links") == codes, "wrong program")
    return codes


def select(original, rule, policy, behavior):
    require(rule in RULES and policy in POLICIES and behavior in ("join", "report"), "bad treatment")
    return [
        dict(r["q"], replacement=rule, relay=policy, behavior=behavior)
        for r in original
        if r["contact"]["operation"]["pack"]["arrival"]
    ]


def runs(home, out, n, policies, behavior="join"):
    require(1 <= n <= 16, "physical cores")
    parent = prior.public()
    codes = programmes(home, out)
    for policy, c, side, rule in product(policies or POLICIES, CASES, SIDES, RULES):
        key = f"ordinary-{c}-{side}"
        orig = load(home, key)
        witness = load(home.parent / "life", "life")["rows"]
        checked = [witness.get(digest(x), x) for x in orig]
        require(parent["cells"][key] == [len(orig), digest(checked)], "wrong source")
        qs = select(orig, rule, policy, behavior)
        tag = f"{behavior}-{policy}-{c}-{side}-{rule}"
        if not (out / (tag + ".gz")).exists():
            data = k.p.I.j.stage.ed.ed.grid.play(out, codes, qs, side, n) if qs else []
            record(out, tag, data)
        data = load(out, tag)
        require([d["q"] for d in data] == qs, "wrong cases")
        print(
            tag,
            len(qs),
            sum(t["contact"]["operation"]["stop"] == "controlled" for t in data),
            digest(data),
            flush=True,
        )
    for v in codes.values():
        verify_bundle(out / "programs" / v, v)


if __name__ == "__main__":
    runs(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), sys.argv[5:], sys.argv[4])
