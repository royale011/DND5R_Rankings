import {distance,EPS} from './steading_geometry.mjs';
// Confirm the casualty at arm's reach. A witnessed fall is not a death report.
export function exchange({pcs,orders,clock,moveBody,note,missing,own,silenceAt,blockedSound,canSpeak}){
  let signal=null,asked=null,reply=null,stage='wait';
  const clear=(a,b)=>distance(a.xy,b.xy)<=30 && !silenceAt(a.xy)&&!silenceAt(b.xy)&&
    !blockedSound(a.xy,b.xy)&&canSpeak(a.id)&&canSpeak(b.id);
  const [wizard,priest,scout]=pcs;
  const station=[585,-35,0];
  function saw(p,list){
    if(p===wizard&&list.includes(priest))signal={at:clock(),point:p.xy.slice()};
  }
  function request(r){
    if(!clear(r,priest)||!r.actor.hp){missing('Cannot ask at meeting point');return;}
    asked=clock();stage='reply';
    note({action:'ask-survivor',at:clock(),id:r.id,distance:distance(r.xy,priest.xy)});
  }
  function turn(r,v,budget){
    if(stage==='wait'||stage==='finished')return false;
    if(stage==='reply'&&r===priest&&clock()>=asked){
      if(!signal||!clear(priest,scout)){missing('No usable eyewitness report');return false;}
      if(v.foes.some(e=>!e.sleepObserved&&!e.stuporObserved))return false;
      note({action:'describe-fall',id:r.id,recipient:scout.id,signal,point:priest.xy,distance:distance(priest.xy,scout.xy)});
      reply=structuredClone(signal);
      stage='visit';
      return false;
    }
    if(r!==scout)return false;
    if(stage==='reply')return true;
    if(v.foes.some(e=>!e.sleepObserved&&!e.stuporObserved)){missing('Unsafe approach to casualty');return false;}
    if(stage==='visit'){
      const p=reply.point;
      if(distance(r.xy,p)>5+EPS){
        const to=[p[0]+5,p[1],p[2]];
        moveBody(r,to,budget,{area:'outside'});
      }
      if(distance(r.xy,p)<=5+EPS)stage='verify';
      return true;
    }
    if(stage==='verify'){
      // Check the location, then resolve contact using the actual board.
      const inspected=distance(r.xy,wizard.xy)<=5+EPS && wizard.area===r.area;
      const dead=inspected&&wizard.actor.dead;
      own(r,'inspect companion','project:3A-physical-examination',()=>({from:r.xy,planned:reply.point,inspected,dead,
        point:inspected?wizard.xy:null,visible:v.allies[0].visible}));
      if(!dead||!v.spells.includes('Mage Hand')){
        missing('Physical examination did not establish a feasible takeover');return true;
      }
      stage='approach';
      return true;
    }
    if(stage==='approach'){
      moveBody(r,station,budget,{area:'outside'});
      if(distance(r.xy,station)<EPS){
        r.delegate=true;
        orders[r.id].goal='explore';
        stage='finished';
        note({action:'take-over',id:r.id,point:r.xy});
      }
      return true;
    }
    return false;
  }
  return {saw,request,turn};
}
