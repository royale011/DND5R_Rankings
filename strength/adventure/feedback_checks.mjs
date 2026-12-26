// This observer never offers an action. It runs only after the episode ends.
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
const sha=x=>createHash('sha256').update(JSON.stringify(x)).digest('hex');
export function verifyFeedback(s,r,world,policy,trail){
  const completed=trail.filter(e=>e.type==='completion');
  const rolls=completed.filter(e=>['hide','pick-passage','unlock'].includes(e.adapterId));
  const middle=completed.filter(e=>e.adapterId==='journey');
  const personal=world.personal??'known';
  const notes=r.feedback;
  assert.equal(rolls.length,notes.length);
  const history=new Map(),costs=[],tried=new Set();
  for(const [i,e] of rolls.entries()){
    const rec=notes[i];
    const roll=e.information.find(x=>x.roll)?.roll;
    assert.ok(roll&&roll.at===e.at&&roll.actorId===e.actorId);
    assert.equal(rec.at,e.at);
    assert.equal(rec.who,e.actorId);
    assert.equal(rec.action,e.adapterId);
    const hide=e.adapterId==='hide';
    assert.equal(roll.dc,hide?15:20);
    assert.equal(roll.passed,roll.total>=roll.dc);
    const known=!(hide&&personal==='concealed');
    assert.equal(rec.signal,known?(roll.passed?'success':'failure'):'undisclosed');
    assert.deepEqual(Object.keys(rec).sort(),['action','at','place','serial','signal','who']);
    if(hide){
      assert.equal(e.channel,e.actorId==='rogue'?'bonus':'main');
      assert.equal(roll.skill,'Stealth');
    }else{
      assert.equal(e.channel,'main');
      assert.equal(rec.place,rec.action==='unlock'?'B6-door':'B5-lock');
      assert.equal(e.actorId,policy.lead??'rogue');
      assert.equal(roll.modifier,e.actorId==='rogue'?13:6);
      assert.equal(roll.faces.length,e.actorId==='rogue'?2:1);
      assert.equal(roll.floor,e.actorId==='rogue'?10:1);
    }
    const prev=history.get(rec.who);
    assert.equal(rec.serial,(prev?.serial??0)+1);
    const sameVisit=prev&&prev.action===rec.action&&prev.place===rec.place&&
       !middle.some(j=>j.actorId===rec.who&&j.at>prev.at&&j.at<=rec.at);
    if(sameVisit){
      assert.equal(prev.signal,'failure');
      assert.equal(policy.feedbackStyle??'known','known');
      assert.ok(e.at-prev.at>=6,'retry without a fresh turn');
      if(hide)assert.equal(rec.place,'cove');
    }
    const travelCount=middle.filter(t=>t.actorId===rec.who&&t.at<=rec.at).length;
    const lane=[rec.who,rec.action,rec.place,travelCount].join('/');
    if(tried.has(lane))assert.ok(sameVisit,'a stale receipt cannot house a new attempt');
    tried.add(lane);
    history.set(rec.who,rec);
    costs.push([e.at,rec.who,rec.place,rec.action,rec.signal,roll.total]);
  }
  for(const id of ['rogue','cleric','warlock','wizard']){
    const signal=s.view(id).observation.visible.lastCheck;
    assert.deepEqual(signal,history.get(id)??null);
    if(signal)assert.ok(Object.isFrozen(signal));
  }
  const lead=policy.lead??'rogue';
  const gem=completed.find(e=>e.adapterId==='take'&&e.declaration.item==='B6-gem');
  if(gem){
    assert.equal(gem.actorId,lead);
    assert.ok(['pick-passage','unlock'].every(a=>notes.some(n=>n.action===a&&n.who===lead&&n.signal==='success'&&n.at<gem.at)));
    if(lead!=='rogue')assert.ok(completed.some(e=>e.adapterId==='give'&&e.at>=gem.at&&e.changes.some(c=>
        c.id==='B6-gem'&&c.oldHolder===lead&&c.holder==='rogue')));
  }
  const casts=completed.filter(e=>e.adapterId==='cast:Dimension Door');
  for(const [i,e] of casts.entries()){
    const from=i?'B13-entry':'cove',to=i?'cove':'B13-entry';
    const consent=completed.find(q=>q.adapterId==='offer-passage'&&q.actorId==='rogue'&&
      q.declaration.to===e.actorId&&q.at<=e.at&&(!i||q.at>casts[0].at));
    assert.ok(consent&&e.payment?.paid&&e.declaration.companion==='rogue');
    const transfer=e.effects.find(x=>x.kind==='transfer');
    if(transfer){
      assert.equal(transfer.from,from);
      assert.equal(transfer.to,to);
      for(const id of ['rogue',e.actorId]){
        assert.ok(transfer.ids.includes(id)&&e.changes.some(c=>c.id===id&&c.from===from&&c.at===to));
      }
    }else assert.equal(e.information[0].outcome,'blocked');
  }
  if(casts.length===2&&lead==='rogue'&&personal==='known'){
    const atCamp=notes.filter(n=>n.action==='hide'&&n.who==='rogue'&&n.place==='cove').at(-1);
    assert.ok(atCamp?.signal==='success');
    assert.ok(!notes.some(n=>n.who==='rogue'&&n.action==='hide'&&n.place==='B13-entry'));
  }
  const thief=rolls.find(e=>e.actorId===lead&&e.adapterId==='hide');
  const wizard=rolls.find(e=>e.actorId==='wizard'&&e.adapterId==='hide');
  const focus=wizard??thief;
  const starts=trail.filter(e=>e.type==='start');
  const index=starts.findIndex(e=>e.actionId===focus?.actionId);
  const prefix=index<0?null:sha(starts.slice(0,index+1).map(e=>[e.at,e.actorId,e.declaration]));
  return {checks:costs,firstGem:gem?.at??null,approach:prefix,
    stopped:r.coverage.gaps.some(g=>g.reason.includes('stopped at retry limit'))};
}
