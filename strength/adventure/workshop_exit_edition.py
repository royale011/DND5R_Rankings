"""Build the opt-in 4D withdrawal child without rewriting any ancestor."""
import argparse
import json
from pathlib import Path
import tempfile

from . import workshop_edition, workshop_exit_rules
from .live_pilot import HERE, encode, sha, tree
from .native_edition import once


def with_exit_hooks(raw):
    # Narrow seams in the addressed parent; exact anchors and digest must match.
    if sha(raw) != '5018fb6e755cfb7a42fad6a2164251d3b54498f50a795e6c72c1ba221a2decd4':
        raise ValueError('review parent 4D workshop before deriving exit')
    hooks = [
        ("blockedSight={}}={})", "blockedSight={}}={},extend=null)"),
        ("  const facts=id=>", """  const exit=extend?.({roster,clock,at,member,able,inventory,dice,npc,rules,blockedSight,
    get session(){return session;},get phase(){return phase;},get active(){return active;},
    get entryAt(){return entryAt;},get pending(){return pending;},observe});
  const facts=id=>"""),
        ("if(room==='prior')return {room};", "if(!['13','11c'].includes(room))return {room};"),
        ("!able(id)||at(id)==='prior'", "!able(id)||!['13','11c'].includes(at(id))"),
        ("timing:'start',claim:{spell,grantId:d.grantId", "timing:exit?'completion':'start',claim:{spell,grantId:d.grantId"),
        ("  session=new AdventureSession", """  const additions=exit?.install({baseAdapter,openMain})??{};
  session=new AdventureSession"""),
        ("zone:'prior'})),zones:['prior','13','11c']", """zone:'prior'})).concat(additions.actors??[]),edges:additions.edges??[],
    zones:['prior','13','11c',...(additions.zones??[])]"""),
        ("...physicalActions(true),arrival]", "...physicalActions(true),arrival,...(additions.adapters??[])]"),
        ("entryAt=clock();observe();}", "entryAt=clock();observe();exit?.enter();}"),
        ("phase==='segment'&&windows[cursor]===id", "phase==='segment'&&(exit?exit.nextPC()===id:windows[cursor]===id)"),
        ("active=id;}\n  function end()", "active=id;exit?.begin(id);}\n  function end()"),
        ("turns.close(active);active=null;if(phase", """const id=active;turns.close(id);active=null;
    if(exit&&phase==='segment'){exit.end(id);return;}if(phase"""),
        ("information:r.information});observe();}", "information:r.information});exit?.afterAction(r);observe();}"),
        ("""    // start has consumed the actual action and (PHB hostile Counterspell) the
    // PC's slot. The same Session action is still queued, not yet resolved.""", """    // The action is occupied. The legacy PHB path pays on start; the child
    // pays on completion so a successful XPHB interruption needs no refund."""),
        ("op=npc.counterspell(room,!blockedSight[room]?.includes(active),rules[spell].row.components)",
         "op=exit?exit.opportunity(q):npc.counterspell(room,!blockedSight[room]?.includes(active),rules[spell].row.components)"),
        ("pending={id,q,decision};reactions.push(decision);return id;", "pending={id,q,decision};reactions.push(decision);exit?.notify(pending);return id;"),
        ("  function result(){", """  function resolveCounterspell(id,rank){
    need(exit&&pending&&id===pending.id,'no matching live Counterspell opportunity');
    const {q,decision}=pending;
    const resolution=exit.counter(pending,rank);
    pending=null;Object.assign(decision,resolution);
    if(decision.status==='countered'){
      need(session.interrupt(q.actorId,'Counterspell',decision.ref),'missing live interrupted spell');
      session.advanceTo(clock());observe();
    }else finish(id,q);
  }
  function result(){"""),
        ("      gaps:['Object", "      ...exit?.result(),\n      gaps:exit?.gaps??['Object"),
        ("fn(...args);observe();", "if(exit)need(phase==='prior','exit conditions must be fixed before entry');fn(...args);exit?.sync();observe();"),
        ("gm:{declineCounterspell,", "...(exit?.api??{}),gm:{...(exit?.gm??{}),resolveCounterspell,declineCounterspell,"),
        ("(phase==='prior'||phase==='segment'),'closed window'", "(phase==='prior'||phase==='segment'&&(!exit||exit.nextPC()===active)),'closed window'"),
        ("const v=session.view(id);return pending?", "const v=session.view(id);return pending||exit?.finished()?")
    ]
    for old, new in hooks:
        raw = once(raw, old.encode(), new.encode())
    return raw


def with_mage_ledger(raw):
    if sha(raw) != 'a3911da5ee80f68900a2e456db4b1a12f90658cf5f239a7bcf69129397707b1a':
        raise ValueError('review parent 4D mage ledger before deriving exit')
    # Only the owner of the original WDMM slot array can mutate it.
    return once(raw, b'  return {state,suppress,strike,counterspell,', b'''  const spentSlotTurns=new Set(events.filter(e=>e.kind==='GM-prior-expenditure')
    .map(e=>`${e.turn.round}:${e.turn.owner}`));
  const ableToCast=()=>alive()&&!unable();
  function spellRanks(rule,channel,turn){
    if(!ableToCast()||!book[rule.level]?.some(s=>s.toLowerCase()===`{@spell ${rule.name.toLowerCase()}}`)||
      (channel==='reaction'?usage.reactionUsed:usage.mainUsed))return [];
    if(!rule.level)return [0];
    if(spentSlotTurns.has(`${turn.round}:${turn.owner}`))return [];
    return slots.flatMap((n,i)=>n>0&&i+1>=rule.level?[i+1]:[]);
  }
  function spendSpell(rule,ref,channel,turn,rank,actionId){
    need(spellRanks(rule,channel,turn).includes(rank),'invalid live mage payment');
    if(rank){slots[rank-1]--;spentSlotTurns.add(`${turn.round}:${turn.owner}`);}
    if(channel==='reaction')usage.reactionUsed=true;else usage.mainUsed=true;
    note('cast',{actionId,form:spirit,spell:rule.name,ref,rank,channel,turn,remaining:rank?slots[rank-1]:null});
  }
  function beginMage(round){
    if(!alive()||round<=usage.ownRound||round===0&&mageTurnCompleted)return false;
    usage.ownRound=round;usage.mainUsed=false;usage.reactionUsed=false;
    note('mage-turn-start',{round,form:spirit,incapacitated:!!unable()});return true;
  }
  function useMageReaction(){need(ableToCast()&&!usage.reactionUsed,'mage reaction not available');usage.reactionUsed=true;}
  function useMageMain(){need(ableToCast()&&!usage.mainUsed,'mage main not available');usage.mainUsed=true;}
  function hurtBody(n,actionId){need(integer(n,0,999),'invalid body damage');bodyHp=Math.max(0,bodyHp-n);note('body-hit',{actionId,n,bodyHp});}
  return {spellRanks,spendSpell,beginMage,useMageReaction,useMageMain,hurtBody,state,suppress,strike,counterspell,''')


def build(work):
    extra = workshop_exit_rules.sources()
    parent = workshop_edition.build(work)
    before = tree(parent)
    parent_packet = json.loads((parent/'workshop.json').read_bytes())
    ancestors = [parent.parent/parent_packet[k] for k in ('originalParty', 'native')]
    ancestor_trees = [tree(p) for p in ancestors]
    files = {
        'workshop.mjs': with_exit_hooks((parent/'workshop.mjs').read_bytes()),
        'workshop_actors.mjs': with_mage_ledger((parent/'workshop_actors.mjs').read_bytes()),
        'workshop_exit.mjs': (HERE/'workshop_exit.mjs').read_bytes(),
        'workshop_exit_policy.mjs': (HERE/'workshop_exit_policy.mjs').read_bytes(),
        'workshop.json': encode(parent_packet),
        'exit.json': encode(dict(parent=parent.name, sourceCommit=parent_packet['sourcesCommit'], rules=extra,
                                 producer=sha(Path(__file__).read_bytes()), complete=False, rankEligible=False)),
    }
    # The child imports the exact parent's Session and own-turn binding. Its
    # sibling path to the addressed PC factory is unchanged.
    for name in ('session.mjs', 'own-turn-binding.mjs', 'workshop_geometry.mjs'):
        files[name] = f"export * from '../{parent.name}/{name}';\n".encode()
    files['manifest.json'] = encode({name: sha(raw) for name, raw in sorted(files.items())})
    out = parent.parent/sha(files['manifest.json'])
    if not out.exists():
        with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
            stage = Path(tmp)/'edition'
            stage.mkdir()
            for name, raw in files.items():
                (stage/name).write_bytes(raw)
            stage.rename(out)
    if (set(out.iterdir()) != {out/n for n in files} or any((out/n).read_bytes()!=b for n,b in files.items())
            or tree(parent)!=before or [tree(p) for p in ancestors]!=ancestor_trees):
        raise ValueError('changed withdrawal edition or ancestor')
    return out


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    print(build(parser.parse_args().work))
