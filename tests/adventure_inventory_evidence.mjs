// Real source Actors, unique physical inventory and original Session. The map
// content/read time are declared mechanism fixtures, not the full 3A scene.
import test from 'node:test';
import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
import {evaluateObjectives} from '../strength/adventure/objectives.mjs';
import {cardContract} from '../strength/adventure/card_contracts.mjs';
const [dir]=process.argv.slice(2),load=n=>import(pathToFileURL(dir+'/adventure/'+n+'.mjs'));
const [{openParty},{Dice},{createCastingInventory},{AdventureSession},information]=await Promise.all(
  ['party_source','native','casting_inventory','session_core','information'].map(load));
const mapId='d33-rift-map',receiver='locator-recipient',ref='fixture:physical-evidence-case';
const fields=['locator-target','locator-evidence','accepted-locator-source','locator-receipt'];
const observation=(subject,field,value)=>({kind:'observed',subject,field,value});

function fixture({register=true,bind=true,mirror=false,tokenChange=null,target='frost-rift',canRead=true}={}) {
  let session;
  const clock=()=>session?.now??0,ids=['carrier',receiver];
  const inventory=createCastingInventory({clock,locate:()=> 'camp',withinReach:()=>true,accepts:()=>true,
    actors:ids.map(id=>({id,hands:2,canSpeak:true,sourceRef:ref})),
    items:[{id:mapId,kind:'plain',holder:'carrier',held:true,sourceRef:ref+'#one-existing-map',locatorTarget:target}]});
  const party=openParty({clock,dice:new Dice(71),members:ids.map((id,i)=>({id,pick:`${i?'Rogue':'Wizard'}:1:0:0:0:0`,
    inventory:inventory.forActor(id),lastLongRestFinished:null})),createInformationState:information.createInformationState,
    bindInformation:state=>information.createInformationResolver({state,adapters:{now:clock}})});
  const meta={edition:party.edition,sourceRef:ref,testRefs:['tests/adventure_inventory_evidence.mjs']};
  const read={...meta,id:'read-delivered-map',observes:fields,propose:()=>[],
    precheck(o){assert.equal(o.actorId,receiver);return {channel:'main',duration:6,payment:null};},
    begin:()=>({ok:true}),resolve(){
      const item=inventory.inspect(mapId);
      if(!item?.alive||item.holder!==receiver||!item.held||!canRead)return {ok:false,reason:'actual item has not been delivered/read'};
      return {ok:true,effects:[observation(mapId,'locator-target',item.locatorTarget),observation(mapId,'locator-evidence','reliable-location'),
        observation(receiver,'accepted-locator-source',item.id),observation(receiver,'locator-receipt',
          item.locatorTarget==='frost-rift'?'accepted-usable-location':'rejected-wrong-location')]};
    }};
  const unbound={...meta,id:'unbound-read-probe',observes:fields,propose:()=>[],
    precheck:()=>({channel:'main',duration:6,payment:null}),begin:()=>({ok:true}),
    resolve:()=>({ok:true,effects:[observation(mapId,'locator-target','frost-rift')]})};
  const fakeTransfer={...meta,id:'illegal-second-custody',propose:()=>[],precheck:()=>({channel:'main',duration:6,payment:null}),
    begin:()=>({ok:true}),resolve:()=>({ok:true,effects:[{kind:'custody',entityId:mapId,fromHolder:'carrier',toHolder:receiver,at:'camp'}]})};
  const token=inventory.evidenceIdentity(mapId),chosen=tokenChange?tokenChange(token):token;
  const config={actors:party.actors.map(m=>({id:m.id,identity:m.identity,io:m.io,zone:'camp'})),
    entities:mirror?[{id:mapId,kind:'item',holder:'carrier'}]:[],sourceSnapshot:party.sourceSnapshot,
    evidenceIdentities:register?[chosen]:[],verification:{groups:{'locator-evidence':[mapId]},times:{'force1-last-intercept':10,'force2-last-intercept':12},sourceRef:ref},
    zones:[{id:'camp',sourceRef:ref}],deadline:{at:20,sourceRef:ref},knowledgeView:()=>[],geometry:{sense:()=>({at:'camp'})},
    adapters:[read,unbound,fakeTransfer,...inventory.adapters({...meta,timing:()=>({channel:'main',duration:6})})]};
  session=new AdventureSession(config);
  if(bind)inventory.bindSession(session);
  function act(id,declaration){const q=session.quotes(id,declaration)[0];assert(q);session.start(q);session.advanceTo(clock()+q.duration);}
  function finish(){session.advanceTo(20);return evaluateObjectives(session,cardContract('3A'));}
  return {session,party,inventory,token,config,act,finish};
}

test('real inventory identity joins verification with no second entity, position, custody or automatic outcome',()=>{
  const h=fixture(),header=h.session.verificationHeader();
  assert.deepEqual(header.groups['locator-evidence'],[mapId]);
  assert.deepEqual(header.externalEvidence,[{id:mapId,sourceRef:ref+'#one-existing-map'}]);
  assert(!header.positions.some(p=>p.id===mapId));assert(!Object.hasOwn(header.actors,mapId));
  assert.throws(()=>h.session.position(mapId),/unknown entity/);
  assert.equal(h.inventory.inspect(mapId).holder,'carrier');
  assert.notEqual(h.finish().parts.find(p=>p.id==='locator').value,true,'registration alone is no locating receipt');
});

test('same actual map is handed over and read before the unchanged 3A locator part is witnessed',()=>{
  const h=fixture();
  h.act('carrier',{adapterId:'inventory:give',itemId:mapId,to:receiver});
  assert.equal(h.inventory.inspect(mapId).holder,receiver);
  assert.equal(h.inventory.evidenceIdentity(mapId),h.token,'custody changes retain the original instance');
  h.act(receiver,{adapterId:'read-delivered-map'});
  const result=h.finish(),part=result.parts.find(p=>p.id==='locator');
  assert.equal(part.value,true);assert.deepEqual(part.weight,[10,1]);
  assert.equal(result.scorable,false,'no force interception was fabricated by this delivery test');
  assert.equal(result.ranking_eligible,false);assert.equal(h.session.assessment().executionFaults.length,0);
});

test('wrong content, absence of actual handoff and unreadable map do not receive a usable locator',()=>{
  for(const options of [{target:'steading'},{canRead:false},{noHandoff:true}]){
    const h=fixture(options);
    if(!options.noHandoff)h.act('carrier',{adapterId:'inventory:give',itemId:mapId,to:receiver});
    h.act(receiver,{adapterId:'read-delivered-map'});
    assert.notEqual(h.finish().parts.find(p=>p.id==='locator').value,true);
  }
});

test('unbound inventory cannot emit an external reading; binding the actual original IO is necessary',()=>{
  const h=fixture({bind:false}),before=h.inventory.inspect(mapId);
  h.act(receiver,{adapterId:'unbound-read-probe'});
  assert(h.session.assessment().executionFaults.some(x=>x.reason.includes('not bound to this Session')));
  assert.deepEqual(h.inventory.inspect(mapId),before);assert.equal(h.finish().status,'fault');
});

test('JSON, shallow copies, renamed proofs, unknown items and mirrored physical entities are rejected',()=>{
  assert.throws(()=>fixture({register:false}),/verification roster/);
  assert.throws(()=>fixture({mirror:true}),/duplicate evidence identity/);
  for(const tokenChange of [t=>JSON.parse(JSON.stringify(t)),t=>Object.freeze({...t}),
    t=>Object.freeze({...t,id:'invented-item'})])assert.throws(()=>fixture({tokenChange}),/evidence identity/);
  const h=fixture();assert.throws(()=>h.inventory.evidenceIdentity('never-created'),/unknown inventory evidence/);
  assert.equal(h.inventory.inspect(mapId).holder,'carrier');
});

test('a proof from an already-bound inventory cannot enter another Session; separate episodes may reuse an ID',()=>{
  const h=fixture();assert.throws(()=>new AdventureSession(h.config),/evidence identity/);
  const other=fixture();assert.notEqual(other.token,h.token);assert.equal(other.token.id,h.token.id);
  assert.throws(()=>fixture({tokenChange:()=>h.token}),/evidence identity/);
  assert.equal(other.inventory.inspect(mapId).holder,'carrier');
});

test('external evidence identity cannot authorize a second Session custody mutation',()=>{
  const h=fixture(),before=h.inventory.inspect(mapId);h.act('carrier',{adapterId:'illegal-second-custody'});
  assert(h.session.assessment().executionFaults.some(x=>x.reason.includes('invalid custody effect')));
  assert.deepEqual(h.inventory.inspect(mapId),before);assert.throws(()=>h.session.position(mapId),/unknown entity/);
});

test('duplicate canonical evidence identities are refused without acquiring physical authority',()=>{
  const h=fixture({bind:false});
  assert.throws(()=>new AdventureSession({...h.config,evidenceIdentities:[h.token,h.token]}),/duplicate evidence identity/);
  assert.deepEqual(h.inventory.inspect(mapId).holder,'carrier');
});
