 const policy=process.env.RAID_POLICY;
 need(['chase','guard','route'].includes(policy),'unknown raid policy');
 const choices=[], chasing=policy==='chase';
 function seenDecision(kind,actor,details){
   choices.push({kind,rd:frame.boundary.round,seat:frame.boundary.index,at:frame.now,id:actor.id,
     seq:history.length,from:actor.xy.slice(),...details});
 }
 function incidental(r,aim,pathIndex){
   if(policy!=='route'||r.kind!=='Orog'||r.retreatReceived||frame.paid||frame.movementUnresolved||
      !able(r.actor)||r.departed)return false;
   const present=bodies().filter(v=>hostile(r,v)&&!v.departed&&v.actor.hp>0&&!v.actor.dead&&near(r,v,5)&&visible(r,v));
   const resident=present.find(t=>t.job==='civilian');
   if(!resident)return false;
   const witness={seen:true,standing:true,distance:range(r,resident)};
   if(!mayStrikeInPassing({role:r.kind,covering:r.retreatReceived,mainSpent:frame.paid,
      overlap:!!blockAt(r,r.xy).contacts.length,defending:present.some(t=>identify(t)==='resisting'),witness}))return false;
   seenDecision('pass',r,{target:resident.id,to:resident.xy.slice(),aim:aim?.id??null,pathIndex});
   return npcAttack(r,resident);
 }
