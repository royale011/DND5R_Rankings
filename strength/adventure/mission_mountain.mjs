// Read the existing encounter twice, without a restart, roster change, or a
// reward for stopping the observation. Only the referee sees the audit.
import {readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
import {join} from 'node:path';
import assert from 'node:assert/strict';

const [folder]=process.argv.slice(2);
const {openMountain,playMountain}=await import(pathToFileURL(join(folder,'adventure','mountain.mjs')));
const ids=['wizard','cleric','warlock','rogue'];
function record(world){
  const t=openMountain(world);
  const roster=t.party.actors.map(({id,actor,io})=>({id,actor,io}));
  assert.deepEqual(roster.map(m=>m.id),ids);
  const cut=audit=>{
    const r=t.result();
    assert.deepEqual(r.coverage.executionFaults,[]);
    assert.equal(r.coverage.rankEligible,false);
    for(const [i,m] of roster.entries()){
      assert.equal(m.actor,t.party.actors[i].actor);
      assert.equal(m.io,t.party.actors[i].io);
      assert.equal(m.actor,t.day.party[i]);
    }
    return {at:r.at,through:r.state.nativeThrough,round:r.state.lastRound,
      stop:r.runState,finished:r.state.finished,active:t.player.inCombat(),
      actors:r.actors.map(({id,at,point,hp,dead,stable})=>({id,at,point,hp,dead,stable})),
      historyThrough:audit.length,
      native:r.objectives,gaps:r.coverage.material.map(g=>g.reason)};
  };
  playMountain(t,{until:110});
  const first=cut(t.session.audit());
  while(t.player.inCombat()&&t.player.now()<510)t.player.wait(t.player.now()+1);
  const audit=t.session.audit(),end=cut(audit);
  assert.equal(end.active,false);
  const moves=[];
  for(const [index,e] of audit.entries()){
    assert.equal(e.id,'e'+(index+1));
    const changed=e.changes?.filter(c=>ids.includes(c.id))??[];
    if(!changed.length)continue;
    const tx=e.effects.filter(x=>x.kind==='transfer'&&x.ids.some(id=>ids.includes(id)));
    assert.equal(tx.length,1);
    const [x]=tx;
    assert.equal(e.type,'world');
    assert.equal(e.adapterId,'mountain-source');
    assert.equal(x.mode,'movement');
    assert.ok(x.capacity>=x.ids.length&&x.ids.length<=2);
    assert.ok(changed.every(c=>c.from===x.from&&c.at===x.to));
    assert.deepEqual(changed.map(c=>c.id).sort(),[...x.ids].sort());
    for(const id of x.ids)assert.ok(x.loads.some(l=>l.id===id&&l.units===1));
    const vital=Object.fromEntries(x.ids.map(id=>{
      const {hp,dead,stable}=e.after[id].state;
      return [id,{hp,dead,stable}];
    }));
    assert.equal(e.detail.action,'move-zone');
    assert.equal(e.detail.id,x.ids[0]);
    moves.push({event:e.id,index,step:e.nativeStep,mover:e.detail.id,at:e.at,from:x.from,to:x.to,ids:x.ids,vital});
  }
  const history=audit.flatMap((event,index)=>{
    if(event.type!=='world'||event.adapterId!=='mountain-source')return [];
    const e=event.detail;
    if(!['passed-door','reached-west-hall','withdrew','lift','set-down','movement'].includes(e?.action))return [];
    if(e.action==='movement'&&!e.passengers?.length)return [];
    const {sourceRef,...row}=e;
    return [{...row,at:event.at,index,step:event.nativeStep}];
  });
  return {world,first,end,history,moves};
}
for(const world of JSON.parse(readFileSync(0,'utf8')))console.log(JSON.stringify(record(world)));
