  const stoneRef='5etools-src/data/adventure/adventure-tftyp-dit.json#/adventureData/0/data/1/entries/9/entries/5/entries/1/entries/5';
  const guidanceRef='5etools-src/data/spells/spells-xphb.json#/spell/171';
  const table=id=>at(id)==='area31'&&able(id);
  let procedure=null,sequence=0;
  const access=id=>bound&&table(id)&&table(funeral)&&table(rescuer)&&onPerson('ritual-note',rescuer);
  adapters.push(mutation('perform-restoration',stoneRef,{
    propose(o){
      const a=o.actorId;
      return [rescuer,funeral].includes(a)&&access(a)&&!procedure&&body(a).slots[2]>0&&
         !body(a).con&&clock()+1200<horizon?[{target:funeral,rank:3}]:[];
    },
    precheck(o,d){
      need(this.propose(o).length&&d.target===funeral&&d.rank===3,'invalid table');
      return {channel:'exclusive',duration:1200,occupancy:1200,payment:null,onInterrupt:true};
    },
    begin(){return {ok:true,apply:true};},
    interrupt(){return {ok:true};},
    resolve(ctx){
      const m=procedure;
      need(m&&m.actor===ctx.actorId&&access(m.actor)&&clock()===m.ends,'incomplete table');
      const boost=m.guide&&table(funeral)&&body(funeral).con==='Guidance'&&clock()<m.guide.at+60;
      const support=m.help&&table(m.help.id)&&session.lastOwnTurn(m.help.id)?.id===m.help.turn;
      const marker=proposal.test[m.n-1];
      // Representatives only. The probability of the branch is calculated
      // over all d20 and d4 faces by a separate enumerator, never from this face.
      need(typeof marker==='boolean'&&!!boost===(m.actor===rescuer)&&support,'wrong conditional support');
      const faces=marker?[15,15]:[1,1],d4=boost?1:0;
      const mod=body(m.actor).p.mod.Arcana;
      const success=Math.max(...faces)+d4+mod>=15;
      need(success===marker,'unearned pass');
      return yes([],{success,faces,d4,mod});
    },
    apply(ctx,{payload}){
      if(ctx.phase==='begin'){
        const a=body(ctx.actorId);
        const before=a.slots.slice();
        need(before[2]>0&&!procedure,'slot unavailable');
        a.slots[2]--;a.spent++;
        sequence++;
        procedure={actor:ctx.actorId,n:sequence,begin:clock(),ends:clock()+1200,before,after:a.slots.slice(),guide:null,help:null};
        notes('table-start',{...procedure});return;
      }
      const t=procedure;
      if(t.guide)body(funeral).con='';
      if(ctx.phase==='resolve'&&payload.success){bound=false;body(funeral).hd=0;}
      notes('table-end',{...t,...payload,bound,hd:body(funeral).hd,hp:body(funeral).hp});
      procedure=null;
    }
  }));
  const canAid=id=>procedure&&id!==procedure.actor&&access(id)&&current(id)&&channel(id,'main');
  ordinary('assist-at-table',ref('Help'),o=>canAid(o.actorId)&&
     body(o.actorId).p.trained.has('Arcana')&&!procedure.help?[{target:procedure.actor}]:[],
     ()=>yes(),ctx=>{
       procedure.help={id:ctx.actorId,turn:current(ctx.actorId).id,at:clock()};
       notes('table-assist',{actor:ctx.actorId,target:procedure.actor});
     });
  adapters.push(mutation('guide-at-table',guidanceRef,{
    propose(o){
      if(o.actorId!==funeral||!canAid(funeral)||procedure.guide||body(funeral).con)return [];
      const m=member(funeral);
      return m.sourceInventory.filter(g=>g.resource==='Guidance'&&g.grantId).flatMap(g=>
        m.io.enumerate({actorId:funeral,claim:{spell:'Guidance',grantId:g.grantId}},m.io.snapshot())
          .filter(x=>x.cost.duration===6&&x.cost.channel==='main'&&x.cost.route==='cantrip')
          .map(x=>({target:procedure.actor,grantId:g.grantId,skill:'Arcana'})));
    },
    precheck(o,d){
      need(this.propose(o).some(x=>x.grantId===d.grantId&&x.target===d.target&&x.skill===d.skill),'no contact');
      return {channel:'main',duration:0,occupancy:0,payment:{timing:'start',claim:{spell:'Guidance',grantId:d.grantId,rank:0,route:'cantrip'}}};
    },
    resolve(ctx){need(ctx.paid&&body(funeral).con==='Guidance','spell unpaid');return yes();},
    apply(ctx){procedure.guide={id:funeral,at:clock()};notes('table-guide',{actor:funeral,target:procedure.actor});}
  }));
  function beginTable(id){
    need(!turnLease&&!current(id)&&!procedure,'unready actor');
    const d=session.view(id).attempts.find(x=>x.adapterId==='perform-restoration');
    need(d,'no ritual available');
    const [quote]=session.quotes(id,d);
    need(quote,'no twenty-minute window');
    session.start(quote);advance(clock()+1194);
  }
  function finishTable(){
    need(procedure&&procedure.ends>=clock(),'no table in progress');
    advance(procedure.ends);
    return {bound,attempts:sequence};
  }
