// Reproducible policy using only personal views, declarations and the clock.
import {times} from './ritual.mjs';

export function playEscape({player:p,result}, {
  deliver=true, scout=deliver, rear=false, escort=true, releaseAt=null, winchAt=times['temple-entry'],
}={}){
  const entry=times['temple-entry'], cutoff=times.cutoff;
  const [lead]=p.ids, operator=rear?p.ids.at(-1):null;
  const front=p.ids.filter(id=>id!==operator);
  function act(id,adapterId,to){
    const d=p.view(id).attempts.find(a=>a.adapterId===adapterId&&(!to||a.to===to));
    if(!d)throw Error(`No local ${adapterId} declaration for ${id}`);
    return p.start(id,d);
  }
  function go(assignments){
    p.wait(p.now()+Math.max(...assignments.map(([id,to])=>act(id,'walk',to))));
  }
  if(scout)p.wait(p.now()+act(lead,'receive-scout-report'));
  if(deliver)p.wait(p.now()+act(lead,'deliver-intelligence'));
  go(p.ids.map(id=>[id,'pens']));
  if(!p.fightEscort())throw Error('The printed escort was not opened');
  // Wait for a local opening, not a check on the enemy's private HP.
  while(!p.view(lead).attempts.some(a=>a.to==='threshold')&&p.now()<entry-13)p.wait(p.now()+1);
  if(p.view(lead).attempts.some(a=>a.to==='threshold')){
    if(escort){
      if(releaseAt!==null)p.wait(releaseAt);
      p.wait(p.now()+act(lead,'take-prisoners-into-escort'));
    }
    go(p.ids.map(id=>[id,id===operator?'winch':'threshold']));
    // The winch action can start before entry and still be in progress as
    // the front begins native initiative. Neither group waits for the other.
    if(operator&&winchAt<entry){p.wait(winchAt);act(operator,'open-crosscut');}
    p.wait(entry-1);go(front.map(id=>[id,'temple']));
    if(operator&&winchAt>=entry&&winchAt<cutoff){p.wait(winchAt);act(operator,'open-crosscut');}
  }
  p.wait(cutoff);
  return result();
}
