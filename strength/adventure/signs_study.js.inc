    // New, local Study choice. No access to DC, modifier, the next roll,
    // an unseen room or another member's private check outcome.
    const informed = new Set(), inspected = new Set();
    const study = simple('examine-runes','Study','main',o=>{
      const id=o.actorId;
      if(round!==0 || c.active!==id || !able(id) || !openMain(id) ||
        at(id)!=='13' || informed.has(id) || inspected.has(id) || (aid.progress.get(id)??0)!==0) return [];
      return o.visible.pillars.filter(p=>p.humming&&!p.ruined&&p.clear&&p.feet<=5).map(p=>({target:p.id}));
    },ctx=>{
      const id=ctx.actorId;
      const modifier=actor(id).p.mod.Arcana;
      need(Number.isSafeInteger(modifier),'unproven Arcana');
      const face=support.extra('examine/'+id,20);
      const success=face+modifier>=20;
      inspected.add(id);
      const observers=[];
      if(success){
        informed.add(id);
        // Prearranged, on the investigator's own turn, at the same
        // station. A silent observer does not inherit the check.
        if(SHARE)for(const t of c.roster){
          if(t===id || at(t)!=='13' || !able(t) || (aid.progress.get(t)??0)!==0 ||
             c.blockedSight['13']?.includes(id)||c.blockedSight['13']?.includes(t)) continue;
          observers.push(t);
          informed.add(t);
        }
      }
      logAt('studied',{id,action:ctx.actionId,target:ctx.attempt.target,face,modifier,
        clue:success?'powers-golem':null,observers});
    });
