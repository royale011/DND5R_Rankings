// Alternative agreed before departure. All original actions except the
// agreed screen assignment are proposed by the same local decision rule.
import {chooseBreach} from './initial_policy.mjs';
import {PCs, doctor, mother, home, dusk} from './breach_geometry.mjs';

export function runProtectedTrip({seat,advance,deadline}){
  function once(id){
    const current=seat(id), view=current.view(), v=view.visible;
    let action=chooseBreach(view);
    if(action?.adapterId==='screen')action=null;
    if(!action && id==='Bard' && v.awake && v.zone===home && v.mainReady &&
        v.riteWindow && !v.portal && v.threat && v.people.includes(doctor)){
      action={adapterId:'screen'};
    }
    return action?current.act(action):null;
  }
  const road=()=>Math.max(...PCs.map(id=>once(id).due));
  PCs.forEach(once);
  advance(6);
  const arrive=road();
  advance(arrive);
  once('Bard');
  once(mother);
  advance(arrive+6);
  advance(road());
  once('Bard');
  for(let t=dusk;t<dusk+90;t+=6){
    advance(t);
    for(const id of PCs)if(once(id)?.status==='completion')once(id);
    once(doctor);
  }
  advance(deadline);
}
