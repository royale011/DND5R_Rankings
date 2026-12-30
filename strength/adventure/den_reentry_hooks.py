"""Extend the sealed H8 encounter once, leaving the original run intact."""

from pathlib import Path

from strength.adventure import mouth_runs as parent
from strength.adventure.convoy_edition import change

HERE = Path(__file__).parent


def source(name):
    return (HERE / name).read_text()


def install(files):
    turn, world, log = parent.base.ARENA, parent.base.BOOK, parent.base.cap.LOG
    files["adventure/fork_policy.mjs"] = source("den_reentry_policy.mjs").encode()
    files["adventure/field_picker.mjs"] += (
        b"\nexport function secondAddress(seed){assert.equal(current.room,'1A');current.room='1A/fork';current.seed=seed;}\n"
    )
    files["adventure/well_dice.mjs"] += (
        b"\nexport function switchDice(seed){current.seed=seed;current.counts.clear();}\n"
    )
    change(
        files,
        "adventure/battle_clock.mjs",
        [
            (
                "const present=ids.filter(i=>roster[i].id!==driver);",
                "const present=ids.filter(i=>roster[i].id!==driver&&!(npcOperationId==='h4'&&roster[i].actor.dead));",
            ),
            (
                "(['h7','h8'].includes(zone)&&m.actor.dead)",
                "((['h7','h8'].includes(zone)||npcOperationId==='h4')&&m.actor.dead)",
            ),
        ],
    )
    # Only the surviving roster crosses H4. A corpse left at H8 takes
    # neither a turn nor a square in a later chamber.
    text = files[turn].decode()
    start = text.index("  function crossing(zone,now){")
    stop = text.index("  function open(which,zone,now,positions)", start)
    block = text[start:stop].replace(
        "    need(!detached()",
        "    const alive=new Set(ids.filter((k,i)=>!day.party[i].dead));\n    const fit=()=>day.party.every((a,i)=>!alive.has(ids[i])||able(a));\n    need(!detached()",
    )
    block = block.replace(
        "const seeing=i=>feet(pc[1],lookout.xy)",
        "const seeing=i=>feet(pc[deal.again?ids.indexOf(deal.forkLight):1],lookout.xy)",
    )
    block = block.replace(
        "if(quietRoad)incoming.returnOrder",
        "if(deal.again)incoming.carrier=deal.forkLight;\n    if(quietRoad)incoming.returnOrder",
    )
    block = block.replace("day.party.every(able)", "fit()").replace(
        "ids.map((_,i)=>i).sort", "ids.map((_,i)=>i).filter(i=>alive.has(ids[i])).sort"
    )
    block = block.replace(
        "incoming.passed.length===4", "incoming.passed.length===alive.size"
    ).replace(
        "ids.filter((who,k)=>!saved(who)",
        "ids.filter((who,k)=>alive.has(who)&&!saved(who)",
    )
    files[turn] = (text[:start] + block + text[stop:]).encode()
    change(
        files,
        turn,
        [
            (
                "  const fighters=zone=>rear.filter",
                "  const postsAt=zone=>zone==='h7'&&lookout.zone==='h7'?[...rear,lookout]:rear;\n  const fighters=zone=>postsAt(zone).filter",
            ),
            (
                "room=rear.filter(r=>r.zone===zone);",
                "room=postsAt(zone).filter(r=>r.zone===zone&&r.e.hp>0&&!r.escaped&&!r.out);",
            ),
            (
                "const knowsAmbush=i=>shaftState?.rim?.lead",
                "const knowsAmbush=i=>!!(deal.again&&deal.fork.prepared)||shaftState?.rim?.lead",
            ),
            ("  const roomState={warned:", "  let roomState={warned:"),
            (
                "    rimState:()=>",
                source("den_reentry_guard.js.inc") + "\n    rimState:()=>",
            ),
            (
                "    need(queued&&shaftState&&shaftState.contact===now,'missing clocked reveal');",
                "    need(queued?shaftState&&shaftState.contact===now:!!deal.again&&deal.path==='stairs','missing clocked reveal');",
            ),
            (
                "      r.e.sceneDeparted=false;r.speedUntil=null;r.spears=2;",
                "      r.e.sceneDeparted=false;r.speedUntil=null;if(!deal.again||r.spears===undefined)r.spears=2;",
            ),
            (
                "    const crewMode=deal.handcall;",
                "    const crewMode=queued?deal.handcall:null;",
            ),
            (
                "grouped(which,room[i],who,disadvantage,single)",
                "grouped(deal.again?'return-'+which:which,room[i],who,disadvantage,single)",
            ),
            (
                "const priorWater=!!pressure.reporter?.water||!!earlier?.surge||!!earlier?.earlier;",
                """const hadWater=!!pressure.reporter?.water||!!earlier?.surge||!!earlier?.earlier;
    const priorWater=deal.again?!!(hadWater&&!deal.fork.pool):hadWater;""",
            ),
            (
                "    if(earlier)need(quietRoad,",
                "    if(earlier&&!deal.again)need(quietRoad,",
            ),
            (
                "    if(quietRoad&&deal.walkBack",
                "    if(quietRoad&&!deal.again&&deal.walkBack",
            ),
            (
                "    const staying=earlier?.surge",
                "    const staying=!deal.again&&earlier?.surge",
            ),
            (
                "        if(!incoming.alert&&!pressure.warned)return true;",
                "        if(!incoming.alert&&!pressure.warned&&!deal.again)return true;",
            ),
            (
                "      const guardSeen=lookout.e.hp>0&&seeing(i)&&(pressure.warned||incoming.alert)",
                "      const guardSeen=lookout.e.hp>0&&seeing(i)&&(pressure.warned||incoming.alert||deal.again)",
            ),
        ],
    )
    files[
        world
    ] = b"""import {judgment,feedback,leaveFork,tryAgain,reviewMidway} from './fork_policy.mjs';
import {secondAddress} from './field_picker.mjs';
import {switchDice} from './well_dice.mjs';
""" + files[world]
    change(
        files,
        world,
        [
            (
                "    const spellLight=()=>light>s.now+480",
                """    function lightOwner(){
      const flame=log.findLast(t=>t.type==='ignite'&&t.light===light);
      return flame?.id??(litSteel?held(striker):'cleric');
    }
    const spellLight=()=>retrace?(light>s.now+480&&mobile().includes(lightOwner())&&able(actor(lightOwner()))||
        someone('light')||['wizard','warlock','rogue'].some(id=>step(id,'ignite'))):light>s.now+480""",
            ),
            (
                "const together=z=>atWork().every(id=>able(actor(id))",
                "const together=z=>(retrace?mobile():atWork()).every(id=>able(actor(id))",
            ),
            (
                "const legs=to==='h6'?atWork().map",
                "const legs=to==='h6'?(retrace?mobile():atWork()).map",
            ),
            (
                "      if(!march('h8','h6'))return end('descent-open');",
                """      if(retrace?.plan.direct){
        if(!spellLight())return end('west-dark');
        trip.belowExit.clear=true;
        if(!someone('leave-kennel'))return end('west-door');
        deal.forkLight=lightOwner();
        need(mobile().includes(deal.forkLight)&&able(actor(deal.forkLight)),'missing returning lamp');
        if(!goWest()||!rescue(true)||!someone('travel-party',d=>d.to==='h6'))return end('west-open');
      }else if(!march('h8','h6'))return end('descent-open');""",
            ),
            (
                "      if(!someone('show-proof'))return end('cannot-present');",
                """      if(retrace){
        const observed=npc.signs();
        const shown=ids.some(id=>at(id)==='h6'&&held('evidence')===id&&able(actor(id)));
        const view={leader:observed.chief,prisoner:observed.hostage,standing:observed.standing,proof:shown,
           fit:observed.recovered,aim:true,earlierLosses:log[0].signs.seenLosses,report:retrace.talk?.view.report??'none'};
        const answer=judgment(view);
        record('proof-return',{view,answer});
        if(answer!=='ransom')return end('no-proof');
      }
      if(!someone('show-proof'))return end('cannot-present');""",
            ),
            (
                "    if(trip.meeting&&from==='junction'&&to==='threshold')delta=6000;",
                "    if((retrace||trip.meeting)&&from==='junction'&&to==='threshold')delta=6000;",
            ),
            (
                "    if(trip.meeting&&!joinFirst&&to==='junction'",
                "    if(!retrace&&trip.meeting&&!joinFirst&&to==='junction'",
            ),
            (
                "  const advantage=(tag,n,...address)=>face(seed,n,",
                "  const advantage=(tag,n,...address)=>face(deal.seed,n,",
            ),
            (
                "  const legTimes=",
                source("den_reentry_actions.js.inc") + "\n  const legTimes=",
            ),
            (
                "  const edges=[['threshold','h7',180]",
                "  const edges=[['threshold','h8',120],['threshold','h7',180]",
            ),
            (
                "    if(travel||unresolvedPosition)return [];",
                """    if(travel||unresolvedPosition)return [];
    if(retrace&&!permissions.freed){
      if(z==='junction'&&trip.legs.at(-1).from==='threshold'&&!retrace.arrived)return [{to:'threshold'}];
      if(z==='threshold')return [{to:'junction'},{to:'h6'}];
      if(z==='h6')return [{to:'threshold'}];
    }""",
            ),
            (
                "if(payload.to==='h6')pendingRoom=",
                "if(retrace&&payload.to==='threshold')retrace.arrived=true;if(!retrace&&payload.to==='h6')pendingRoom=",
            ),
            (
                "    if(from==='h6'&&!roomCleared())return no(",
                "    if(from==='h6'&&!roomCleared()&&!(retrace&&retrace.talk))return no(",
            ),
            (
                "    function leaveUnderCover(r){",
                source("den_reentry_resume.js.inc")
                + "\n    function leaveUnderCover(r){",
            ),
            (
                "      if(!someone('travel-party',d=>d.to==='village'))return 'surface-open';\n      acceptGoods(false);\n      return 'returned-from-base';",
                "      if(fromFork())return 'revisit';\n      if(!someone('travel-party',d=>d.to==='village'))return 'surface-open';\n      acceptGoods(false);\n      return 'returned-from-base';",
            ),
            (
                "    const shaftEntry=true;\n    const stopped=approach();",
                """    return expedition(true);
    function expedition(shaftEntry){
    const stopped=shaftEntry?approach():null;""",
            ),
            (
                "      if(deal.handcall&&r.exit)return end(leaveUnderCover(r));",
                """      if(deal.handcall&&r.exit){
        const result=leaveUnderCover(r);
        return result==='revisit'?resume():end(result);
      }""",
            ),
            (
                "    return reportBack();\n  }\n\n  function returnGuideNow(){",
                "    return reportBack();\n    }\n  }\n\n  function returnGuideNow(){",
            ),
            (
                "      if(!march('h6','h8'))return 'approach-open';",
                "      if(retrace?.plan.direct?!someone('kennel-again'):!march('h6','h8'))return 'approach-open';",
            ),
            (
                "      need(entered&&permissions.accepted&&!trip.leftShaft&&",
                "      need(entered&&permissions.accepted&&(retrace||!trip.leftShaft&&",
            ),
            (
                "!log.some(t=>t.type==='breach'||t.type==='contact'),'different withdrawal'",
                "!log.some(t=>t.type==='breach'||t.type==='contact')),'different withdrawal'",
            ),
            (
                "      deal.seed=face(seed,",
                "      deal.again=true;deal.seed=face(seed,",
            ),
            (
                "        need(!signal.growl&&(signal.members.filter(t=>t.fit).length<3||",
                """        if(retrace){
          via.brief=members;
          record('second-listen',{signal});
          if(signal.growl&&(members.filter(v=>v.fit).length<3||!members.some(v=>v.aid)))return 'rim-withdraw';
        }else need(!signal.growl&&(signal.members.filter(t=>t.fit).length<3||""",
            ),
            (
                "          need(study.route==='contact','expected an interrupted look');",
                "          need(retrace||study.route==='contact','expected an interrupted look');",
            ),
        ],
    )
    change(
        files,
        log,
        [
            ("policy:'parley',deal:q,", "policy:'parley',deal:{...q},"),
            (
                "  return {q,turnLedger:",
                "  return {q,posts:t.referee.registry.snapshotPosts(),probe:log.flatMap(e=>e.detail?.action==='inner-initiative'?[[e.at,e.detail]]:[]),turnLedger:",
            ),
            (
                "      for(const handcall of arms)histories[handcall]=during(q.seed,'1A',()=>run({...q,handcall})).result;",
                "      for(const [name,fork] of Object.entries(arms))histories[name]=during(q.seed,'1A',()=>run({...q,fork})).result;",
            ),
        ],
    )
