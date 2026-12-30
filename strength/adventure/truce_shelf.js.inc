  // The library contents are hidden from the route chooser. Walk to each
  // closed door, open it, and commit an entire hour without a free rest.
  const openedShelves=new Set(),readShelves=new Set();
  const niches=['west-alcove','east-alcove'];
  function factsOf(id){
    const a=body(id);
    return [id,a.hp,[...a.slots],a.hd??null,a.exhaust];
  }
  const fitToStudy=id=>able(id)&&area(id)==='32'&&
      !full.view(id).enemies.some(v=>!v.down)&&
      pcIds.every(i=>body(i).hp>0&&able(i))&&
      full.view(id).undisturbed;
  ordinary('check-quarter',ref('Ordinary Doors'),o=>o.actorId==='wizard'&&at(o.actorId)==='post32'&&
    proposal.books&&channel(o.actorId,'main')&&handFree(o.actorId)?niches.filter(g=>!openedShelves.has(g)).map(room=>({room})):[],
    ()=>yes(),ctx=>{
      const room=ctx.attempt.room;
      openedShelves.add(room);
      observe(ctx,ctx.actorId,[{subject:room,sense:'sight',predicate:'library',value:true}]);
      notes('shelf-found',{room,actor:ctx.actorId});
    });
  const studies=new Map();
  adapters.push(mutation('consult-books',ref('area32'),{
    propose:o=>proposal.books&&o.actorId==='wizard'&&openedShelves.has(at(o.actorId))&&
      !readShelves.has(at(o.actorId))&&fitToStudy(o.actorId)&&clock()+3600<horizon?
      [{room:at(o.actorId)}]:[],
    precheck(o,d){
      need(this.propose(o).some(t=>t.room===d.room),'no accessible shelves');
      return {channel:'exclusive',duration:3600,occupancy:3600,payment:null,onInterrupt:true};
    },
    begin:()=>yes(),
    interrupt:()=>absent('research interrupted'),
    resolve(ctx){
      const {room}=ctx.attempt;
      if(at(ctx.actorId)!==room||!fitToStudy(ctx.actorId)||readShelves.has(room))return absent('unsafe study');
      return yes();
    },
    apply(ctx){
      const id=ctx.actorId,room=ctx.attempt.room;
      if(ctx.phase==='begin'){
        studies.set(ctx.actionId,{at:clock(),before:pcIds.map(factsOf)});return;
      }
      if(ctx.phase!=='resolve')return;
      const paid=studies.get(ctx.actionId);
      need(clock()-paid.at===3600,'missing study interval');
      studies.delete(ctx.actionId);
      const useful=proposal.books===room;
      const start=readShelves.size*2;
      const given=useful?['vault3','vault4']:['temple'+(start+1),'temple'+(start+2)];
      need(loreRevealed.has('vault1')&&loreRevealed.has('vault2'),'skipped earlier clues');
      observe(ctx,id,given.map(k=>({sense:'sight',...(useful?loreFacts[k]:{subject:'temples',predicate:'lore',value:k})})),ref('area32'));
      for(const k of given)loreRevealed.add(k);
      readShelves.add(room);
      notes('examined-shelf',{actor:id,room,start:paid.at,before:paid.before,after:pcIds.map(factsOf),given});
    }
  }));
