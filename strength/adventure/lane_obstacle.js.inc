   if(!inside)return;
   // A new obstruction is a signal to look locally. Reserve at most one
   // adjacent step, with the diagonal phase accumulated so far.
   const carry=carries.get(r.id)??0;
   const seen=bodies().filter(b=>visible(r,b));
   const occupied=new Set(seen.map(b=>b.id));
   const options=[];
   for(const dx of [-5,0,5])for(const dy of [-5,0,5])if(dx||dy){
     const p=[r.xy[0]+dx,r.xy[1]+dy];
     if(attempted&&p.every((x,j)=>x===attempted[j]))continue;
     const future={...r,xy:p},cell=blockAt(r,p,occupied);
     if(!visible(r,future)||cell.contacts.length||cell.hard.length)continue;
     const cost=5+(alt&&carry&&dx&&dy?5:0);
     if(spent+cost>budget)continue;
     const threats=seen.filter(b=>hostile(r,b)&&able(b.actor)&&
        range(r,b)<=hostileReach(b)+1e-8&&range(future,b)>hostileReach(b)+1e-8);
     options.push({p,cost,risk:disengage?0:threats.length,left:Math.max(0,distanceAt(p)-desired)});
   }
   const pick=peer(r.id,round,'room/'+r.xy.join(',')+'/'+spent,options,
      v=>v.p.join(','),v=>v.risk*1000000+v.left*100+v.cost);
   const event={kind:'reroute',id:r.id,at:frame.now,reason,from:[...r.xy],remaining:budget-spent,
      phase:carry,to:pick?.p??null,cost:pick?.cost??0,risk:pick?.risk??null,committed:false};
   gate.record(event);
   if(pick){
     const empty=()=>{const b=blockAt(r,pick.p);return !b.hard.length&&!b.contacts.length;};
     if(empty()&&(disengage||provoke(r,{...r,xy:pick.p}))&&able(r.actor)&&!gaps.size&&empty()){
       const prior=[...r.xy],carried=rideOn&&r.rider?byId.get(r.rider):null;
       const carriedFrom=carried&&[...carried.xy];
       relocate(r,pick.p);
       observeMotion(r,prior);if(carried)observeMotion(carried,carriedFrom);
       carries.set(r.id,alt?(carry+Number(diag(prior,pick.p)))%2:0);
       actualPath.push([...pick.p]);stepCosts.push(pick.cost);walked+=5;spent+=pick.cost;
       if(isGiant(r))markOrigin(r,prior,pick.p);
       event.committed=true;
       return;
     }
   }
   frame.movementUnresolved=true;
   missing('No certified step from occupied space within the movement remaining');
