    // A warning must reach a living receiver before support removal starts.
    // No automatic second flood: only the bridge lookout can request it.
    function poolTurn(r,rd){
      const v=relief.reporter;
      if(!v||!v.to||v.to!==r.id||r.zone!=='h7'||!r.e.hp||v.delivered==null)return false;
      if(rd===v.notice+1){
        own(frame.boundary.index,r.id,'weaken-support',ref('H7'),()=>{
          v.weaken=instant();return {id:r.id};});
        return true;
      }
      if(rd!==v.notice+2||!v.weaken)return false;
      const surge=v.water={rd,at:frame.now,people:[]};
      const units=[...sentries.filter(t=>t.e.hp>0),...assigned(),...activeWolves()];
      const onFloor=p=>roads.approach(p)||board.mouth(p)||board.stairs(p);
      const locations=()=>[...squad().map(spot),...units.filter(t=>t.e.hp>0).map(pos)];
      for(const id of [...squad(),...units.map(v=>v.id)]){
        const i=ids.indexOf(id),n=units.find(u=>u.id===id);
        const loc=i>=0?spot(id):pos(n);
        if(!onFloor(loc))continue;
        const a=i>=0?hero(id):null,mods=a?a.p.save:n.e.m.save;
        const e={id,loc,awake:a?able(a):true,before:a?a.hp:n.e.hp,covered:Math.min(dist(loc,[12,11]),dist(loc,[10,6]))<=10};
        const test=(n,tag)=>dice(n,'H7','surge',tag,id);
        e.dex=e.covered&&e.awake?test(20,'dex')+mods[1]:null;
        e.str=!(e.dex>=10)&&e.awake?test(20,'str')+mods[0]:null;
        if(!(e.dex>=10||e.str>=15)){
          const point=board.tiles().filter(([area])=>area==='bank').map(([,x,y])=>[x,y])
            .filter(t=>locations().every(p=>dist(p,t)>0))
            .sort((p,q)=>dist([9,13],p)-dist([9,13],q))[0];
          need(point,'no legal washout point');
          e.blows=test(6,'a')+test(6,'b');e.to=point;
          if(a){
            pc[i]=[...point,0];prone.add(id);defending.delete(id);
            harm(i,e.blows,false);
          }else{
            n.xy=[...point,0];n.onGround=true;markHit(n,e.blows);
          }
        }
        e.after=a?a.hp:n.e.hp;
        surge.people.push(e);
      }
      log('water',surge);return true;
    }
