  // Chapter 10 needs an actual exile to get the secret via the link.
  // No use of chapter 11's specific ending here.
  const capacity=Number(stat.trait.find(t=>t.name.startsWith('Legendary Resistance')).name.match(/\((\d+)\/Day/)[1]);
  let remaining=capacity,exiled=false;
  need(capacity===3,'unrecognized Kas');
  add('sound-chime','chime',{
    observes:['knowledge','condition'],
    precheck(o,d){
      const id=o.actorId;
      need(Object.keys(d).length===1&&heldChime(id)&&saw(id)&&current(id)&&distance(id)<=30&&
        !yielded&&!unconscious,'holder lacks an opportunity');
      return {channel:'main',duration:0,occupancy:1,payment:{timing:'start',claim:'chime-use'}};
    },
    resolve(ctx){
      const id=ctx.actorId;
      need(ctx.paid&&readUses()===0&&current(id)&&saw(id)&&distance(id)<=30&&hp>0&&hp<=50,
        'only the post-threshold control was requested');
      const pass=remaining===0;
      return accept({id,hp,prior:remaining,range:distance(id),pass},
        pass?[reading('Kas','condition','banished-to-Tovag'),reading('party','knowledge','ritual-location')]:[]);
    },
    apply(ctx,{payload:p}){
      if(!p.pass)remaining--;
      note('sounded',{...p,after:remaining,automatic:true});
      if(p.pass){
        exiled=true;endFight();
        revealLink(ctx,participants().filter(able));
      }
    }
  });
  // All the tested saves are made while the opponent still has at least
  // one use. The strategy only reacts to publicly announced expenditure.
  add('pressure-kas','fight',{
    precheck(o,d){
      const id=o.actorId;
      const ray=id==='Wizard';
      need((ray||id==='Cleric') && saw(id)&&current(id)&&distance(id)<=60&&!yielded&&!unconscious&&remaining>0,
        'no contest');
      need(Object.keys(d).length===2 && (ray?d.rank>=6:d.rank===1),'unbound rank');
      return spellPlan(o,ray?'Disintegrate':'Command',d.rank);
    },
    resolve(ctx){need(ctx.paid,'unpaid pressure');return accept();},
    apply(ctx){
      markSlot(ctx);
      const id=ctx.actorId,ray=id==='Wizard',name=ray?'Disintegrate':'Command';
      const rank=ctx.plan.payment.claim.rank;
      const totalDC=8+member(id).actor.p.pb+member(id).actor.p.prime;
      const mod=ray?Math.floor((stat.dex-10)/2):Number(stat.save.wis);
      const d=dice.begin('pressure',id,name).die(20);
      const fail=d+mod<totalDC,prior=remaining;
      const n=10+3*(rank-6);
      const risk=guard==='hold'&&ray&&remaining===1&&hp>40+6*n;
      if(fail&&!risk)remaining--;
      note('contested',{id,name,mod,rank,totalDC,d,fail,risk,prior,after:remaining,hp});
      if(fail&&risk){
        const loss=40+dice.begin('ray',id).sum(n,6);
        wound(id,loss,'force',{sourceRef:ref('Disintegrate')});
      }
    }
  });
