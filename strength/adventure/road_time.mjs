// A local hour is shared by the party on one level. A second visitor
// resumes the accumulated time. No character rolls for an empty corridor.
export function exposure(){
  const zones={upper:0,lower:0};
  let prior=null;
  function tick(now,occupants,check){
    if(!Number.isInteger(now)||prior!==null&&now<prior)throw Error('invalid local time');
    const dt=prior===null?0:now-prior;
    prior=now;
    for(const place of ['upper','lower']){
      if(!dt||!occupants.includes(place))continue;
      const before=zones[place];
      zones[place]+=dt;
      for(let i=Math.floor(before/3600)+1;i<=Math.floor(zones[place]/3600);i++)
        check(place,i);
    }
  }
  return {tick,read:()=>({...zones})};
}
