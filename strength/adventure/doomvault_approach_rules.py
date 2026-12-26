"""Exact child-only seams for the reviewed Doomvault edition."""
import json

from .live_pilot import HERE, ROOT, encode, sha
from .native_edition import once

PARENT = 'c84835b15bb4f205c4beaa276ace892d635bb9acda7bac0d2af539e30c6b8837'
OBJECTIVES = 'ad9dfbf7d4bf3e1ac97d71eaf17505e999392afa2362c9750c83f7103c21abcd'


def extra_sources():
    pins = json.loads((HERE/'doomvault_approach_sources.json').read_bytes())
    documents = {}
    result = {}
    for name, (file, pointer, digest) in pins.items():
        path = '5etools-src/data/'+file
        if path not in documents:
            raw = (ROOT/path).read_bytes()
            documents[path] = json.loads(raw), sha(raw)
        row, document_hash = documents[path]
        for token in pointer.split('/')[1:]:
            row = row[int(token)] if isinstance(row, list) else row[token]
        if sha(encode(row)) != digest:
            raise ValueError('unreviewed 2E approach source: '+name)
        result[name] = dict(row=row, ref=path+'#'+pointer, sha256=digest, documentSha256=document_hash)
    return result


def bind_live_objectives(source):
    """Use the original contract monitor on committed events, even before closing.

    The named live reader is only for this branch's local diagnostics. It does
    not close the Session, process pending events, or give an interim score.
    """
    if sha(source) != OBJECTIVES:
        raise ValueError('unreviewed Doomvault objective evaluator')
    source = once(source,
        b'export function evaluateObjectives(session, contract, {missing=[]}={}) {',
        b'''export function evaluateObjectives(session, contract, {missing=[]}={}) {
  return assessObjectives(session, contract, missing, false);
}
export function observeApproachObjectives(session, contract) {
  return assessObjectives(session, contract, [], true);
}
function assessObjectives(session, contract, missing, live) {''')
    source = once(source, b"!end?'unfinished horizon'", b"!end&&!live?'unfinished horizon'")
    source = once(source, b'e.at<=end.at', b'(!end||e.at<=end.at)')
    source = once(source, b'scorable=results.every', b'scorable=!!end&&results.every')
    return once(source, b"scorable?'verified':'incomplete'", b"live&&!end?'pending':scorable?'verified':'incomplete'")


def bind_approach(source):
    if sha(source) != PARENT:
        raise ValueError('unreviewed Doomvault parent')

    def seam(old, new):
        nonlocal source
        source = once(source, old.encode(), new.encode())

    seam('import {readFileSync}', "import {bindApproach} from './doomvault_approach.mjs';\nimport {readFileSync}")
    seam('import {evaluateObjectives}', 'import {evaluateObjectives,observeApproachObjectives}')
    seam("['unbound','controlled-fixture'].includes(approach)", "['unbound','controlled-fixture','full'].includes(approach)")
    seam("['area32','area31',40]", "['area32','area31',approach==='full'?30:40]")
    # The room controller borrows authority from this exact instance.
    seam('  const npc=new Map();', '''  const npc=new Map();
  const keyIds=['rebel-key','phaia-key'], roomEvents=[], restInterrupts=new Set();
  const full=approach==='full'?bindApproach({rules,loc,edges,keyIds,held,initialItems,pcIds,scouts,
    clock,horizon,dice,prone,place:id=>places[id],at:id=>at(id),area:id=>area(id),
    body:id=>body(id),member:id=>member(id),able:id=>able(id),known:id=>actualFacts(id),
    keyReceived:(id,key)=>keyReceipts.has(id+'|'+key),
    note:(kind,row)=>notes(kind,row),
    stageHits:(...args)=>stageHits(...args),applyHits:hits=>applyHits(hits),
    projectAlert:()=>projectAlert,expose:()=>{if(!full.exposed){full.exposed=true;projectAlert=Math.max(1,projectAlert);}},
    gateState:()=>gates,session:()=>session,move:(...args)=>moveEffect(...args),
    current:id=>current(id),channel:(...args)=>channel(...args),canAct:id=>canAct(id),
    stop:()=>materialStop,schedule:(time,d)=>roomEvents.push({at:time,adapterId:world.id,sourceRef:world.sourceRef,...d}),
    turnRef:()=>binding.ownTurns.rules.yourTurn.sourceId}):null;''')
    seam('  const rows=()=>session?', '''  if(full)npcRows.push(...full.roster((id,...args)=>{held.set(id,new Set());return add(id,...args);}));
  const rows=()=>session?''')
    seam("gates=bindKeyedGates({keys:[{id:'rebel-key',zones:[A],sourceRef:ref('introduction')},{id:'phaia-key',zones:[B,T],sourceRef:ref('area31')}],", "gates=bindKeyedGates({keys:[{id:'rebel-key',zones:[A],sourceRef:ref('introduction')},{id:'phaia-key',zones:[B,T],sourceRef:ref('area31')},...(full?.keys??[])],")
    for expression, count in (('x.id', 1), ('ctx.attempt.item', 3)):
        old = f"['rebel-key','phaia-key'].includes({expression})".encode()
        if source.count(old) != count:
            raise ValueError('changed glyph-key inventory use')
        source = source.replace(old, f'keyIds.includes({expression})'.encode())
    # Sight, damage and agreement, rather than inferred room milestones.
    seam("(target==='phaia'?approach==='controlled-fixture'&&phaiaBargain==='life-preservation':target==='kelson'&&body(target).hp>0);",
         "(full?full.replyAllowed(actor,target):target==='phaia'?approach==='controlled-fixture'&&phaiaBargain==='life-preservation':target==='kelson'&&body(target).hp>0);")
    seam("const identityFacts=id=>[...pcIds,...npc.keys()].filter(other=>other!==id&&local(id,other))", "const identityFacts=id=>[...pcIds,...npc.keys()].filter(other=>other!==id&&local(id,other)&&(!full||full.visible(id,other)))")
    seam("const canAct=id=>", "const cooperating=()=>full?full.cooperating():bargainDone;\n  const canAct=id=>")
    for old in ("id!=='phaia'||bargainDone", "holder==='phaia'&&bargainDone", "o.actorId!=='phaia'||bargainDone", "holder!=='phaia'||bargainDone"):
        seam(old, old.replace('bargainDone', 'cooperating()'))
    seam("if(resting(h.id))restCall('interrupt',[h.id,{kind:'damage',damage:h.amount,sourceRef:h.sourceRef}]);", "if(resting(h.id)&&(!full||h.amount>0)){restCall('interrupt',[h.id,{kind:'damage',damage:h.amount,sourceRef:h.sourceRef}]);if(full)restInterrupts.add(h.id);}")
    seam("a.hp=Math.max(0,a.hp-h.amount);if(a.hp===0&&h.id!=='kelson')a.dead=true;", "a.hp=Math.max(0,a.hp-h.amount);if(a.hp===0&&h.id!=='kelson'&&a.profile!=='Troll')a.dead=true;")
    seam("else if(a.hp===0&&h.amount>0){a.stable=false;", "else if(a.hp===0&&h.amount>0&&h.id==='kelson'){a.stable=false;")
    seam("      if(a.hp===0){prone.add", "      full?.afterHit(h);\n      if(a.hp===0){prone.add")
    arrival = "if(full)queue.push({event:'approach-arrival',actor:ctx.actorId});"
    seam("(ctx,{payload})=>{turnLease.moved+=payload.feet;});\n  ordinary('cross-black'", "(ctx,{payload})=>{turnLease.moved+=payload.feet;"+arrival+"});\n  ordinary('cross-black'")
    seam("if(payload.route.applyOnArrival)queue.push", "if(full)queue.push({event:'approach-arrival',actor:ctx.actorId,route:payload.route});\n       if(payload.route.applyOnArrival)queue.push")
    seam("stepCost(o.actorId,e.feet)<=moveBudget(o.actorId)", "stepCost(o.actorId,full?.walkCost(e)??e.feet)<=moveBudget(o.actorId)")
    seam("{feet:stepCost(ctx.actorId,e.feet)}", "{feet:stepCost(ctx.actorId,full?.walkCost(e)??e.feet)}")
    seam("},(_ctx,{payload})=>{turnLease.moved+=payload.feet;});\n  ordinary('dash'", "},(ctx,{payload})=>{turnLease.moved+=payload.feet;"+arrival+"});\n  ordinary('dash'")
    seam("local(o.actorId,target)&&!speakerBusy.has(target)", "local(o.actorId,target)&&!speakerBusy.has(target)&&(!full||full.interviewOffer(o.actorId,target))")
    seam("if(method==='interview'&&ctx.attempt.target!=='syranna')speakerBusy.set(ctx.attempt.target,ctx.actionId);", "if(method==='interview'&&ctx.attempt.target!=='syranna'){speakerBusy.set(ctx.attempt.target,ctx.actionId);full?.startTalk(ctx.actorId,ctx.attempt.target);}")
    seam("loreReplies.delete(ctx.actionId);if(ctx.attempt.target==='phaia')bargainDone=true;", "loreReplies.delete(ctx.actionId);if(ctx.attempt.target==='phaia'){bargainDone=true;full?.agree(ctx.actorId);}")
    seam("ctx=>approach==='controlled-fixture'?yes", "ctx=>full||approach==='controlled-fixture'?yes")
    seam("receivedEntries.set(ctx.actorId,{", arrival+"receivedEntries.set(ctx.actorId,{")
    seam("['gatehouse','area33'].includes(at(o.actorId))&&", "['gatehouse','area33'].includes(at(o.actorId))&&(!full||full.canRest(o.actorId))&&")
    seam("else{restCall('abandon',[ctx.actorId]);restPeriods.delete(ctx.actorId);}", "else{if(!full||party.rests.state(ctx.actorId).active)restCall('abandon',[ctx.actorId]);restPeriods.delete(ctx.actorId);}")
    # Room reactions run only after the triggering Session write commits.
    seam("      if(d.event==='life'){\n", "      if(d.event==='approach-arrival'){full.arrived(d.actor);if(d.route)full.crossed(d.actor,d.route);return;}\n      if(d.event==='approach-pulse'){full.pulse(d.at);return;}\n      if(d.event==='life'){\n")
    seam("  });adapters.push(world);", "  });adapters.push(world);\n  full?.install({adapters,ordinary,mutation,yes,absent});")
    seam(".filter(id=>id!==actorId&&local(id,actorId)).map(id=>({id,conscious:able(id),prone:prone.has(id)}))", ".filter(id=>id!==actorId&&local(id,actorId)&&(!full||full.visible(actorId,id))).map(id=>({id,conscious:able(id),prone:prone.has(id)}))")
    seam("remainingMovement:moveBudget(actorId)})", "remainingMovement:moveBudget(actorId),...(full?.view(actorId)??{})})")
    seam("    const next=scouts.some", "    full?.reconcile();\n    for(const id of restInterrupts)session.interrupt(id,'2E room damage',REF);\n    restInterrupts.clear();\n    for(const event of roomEvents.splice(0))session.schedule(event);\n    const next=(!full||full.received())&&scouts.some")
    seam("    if(projectAlert>=2)gap(", "    if(!full&&projectAlert>=2)gap(")
    seam("if(a.hp===0&&!a.dead){\n        if(a.stable", "if(a.hp===0&&!a.dead&&a.profile!=='Troll'){\n        if(a.stable")
    seam("if(clock()<Math.min(end,horizon))advance", "if(!full&&clock()<Math.min(end,horizon))advance")
    seam("for(const q of qs)session.start(q);advance", "for(const q of qs)session.start(q);if(full)reconcile();advance")
    # Local observed results stay separate from formal ranking eligibility.
    seam("localOutcome:evaluateObjectives(session,cardContracts['2E'])", "localOutcome:(full?observeApproachObjectives:evaluateObjectives)(session,cardContracts['2E'])")
    seam("const coverageGaps=[{part:'*',sourceRef:REF,reason:'Conditional local mechanism fixture: printed guards, room hazards, Phaia life-preservation leverage and chosen lore allocation are not whole-adventure execution'},", "const coverageGaps=[...(full?full.gaps():[{part:'*',sourceRef:REF,reason:'Conditional local mechanism fixture: printed guards, room hazards, Phaia life-preservation leverage and chosen lore allocation are not whole-adventure execution'}]),")
    seam("!['Healing Word','Dispel Magic'].includes(n)", "!['Healing Word','Dispel Magic',...(full?.spells??[])].includes(n)")
    seam("'Guard fights/first-exposure detection, alternate NPC lore/library research, six-gate Vault endgame, unconfigured remote stone parties and group keyless gatehouse transport remain unbound'", "...(full?full.candidates:['Guard fights/first-exposure detection, alternate NPC lore/library research, six-gate Vault endgame, unconfigured remote stone parties and group keyless gatehouse transport remain unbound'])")
    seam("sourceDecisions,history:", "approach,approachEvidence:full?.evidence(),sourceDecisions:full?{...sourceDecisions,...full.decisions}:sourceDecisions,history:")
    seam("rest:ids=>{rest(ids);return publicStatus();},result:publicStatus", "rest:ids=>{rest(ids);return publicStatus();},...(full&&{waitRound:()=>advance(Math.min(horizon,clock()+6))}),result:publicStatus")
    return source
