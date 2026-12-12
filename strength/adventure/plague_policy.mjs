// A fixed mechanism itinerary, not a success-rate policy. Decisions never
// read private disease saves, exact patient HP or the future world queue.
const need=(x,m)=>{if(!x)throw Error(m);};
const members=h=>h.party.actors.map(m=>m.id);
function parallel(h,actors,make){
  const actions=actors.map(id=>h.start(id,make(id)));h.session.advanceTo(Math.max(...actions.map(x=>x.due)));
}
const travel=(h,actors,to)=>parallel(h,actors,()=>({adapterId:'plague:travel',to,pace:'normal'}));

// Stop after actual arrival. Other routes can branch here without copying a
// world, teleporting cargo, manufacturing a rest event or resetting a body.
export function reachPlagueBase(h){
  const ids=members(h),who=id=>h.party.actors.find(m=>m.id===id);
  parallel(h,ids,()=>({adapterId:'plague:study'}));
  for(const id of ids)h.party.rests.begin(id,'long');
  const began=h.publicView('Cleric').now;h.session.advanceTo(began+6*3600);
  for(const id of ids)h.party.rests.activity(id,'light');
  parallel(h,ids,()=>({adapterId:'plague:stand'}));
  h.session.advanceTo(began+8*3600);
  for(const id of ids){const r=h.party.rests.finish(id);need(r.status==='finished','real overnight unfinished');
    const e=h.party.rests.apply(r.recovery).event;
    if(h.choices.preparation[id])h.prepare(id,e,h.choices.preparation[id]);
    if(id==='Warlock')who(id).tome.conjure(e,h.choices.tome);
    if(id==='Druid'){
      const before=who(id).access().ordinaryPrepared;
      h.prepare(id,e,before.includes('Goodberry')?before:before.map((n,i)=>i===0?'Goodberry':n));
    }
  }
  travel(h,ids,'base');
}
export function runLogisticsReference(h,{purifyCargo=true,medicalApproach='ranged-heal'}={}){
  need(['ranged-heal','touch-lesser'].includes(medicalApproach),'unreviewed itinerary');
  const ids=members(h),counter=id=>h.publicView(id).briefing.sites[h.publicView(id).position.zone];
  const carry=id=>'food:'+id,drop=(id,itemId,point)=>h.act(id,{adapterId:'inventory:drop',itemId,point});
  reachPlagueBase(h);
  if(purifyCargo){
    const point=counter('Cleric');
    for(const id of ids)drop(id,carry(id),point);
    h.act('Cleric',{adapterId:'plague:cast',...h.claim('Cleric','Purify Food and Drink',{route:'ritual'}),point});
    for(const id of ids)h.act(id,{adapterId:'inventory:take',itemId:carry(id)});
    parallel(h,ids,id=>({adapterId:'inventory:stow',itemId:carry(id)}));
  }
  travel(h,ids,'clinic');
  // Execution only. A used slot/channel needs a real next turn. Never wait
  // just because the actor moved, or because a view was requested.
  const treat=(spell,target,details={})=>{
    const id='Cleric',d={adapterId:'plague:cast',...h.claim(id,spell),target,...details};
    h.ownTurn(id);
    if(h.publicView(id).own.state.slotTurn||!h.session.quotes(id,d).length)h.settle(id);
    return h.act(id,d);
  };
  const medical=h.publicView('Cleric').briefing.medicalDemand;
  if(medical==='reserve'){
    const view=h.publicView('Cleric'),point=counter('Cleric');
    const medicine=view.supplies.filter(x=>x.holder==='Cleric'&&x.contentsUid==='Elixir of Health|XDMG'&&x.amount>0).map(x=>x.id);
    for(const itemId of medicine)drop('Cleric',itemId,point);
    if(medicine.length)h.act('Cleric',{adapterId:'plague:offer',line:'medicine',items:medicine});
  }else if(medicalApproach==='ranged-heal'){
    for(const target of ['patient-a','patient-b']){
      need(h.publicView('Cleric').visibleBodies.some(x=>x.id===target),'the actual patient is not visible');
      treat('Heal',target);
    }
  }else{
    // Preserve the historical waypoint stops only in the P2 comparison. For
    // the managed itinerary use the same points, attempting each actual leg in
    // the current window; retry a movement budget refusal once, not other gaps.
    const id='Cleric',elapsed=h.scope.actionTiming==='elapsed-work';
    const local=(d,oldStop)=>{
      if(!elapsed&&h.session.currentTurn(id)){
        try{h.session.quotes(id,d);}catch(e){
          if(e.code!=='PLAGUE_LOCAL_WINDOW')throw e;
          h.settle(id);
        }
      }
      h.act(id,d);if(elapsed&&oldStop)h.settle(id);
    };
    const walk=to=>local({adapterId:'plague:walk',to},true);
    walk('clinic-mid');walk('ward');
    const view=h.publicView(id),entry=view.position.point,point=view.visibleBodies.find(x=>x.id==='patient-a').point;
    local({adapterId:'plague:step',point:[point[0]+5,point[1]]},false);
    for(const target of ['patient-a','patient-b',id])treat('Lesser Restoration',target,{mode:'plague'});
    local({adapterId:'plague:step',point:entry},true);walk('clinic-mid');walk('clinic');
  }
  travel(h,ids,'granary');
  const point=counter('Cleric');for(const id of ids)drop(id,carry(id),point);
  h.act('Cleric',{adapterId:'plague:offer',line:'provisions',items:ids.map(carry)});
  return {at:h.publicView('Cleric').now,actorIds:ids,scope:'physical logistics/individual-care itinerary only; no complete card result'};
}
