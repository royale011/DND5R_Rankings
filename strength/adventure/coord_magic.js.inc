  // All four willing speaking allies in the same prior room, grouped
  // within 30 feet on the same plane. No concentration on the bond.
  const links=[];
  function unusual(id,spell,route,who,when,target) {
    return {...baseAdapter(id,spell),propose(o){
      if(!openMain(o.actorId)||o.actorId!==who||!when()||!able(who))return [];
      const m=member(who),snap=m.io.snapshot();
      return m.sourceInventory.filter(g=>g.resource===spell && g.grantId && g.families.includes(route)).flatMap(g=>{
        const claim={spell,route,grantId:g.grantId};
        return m.io.enumerate({actorId:who,claim},snap).filter(q=>q.cost.channel==='main'&&q.cost.duration===6)
          .map(q=>({...claim,rank:q.cost.rank,target}));
      });
    },precheck(o,d){
      need(this.propose(o).some(x=>equal(x,clean(d))),'no permission to contact');
      return {channel:'main',duration:0,occupancy:0,payment:{timing:route==='intervention'?'start':'completion',
        claim:{spell,route,grantId:d.grantId,rank:d.rank}}};
    },resolve(ctx){
      need(ctx.paid&&ctx.actorId===who,'missing payment');
      return {ok:true,apply:true};
    },apply(ctx){
      links.push({actor:who,action:ctx.actionId,route,at:clock(),target,
        until:route==='wish'?clock()+3600:null});
    }};
  }
  const link=unusual('prior-link',"Rary's Telepathic Bond",'wish','wizard',
    ()=>phase==='prior' && !links.length && roster.every(x=>able(x)&&at(x)==='prior'),'party');
  const call=unusual('ask-scout','Sending','intervention','cleric',
    ()=>phase==='segment' && at('cleric')==='13' && !links.length,'rogue');
