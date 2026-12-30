  // Bound to this stationary return encounter only, with no reinforcements
  // entering mid-cast and no PC retreat to a second room while concentrating.
  const wardName='Spirit Guardians', owner='cleric';
  let field=null;
  function inReach(g){return area(g)==='33'&&dist(owner,g)<=15;}
  function inField(g){return field&&body(owner).con===wardName&&able(owner)&&clock()<field.ends
    &&!field.friends.includes(g)&&!body(g).dead&&inReach(g);}
  function guardianPulse(ids,rank,when){
    const check=body(owner).p.dc;
    const raw=lane('ward',when,...(when==='cast'?[]:ids)).sum(rank,8);
    const throws=ids.map(id=>save(id,'wis',check));
    const hits=throws.map(q=>hit(q.id,q.passed?Math.floor(raw/2):raw,'radiant',wardName,{by:owner}));
    return {effect:'spirits',hits,raw,rank,when,throws,point:at(owner),ranges:ids.map(g=>[g,dist(owner,g)])};
  }
  function emitPulse(p){
    note('spirits-hit',{when:p.when,rank:p.rank,point:p.point,raw:p.raw,throws:p.throws,ranges:p.ranges,hits:p.hits.map(h=>h.amount)});
  }
  function finishField(){
    if(!field)return;
    const a=body(owner);
    if(a.con===wardName&&able(owner)&&clock()<field.ends){
      if(at(owner)!=='g33-rim')throw Error('unverified emanation movement');
      if([...hostile].some(([id,r])=>r.ready&&area(id)==='33'&&able(id)))return;
      a.con=''; // voluntarily end before the handoff and before new entrants
    }
    if(a.con===wardName)throw Error('clock exceeded');
    note('spirits-end',{cause:!able(owner)?'down':field.broken?'lost':'clear'});
    field=null;
  }
  function checkFocus(a,amount,striker){
    if(!field||a.con!==wardName||!able(owner))throw Error('invalid concentration');
    // Actor.hit still makes its normal check and clears the spell on loss.
    const faces=[];
    const stream=lane('hold-spirits',owner,striker);
    a.hit(amount,{test(dc,mod){
      const face=stream.die(20);faces.push({dc,mod,face});return face+mod>=dc;
    }});
    if(faces.length!==1)throw Error('unverified protection');
    if(a.con!==wardName)field.broken=true;
    note('spirits-check',{striker,amount,faces,active:a.con===wardName,hp:a.hp});
  }
  function installGuardians(adapters,mutation,yes){
    adapters.push(mutation('cast-spirit-guardians',ref(wardName),{
      propose(o){
        if(!visit||!['ending','onset'].includes(group.tactic)||o.actorId!==owner||
          !ready(owner)||at(owner)!=='g33-rim'||body(owner).con||field||!body(owner).hp)return [];
        const targets=visibleTargets(owner).filter(g=>able(g)&&inReach(g));
        if(targets.length<3)return [];
        if(prisoners.some(g=>!visible(owner,g)))return [];
        const m=member(owner);
        const friends=[...pcIds,...prisoners];
        return m.sourceInventory.filter(g=>g.resource===wardName&&g.grantId).flatMap(g=>
          m.io.enumerate({actorId:owner,claim:{spell:wardName,grantId:g.grantId}},m.io.snapshot()).filter(q=>
          q.cost.channel==='main'&&q.cost.duration===6&&q.cost.route==='slot').map(q=>({
            grantId:g.grantId,spell:wardName,rank:q.cost.rank,route:'slot',target:owner,friends,targets})));
      },
      precheck(o,d){
        if(!this.propose(o).some(x=>x.grantId===d.grantId&&x.rank===d.rank&&x.route===d.route&&d.spell===wardName&&d.target===owner&&
           JSON.stringify([x.friends,x.targets])===JSON.stringify([d.friends,d.targets])))throw Error('ward proposal changed');
        return {channel:'main',duration:0,occupancy:0,payment:{timing:'start',claim:{spell:wardName,grantId:d.grantId,rank:d.rank,route:'slot'}}};
      },
      resolve(ctx){
        if(!ctx.paid||body(owner).con!==wardName)throw Error('unpaid field');
        const {targets,rank}=ctx.attempt;
        const p=group.tactic==='onset'?guardianPulse(targets,rank,'cast'):null;
        return yes(p?stageHits(p.hits):[],{p},p?p.throws:[]);
      },
      apply(ctx,{payload}){
        const {friends,targets,rank}=ctx.attempt;
        field={rank,ends:clock()+600,friends,broken:false};
        note('spirits-begin',{rank,friends,targets,ends:field.ends});
        if(payload.p){applyHits(payload.p.hits);emitPulse(payload.p);}
      }
    }));
  }
