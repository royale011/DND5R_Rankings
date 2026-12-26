// XMM 126. The target in the return corridor is a flying Tiny owl.
// Flyby suppresses opportunity attacks, not the fungus's own Multiattack.
import assert from 'node:assert/strict';

export function multiattack({ actor, form, random, world, tag, point, origin, canSee }) {
  assert.ok(form.active() && !form.wizard && point[2] === 10 && canSee);
  const ac=form.moon ? 13+actor.p.stat[4] : 11;
  const record = { point, origin, ac, attacks: [] };
  for (let index=0; index<2 && actor.hp; index++) {
    const die=(kind,d)=>random(tag+'/rot/'+index+'/'+kind,d);
    const d=die('attack',20);
    const critical=d===20;
    const hit=critical || (d!==1 && d+7>=ac);
    const dice=(kind,n,sides)=>hit?Array.from({length:n*(critical?2:1)},()=>die(kind,sides)):[];
    const club=dice('blunt',1,10), rot=dice('necrotic',2,6);
    const loss=hit ? [...club,...rot].reduce((a,b)=>a+b,4) : 0;
    const row={d,critical,hit,club,rot,loss,hp:actor.hp,buffer:actor.temp,focus:actor.con||null};
    if (hit) {
      const bonus=form.save();
      world(()=>actor.hit(loss,{
        die:n=>die('extra',n),
        test:dc=>{
          const face=die('focus',20);
          row.check={face,dc,bonus};
          return face+bonus>=dc;
        },
      }));
    }
    record.attacks.push({...row,after:actor.hp,temp:actor.temp,con:actor.con||null});
  }
  return record;
}
