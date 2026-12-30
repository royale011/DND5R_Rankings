      const id=ctx.actorId,{target}=ctx.attempt,r=hostile.get(id);
      const [mod,part,short,,count=1]=weapon(id,target);
      const checks=[],hits=[],remaining=new Map(),steps=[];
      let now=target;
      for(let i=0;i<count;i++){
        if(i>0&&(remaining.get(now)??1)<=0){
          // The previous attack dropped the target. No pursuit or lost movement
          // here. Complete this melee sequence only against another visible foe.
          const free=intruders.filter(g=>able(g)&&visible(id,g)&&dist(id,g)<=5&&(remaining.get(g)??1)>0);
          if(!free.length)break;
          now=choose(id,free,i);
        }
        const distance=dist(id,now),before=remaining.get(now)??(body(now).hp+(body(now).temp??0));
        const pack=r.profile==='Thayan Warrior'&&[...hostile.keys()].some(g=>g!==id&&able(g)&&dist(g,now)<=5);
        const ranged=weapon(id,now)===rangedProfile(id);
        const close=ranged&&intruders.some(g=>able(g)&&visible(id,g)&&dist(id,g)<=5);
        const q=rollAttack(id,now,mod,distance,distance>short||close,pack);
        checks.push(q);
        const spec=id==='troll35'&&i===0?dicePart(1,6,4):part;
        const amount=q.hit?damageRoll(spec,q.critical,lane('guard',id,now,i)):0;
        const after=Math.max(0,before-amount);
        steps.push([now,before,amount,after,q.critical]);
        remaining.set(now,after);
        if(amount)hits.push(hit(now,amount,spec.type,id==='urn-wight'?'area31':r.profile,{by:id,critical:q.critical}));
      }
      const u=id==='urn-wight'&&hits.length?urnSave(target):null;
      if(u?.hits.length){
        const h=hits[0];h.urnDust=remaining.get(target)>0;h.amount+=u.hits[0].amount;
        h.type='bludgeoning + necrotic';
      }
      // Custody changes once per object even for a cumulative knockout.
      // Apply damage separately in attack order, not as massive damage.
      const drops=[...remaining].filter(([,hp])=>!hp).flatMap(([g])=>[...held.get(g)]);
      return yes(stageHits(hits,drops),{hits,u,target,steps},[...checks,...(u?[u.check]:[])]);
    },(ctx,{payload:{hits,u,target,steps}})=>{
      applyHits(hits);if(u)settleUrn(target,u,false);
      if(!u)for(const g of new Set(steps.map(s=>s[0]))){
        const a=body(g);
        if(a.hp+(a.temp??0)!==steps.findLast(s=>s[0]===g)[3])throw Error('unsupported damage modifier');
      }
      const ordinal=1+(committed.get(ctx.actorId)??0);
      committed.set(ctx.actorId,ordinal);
      note('guard-action',{actor:ctx.actorId,target,hits,steps,ordinal,sourceRef:ref(ctx.actorId==='urn-wight'?'area31':hostile.get(ctx.actorId).profile)});
    });
