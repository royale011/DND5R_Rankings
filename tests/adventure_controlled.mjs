import assert from 'node:assert/strict';
import test from 'node:test';
import {pathToFileURL} from 'node:url';
import {join} from 'node:path';

const {runControlled:run}=await import(pathToFileURL(join(process.argv[2],'adventure/controlled.mjs')));
const row=(key,opts={})=>run({tasks:[`control.${key}`],...opts}).receipts[0].outcomes;
const events=(arm,kind)=>arm.events.filter(e=>e.kind===kind);
const pays=(arm,spell)=>events(arm,'payment').filter(e=>e.spell===spell);

test('ordinary diamonds do not replace consumed dust, and expiration is not treatment',()=>{
  for(const kit of [false,true]){
    const [r]=row('1.2',{level:11,subject:'Cleric',kit});
    assert.equal(r.observed,kit);
    assert.equal(pays(r,'Greater Restoration').length,Number(kit));
    assert.equal(events(r,'condition-expired').length,Number(!kit));
    assert.equal(events(r,'condition-removed').length,Number(kit));
    const before=r.entry.actors.Cleric, after=r.exit.actors.Cleric;
    assert.equal(before.materials.some(x=>x.id==='exp:diamond-dust'),kit);
    assert.equal(after.materials.some(x=>x.id==='exp:diamond-dust'),false);
    assert.equal(after.materials.some(x=>x.id==='diamond'),true);
    assert.equal(before.slots[4]-after.slots[4],Number(kit));
  }
});

test('a single Command consumes one slot, with one save per legal target',()=>{
  for(const [level,targets] of [[1,1],[7,3],[11,3],[17,4]]){
    const [a]=row('2.1',{subject:'Cleric',level});
    const payments=pays(a,'Command'), saves=events(a,'enemy-save');
    assert.equal(payments.length,1);
    assert.equal(payments[0].rank,targets);
    assert.equal(new Set(payments[0].targets).size,targets);
    assert.deepEqual(saves.map(s=>s.target),payments[0].targets);
    const delivered=events(a,'enemy-delivery')[0].delivered;
    assert.deepEqual(delivered.slice(0,targets),saves.map(s=>!s.halt));
    if(level===1)assert.equal(delivered[1],true);
  }
});

test('initiative advantage requires a prior paid effect on the actual ally',()=>{
  for(const [variant,count] of [['reference',3],['structural',2]]){
    const [cold,warm]=row('4.2',{level:7,variant});
    const a=events(cold,'initiative')[0],b=events(warm,'initiative')[0];
    assert.equal(a.changed.length,0);
    assert.equal(a.order.filter(o=>o.second!==null).length,0);
    assert.equal(pays(warm,'Invisibility')[0].rank,count+1);
    assert.equal(b.order.filter(o=>o.second!==null).length,count);
    assert.equal(events(warm,'end-concentration').length,1);
    assert.equal(warm.exit.actors.Wizard.concentrating,null);
  }
});

test('time to reach a passenger and a previously surveyed landing change the available routes',()=>{
  const [cold,warm]=row('5.2',{level:7});
  assert.equal(pays(cold,'Dimension Door').length,0);
  assert.equal(pays(warm,'Dimension Door').length,1);
  assert.equal(warm.observed,true);
  const [onFoot,door]=row('8.1',{level:7});
  const [,unsurveyed]=row('8.1',{level:7,variant:'structural'});
  assert.equal(events(onFoot,'check').length,4);
  assert.equal(events(door,'check').length,2);
  assert.equal(events(door,'passage')[0].bypass.length,2);
  assert.equal(pays(door,'Dimension Door').length,1);
  assert.equal(door.observed,events(door,'check').every(e=>e.ok));
  assert.equal(events(unsurveyed,'check').length,4);
  assert.equal(pays(unsurveyed,'Dimension Door').length,0);
});

test('iterate 176 unique real task routes without awarding incomplete results',()=>{
  const keys=[];
  for(const level of [1,7,11,17]){
    const result=run({level,mode:'joint',seed:1});
    assert.equal(result.registeredKeys,176);
    assert.equal(result.receipts.length,44);
    assert.equal(result.score,null);
    for(const r of result.receipts){
      keys.push(r.key);
      for(const o of r.outcomes){
        assert.equal(o.score,null);
        if(o.status==='incomplete')assert.ok(o.gap||o.observed===null);
      }
    }
  }
  assert.equal(new Set(keys).size,176);
  assert.throws(()=>run({tasks:['T2.control.0.0']}),/wrong-tier/);
  assert.throws(()=>run({tasks:['control.0.0','T1.control.0.0']}),/duplicate/);
});

test('frozen quarter-HP setup; hidden strike change cannot change warning intent',()=>{
  const [cold,warned]=row('0.0',{subject:'Warlock',level:7});
  const [,hidden]=row('0.0',{subject:'Warlock',level:7,variant:'structural'});
  assert.equal(cold.entry.actors.Warlock.hp,Math.ceil(cold.entry.actors.Warlock.maxHp/4));
  assert.deepEqual(cold.entry,warned.entry);
  assert.deepEqual(warned.before,hidden.before);
  assert.ok(Object.isFrozen(warned.before.roster.Warlock.slots));
  assert.deepEqual(events(warned,'declaration'),events(hidden,'declaration'));
  assert.equal(events(cold,'declaration').length,0);
  assert.equal(pays(warned,'Armor of Agathys').length,1);
  assert.deepEqual(warned.before.budget.payers,['Warlock']);
  assert.equal(warned.exit.actors.Warlock.slots.reduce((a,b)=>a+b),warned.entry.actors.Warlock.slots.reduce((a,b)=>a+b)-1);
  assert.notEqual(events(warned,'attack')[0].visible,events(hidden,'attack')[0].visible);
});

test('zero HP triggers automatic Dexterity failure and actual injury',()=>{
  let arm;
  for(const level of [7,1])for(let seed=1;seed<=12&&!arm;seed++){
    const blast=run({level,subject:'Rogue',mode:'joint',seed,tasks:['control.0.0','control.0.1']}).receipts[1].outcomes[0];
    if(blast.entry.actors.Rogue.hp===0&&!blast.entry.actors.Rogue.dead)arm=blast;
  }
  assert.ok(arm);
  const save=events(arm,'save').find(e=>e.id==='Rogue');
  assert.equal(save.attr,1);
  assert.equal(save.automaticFailure,true);
  assert.equal(save.faces,undefined);
  const wound=events(arm,'damage').find(e=>e.id==='Rogue');
  assert.equal(wound.hpBefore,0);
  assert.equal(wound.amount,events(arm,'shared-cause')[0].damage);
  assert.ok(wound.dead||wound.failures>0);
});

test('Con saves follow damage, and no roll is invented when not concentrating',()=>{
  const [pouchOnly]=row('0.3',{subject:'Cleric',level:7,seed:1,holySymbol:false});
  assert.equal(pays(pouchOnly,'Bless').length,0);
  assert.equal(events(pouchOnly,'save').length,0);
  const [cleric]=row('0.3',{subject:'Cleric',level:7,seed:1});
  const [rogue]=row('0.3',{subject:'Rogue',level:7,seed:1});
  assert.equal(pays(cleric,'Bless').length,1);
  assert(cleric.exit.actors.Cleric.materials.some(x=>x.id==='cleric-amulet'&&x.held&&x.valueCp===500));
  const saves=events(cleric,'save');
  assert.ok(saves.length>0&&saves.length<=3);
  assert.ok(saves.every(e=>e.attr===2&&e.faces.length===1&&e.bless>=1));
  assert.equal(events(rogue,'save').length,0);
  assert.equal(rogue.status,'incomplete');
});

test('reaction trigger, shared debit, and preserved enemy slot',()=>{
  const [primary,noComponents]=row('3.0',{level:11,seed:1});
  assert.equal(pays(primary,'Counterspell').length,1);
  assert.equal(pays(primary,'Counterspell')[0].channel,'reaction');
  assert.equal(events(primary,'enemy-cast-result')[0].slot,1);
  assert.equal(pays(noComponents,'Counterspell').length,0);
  assert.equal(events(noComponents,'enemy-cast-result')[0].slot,0);
  const [low]=row('3.0',{level:1});
  assert.equal(pays(low,'Counterspell').length,0);
  assert.equal(low.status,'not-delivered');
  const witnessed=[1,2,3,4].map(seed=>row('2.2',{level:7,seed})[1]).find(arm=>events(arm,'casting-started').length===2);
  assert.ok(witnessed);
  assert.equal(pays(witnessed,'Counterspell').length,1);
});

test('joint arm preserves real injuries and spending, and saves share a cause',()=>{
  const [a,b,c]=run({level:1,subject:'Wizard',mode:'joint',seed:1,
    tasks:['control.1.0','control.4.1','control.1.3']}).receipts.map(r=>r.outcomes[0]);
  assert.deepEqual(a.exit,b.entry);
  assert.deepEqual(b.exit,c.entry);
  assert.strictEqual(a.before,b.before);
  assert.equal(pays(a,'Healing Word').length,1);
  assert.equal(pays(b,'Bless').length,1);
  assert.equal(pays(c,'Cure Wounds').length,0);
  const [cause]=events(b,'shared-cause');
  const saves=events(b,'save');
  assert.equal(cause.ids.length,3);
  assert.equal(saves.length,3);
  assert.ok(saves.every(e=>e.cause===cause.cause&&e.bless>0));
  assert.equal(b.observed,saves.every(e=>e.ok));
});

test('level-one rescue and retained-action movement need not be zero',()=>{
  const [wake]=row('1.0',{level:1,subject:'Cleric'});
  assert.equal(wake.status,'delivered');
  assert.equal(pays(wake,'Healing Word').length,1);
  assert.ok(events(wake,'healing')[0].gained>0);
  const [plain,long]=row('5.0',{level:1,subject:'Rogue'});
  assert.equal(plain.observed,true);
  assert.equal(long.observed,false);
  assert.equal(events(plain,'action')[0].name,'operate arrived station');
});

test('paid transport uses original identities; far passenger and late revival do not inherit success',()=>{
  const [near]=row('5.1',{level:7});
  const [far]=row('5.2',{level:7});
  assert.equal(pays(near,'Dimension Door').length,1);
  assert.equal(events(near,'arrival')[0].ids.length,2);
  assert.equal(pays(far,'Dimension Door').length,0);
  assert.equal(far.status,'incomplete');
  const [revived]=row('10.2',{level:7,subject:'Cleric'});
  const [late]=row('10.2',{level:7,subject:'Cleric',variant:'structural'});
  assert.equal(pays(revived,'Revivify').length,1);
  assert.equal(revived.exit.actors.Cleric.materials.some(x=>x.id==='diamond'),false);
  assert.equal(pays(late,'Revivify').length,0);
  assert.equal(late.exit.actors.Wizard.dead,true);
  assert.equal(late.score,null);
});
