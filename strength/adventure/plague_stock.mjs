// Source effect side of the sole physical inventory. No duplicated holder,
// position, or remaining-content quantity is kept here.
import {bindSupplyInventory} from './casting_inventory.mjs';
const need=(x,m)=>{if(!x)throw Error(m);},copy=x=>structuredClone(x);
export const SUPPLY={ration:'Rations|XPHB',elixir:'Elixir of Health|XDMG',water:'Fresh Water|XPHB',
  food:'Create Food and Water:food|XPHB',berry:'Goodberry:berries|XPHB'};
const SPEC={
  [SUPPLY.ration]:{unit:'ounce',unitWeightLb:1/16,foodDays:1/16},
  [SUPPLY.elixir]:{unit:'dose',unitWeightLb:0.0625,medicalDoses:1},
  [SUPPLY.water]:{unit:'pint',unitWeightLb:1,waterPints:1},
  [SUPPLY.food]:{unit:'ounce',unitWeightLb:1/16,foodDays:1/16},
  // Berry mass is not printed. This fixture explicitly adopts 0.01 lb each;
  // the printed one-creature/day nourishment, not that mass, is what qualifies.
  [SUPPLY.berry]:{unit:'berry',unitWeightLb:0.01,foodDays:1}
};
const content=(uid,amount,sourceRef,extra={})=>({uid,amount,unit:SPEC[uid].unit,unitWeightLb:SPEC[uid].unitWeightLb,
  sourceRef,state:'fresh',infected:false,expiresAt:null,...extra});

export function initialSupplyItems(ids,ref,{foodPounds=120,medicineDoses=2}={}){
  need(Number.isSafeInteger(foodPounds)&&foodPounds>=0&&foodPounds%2===0&&foodPounds<=240&&
    Number.isSafeInteger(medicineDoses)&&medicineDoses>=0&&medicineDoses<=8,'invalid finite initial cargo');
  const result=[],unit=foodPounds/2;
  for(let i=0;i<ids.length;i++){
    const id=ids[i],n=Math.floor(unit/ids.length)+(i<unit%ids.length?1:0);
    need(n<=15,'the actual sack capacity is thirty pounds');
    result.push({id:'food:'+id,uid:'Backpack|XPHB',kind:'plain',holder:id,emptyWeightLb:5,capacityLb:30,
      sourceRef:ref('XPHB:Backpack'),contents:content(SUPPLY.ration,n*32,ref('XPHB:Rations')),cargo:'provisions'});
    result.push({id:'personal-food:'+id,uid:'Rations|XPHB',kind:'plain',holder:id,emptyWeightLb:0,
      sourceRef:ref('XPHB:Rations'),contents:content(SUPPLY.ration,64,ref('XPHB:Rations'))});
    for(let j=1;j<=2;j++)result.push({id:`water:${id}:${j}`,uid:'Waterskin|XPHB',kind:'plain',holder:id,
      emptyWeightLb:1,capacityPints:4,sourceRef:ref('XPHB:Waterskin'),
      contents:content(SUPPLY.water,4,ref('XPHB:Dehydration'))});
  }
  for(let i=0;i<medicineDoses;i++)result.push({id:'medicine:'+i,uid:SUPPLY.elixir,kind:'plain',holder:'Cleric',
    emptyWeightLb:0.4375,sourceRef:ref('XDMG:Elixir of Health'),contents:content(SUPPLY.elixir,1,ref('XDMG:Elixir of Health')),cargo:'medicine'});
  result.push({id:'base-food',uid:'Rations|XPHB',kind:'plain',zone:'base',emptyWeightLb:0,
    sourceRef:ref('XPHB:Rations'),contents:content(SUPPLY.ration,168*16,ref('XPHB:Rations'))});
  result.push({id:'base-water',uid:'Water Store|P2',kind:'plain',zone:'base',emptyWeightLb:0,immovable:true,
    sourceRef:'P2:finite-base-water-store',contents:content(SUPPLY.water,960,ref('XPHB:Dehydration'))});
  return result;
}

export function bindPlagueSupplies({inventory,initialIds=[],members,session,catalog,rules,clock,position,within,permit,queue}){
  const ref=k=>rules.rules[k].ref.sourceId;
  for(const r of Object.values(rules.rules))catalog.verifySource(r.ref);
  const authority=Object.freeze({}),proofs=new WeakMap(),done=new Set(),ids=new Set(initialIds),journal=[];
  let serial=0;
  const knownIds=()=>new Set([...ids,...members.flatMap(m=>inventory.forActor(m.id).read().onPerson.map(x=>x.id)),
    'base-food','base-water',...Array.from({length:8},(_,i)=>'medicine:'+i)]);
  const all=()=>[...knownIds()].map(id=>inventory.inspect(id)).filter(x=>x?.alive&&x.contents);
  const sources=[...new Set(Object.values(rules.rules).map(x=>x.ref.sourceId))];
  const bindings=new Map(members.map(m=>[m.id,bindSupplyInventory({inventory:inventory.forActor(m.id),actor:m.actor,session,
    definition:{authority,uids:Object.values(SUPPLY),sourceRefs:sources,authorize(proof,change,c){
      const p=proofs.get(proof);return !!p&&permit(p.ctx)&&p.actorId===c.actorId&&p.at===c.at&&
        JSON.stringify(change)===p.serialized&&!done.has(p.key);
    }}})]));
  function mutate(ctx,reason,updates,create=[]){
    need(permit(ctx)&&ctx.now===clock(),'supply effect is not the actual active source event');
    const actorId=bindings.has(ctx.actorId)?ctx.actorId:members[0].id;
    const change={actionId:ctx.actionId,reason,updates,create},key=ctx.actionId+':'+reason;
    need(!done.has(key),'source supply event replayed');
    const proof=Object.freeze({});proofs.set(proof,{ctx,actorId,at:clock(),serialized:JSON.stringify(change),key});
    try{
      const b=bindings.get(actorId),ticket=b.prepare(proof,change);
      need(ticket&&b.commit(ticket),'source supply content changed before atomic commitment');
      done.add(key);for(const x of create)ids.add(x.id);
      journal.push({at:clock(),actorId:ctx.actorId??null,actionId:ctx.actionId,reason,
        updates:updates.map(x=>({id:x.id,contents:copy(x.contents)})),created:create.map(x=>x.id)});
    }finally{proofs.delete(proof);}
  }
  function requireContent(itemId){const x=inventory.inspect(itemId);need(x?.alive&&SPEC[x.contents?.uid],'no actual supply contents');return x;}
  // Physical fitness for an attempt is distinct from certified safe delivery.
  const mealPortion=(x,at=clock(),reservation=null)=>x?.alive&&x.contents?.amount>0&&x.contents.state==='fresh'&&
    (x.contents.reservedBy??null)===reservation&&(x.contents.expiresAt===null||x.contents.expiresAt>at);
  function usable(x,at=clock()){return mealPortion(x,at)&&!x.contents.infected;}
  function mealDays(x){return mealPortion(x)?x.contents.amount*(SPEC[x.contents.uid]?.foodDays??0):0;}
  function mealAvailable({subject,foodId,foodUid,foodUnits,waterIds,reservation}){
    const food=inventory.inspect(foodId),waters=waterIds.map(id=>inventory.inspect(id));
    const reachable=x=>mealPortion(x,clock(),reservation)&&within(subject,x.id,5);
    return reachable(food)&&food.contents.uid===foodUid&&food.contents.amount>=foodUnits&&
      waters.every(x=>reachable(x)&&x.contents.uid===SUPPLY.water)&&waters.reduce((n,x)=>n+x.contents.amount,0)>=8;
  }
  function consume(ctx,itemId,amount,reason){
    const x=requireContent(itemId),c=x.contents;need(Number.isSafeInteger(amount)&&amount>0&&c.amount>=amount,'insufficient actual contents');
    mutate(ctx,reason,[{id:itemId,contents:{...c,amount:c.amount-amount}}]);
    return {uid:c.uid,amount,infected:c.infected,foodDays:(SPEC[c.uid].foodDays??0)*amount,waterPints:(SPEC[c.uid].waterPints??0)*amount};
  }
  return Object.freeze({
    all,inspect:id=>inventory.inspect(id),history:()=>copy(journal),usable,mealDays,mealPortion,
    registerInitial(){for(const x of all())ids.add(x.id);},
    weightFor(id){return all().filter(x=>x.holder===id).reduce((n,x)=>n+(x.emptyWeightLb??0)+x.contents.amount*x.contents.unitWeightLb,0);},
    nutrition(x,at=clock()){return usable(x,at)?x.contents.amount*(SPEC[x.contents.uid]?.foodDays??0):0;},
    medicine(x,at=clock()){return usable(x,at)?x.contents.amount*(SPEC[x.contents.uid]?.medicalDoses??0):0;},
    consume,
    reserveMeal(ctx,subject,foodId,waterIds){
      const values=[requireContent(foodId),...waterIds.map(requireContent)];
      need(new Set(values.map(x=>x.id)).size===values.length&&values.every(x=>mealPortion(x)&&within(subject,x.id,5)),
        'actual unreserved meal supplies must be within reach');
      const foodUnits=Math.ceil(1/(SPEC[values[0].contents.uid].foodDays??0));
      need(Number.isSafeInteger(foodUnits)&&values[0].contents.amount>=foodUnits&&values.slice(1).every(x=>x.contents.uid===SUPPLY.water)&&
        values.slice(1).reduce((n,x)=>n+x.contents.amount,0)>=8,'insufficient actual meal or water');
      mutate(ctx,'meal-reserved',values.map(x=>({id:x.id,contents:{...x.contents,reservedBy:ctx.actionId}})));
      return {subject,foodId,foodUid:values[0].contents.uid,waterIds:waterIds.slice(),foodUnits,reservation:ctx.actionId,startedAt:clock()};
    },
    mealAvailable,
    meal(ctx,receipt){
      need(mealAvailable(receipt),'actual uninterrupted meal supplies changed');
      const {foodId,waterIds,foodUnits}=receipt,food=requireContent(foodId),waters=waterIds.map(requireContent);
      let remaining=8;const updates=[{id:food.id,contents:{...food.contents,amount:food.contents.amount-foodUnits,reservedBy:null}}];
      for(const x of waters){const n=Math.min(remaining,x.contents.amount);remaining-=n;
        updates.push({id:x.id,contents:{...x.contents,amount:x.contents.amount-n,reservedBy:null}});}
      mutate(ctx,'meal',updates);
      return {foodDays:SPEC[food.contents.uid].foodDays*foodUnits,waterPints:8,infectedFood:food.contents.infected?food.id:null};
    },
    fill(ctx,itemId){
      const x=requireContent(itemId),base=requireContent('base-water'),missing=x.capacityPints-x.contents.amount;
      need(x.holder===ctx.actorId&&position(ctx.actorId).zone==='base'&&within(ctx.actorId,'base-water',5)&&
        x.contents.uid===SUPPLY.water&&Number.isSafeInteger(missing)&&missing>0&&base.contents.amount>=missing,'no actual refill at the finite base water');
      mutate(ctx,'refill:'+itemId,[{id:itemId,contents:{...x.contents,amount:x.capacityPints}},
        {id:base.id,contents:{...base.contents,amount:base.contents.amount-missing}}]);
    },
    contaminate(ctx,itemIds,dice){
      const updates=[];
      for(const id of itemIds){const x=requireContent(id),c=x.contents;
        if(!SPEC[c.uid].foodDays||c.amount===0||c.state!=='fresh'||c.infected)continue;
        const faces=[dice.die(12),dice.die(12)],decayAt=clock()+(faces[0]+faces[1])*3600;
        updates.push({id,contents:{...c,infected:true,decayAt}});queue({at:decayAt,kind:'food-decay',itemId:id,expected:decayAt});
      }
      if(updates.length)mutate(ctx,'food-exposure',updates);
    },
    decay(ctx,itemId,expected){
      const x=inventory.inspect(itemId),c=x?.contents;
      if(!c?.infected||c.decayAt!==expected||clock()!==expected||c.state!=='fresh')return false;
      mutate(ctx,'food-decay:'+itemId,[{id:itemId,contents:{...c,state:'fungal-mass'}}]);return true;
    },
    purify(ctx,center){
      const updates=[],unresolved=[];
      for(const x of all()){
        const c=x.contents;
        // CM's already transformed fungal mass isn't restored. Nor does a
        // clean bundle acquire a certificate or immunity from a later exposure.
        if(!c.amount||!c.infected||c.state!=='fresh'||![SUPPLY.ration,SUPPLY.water,SUPPLY.food].includes(c.uid))continue;
        const p=position(x.id);
        // P2 upper bound for these portable packages only. Do not infer the
        // dimensions of a bulk store/created pile from its inventory anchor.
        const compact=x.uid==='Backpack|XPHB'||x.uid==='Waterskin|XPHB'||x.id.startsWith('personal-food:');
        if(!p.known||!compact){unresolved.push({id:x.id,reason:'unbound contents geometry'});continue;}
        const d=Math.hypot(p.point[0]-center[0],p.point[1]-center[1]);
        if(d-0.5>5)continue;
        if(d+0.5>5){unresolved.push({id:x.id,reason:'partial bundle coverage'});continue;}
        if(c.uid===SUPPLY.food){unresolved.push({id:x.id,reason:'classification of created food'});continue;}
        updates.push({id:x.id,contents:{...c,infected:false,decayAt:null,purifiedAt:clock()}});
      }
      if(updates.length)mutate(ctx,'purify-food',updates);
      return {items:updates.map(x=>x.id),unresolved};
    },
    createFood(ctx,spell,zone){
      need(['Create Food and Water','Goodberry'].includes(spell),'unbound food factory');
      const berry=spell==='Goodberry',uid=berry?SUPPLY.berry:SUPPLY.food,sourceRef=ref('XPHB:'+spell),n=++serial;
      const food={id:`supply:${ctx.actorId}:${n}:food`,kind:'plain',uid:berry?'Created Berries|XPHB':'Created Food|XPHB',
        quantity:1,hands:1,held:berry,holder:berry?ctx.actorId:null,zone:berry?null:zone,emptyWeightLb:0,sourceRef,
        contents:content(uid,berry?10:45*16,sourceRef,{expiresAt:clock()+86400,createdAt:clock(),creator:ctx.actorId})};
      const create=[food];
      if(!berry)create.push({id:`supply:${ctx.actorId}:${n}:water`,kind:'plain',uid:'Created Water|XPHB',quantity:1,hands:1,held:false,
        holder:null,zone,emptyWeightLb:0,looseLiquid:true,sourceRef,contents:content(SUPPLY.water,30*8,sourceRef)});
      mutate(ctx,'created-food',[],create);queue({at:clock()+86400,kind:'food-expiry',itemId:food.id,expected:clock()+86400});
      return create.map(x=>x.id);
    },
    expire(ctx,itemId,expected){
      const x=inventory.inspect(itemId),c=x?.contents;
      if(!c||c.expiresAt!==expected||clock()!==expected||c.state!=='fresh')return false;
      mutate(ctx,'food-expiry:'+itemId,[{id:itemId,contents:{...c,state:c.uid===SUPPLY.berry?'vanished':'spoiled',
        amount:c.uid===SUPPLY.berry?0:c.amount}}]);return true;
    },
    // Contents are inspected by the private adjudicator, but the ordinary
    // player view never receives hidden infection/2d12 decay timestamps.
    publicItem(x,observer){const c=x.contents,s=SPEC[c.uid];return {id:x.id,uid:x.uid,contentsUid:c.uid,amount:c.amount,unit:c.unit,
      holder:x.holder,zone:x.zone,held:x.held,visibleState:['spoiled','fungal-mass','vanished'].includes(c.state)?c.state:'apparently-fresh',
      knownExpiry:c.creator===observer?c.expiresAt:null,weightLb:(x.emptyWeightLb??0)+c.amount*s.unitWeightLb};}
  });
}
