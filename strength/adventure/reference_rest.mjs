// Opt-in for new editions using an ordinary seat and the plain martial
// recovery IO. Use at assembly, before passing row.io to RestAuthority.
// Where a scenario already pays dice (e.g. Prayer of Healing), do not attach.
import assert from 'node:assert/strict';
import {face} from './outpost_gate.mjs';

const attached=new WeakSet();
export function ordinaryRecovery(row,{seed,episode,site,decision}){
  const {actor,io,sel}=row;
  const p=actor.p;
  assert.ok(row.reference&&sel.identity==='Ref'&&p.cls==='Ref'&&!sel.martial.resources.length);
  assert.ok(p.hitDieFaces===8&&p.hitDieCount===p.level&&Number.isInteger(p.stat[2]));
  assert.ok(Number.isSafeInteger(seed)&&seed>=0&&typeof episode==='string'&&episode.length);
  assert.ok(typeof site==='function'&&typeof decision==='function'&&!attached.has(actor));
  const count=new Map();
  const prior=io.recover;
  const recover=req=>{
    if(req.kind!=='short')return prior(req);
    const id=p.adventureActorId;
    const place=site(req);
    assert.ok(typeof place==='string'&&place.length);
    const visit=1+(count.get(place)??0);
    const con=p.stat[2];
    const before=actor.hp,old=actor.hd;
    assert.ok(Number.isInteger(before)&&before>=0&&before<=p.hp);
    assert.ok(Number.isInteger(old)&&old>=0&&old<=p.hitDieCount);
    // The chooser never sees the seed or the faces. Reserve means a positive
    // decision to keep the dice, including settings with external payment.
    const choice=decision(Object.freeze({id,place,visit,hp:before,maximum:p.hp,hd:old}));
    assert.ok(['usual','reserve'].includes(choice),'undecided short rest');
    const result=prior(req);
    if(!result.ok)return result;
    assert.ok(result.evidence.hitDiceSpent===0&&actor.hp===before&&actor.hd===old,'second dice owner');
    const receipt={episode,place,visit,id,choice,before,old,con,maximum:p.hp,rolls:[]};
    let hp=before,hd=old;
    while(choice==='usual'&&hp>0&&hd>0&&p.hp-hp>=3){
      const die=face(seed,8,'ordinary-rest',episode,place,visit,id,old-hd+1);
      receipt.rolls.push(die);
      hp=Math.min(p.hp,hp+Math.max(1,die+con));
      --hd;
    }
    count.set(place,visit);
    actor.hp=hp;actor.hd=hd;
    return {ok:true,evidence:{...result.evidence,hitDiceSpent:old-hd,hitDice:{...receipt,hp,hd}}};
  };
  attached.add(actor);
  row.io={...io,recover};
}
