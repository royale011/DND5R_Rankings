// Slot keys are opaque, including when two people share a class.
const registry=JSON.parse(read('adventure/rotation.json'));
export const ids=Object.freeze(['seat0','seat1','seat2','seat3']);
function membersFor(picks,entities,hands,loose,sess,getRegistry){
  need(picks.length===4 && picks.every(p=>Object.hasOwn(registry.sheets,p)),'unregistered pick');
  const kits=picks.map(k=>registry.sheets[k]);
  const own=id=>ids.indexOf(id),issued=[];
  function issue(n,key) {
    const id=ids[n]+'-'+key;
    entities.push({id,kind:'item',holder:ids[n]});issued.push(id);
    return id;
  }
  const rows=kits.map((kit,n)=>{
    const id=ids[n],b=kit.bow,short=kit.side;
    const ranged=b&&issue(n,b);
    const blade=short&&issue(n,short);
    if(ranged)hands.get(id).add(ranged);
    const heldItems=Number(!!ranged)+Number(!!blade);
    return {kit,ranged,blade,heldItems,
      armor:kit.armor?issue(n,'armor'):null,shield:kit.shield?issue(n,'shield'):null,
      ammo:b?issue(n,'ammo'):null,arrows:b?20:0,
      book:kit.cls==='Wizard'?issue(n,'book'):null,
      focus:kit.focus?issue(n,'focus'):null};
  });
  function position(item){
    if(!item)return null;
    return sess()?.position(item)??entities.find(p=>p.id===item);
  }
  const owns=(id,item)=>!!item&&position(item).holder===id;
  const free=id=>2-(getRegistry()?.handsUsed(id)??0)-hands.get(id).size-Number(owns(id,rows[own(id)].shield));
  const available=(id,key,x,z)=>owns(id,key)||(key&&position(key).holder===null&&position(key).at===z&&loose.get(key)?.zone===z&&Math.abs(loose.get(key).point-x)<=5);
  function burden(id){
    const r=rows[own(id)],k=r.kit;
    return k.weight-(r.ranged&&!owns(id,r.ranged)?k.bowWeight:0)-(r.blade&&!owns(id,r.blade)?k.sideWeight:0)
      -(r.ammo?(20-r.arrows)*5:0);
  }
  const gear={
    free,weight:id=>burden(id)/100,
    drop(id,x,z){
      const dropped=[...hands.get(id)],effects=dropped.map(entityId=>({kind:'custody',entityId,fromHolder:id,toHolder:null,at:z}));
      return {effects,detail:{action:'drop-held',id,items:dropped,point:x,zone:z,sourceRef:ref('Unconscious')},
        apply(){for(const key of dropped){hands.get(id).delete(key);loose.set(key,{point:x,zone:z});}}};
    },
    weapons(id,x,z){
      const {kit,ranged,blade,ammo,arrows}=rows[own(id)],v=[];
      if(available(id,ranged,x,z)&&arrows>0&&owns(id,ammo)&&free(id)+hands.get(id).size>=2)v.push(kit.bow);
      if(available(id,blade,x,z)&&free(id)+hands.get(id).size>=1)v.push(kit.side);
      return v;
    },
    equip(id,name,x,z,interaction){
      const r=rows[own(id)],item=name===r.kit.bow?r.ranged:r.blade;
      if(!this.weapons(id,x,z).includes(name)||!item)return null;
      const swap=[...hands.get(id)].filter(k=>k!==item);
      if(swap.length&&!interaction)return null;
      const effects=owns(id,item)?[]:[{kind:'custody',entityId:item,fromHolder:null,toHolder:id,at:z}];
      return {effects,interaction:swap.length>0,detail:{action:'equip-weapon',id,name,point:x,zone:z,sourceRef:ref('Attack')},
        apply(){hands.get(id).clear();hands.get(id).add(item);loose.delete(item);}};
    },
    arrow(id){const r=rows[own(id)];if(!r.arrows||!owns(id,r.ammo)||!hands.get(id).has(r.ranged))return false;r.arrows--;return true;},
    kits,rows
  };
  const members=picks.map((pick,i)=>{
    const id=ids[i],r=rows[i];
    const inventory={
      read(){
        const inv={canSpeak:true,freeHand:free(id)>0,freeHands:free(id),wearingArmor:owns(id,r.armor),
          usingShield:owns(id,r.shield),componentPouch:false,held:[...hands.get(id)],
          carried:issued.filter(name=>owns(id,name)),arrows:r.arrows,
          ammunitionStorage:r.ammo?{item:'Arrows',container:'Quiver',count:r.arrows}:null};
        return {revision:JSON.stringify(inv),...inv};
      },
      readableBook:()=>owns(id,r.book),armorHistory:()=>({actorId:id,donCount:0}),
      allows:(n,c)=>free(id)>0&&(!c.materials.length||c.materials.every(m=>m.focusOrPouchAllowed&&!m.consumed&&!m.minCp&&owns(id,r.focus)))};
    return {id,pick,zone:'outside',inventory,lastLongRestFinished:0};
  });
  return {members,gear,burden:()=>rows.map((r,i)=>[ids[i],burden(ids[i]),free(ids[i]),r.arrows])};
}
