import {pathToFileURL} from 'node:url';
import {resolve} from 'node:path';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
const [dir,spec]=process.argv.slice(2);
const {openMountain,playMountain}=await import(pathToFileURL(resolve(dir,'adventure/mountain.mjs')));
for(const {seed,style}of JSON.parse(spec)){
  const h=openMountain({seed,pace:'ordinary',variant:'card',returnFixture:'expedition'});
  const r=playMountain(h,{until:510});
  assert.deepEqual(h.session.assessment().executionFaults,[]);
  assert.ok(!h.player.inCombat());
  const events=h.session.audit();
  const attempts=[],choices=[],rescues=[];
  for(const e of events){
    const d=e.detail;
    if(!d)continue;
    if(d.action==='pc-decision'&&d.view.nextPush!=='first')
      choices.push([e.at,d.id,d.view.nextPush,d.view.point,d.choice.main,d.view.door.blocked,d.view.own.hp]);
    if(e.type==='completion' && ['force-door','unbar'].includes(d.action)&&d.face!==undefined){
      assert.equal(e.payment.cost.main,1);
      attempts.push([e.at,e.actorId,d.action,d.face,d.modifier,d.passed]);
    }
    if(d.action==='passed-door')rescues.push([e.at,d.id]);
  }
  const state=r.actors.map(v=>[v.id,v.point,v.hp,v.dead,v.stable]);
  const entered=Object.keys(r.state.reached);
  const out=entered.length===4&&r.actors.every(x=>x.at==='outside'&&!x.dead);
  console.log(JSON.stringify({seed,style,at:r.at,attempts,choices,entered,out,state,rescues,
    stop:r.runState,unresolved:r.coverage.material.length,rankEligible:false,
    hash:createHash('sha256').update(JSON.stringify(events)).digest('hex')}));
}
