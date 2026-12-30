    // Two carers are enough to clear a narrow passage one patient at a time.
    // Volunteer only for the next reachable extraction. Do not look beyond
    // the bend for opposing positions or accepted future rescue attempts.
    const ledge=note.extract=[];
    function bankCare(i,rd,speed){
      if(crew.length!==4||!pack.arrival||up().length!==2)return false;
      const id=ids[i],start=spot(id);
      const casualties=crew.filter(k=>!hero(k).hp&&hero(k).stable&&!hero(k).dead&&see(id,spot(k)));
      if(casualties.length!==2||hostiles(id).length||board.inside(start)!=='bank')return false;
      const near=casualties.filter(k=>board.mouth(spot(k)));
      if(!near.length)return false;
      const others=crew.filter(k=>k!==id).map(spot);
      const clear=p=>board.inside(p)==='bank';
      const leg=(point,budget,goal,phase=0)=>board.walk({
        grid:deal.grid,start:point,budget,goal,phase,allowed:clear,occupied:others,blocked:others
      });
      const goal=p=>near.some(k=>dist(p,spot(k))===5&&board.touch(p,spot(k)));
      const join=leg(start,speed,goal);
      if(join.need===null||join.paid!==join.need)return false;
      const point=join.end;
      const candidates=near.filter(k=>dist(point,spot(k))===5&&board.touch(point,spot(k)));
      const patient=peer(id,rd,'body-at-bend',candidates);
      const origin=spot(patient);
      let phase=0,last=start;
      for(const s of join.path){
        if(s.point[0]!==last[0]&&s.point[1]!==last[1])phase++;
        last=s.point;
      }
      // A side-step on the bank must allow the dragged ally to occupy
      // the previous cell without overlapping a second actor.
      const pull=leg(point,Math.floor((speed-join.paid)/2),p=>dist(p,point)>=10,phase);
      if(!pull.paid)return false;
      const to=pull.path.at(-2)?.point??point;
      const shield=!!data.qualified[picks[day.lv][i]].shield;
      // In these loadouts only the unarmed cleric wears a shield. The
      // archers do not have to make an attack while using the free hand.
      need(!shield||i===1,'no available hand');
      const entry={id,patient,at:frame.now,rd,start,origin,others,join,pull,to,shield,speed,
        prefix:note.log.length,formation:orders()};
      if(join.paid)travel(id,join,speed,'approach-patient');
      own(i,id,'Grapple',ref('unarmed'),()=>{
        need(spot(id).every((n,j)=>point[j]===n)&&hero(patient).stable&&!hero(patient).hp,'patient changed');
        return {patient,point,origin,automatic:true};
      });
      travel(id,pull,Math.floor((speed-join.paid)/2),'pull-ashore',{patient,phase,spent:join.paid+2*pull.paid});
      pc[ids.indexOf(patient)]=[...to,0];
      log('to-bank',{id,target:patient,point:to});
      ledge.push(entry);
      return true;
    }
