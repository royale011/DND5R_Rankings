    let preserved=false;
    if(a.p.short==='Life'&&a.channel>0&&gear.kits[i].symbol&&gear.free(ids[i])>0&&
      !['unbar','force-door'].includes(choice.main)){
      const candidates=v.allies.filter(m=>m.visible&&m.down&&!m.dead&&m.distance<=30)
        .map(m=>ids.indexOf(m.id)).filter(j=>j!==i&&day.party[j].hp===0&&!day.party[j].dead&&
          companionVisible(i,j)&&distance(pcPoint(i),pcPoint(j))<=30);
      if(candidates.length&&(candidates.length>1||!v.spells.includes('Healing Word'))){
        actorMain(i,'Preserve Life',gear.kits[i].preserve,()=>{
          const pool=15,before=a.channel--;let left=pool;
          const grants=[];
          for(let k=0;k<candidates.length;k++){
            const j=candidates[k],target=day.party[j],limit=Math.floor(target.p.hp/2)-target.hp;
            const paid=Math.min(limit,Math.ceil(left/(candidates.length-k)));
            if(paid>0){
              heal(j,paid,'Preserve Life');left-=paid;grants.push([j,paid]);
              need(target.hp<=Math.floor(target.p.hp/2),'restored above half');
            }
          }
          return {before,after:a.channel,pool,left,grants};
        });
        preserved=true;
      }
    }
