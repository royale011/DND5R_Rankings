import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {join} from 'node:path';
import {pathToFileURL} from 'node:url';
import test from 'node:test';

const [mode,path,parent]=process.argv.slice(2);
const load=where=>import(pathToFileURL(join(where,'adventure/controlled.mjs')));
const events=(row,kind)=>row.events.filter(e=>e.kind===kind);
const one=(row,kind)=>{
  const found=events(row,kind);
  assert.equal(found.length,1,kind);
  return found[0];
};
const stock=s=>s.actors.Cleric.materials;
const has=(s,id)=>stock(s).some(x=>x.id===id);
const asset=rank=>`exp:condition-scroll-${rank}`;
const cases=[[7,'Paralyzed','Lesser Restoration',2,'bonus'],[17,'Stunned','Power Word Heal',9,'main']];

if(mode==='sources'){
  const {equipment,scrollReader}=await import('../strength/adventure/condition_trial.mjs');
  const {choose}=await import('../strength/adventure/condition_trial_policy.mjs');
  const evidence=JSON.parse(readFileSync(path,'utf8'));
  const rule=name=>{assert.ok(evidence.rules[name],name);return evidence.rules[name];};
  test('extra stock is conditional, pre-issued and print-qualified',()=>{
    for(const [level,,spell,rank] of cases){
      assert.deepEqual(equipment(rule,{level,kit:false}),[]);
      const [item,...other]=equipment(rule,{level,kit:true});
      assert.deepEqual(other,[]);
      assert.equal(item.id,asset(rank));
      assert.equal(item.holder,'Cleric');
      assert.equal(item.kind,'spell-scroll');
      assert.equal(item.spellUid,`${spell}|XPHB`);
      assert.equal(item.spellRef,rule(spell).ref);
      assert.equal(item.uid,`Spell Scroll (Level ${rank})|XDMG`);
      assert.equal(item.sourceRef,rule(`condition:Spell Scroll (Level ${rank})`).ref);
      assert.equal(item.acquisition,'project:controlled-condition-trial-v1');
    }
    for(const level of [1,11])assert.deepEqual(equipment(rule,{level,kit:true}),[]);
  });
  test('class-list prerequisite and above-normal-rank ability check use printed data',()=>{
    for(const [, ,spell,rank] of cases){
      for(const cls of ['Wizard','Warlock','Rogue'])assert.equal(scrollReader(rule,spell,{cls,level:17}).why,'off-class-list');
      const first=2*rank-1, caster={cls:'Cleric',level:first-1,slots:[],prepared:[]};
      const result=scrollReader(rule,spell,caster);
      assert.equal(result.why,null);
      assert.equal(result.ability,4); // Wisdom, not Arcana or proficiency.
      assert.equal(result.dc,10+rank);
      assert.equal(scrollReader(rule,spell,{...caster,level:first}).dc,null);
    }
  });
  test('pure policy cannot invent, mutate or select a blocked offer',()=>{
    const slot=Object.freeze({route:'slot',rank:2,dash:false,range:5,ready:true});
    const item=Object.freeze({...slot,route:'scroll'});
    const missing=Object.freeze({...slot,ready:false});
    assert.equal(choose(Object.freeze([missing,item,slot])),slot);
    assert.equal(choose(Object.freeze([missing,item])),item);
    assert.equal(choose(Object.freeze([missing])),null);
  });
}else{
  assert.equal(mode,'bundle');
  const {runControlled:run}=await load(path);
  const {runControlled:baseline}=await load(parent);
  const case12=(fn,opts)=>fn({tasks:['control.1.2'],subject:'Cleric',...opts}).receipts[0];
  const trial=opts=>case12(run,opts).outcomes[0];
  const same=(row,k)=>{
    for(const [id,a] of Object.entries(row.entry.actors))assert.deepEqual(row.exit.actors[id][k],a[k]);
  };
  const none=(row,...kinds)=>kinds.forEach(k=>assert.equal(events(row,k).length,0,k));
  const noRelief=(row,condition)=>{
    assert.equal(row.observed,false);
    assert.equal(row.attempt,'no-route');
    none(row,'condition-removed','payment','item-cast','item-debit');
    const start=one(row,'condition-start'), expired=one(row,'condition-expired');
    assert.equal(start.condition,condition);
    assert.equal(start.active,true);
    assert.equal(expired.patient,start.patient);
    assert.equal(expired.condition,condition);
    assert.equal(expired.active,false);
    assert.equal(expired.at,start.until);
    assert.equal(expired.at,start.at+6);
    assert.equal(expired.at,row.exit.at);
    one(row,'condition-no-route');
    same(row,'slots');same(row,'prepared');
  };
  const paidRelief=(row,[,condition,spell,rank,channel])=>{
    assert.equal(row.observed,true);
    assert.equal(row.attempt,'performed');
    const start=one(row,'condition-start'),cast=one(row,'item-cast'),debit=one(row,'item-debit'),end=one(row,'condition-removed');
    assert.equal(start.condition,condition);
    assert.equal(start.patient,'Wizard');
    assert.equal(start.active,true);
    assert.equal(start.able,false);
    assert.equal(end.patient,start.patient);
    assert.equal(end.condition,start.condition);
    assert.equal(end.active,false);
    assert.equal(end.able,true);
    assert.ok(end.at<start.until);
    assert.equal(end.spell,spell);
    assert.equal(end.route,'scroll');
    assert.equal(cast.id,'Cleric');
    assert.deepEqual(cast.targets,[start.patient]);
    assert.equal(cast.rank,rank);
    assert.equal(cast.channel,channel);
    assert.equal(cast.item,asset(rank));
    assert.equal(end.item,cast.item);
    assert.equal(debit.item,cast.item);
    assert.equal(debit.remaining,0);
    assert.equal(debit.reason,'cast');
    assert.match(cast.listRef,/spells\/sources\.json#\/XPHB\//);
    assert.match(cast.spellRef,/spells-xphb\.json#\/spell\//);
    assert.ok(row.events.indexOf(start)<row.events.indexOf(debit));
    assert.ok(row.events.indexOf(debit)<row.events.indexOf(end));
    assert.ok(has(row.entry,asset(rank)));
    assert.ok(!has(row.exit,asset(rank)));
    assert.deepEqual(stock(row.exit),stock(row.entry).filter(x=>x.id!==asset(rank)));
    assert.equal(row.entry.actors.Cleric.prepared.includes(spell),false);
    none(row,'payment','condition-expired','check'); // no above-rank check at representative levels
    same(row,'slots');same(row,'prepared');
  };
  test('T1/T3 match frozen parent; dust is not the Revivify diamond',()=>{
    for(const level of [1,11])for(const kit of [false,true]){
      const opts={level,kit},receipt=case12(run,opts),original=case12(baseline,opts);
      const [row]=receipt.outcomes,[prior]=original.outcomes;
      assert.equal(receipt.source,original.source);
      assert.equal(receipt.prompt,original.prompt);
      assert.equal(row.observed,prior.observed);
      assert.deepEqual(row.entry,prior.entry);
      assert.deepEqual(row.exit,prior.exit);
      assert.equal(has(row.entry,'exp:diamond-dust'),kit);
      assert.equal(has(row.exit,'exp:diamond-dust'),kit&&level===1);
      if(level===1||!kit){
        noRelief(row,level===1?'Poisoned':'Charmed');
        if(level===11)assert.equal(one(row,'condition-choice').offers.find(x=>x.spell==='Greater Restoration').why,'missing-consumed-material');
      }else{
        assert.equal(row.observed,true);
        assert.equal(row.attempt,'performed');
        const pay=one(row,'payment');
        assert.equal(pay.spell,'Greater Restoration');
        assert.equal(pay.rank,5);
        assert.equal(pay.channel,'main');
        assert.equal(one(row,'condition-removed').condition,'Charmed');
        none(row,'condition-expired');
        assert.deepEqual(row.exit.actors.Cleric.slots,row.entry.actors.Cleric.slots.map((n,i)=>n-Number(i===4)));
      }
      assert.ok(has(row.exit,'diamond'));
      assert.equal(row.score,null);
      same(row,'prepared');
    }
  });
  test('T2: real paralysis, paid Bonus Action scroll, ordinary loadout lacks a solution',()=>{
    const yes=trial({level:7,kit:true});
    paidRelief(yes,cases[0]);
    assert.equal(one(yes,'bonus-action').item,asset(2));
    assert.equal(yes.exit.actors.Cleric.bonus,false);
    const no=trial({level:7,kit:false});
    assert.equal(no.entry.actors.Cleric.prepared.includes('Lesser Restoration'),false);
    noRelief(no,'Paralyzed');
    assert.equal(one(no,'condition-start').able,false);
    assert.equal(one(no,'condition-expired').able,true);
    assert.equal(one(no,'condition-choice').offers.find(x=>x.spell==='Lesser Restoration'&&x.route==='scroll').why,'no-owned-scroll');
  });
  test('T4: full heal on the same injured actor and no ordinary prepared substitute',()=>{
    const opts={level:17,subject:'Cleric',mode:'joint',tasks:['control.1.2','control.6.0']};
    const r=run({...opts,kit:true}),[[yes],[next]]=r.receipts.map(x=>x.outcomes);
    paidRelief(yes,cases[1]);
    assert.equal(one(yes,'action').item,asset(9));
    const start=yes.entry.actors.Wizard,end=yes.exit.actors.Wizard,healing=one(yes,'healing');
    assert.ok(start.hp<start.maxHp);
    assert.equal(healing.id,'Wizard');
    assert.equal(healing.gained,start.maxHp-start.hp);
    assert.equal(end.hp,end.maxHp);
    assert.deepEqual(next.entry,yes.exit);
    assert.equal(next.exit.actors.Wizard.hp,end.hp);
    assert.ok(!has(next.exit,asset(9)));
    assert.equal(r.rankEligible,false);
    const [no]=run({...opts,kit:false}).receipts[0].outcomes;
    noRelief(no,'Stunned');
    assert.deepEqual(no.entry.actors.Cleric.slots,yes.entry.actors.Cleric.slots);
    assert.ok(no.entry.actors.Cleric.slots[8]>0);
    assert.equal(no.exit.actors.Wizard.hp,no.entry.actors.Wizard.hp);
  });
  test('the actual scroll is retained when range or class eligibility blocks treatment',()=>{
    for(const [level,condition,spell,rank] of cases){
      const offer=r=>one(r,'condition-choice').offers.find(x=>x.spell===spell&&x.route==='scroll');
      const far=trial({level,kit:true,variant:'structural'});
      noRelief(far,condition);
      assert.equal(one(far,'condition-choice').distance,100);
      assert.equal(offer(far).why,'out-of-range');
      assert.ok(has(far.exit,asset(rank)));
      const wrong=trial({level,kit:true,subject:'Wizard'});
      noRelief(wrong,condition);
      assert.equal(one(wrong,'condition-choice').id,'Wizard');
      assert.equal(offer(wrong).why,'off-class-list');
      assert.equal(one(wrong,'condition-start').patient,'Cleric');
      assert.ok(has(wrong.exit,asset(rank)));
    }
  });
  test('joint T2 uses live positions on both sides of the task boundary',()=>{
    const [[prior],[row],[next]]=run({level:7,subject:'Cleric',mode:'joint',kit:true,
      tasks:['control.5.0','control.1.2','control.6.0']}).receipts.map(r=>r.outcomes);
    assert.deepEqual(row.entry,prior.exit);
    assert.deepEqual(next.entry,row.exit);
    paidRelief(row,cases[0]);
    const arrival=one(row,'move');
    assert.equal(arrival.id,'Cleric');
    assert.equal(arrival.from,prior.exit.actors.Cleric.x);
    assert.equal(arrival.to,prior.exit.actors.Wizard.x+5);
    assert.ok(arrival.spent>0);
    assert.equal(next.exit.actors.Cleric.x,arrival.to);
    none(row,'condition-layout');
  });
  test('the dead original patient inherited from 10.2 is not replaced',()=>{
    const [[prior],[row]]=run({level:17,subject:'Cleric',mode:'joint',variant:'structural',kit:true,
      tasks:['control.10.2','control.1.2']}).receipts.map(r=>r.outcomes);
    assert.equal(prior.exit.actors.Wizard.dead,true);
    assert.deepEqual(row.entry,prior.exit);
    assert.equal(row.observed,null);
    assert.equal(row.attempt,'no-opportunity');
    assert.equal(one(row,'condition-no-opportunity').patient,'Wizard');
    none(row,'condition-start');
    assert.deepEqual(row.exit,row.entry);
  });
}
