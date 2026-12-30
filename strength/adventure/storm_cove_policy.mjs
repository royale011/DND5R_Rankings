// One observed route, not a solver. Every step uses the normal offer/quote API.
import {rescuePolicy} from './storm_policy.mjs';
const ids=['wizard','cleric','warlock','rogue'];
const find=(v,id,accept=()=>true)=>v.attempts.find(d=>d.adapterId===id&&accept(d));
const when=(id,accept)=>v=>find(v,id,accept);

export function playCove(s,{rest=true,rain=true,install=true,takeSecond=true,returnDelay=0,carrier='rogue',caster='wizard',
  finish=true,fire={},scouting='none',lockPlan='available',explore=false}={}){
  if(typeof explore!=='boolean'||!ids.includes(carrier)||!['wizard','warlock','available'].includes(caster)||
     !['none','report','silent'].includes(scouting)||!['available','tools','knock'].includes(lockPlan)||!Number.isSafeInteger(returnDelay)||returnDelay<0)
    throw Error('unsupported Cove itinerary');
  const scout='rogue',at=id=>s.view(id).observation.visible.at,night=s.result().nightAt;
  const end=()=>finish?s.finish():s.result(),pending=()=>{
    const r=s.result();return r.at<night&&!r.alarm&&!r.sensingGap;
  };
  const turn=(id,policy)=>{
    if(!pending()||s.session.nextOwnTurnAt(id)>=night)return false;
    s.sceneTurn(id,policy);return pending();
  };
  const action=(id,adapter,match)=>{
    if(!pending())return false;
    const d=find(s.view(id),adapter,match);if(!d)return false;
    s.execute(id,d);return pending();
  };
  const move=(id,to)=>{
    if(at(id)===to)return true;
    return turn(id,v=>v.observation.visible.at===to?null:find(v,'move',d=>d.to===to)??
      (v.observation.visible.exits.some(e=>e.to===to)?find(v,'dash'):null))&&at(id)===to;
  };
  const path=(id,...leg)=>leg.every(to=>move(id,to));
  const travel=to=>{
    if(!pending()||!ids.every(id=>find(s.view(id),'journey',d=>d.to===to)))return false;
    s.journey(ids,to);return pending()&&ids.every(id=>at(id)===to);
  };
  const owns=(id,item)=>s.view(id).observation.visible.objects.some(x=>x.id===item&&x.holder===id);
  // Pre-agreed jobs, fulfilled using each actor's own information. Never inspect
  // the outcome ledger, the hidden guards or the future landing to assign a job.
  function canReturn(id){
    const {own,visible}=s.view(id).observation;
    return !!visible.coveDay.survey&&own.state.prepared.includes('Dimension Door')&&
      own.state.slots.slice(3).reduce((n,x)=>n+x,0)>=2;
  }
  function scoutTrip(){
    if(!find(s.view(scout),'journey',d=>d.to==='cove'))return false;
    s.journey([scout],'cove');
    turn(scout,when('hide',d=>d.channel==='bonus'));
    if(!path(scout,'B1','B2','B5-lock')||!turn(scout,when('inspect-lock'))||
       !path(scout,'B2','B1','cove')||!find(s.view(scout),'journey',d=>d.to==='square'))return false;
    s.journey([scout],'square');
    if(!pending())return false;
    if(scouting==='report')return action(scout,'report-lock');
    // Same rendezvous time in the silent control. Waiting grants no rest.
    s.session.advanceTo(s.session.now+6);
    return pending();
  }

  s.runFire({policy:v=>{
    // Rain is optional, and only a real already-prepared slot is a candidate.
    const d=rain&&!v.observation.visible.fireOut&&find(v,'cast:Create or Destroy Water',d=>
      d.route==='slot'&&d.rank===3&&d.target==='center');
    return d||rescuePolicy(v);
  },...fire});
  s.workAftermath();
  if(!travel('square'))return end();
  for(const id of ids)if(!action(id,'mayor'))return end();
  if(scouting!=='none'&&!scoutTrip())return end();
  if(!travel('rest-stop'))return end();
  if(rest&&ids.every(id=>find(s.view(id),'short-rest')))s.restAll();
  if(!travel('cove'))return end();

  // Where the scout has no tools, a second seat can offer a genuinely
  // prepared spell. An audible cast may end the covered approach.
  const toolRoute=owns(scout,'rogue-tools');
  if(lockPlan==='knock'||lockPlan==='available'&&!toolRoute&&s.view('wizard').observation.own.state.prepared.includes('Knock')){
    const id='wizard';
    if(!s.view(id).observation.own.state.prepared.includes('Knock'))return end();
    turn(id,when('hide',d=>d.channel==='main'));
    if(!path(id,'B1','B2','B5-lock'))return end();
    turn(id,when('cast:Knock',d=>d.target==='B5'&&d.rank===2));
    return end(); // Resolve guards before anyone may claim a second lock.
  }
  turn(scout,when('hide',d=>d.channel==='bonus'));
  if(!path(scout,'B1','B2','B5-lock'))return end();
  turn(scout,v=>find(v,'hold',d=>d.item==='rogue-tools'&&d.channel==='free')??find(v,'pick-passage'));
  turn(scout,when('open-passage',d=>d.channel==='free'));
  if(!path(scout,'B6-entry','B6-cover','B6-door'))return end();
  turn(scout,v=>find(v,'unlock')??find(v,'open-door',d=>d.channel==='free'));
  if(!path(scout,'B6-room'))return end();
  turn(scout,v=>find(v,'stow',d=>d.item==='rogue-tools'&&d.channel==='free')??find(v,'take',d=>d.item==='B6-gem'));
  if(!owns(scout,'B6-gem')||!path(scout,'B6-door','B6-cover','B6-entry','B5-lock','B2'))return end();
  // After leaving the lock room, check the nearest untried visible branch.
  // No knowledge of the cook, his guards or a map enters this decision.
  if(explore){
    const exits=s.view(scout).observation.visible.exits;
    const side=exits.filter(e=>!['B1','B5-lock'].includes(e.to)).sort((a,b)=>a.ft-b.ft)[0];
    if(side&&!path(scout,side.to,'B2'))return end();
  }
  if(!path(scout,'B1','cove'))return end();

  if(takeSecond){
    if(caster==='available'){
      caster=['wizard','warlock'].find(canReturn);
      if(!caster)return end();
    }
    const spell='cast:Dimension Door';
    if(!s.view(caster).observation.visible.coveDay.survey||!action(scout,'offer-passage',d=>d.to===caster))return end();
    if(!turn(caster,when(spell,d=>d.companion===scout&&d.to==='B13-entry'))||at(scout)!=='B13-entry')return end();
    turn(scout,when('hide',d=>d.channel==='bonus'));
    if(!path(scout,'B13-cover','B13-hoard'))return end();
    turn(scout,when('take',d=>d.item==='B13-gem'&&d.channel==='free'));
    if(!owns(scout,'B13-gem')||!path(scout,'B13-cover','B13-entry'))return end();
    if(!action(scout,'offer-passage',d=>d.to===caster)||!turn(caster,when(spell,d=>d.companion===scout&&d.to==='cove'))||at(scout)!=='cove')return end();
  }
  if(carrier!==scout){
    turn(scout,v=>find(v,'give',d=>d.target===carrier&&d.channel==='free')??find(v,'give',d=>d.target===carrier));
    if(!owns(carrier,'B6-gem')||takeSecond&&!owns(carrier,'B13-gem'))return end();
  }
  if(returnDelay)s.session.advanceTo(s.session.now+returnDelay);
  if(!travel('square'))return end();
  if(install&&move(carrier,'vane'))
    turn(carrier,v=>find(v,'install',d=>d.channel==='free')??find(v,'install'));
  return end();
}
