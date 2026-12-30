// Audit the published 3B supply-line slice. Treatment and medical stock are distinct demands.
import assert from 'node:assert/strict';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
const moduleAt=name=>import(pathToFileURL(resolve(process.argv[2],'adventure',name+'.mjs')));
const {openPlague}=await moduleAt('plague');
const {reachPlagueBase}=await moduleAt('plague_policy');
const ids=['Wizard','Cleric','Warlock','Rogue'], food=ids.map(id=>'food:'+id);
function trial(layout,demand,order,pace){
  const h=openPlague({layout,medicalDemand:demand,medicineDoses:demand==='patients'?0:2,seed:1});
  reachPlagueBase(h);
  const check=a=>assert.equal(a.status,'completion',JSON.stringify(a));
  const act=(id,d)=>check(h.act(id,d));
  const move=(team,to)=>team.map(id=>h.start(id,{adapterId:'plague:travel',to,pace}));
  const finish=group=>h.session.advanceTo(Math.max(h.session.now,...group.map(a=>a.due)));
  const task=(at,line,packs)=> {
    const point=h.publicView(at).briefing.sites[line==='medicine'?'clinic':'granary'];
    for(const itemId of packs)act(h.inventory.inspect(itemId).holder,{adapterId:'inventory:drop',itemId,point});
    act(at,{adapterId:'plague:offer',items:packs,line});
  };
  function clinic(){
    if(demand==='reserve')return task('Cleric','medicine',['medicine:0','medicine:1']);
    for(const target of ['patient-a','patient-b']){
      const id='Cleric';
      h.ownTurn(id);
      const d={adapterId:'plague:cast',...h.claim(id,'Heal'),target};
      if(h.publicView(id).own.state.slotTurn||!h.session.quotes(id,d).length)h.settle(id);
      act(id,d);
    }
  }
  const start=h.session.now;
  if(order==='split'){
    act('Cleric',{adapterId:'plague:step',point:[5,5]});h.settle('Cleric');
    act('Cleric',{adapterId:'inventory:give',itemId:'food:Cleric',to:'Warlock'});
    act('Warlock',{adapterId:'inventory:stow',itemId:'food:Cleric'});h.settle('Warlock');
    const shipment=move(ids.filter(i=>i!=='Cleric'),'granary');
    finish(move(['Cleric'],'clinic'));clinic();
    finish(shipment); task('Wizard','provisions',food);
  }else{
    for(const stop of order==='clinic'?['clinic','granary']:['granary','clinic']){
      if(h.session.now>=(stop==='clinic'?48600:55800))continue;
      finish(move(ids,stop));
      if(stop==='clinic')clinic();else task('Cleric','provisions',food);
    }
  }
  const r=h.report();
  assert.equal(r.rankEligible,false);assert.equal(r.complete,false);
  assert.deepEqual(r.sessionAssessment.executionFaults,[]);assert.deepEqual(r.executionGaps,[]);
  const accepted=line=>r.receipts.filter(t=>t.line===line);
  const med=demand==='reserve'?accepted('medicine'):r.medicalCures.filter(x=>x.subject.startsWith('patient-'));
  const grain=accepted('provisions');
  // Stop a new leg when its intake has already closed. A later cure
  // cannot earn the earlier receipt and lies outside this comparison.
  assert.ok(med.length===2||(!med.length&&order==='granary'&&r.now>=48600));
  assert.equal(grain.length,4);
  assert.equal(new Set(grain.map(r=>r.itemId)).size,4);
  assert.equal(new Set(med.map(r=>r.itemId??r.subject)).size,med.length);
  const medAt=med.length?Math.max(...med.map(t=>t.at)):null,grainAt=Math.max(...grain.map(t=>t.at));
  const care=demand==='patients'?r.partial.currentPatientsTreated:r.partial.medicineReserve;
  assert.equal(care,medAt!==null&&medAt<48600);
  assert.equal(r.partial.provisions,grainAt<55800);
  assert.equal(r.partial.supplyLine,care||r.partial.provisions);
  return {layout,demand,pace,order,start,medAt,grainAt,clinic:Number(care),grain:Number(r.partial.provisions),
    supply:Number(r.partial.supplyLine),finish:r.now,grade:false};
}
for(const layout of ['near-line','split-line'])for(const demand of ['reserve','patients'])
for(const pace of ['normal','fast'])for(const order of ['clinic','granary','split']){
 try { console.log(JSON.stringify(trial(layout,demand,order,pace))); }
 catch(err){throw Error([layout,demand,pace,order,err.stack].join(' '));}
}
