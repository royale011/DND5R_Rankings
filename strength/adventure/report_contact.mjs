// A message can justify an attempt. It cannot execute it, lend personal
// perception, or move an item. Callers supply actual observations at this time.
export function relay({from,to,claim,channel,at,canSend,canReceive,understood}){
  if(!claim||claim.witness!==from||claim.at>at||!Number.isFinite(claim.at)||
     !Number.isFinite(at)||!channel||from===to||!from||!to||
     !canSend||!canReceive||!understood)return null;
  return Object.freeze({from,to,at,channel,firsthandAt:claim.at,topic:claim.topic});
}

export function recognize({actor,report,at,contact,sawPassage,paid,alreadyIdentified}){
  if(alreadyIdentified)return {actor,at,basis:'study'};
  if(!report||report.to!==actor||report.at>=at||report.topic!=='apparent barrel'||
     !paid||!contact||!sawPassage)return null;
  return Object.freeze({actor,at,basis:'observed passage'});
}

export function inspect({actor,at,recognition,visible,clear,point,from}){
  if(!recognition||actor!==recognition.actor||at<recognition.at||
     !visible||!clear||!point||!from||point.length!==3||from.length!==3)return null;
  if(!point.every(Number.isFinite)||!from.every(Number.isFinite))return null;
  return {actor,at,point:point.slice(),feet:Math.hypot(...point.map((x,i)=>x-from[i]))};
}

// Opening and taking are separate Magic actions even after a successful test.
export function usable({actor,at,aim,hand,canCast,open,locked,phase,quantity,weight,free,clear}){
  if(!aim||aim.actor!==actor||at!==aim.at||!(aim.feet>=0&&aim.feet<=30+1e-8)||!clear)return false;
  if(hand?(hand.owner!==actor||!(hand.until>at)||!(hand.reach>=0&&hand.reach<=30+1e-8)):!canCast)return false;
  if(phase==='open')return !open&&locked===false;
  return phase==='take'&&!!open&&!!free&&quantity===1&&Number.isFinite(weight)&&weight>=0&&weight<=10;
}
