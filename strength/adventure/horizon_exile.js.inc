  // Local control, never a route past a gate. The commissioned task does not
  // credit removing this giant, temporarily or otherwise.
  const refuge='temporary-demiplane',subject='troll35',minder='cleric',banishName='Banishment';
  const banishRef='XPHB:5etools-src/data/spells/spells-xphb.json#/spell/26';
  loc(refuge,'off-map','temporary',[0,0,0]);
  let sent=null,attempted=false;
  function banishOffer(o){
    const id=o.actorId;
    if(id!==minder||!opt.exile||attempted||!ready(id)||body(id).con||!able(subject)||
       area(id)!=='35'||!visible(id,subject)||meter(id,at(subject))>30)return [];
    const m=member(id),spell=banishName,route='slot';
    return m.sourceInventory.filter(g=>g.resource===spell&&g.grantId).flatMap(({grantId})=>
      m.io.enumerate({actorId:id,claim:{spell,grantId,route}},m.io.snapshot())
       .filter(q=>q.cost.channel==='main'&&q.cost.duration===6&&q.cost.rank===4&&q.cost.route===route)
       .map(()=>({spell,grantId,route,target:subject,rank:4})));
  }
  function installExile(adapters,mutation,yes){
    adapters.push(mutation('cast-banishment',banishRef,{
      propose:banishOffer,
      precheck(o,d){
        if(!banishOffer(o).some(x=>Object.entries(x).every(([k,z])=>d[k]===z)))throw Error('no legal banishment');
        const {spell,grantId,route,rank}=d;
        return {channel:'main',duration:0,occupancy:0,payment:{timing:'start',claim:{spell,grantId,route,rank}}};
      },
      resolve(ctx){
        const id=ctx.actorId,a=body(id);
        if(!ctx.paid||a.con!==banishName||!visible(id,subject)||attempted)throw Error('unpaid Banishment');
        const start=at(subject),distance=meter(id,start);
        const sealed=opt.exile==='blocked',check=sealed?null:save(subject,'cha',a.p.dc);
        const away=!sealed&&!check.passed;
        return yes(away?[w.transport([subject],start,refuge)]:[],{
          id,start,source:at(id),a:coords(id),b:coords(subject),distance,check,sealed,away,
          hp:body(subject).hp,until:clock()+60,by:id,dc:a.p.dc
        },check?[check]:[]);
      },
      apply(ctx,{payload}){
        attempted=true;
        note('exile-attempt',payload);
        if(!payload.away){body(minder).con='';return;}
        sent=payload;
        const t=body(subject);t.incapacitated=true;t.rev++;
        enqueue(clock()+6);
      }
    }));
    adapters.push(mutation('giant-return',banishRef,{
      world(){
        if(!sent||at(subject)!==refuge)throw Error('missing giant');
        const why=body(minder).con!==banishName?'broken':'duration';
        if(why==='duration'&&clock()<sent.until)throw Error('early return');
        return yes([w.transport([subject],refuge,sent.start)],{why,point:sent.start,hp:body(subject).hp,until:sent.until});
      },
      apply(ctx,{payload}){
        if(body(minder).con===banishName)body(minder).con='';
        const t=body(subject);t.incapacitated=false;t.rev++;
        sent=null;note('exile-return',payload);
      }
    }));
  }
  function exileFocus(a,amount,striker){
    if(!sent||a!==body(minder)||a.con!==banishName)throw Error('not concentrating');
    const checks=[],stream=lane('holding-banishment',minder,striker??'environment');
    a.hit(amount,{test(dc,mod){
       const die=stream.die(20);
       checks.push({dc,mod,die});return die+mod>=dc;
    }});
    if(checks.length!==1)throw Error('unverified banishment');
    note('exile-check',{striker,checks,amount,held:a.con===banishName,hp:a.hp});
  }
  function endExile(){
    if(!sent||body(minder).con===banishName&&clock()<sent.until)return;
    const s=session();
    s.schedule({at:clock(),adapterId:'giant-return',sourceRef:banishRef});
    s.advanceTo(clock());
  }
  function tickExile(){
    if(!sent)return;
    if(at(subject)!==refuge)throw Error('absent target on map');
    // Regeneration is not an action. No enemy access to the isolated giant.
    if(clock()>sent.until-60)world('troll',subject,'Troll');
    endExile();
    if(sent)enqueue(clock()+6);
  }
