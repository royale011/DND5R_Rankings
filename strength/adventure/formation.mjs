import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';

// The referee owns the roster, initiative and draw windows. Controllers
// cannot use the order of participants they have never observed.
const sessions = new WeakMap();
export function attach(day,seed,site,arm) {
  const s={site,arm,seed,scene:'',windows:[],active:null,ledger:[]};
  assert.ok(!sessions.has(day));
  sessions.set(day,s);
  if(arm!=='copy'){
    for(const [pool,die] of [day.r,...day.rd].entries()){
      const raw=die.uniform.bind(die);
      die.uniform=()=>{
        if(!s.active)return raw();
        const {tag,counters}=s.active;
        const i=counters[pool]++;
        const key=['adventure/group/v1',site,seed,s.scene,tag,pool,i];
        const word=createHash('sha256').update(JSON.stringify(key)).digest().readUInt32LE();
        if(tag==='initiative') s.ledger.at(-1).draws.push([pool,i,word]);
        return word/4294967296;
      };
    }
  }
  return s;
}
export function enterScene(day,units) {
  const s=sessions.get(day);
  assert.ok(units?.length && s);
  s.scene=s.site==='3E'?(units.length===5?'pens':'temple'):s.site;
  const table={where:s.scene,draws:[],rolls:[],order:[]};
  s.ledger.push(table);
  const keys=new Map();
  function at(tag){
    s.active={tag,counters:[0,0,0,0,0]};
  }
  at('initiative');
  return {
    at,
    roll(i,m,dice) {
      const [id,post]=units[i];
      assert.ok(id&&post&&!m.initEdge&&Number.isInteger(m.init));
      const group=s.arm==='copy'||s.arm==='single'?id:s.arm==='type'?m.name:post+'/'+m.name;
      if(!keys.has(group))keys.set(group,{id,face:dice.die(20),mod:m.init});
      else dice.uniform();
      const leader=keys.get(group);
      assert.equal(leader.mod,m.init);
      table.rolls.push([id,post,m.name,leader.id,leader.face,m.init]);
      return leader.face+m.init;
    },
    order(list){table.order=list.map(x=>x.slice());},
  };
}
