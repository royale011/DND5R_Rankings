  // R3 has two distinct chambers in this fixture. An object is at its
  // former holder's actual depth, never just anywhere in the cave.
  const floor=new Map(),spentInteraction=new Set(),prone=new Set();
  add('lose-object','utilize',{world:ctx=>{
    const {item,id}=ctx.attempt;
    need(held(id,item)&&pc(id).hp===0&&zone(id)===cave,'invalid drop');
    return {ok:true,effects:[{kind:'custody',entityId:item,at:cave,fromHolder:id,toHolder:null}]};
  }});
  add('pick-object','utilize',{world:ctx=>{
    const {item,id}=ctx.attempt;
    need(inTurn(id)&&able(id)&&floor.has(item)&&holder(item)===null&&hands(id)<2,'invalid recovery');
    return {ok:true,effects:[{kind:'custody',entityId:item,at:cave,fromHolder:null,toHolder:id}]};
  }});
  function custody(adapterId,id,item){
    session.schedule({adapterId,at:clock(),sourceRef:ref('utilize'),id,item});
    session.advanceTo(clock());
    need(holder(item)===(adapterId==='pick-object'?id:null),'lost custody event');
  }
  function loseHeldObjects(){
    if(!encounter||won||clock()>=horizon)return;
    for(const id of ids)if(pc(id).hp===0)prone.add(id);
    for(const item of items){
      const id=holder(item);
      if(!id||zone(id)!==cave||pc(id).hp!==0)continue;
      const place={owner:id,room:local.get(id),depth:vecna.depth(id)};
      custody('lose-object',id,item);
      floor.set(item,place);
      note('dropped-item',{id,item,...place});
    }
  }
  function collect(id,item){
    // A brief free interaction happens during movement or as part of
    // the ensuing action. No extra combat turn or action is created.
    if(!inTurn(id)||!able(id)||!floor.has(item)||hands(id)>=2||zone(id)!==cave)return false;
    const place=floor.get(item), room=local.get(id), own=place.owner===id;
    if(room!==place.room||room!=='center'||!see(id))return false;
    if(!own && !(item==='chime'&&vecna.read().asleep))return false;
    if(item==='rod'&&attuned!==id)return false;
    const tag=JSON.stringify([encounter.round,id]);
    if(spentInteraction.has(tag))return false;
    const before=vecna.depth(id), reach=5;
    const feet=Math.max(0,Math.abs(place.depth-before)-reach);
    const speed=pc(id).p.speed, stand=prone.has(id)?Math.floor(speed/2):0;
    if(stand+feet>speed||(!vecna.read().asleep&&feet>0))return false;
    const depth=before+Math.sign(place.depth-before)*feet;
    custody('pick-object',id,item);
    spentInteraction.add(tag);floor.delete(item);
    vecna.walk(id,depth,feet+stand);prone.delete(id);
    note('picked-item',{id,item,owner:place.owner,room,ground:place.depth,before,depth,stand,feet,speed,round:encounter.round});
    return true;
  }
