// One observed route, not a solver. Every step uses the normal offer/quote API.
import {rescuePolicy} from './storm_policy.mjs';
const ids=['wizard','cleric','warlock','rogue'];
const find=(v,id,accept=()=>true)=>v.attempts.find(d=>d.adapterId===id&&accept(d));
const when=(id,accept)=>v=>find(v,id,accept);

export function playCove(s,{rest=true,rain=true,install=true,takeSecond=true,returnDelay=0,carrier='rogue',caster='wizard',
  finish=true,fire={}}={}){
  if(!ids.includes(carrier)||!['wizard','warlock'].includes(caster)||!Number.isSafeInteger(returnDelay)||returnDelay<0)
    throw Error('unsupported Cove itinerary');
  const scout='rogue',at=id=>s.session.position(id).at,night=s.result().nightAt;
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
  const owns=(id,item)=>s.session.position(item).holder===id;

  s.runFire({policy:v=>{
    // Rain is optional, and only a real already-prepared slot is a candidate.
    const d=rain&&!v.observation.visible.fireOut&&find(v,'cast:Create or Destroy Water',d=>
      d.route==='slot'&&d.rank===3&&d.target==='center');
    return d||rescuePolicy(v);
  },...fire});
  s.workAftermath();
  if(!s.result().coveDay.ready||!travel('square'))return end();
  for(const id of ids)if(!action(id,'mayor'))return end();
  if(!travel('rest-stop'))return end();
  if(rest&&ids.every(id=>find(s.view(id),'short-rest')))s.restAll();
  if(!travel('cove'))return end();

  turn(scout,when('hide',d=>d.channel==='bonus'));
  if(!path(scout,'B1','B2','B5-lock'))return end();
  turn(scout,v=>find(v,'hold',d=>d.item==='rogue-tools'&&d.channel==='free')??find(v,'pick-passage'));
  turn(scout,when('open-passage',d=>d.channel==='free'));
  if(!path(scout,'B6-entry','B6-cover','B6-door'))return end();
  turn(scout,v=>find(v,'unlock')??find(v,'open-door',d=>d.channel==='free'));
  if(!path(scout,'B6-room'))return end();
  turn(scout,v=>find(v,'stow',d=>d.item==='rogue-tools'&&d.channel==='free')??find(v,'take',d=>d.item==='B6-gem'));
  if(!owns(scout,'B6-gem')||!path(scout,'B6-door','B6-cover','B6-entry','B5-lock','B2','B1','cove'))return end();

  if(takeSecond){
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
