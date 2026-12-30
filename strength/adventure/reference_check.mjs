// Exercise the actual native seat and the rest authority, independently of
// which map happens to trigger a rest. No scores, players or NPCs are sampled.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {pathToFileURL} from 'node:url';
import {resolve} from 'node:path';
import {ordinaryRecovery} from './reference_rest.mjs';
import {RestAuthority} from './rest.mjs';

const host=process.argv[2],file=process.argv[3];
const {referenceRow,bindReference}=await import(pathToFileURL(resolve(host,'ordinary_seat.mjs')));
const {Dice}=await import(pathToFileURL(resolve(host,'native.mjs')));
const {selections,world:w}=JSON.parse(fs.readFileSync(file));
w.clericSet=new Set(w.clericList);
w.window=w.cards.map(c=>c.briefing==='可过夜准备'?3:c.briefing==='事前简报'?1:0);
w.adventurePrepared={};
const results=[];
for(const sel of selections){
  const lv=sel.level,id='warlock';
  const checked=new Set();
  const member={id,inventory:{read:()=>({revision:0})},lastLongRestFinished:null};
  const run=kind=>{
    const row=referenceRow(member,sel);
    let auth,stamp=0;
    const catalog={verifySource(s){assert.ok(s.sha256.length===64);checked.add(s.sourceId);}};
    const {actor:a}=bindReference(row,w,{catalog,dice:new Dice(430+lv),rests:()=>auth,currentTurn:()=>null});
    assert.equal(checked.size,3);
    assert.deepEqual([a.p.cls,a.hd,a.p.hitDieFaces,a.hp],['Ref',lv,8,6*lv+2]);
    const cfg={seed:430+lv,episode:'audit',site:()=> 'shelter',decision:()=>kind};
    if(kind!=='plain'){
      ordinaryRecovery(row,cfg);
      assert.throws(()=>ordinaryRecovery(row,cfg));
    }
    auth=new RestAuthority({clock:()=>stamp,health:()=>a,revision:()=>row.io.snapshot().version,
       recover:req=>row.io.recover(req),actors:[member]});
    const finish=()=>{
      auth.begin(id,'short');
      stamp+=3599;
      assert.equal(auth.finish(id).status,'unfinished');
      stamp++;
      return auth.finish(id).recovery;
    };
    const spend=()=>{
      const ticket=finish();
      const res=auth.apply(ticket);
      assert.equal(res.status,'applied');
      assert.throws(()=>auth.apply(ticket));
      return res.event.recoveryEvidence;
    };
    const hp=a.hp;
    for(const gap of [0,2]){
      a.hp=hp-gap;
      assert.equal(spend().hitDiceSpent,0);
      assert.deepEqual([a.hp,a.hd],[hp-gap,lv]);
    }
    a.hp=0;
    assert.throws(()=>auth.begin(id,'short'));
    a.hp=1;
    auth.begin(id,'short');stamp+=1700;
    auth.interrupt(id,{kind:'initiative',sourceRef:'audit-contact'});
    assert.deepEqual([a.hp,a.hd],[1,lv]);
    const stale=finish();a.hp=2;
    assert.throws(()=>auth.apply(stale));a.hp=1;
    const result=[];
    for(let n=0;n<2;n++){
      const evidence=spend();
      result.push(evidence.hitDice??null);
      if(kind==='usual'&&n===0)assert.ok(a.hp>1&&a.hd<lv);
      if(kind!=='usual')assert.deepEqual([a.hp,a.hd],[1,lv]);
      a.hp=1;
    }
    a.hd=0;
    assert.equal(spend().hitDiceSpent,0);
    assert.equal(a.hp,1);
    auth.begin(id,'long');stamp+=28800;
    const long=auth.apply(auth.finish(id).recovery);
    assert.deepEqual([long.status,a.hp,a.hd],['applied',hp,lv]);
    a.hp=hp-3;
    assert.equal(spend().hitDiceSpent,Number(kind==='usual'));
    assert.equal(a.hp,kind==='usual'?hp:hp-3);
    return result;
  };
  const plain=run('plain'),usual=run('usual'),reserve=run('reserve');
  assert.deepEqual(plain,[null,null]);
  results.push({lv,usual,reserve});
}
process.stdout.write(JSON.stringify(results));
