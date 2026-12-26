    // Controlled response while everyone in the ford can see the sentries.
    // Holding the spell is local to this one round. No other concentration
    // may already be active, and no one gets a second action in the sample.
    let pendingCure=null;
    const nearby=()=>party.filter(m=>m.id!=='cleric'&&
       shotDistance(pc[1],pc[ids.indexOf(m.id)])<=5&&able(day.party[ids.indexOf(m.id)]));
    function prepare(a){
      const allies=nearby();
      if(!allies.length||!a.react||a.con||a.slotTurn||!a.prepared.has('Cure Wounds')||
         party.some(m=>{const b=day.party[ids.indexOf(m.id)];return !b.hp&&!b.dead;})||observedPost.shots.length>=sentries.length)return false;
      const level=cast(1,'Cure Wounds',1);
      if(!level)return false;
      need(level===1&&a.slotTurn,'no slot payment');
      pendingCure={when:frame.now,rank:level,adjacent:allies.map(v=>v.id),outcome:'held'};
      observedPost.ready=pendingCure;
      recordResponse({at:frame.now,id:'cleric',action:'Ready',spell:'Cure Wounds',level});
      events({action:'Ready',spell:'Cure Wounds',rank:level,id:'cleric',sourceRef:ref('Cure Wounds')});
      return true;
    }
    function afterShot(target,n,attacker){
      if(!pendingCure||!n)return;
      const self=day.party[1],ally=day.party[ids.indexOf(target)];
      if(!able(self)){
        pendingCure.outcome='incapacitated';pendingCure=null;return;
      }
      if(target==='cleric'){
        const value=dice(20,'ready-concentration',attacker),bonus=self.p.save[2];
        const dc=Math.max(10,Math.min(30,Math.floor(n/2)));
        (pendingCure.checks??=[]).push({value,bonus,dc,attacker});
        if(value+bonus<dc){pendingCure.outcome='lost';pendingCure=null;}
        return;
      }
      if(ally.hp||ally.dead||!self.react||self.con||shotDistance(pc[1],pc[ids.indexOf(target)])>5)return;
      need(frame.now>pendingCure.when&&localPC(1)&&localPC(ids.indexOf(target)),'remote or retroactive cure');
      const amount=dice(8,'touch',target,0)+dice(8,'touch',target,1)+self.p.prime;
      self.react=false;
      const restored=heal(target,amount,frame.now);
      Object.assign(pendingCure,{outcome:'released',target,amount,restored,at:frame.now});
      events({action:'release',id:'cleric',target,amount,restored,sourceRef:ref('Cure Wounds')});
      pendingCure=null;
    }
