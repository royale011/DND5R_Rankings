  if(r.kind==='Orog' && !r.retreatReceived && !frame.paid && way.length>=2 && goal.id &&
      !isEnemy(goal) && identify(goal)==='resisting'){
    const scene=bodies().filter(t=>known.has(t.id)&&!t.departed&&hostile(r,t)&&!t.actor.dead&&t.actor.hp>0);
    const residents=scene.filter(t=>t.job==='civilian'&&near(r,t,budget+5));
    if(residents.length){
      const guard=scene.filter(t=>identify(t)==='resisting'&&near(r,t,budget+5));
      const cache=new Map();
      const terrain=p=>{
        const key=p.join('/');
        if(!cache.has(key)){
          const {contacts,hard}=blockAt(r,p,known);
          cache.set(key,{busy:!!contacts.length,wall:!!hard.length,slow:contacts.some(t=>hostile(r,t))});
        }
        return cache.get(key);
      };
      const close=(p,t)=>Math.max(Math.abs(p[0]-t.xy[0]),Math.abs(p[1]-t.xy[1]))<=5;
      const alt=tieBreak({style:process.env.RAID_PATH,from:r.xy,original:way,prior,terrain,price:step,
         exposed:(p,q)=>guard.some(t=>close(p,t)&&!close(q,t)),
         passBy:p=>residents.some(t=>close(p,t)&&structureSight({...r,xy:p},t)!=='none')&&!guard.some(t=>close(p,t))});
      if(alt){
        shifts.push({id:r.id,aim:goal.id,rd:frame.boundary.round,seat:frame.boundary.index,seq:history.length,
          start:r.xy.slice(),destination:goal.xy.slice(),original:way.slice(),...alt});
        way.splice(0,way.length,...alt.way);
      }
    }
  }
