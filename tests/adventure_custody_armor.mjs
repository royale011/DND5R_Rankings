import test from 'node:test';
import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
import {writeFileSync} from 'node:fs';
const [dir,traceFile]=process.argv.slice(2),load=n=>import(pathToFileURL(`${dir}/adventure/${n}.mjs`));
const [{openPartyBattle},{createCastingInventory}]=await Promise.all(['party_battle','casting_inventory'].map(load));
const ids=['Wizard','Cleric','Warlock','Rogue'],ref='fixture:actor-fixed-armor-history',traces=[];
function setup({wizardArmored=false}={}){
  let h;const clock=()=>h?.session.now??0;
  const inventory=createCastingInventory({clock,locate:()=> 'camp',withinReach:()=>true,accepts:()=>true,
    actors:ids.map(id=>({id,hands:2,canSpeak:true,wearingArmor:id==='Wizard'?wizardArmored:id!=='Warlock',sourceRef:ref+'#fixed-initial-body-armor'})),
    items:[...ids.map(id=>({id:'pouch:'+id,kind:'component-pouch',holder:id,sourceRef:ref+'#owned-pouch'})),
      {id:'parcel',kind:'plain',holder:'Warlock',held:true,sourceRef:ref+'#owned-parcel'}]});
  const itemAdapters=inventory.adapters({edition:ref,sourceRef:ref,testRefs:['tests/adventure_custody_armor.mjs'],timing:()=>({channel:'main',duration:6})});
  h=openPartyBattle({seed:31,members:ids.map(id=>({id,pick:`${id}:1:0:0:0:0`,zone:'camp',inventory:inventory.forActor(id),lastLongRestFinished:null})),
    scene:{zones:[{id:'camp',sourceRef:ref}],adapters:itemAdapters,geometry:{sense:()=>[]}}});inventory.bindSession(h.session);
  const people=new Map(h.party.actors.map(m=>[m.id,m])),own=id=>{const at=h.session.nextOwnTurnAt(id);h.session.scheduleOwnTurn({actorId:id,at,sourceRef:ref+'#actual-own-turn'});h.session.advanceTo(at);};
  const run=(id,d)=>{own(id);const q=h.session.quotes(id,d)[0];assert(q);h.session.start(q);h.session.advanceTo(h.session.now+q.duration);return q;};
  return {h,inventory,people,run};
}
test('real Mage Armor stays active after another original Actor conjures Tome and hands over an actual object',()=>{
  const {h,inventory,people,run}=setup(),w=people.get('Wizard'),t=people.get('Warlock'),original=w.actor,slots=w.actor.slots[0];
  assert.equal(w.io.snapshot().state.defense.effect,'not-cast');run('Wizard',{adapterId:'self-mage-armor'});
  const first=w.io.snapshot();assert.equal(first.state.defense.effect,'active');assert.equal(w.actor.p.ac,13+w.actor.p.stat[1]);assert.equal(w.actor.slots[0],slots-1);
  const armor=inventory.forActor('Wizard').armorHistory('Wizard'),revision=inventory.forActor('Wizard').read().revision;
  h.party.rests.begin('Warlock','short');h.session.advanceTo(h.session.now+3600);
  const event=h.party.rests.apply(h.party.rests.finish('Warlock').recovery).event;
  const book=t.tome.conjure(event,{cantrips:['Guidance|XPHB','Light|XPHB','Mending|XPHB'],rituals:['Find Familiar|XPHB','Detect Magic|XPHB']});
  assert.equal(inventory.inspect(book.bookId).holder,'Warlock');assert(inventory.forActor('Wizard').read().revision>revision);
  assert.deepEqual(inventory.forActor('Wizard').armorHistory(),armor);assert.equal(w.io.snapshot().state.defense.effect,'active');
  run('Warlock',{adapterId:'inventory:give',itemId:'parcel',to:'Rogue'});assert.equal(inventory.inspect('parcel').holder,'Rogue');
  assert.equal(w.io.snapshot().state.defense.effect,'active');assert.equal(w.actor.p.ac,13+w.actor.p.stat[1]);assert.equal(w.actor,original);assert.equal(w.actor.slots[0],slots-1);
  assert.throws(()=>inventory.forActor('Wizard').armorHistory('Rogue'),/belongs/);
  assert.match(armor.scope,/no ordinary armor don\/doff/);assert.throws(()=>h.session.quotes('Wizard',{adapterId:'inventory:don-armor'}),/unsupported adapter/);
  h.session.advanceTo(6+8*3600);assert.equal(w.io.snapshot().state.defense.effect,'expired');assert.equal(w.actor.p.ac,10+w.actor.p.stat[1]);
  traces.push({label:'paid-mage-armor-other-custody-not-donning',first,after:w.io.snapshot(),armorHistory:armor,inventory:inventory.history(),audit:h.session.audit()});
});
test('fixed initial worn armor is distinct from an unimplemented future don/doff operation',()=>{
  const {h,inventory,people}=setup({wizardArmored:true}),w=people.get('Wizard');
  assert.equal(inventory.forActor('Wizard').read().wearingArmor,true);assert.equal(inventory.forActor('Wizard').armorHistory().donCount,0);
  assert.throws(()=>h.session.quotes('Wizard',{adapterId:'self-mage-armor'}),/no legal/);
  assert.equal(w.io.snapshot().state.defense.baseAC,null);assert.equal(w.io.snapshot().state.defense.effect,'not-cast');
});
process.on('exit',()=>{if(traceFile)writeFileSync(traceFile,JSON.stringify(traces,null,2)+'\n');});
