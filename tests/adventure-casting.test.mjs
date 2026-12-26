import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {effectiveCast,RestCooldowns} from '../strength/adventure/casting.mjs';
import {describeAction,createInformationResolver} from '../strength/adventure/information.mjs';
import {RestAuthority} from '../strength/adventure/rest.mjs';

function source(name,path,section){
  const b=readFileSync(new URL('../'+path,import.meta.url)),rows=JSON.parse(b)[section];
  const index=rows.findIndex(r=>r.name===name&&r.source==='XPHB');
  assert.ok(index>=0);
  return {name,path,pointer:`/${section}/${index}`,sourceId:`XPHB:${path}#/${section}/${index}`,
    sha256:createHash('sha256').update(b).digest('hex')};
}
const intervention=source('Divine Intervention','5etools-src/data/class/class-cleric.json','classFeature');
const greater=source('Greater Divine Intervention','5etools-src/data/class/class-cleric.json','classFeature');
const wish=source('Wish','5etools-src/data/spells/spells-xphb.json','spell');
const grant={route:'intervention',authorized:true,clericLevel:10,isClericSpell:true,intervention};

test('Divine Intervention changes the whole casting action and materials, not the spell effect',()=>{
  const d=describeAction('Commune',{route:'slot'}),r=effectiveCast(d,'intervention',grant);
  assert.equal(d.timing.minimumSeconds,60);assert.equal(r.timing.base.unit,'action');
  assert.deepEqual(r.components.materials,[]);assert.equal(r.components.verbal,true);assert.equal(r.components.somatic,true);
  assert.equal(d.rules.durationSeconds,60);
  assert.throws(()=>effectiveCast(d,'intervention'),/authority/);
  assert.throws(()=>effectiveCast(d,'intervention',{...grant,clericLevel:9}),/class level/);
  assert.throws(()=>effectiveCast(d,'intervention',{...grant,isClericSpell:false}),/eligible/);
});

test('Wish duplicates a longer, costly spell through Wish requirements and tracks the greater intervention delay',()=>{
  const d=describeAction('Find Familiar',{route:'slot'});
  assert.equal(d.timing.minimumSeconds,3600);assert.equal(d.components.materials[0].consumed,true);
  const r=effectiveCast(d,'grand',{route:'grand',authorized:true,clericLevel:20,intervention,greater,wish});
  assert.equal(r.timing.base.unit,'action');assert.equal(r.timing.requiresCastingConcentration,false);
  assert.deepEqual(r.components,{verbal:true,somatic:false,materials:[]});
  assert.deepEqual(r.recoveryRule.dice,{number:2,faces:4});
  assert.throws(()=>effectiveCast(d,'grand',{route:'grand',authorized:true,clericLevel:19,intervention,greater,wish}),/class level/);
  assert.throws(()=>effectiveCast(d,'free',{route:'free',authorized:true}),/source-specific/);
});

test('effective requirements reach the actual information reservation; route text alone changes nothing',()=>{
  function run(authorized){
    let now=0,paid=0,request=null;
    const resolver=createInformationResolver({opportunities:[{id:'commune',method:'Commune',label:'Commune'}],adapters:{
      now:()=>now,quote:()=>({ok:true,token:'real fixture quote',...(authorized?{castingGrant:grant}:{})}),
      components:r=>({ok:r.requirements.materials.length===0}),pay:()=>{paid++;return {ok:true,costs:[{resource:'Divine Intervention',amount:1}]};},
      time:(r,charge)=>{request=r;assert.equal(r.timing.base.unit,'action');charge('main action');now+=6;return {status:'completed'};},
      oracle:()=>({ok:true}),dice:()=>({roll:100}),effect:()=>({ok:true})}});
    return {event:resolver.resolve({actor:'Cleric',opportunity:'commune',args:{route:'intervention'}}),paid,request};
  }
  const valid=run(true);assert.equal(valid.event.status,'resolved');assert.equal(valid.paid,1);
  assert.equal(valid.event.at,6);assert.equal(valid.request.castingSourceRefs[0].sourceId,intervention.sourceId);
  const invalid=run(false);assert.equal(invalid.event.status,'unsupported');assert.equal(invalid.paid,0);
});

test('only genuine long-rest completions advance a persistent paid cooldown once',()=>{
  let now=0,revision=0;
  const rest=new RestAuthority({clock:()=>now,health:()=>({hp:10,dead:false}),revision:()=>revision,
    actors:[{id:'Cleric',lastLongRestFinished:-57600}],consumers:['cooldowns'],
    recover:()=>{revision++;return {ok:true,evidence:{revision}};}});
  const cooldown=new RestCooldowns({acceptLongRest:e=>{rest.consume(e,'cooldowns');return true;}});
  cooldown.start('Cleric','Divine Intervention',4,'paid-grand-1');
  const fake={id:'fake',actorId:'Cleric',kind:'long-rest',completed:true,recoveryEvidence:{}};
  assert.throws(()=>cooldown.completeLongRest(fake),/foreign/);
  rest.begin('Cleric','long');now=28800;
  const event=rest.apply(rest.finish('Cleric').recovery).event;
  assert.equal(cooldown.completeLongRest(event),true);assert.equal(cooldown.remaining('Cleric','Divine Intervention'),3);
  assert.equal(cooldown.completeLongRest(event),false);assert.equal(cooldown.remaining('Cleric','Divine Intervention'),3);
  assert.throws(()=>cooldown.start('Cleric','Divine Intervention',1,'paid-grand-1'),/active|replayed/);
});
