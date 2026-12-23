  const notedDoors=new Map(),consulted=new Set(),spent=new Map();
  function holdings(){
    return pcIds.map(id=>{const a=body(id);return [id,a.hp,[...a.slots],a.hd??null,a.exhaust];});
  }
  const findBook=id=>actualFacts(id).some(f=>f.subject==='court'&&f.predicate==='doors-seen');
  function findQuarters(id){
    if(!pcIds.includes(id)||!able(id)||findBook(id)||area(id)!=='32'||at(id)!=='area32')return;
    // Observation of the shut doors comes from the printed room description.
    // No GM labels or unsupported location are handed out.
    emit({event:'court-sight',actor:id});
  }
  const hereDoor=id=>at(id).startsWith('survey-d')?at(id).slice(7):null;
  const witness=id=>able(id)&&area(id)==='32'&&handFree(id)&&findBook(id);
  ordinary('open-quarter',ref('Normal Doors'),o=>{
    const id=o.actorId,door=hereDoor(id);
    return door&&witness(id)&&!notedDoors.has(door)&&channel(id,'main')?[{door}]:[];
  },()=>yes(),ctx=>{
    const id=ctx.actorId,k=ctx.attempt.door;
    need(k===hereDoor(id),'not present');
    const type=ward.key[Number(k.slice(1))];
    const kind=type==='D'?'library':type==='A'?'desk':'quarters';
    notedDoors.set(k,kind);
    observe(ctx,id,[{sense:'sight',subject:k,predicate:'inside-room',value:kind}],ref('area32'));
    notes('checked-room',{actor:id,door:k,kindSeen:kind,point:at(id)});
  });
  ordinary('check-desk',ref('area32'),o=>{
    const id=o.actorId,door=hereDoor(id);
    return witness(id)&&notedDoors.get(door)==='desk'&&!consulted.has(door)&&channel(id,'main')?[{door}]:[];
  },()=>yes(),ctx=>{
    const id=ctx.actorId,k=ctx.attempt.door;
    consulted.add(k);
    observe(ctx,id,[{sense:'sight',subject:'sector',predicate:'lore',value:'necromancy can restore life'}],ref('area32'));
    notes('desk-lore',{actor:id,door:k});
  });
  const roomOf=id=>at(id).startsWith('shelf-')?at(id).slice(6):null;
  const quiet=id=>able(id)&&roomOf(id)&&!full.view(id).enemies.some(g=>!g.down)&&
    pcIds.every(i=>able(i))&&full.view(id).undisturbed;
  adapters.push(mutation('read-quarter',ref('area32'),{
    propose(o){
      const id=o.actorId,door=roomOf(id);
      return door&&notedDoors.get(door)==='library'&&!consulted.has(door)&&quiet(id)&&clock()+3600<horizon?[{door}]:[];
    },
    precheck(o,d){
      need(this.propose(o).some(s=>s.door===d.door),'not on site');
      return {channel:'exclusive',duration:3600,occupancy:3600,payment:null,onInterrupt:true};
    },
    begin:()=>yes(), interrupt:()=>yes(),
    resolve(ctx){
      if(!quiet(ctx.actorId)||roomOf(ctx.actorId)!==ctx.attempt.door)return absent('unsafe at completion');
      return yes();
    },
    apply(ctx){
      const id=ctx.actorId,k=ctx.attempt.door;
      if(ctx.phase==='begin'){
        spent.set(id,{at:clock(),before:holdings(),action:ctx.actionId});
        notes('reading-start',{actor:id,door:k,action:ctx.actionId});return;
      }
      const start=spent.get(id);spent.delete(id);
      if(ctx.phase!=='resolve'){
        notes('reading-broken',{actor:id,door:k,start:start.at,action:ctx.actionId});return;
      }
      need(start&&start.action===ctx.actionId&&start.at+3600===clock(),'incomplete hour');
      const valuable=proposal.source===k;
      const n=2*[...consulted].filter(door=>notedDoors.get(door)==='library').length;
      const given=valuable?['vault3','vault4']:['temple'+(n+1),'temple'+(n+2)];
      need(loreRevealed.has('vault1')&&loreRevealed.has('vault2'),'missing conversation');
      observe(ctx,id,given.map(g=>({sense:'sight',...(valuable?loreFacts[g]:{subject:'temples',predicate:'lore',value:g})})),ref('area32'));
      consulted.add(k);for(const value of given)loreRevealed.add(value);
      notes('reading-complete',{actor:id,door:k,start:start.at,before:start.before,after:holdings(),given,action:ctx.actionId});
    }
  }));
