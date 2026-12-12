// Read the original courier's actual receipts, without delegating scoring.
import {play} from './matched_party.mjs';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
const recipe=JSON.parse(readFileSync(new URL('./recipe.json',import.meta.url)));
const rows=[];
for(const seat of recipe.examined){
  const sel=recipe.selections[seat];
  for(const [deadline,dash] of recipe.conditions){
    const traces=createHash('sha256');
    let observed=null,delivered=0,passed=0;
    const seeds=[];
    for(const seed of recipe.seeds){
      const r=play(seat,seed,{deadline,dash});
      assert.equal(r.cast,null);
      assert.deepEqual(r.slotsBefore,r.slotsAfter);
      assert(r.check&&r.paperReceipt&&r.blankSheets===0);
      const check=r.check;
      const facts={skill:check.skill,mod:check.mod,floor:check.floor,exhaustion:check.exhaustion,
        dc:check.dc,dice:check.rolls.length,speed:sel.profile.speed};
      if(observed===null)observed=facts;
      assert.deepEqual(observed,facts);
      const hit=check.total>=check.dc;
      const ok=r.objective.value;
      assert.equal(typeof ok,'boolean');
      assert.equal(ok,r.original.holder==='receiver');
      assert.deepEqual(r.objective.delivered,ok?['packet-a']:[]);
      if(ok)assert(hit&&r.elapsed<deadline);
      for(const leg of r.travel)assert.deepEqual(leg.source,leg.dash?recipe.dashRef:null);
      seeds.push({seed,rolls:check.rolls,total:check.total,delivered:ok,elapsed:r.elapsed,travel:r.travel});
      passed+=Number(hit);
      delivered+=Number(ok);
      traces.update(JSON.stringify(r)+'\n');
    }
    rows.push({seat,sourceId:sel.sourceId,deadline,dash,observed,seeds,delivered,passed,trace:traces.digest('hex')});
  }
}
console.log(JSON.stringify(rows));
