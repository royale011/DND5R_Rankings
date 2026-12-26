  add('actual-armor',project,{
    precheck(o,d){
      keys(d,['adapterId']);
      const m=member(o.actorId);
      need(o.actorId==='Wizard' && able(o.actorId) && pos(o.actorId)===room &&
        !notes.some(e=>e.kind==='worn'),'caster or place');
      for(const g of m.access().grants.filter(x=>x.resource==='Mage Armor'&&x.acquisition!=='eligible')){
        try{return {...m.io.plan(o,{spell:'Mage Armor',rank:1,route:'slot',grantId:g.id}),channel:'exclusive'};}
        catch(e){if(e.message!=='no current casting path')throw e;}
      }
      need(false,'no verified Mage Armor');
    },
    resolve:ctx=>{need(ctx.paid,'unpaid armor');return mutate();},
    apply(ctx){note('worn',{id:ctx.actorId,until:clock()+28800});}
  });
