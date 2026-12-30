// Controller receives ONLY currently offered, visible declarations. No truth,
// future rolls, DC, rival results, source identity or ability-name bonuses.
export function choose(attempts, schedule=null) {
  if(schedule?.considerTime && attempts.some(a=>a.kind==='cast')){
    // Open desk, announced road distance, printed reading time. No check
    // result or invisible incident is available for the first decision.
    const walk=6*Math.ceil(schedule.roadFeet/schedule.speed);
    const readAndDeliver=6+60+6+6+walk+6;
    const study=attempts.find(a=>a.kind==='study');
    if(study && readAndDeliver>=schedule.timeLeft)return study;
  }
  for (const kind of ['cast','read-page','study','request','release','walk','accept']) {
    const action=attempts.find(a=>a.kind===kind);
    if(action)return action;
  }
  return null;
}
