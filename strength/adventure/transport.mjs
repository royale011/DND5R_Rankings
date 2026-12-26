// Source-defined movement actions. The world owns geography and consent; the
// real Actor IO owns acquisition, preparation, components and every payment.
function requireThat(ok,message){if(!ok)throw new Error(message);}
function verdict(value,label){
  requireThat(value&&typeof value.ok==='boolean'&&typeof value.sourceRef==='string',`missing ${label} adjudication`);
  return value;
}

/** XPHB Plane Shift: caster plus at most eight willing creatures, linking hands;
 * actual different plane, qualified destination and its material fork. Each
 * declaration is ONE cast. Nothing schedules a return or caps the number of
 * later casts; the current position, time and remaining resources decide those.
 *
 * casting.plan(observation,declaration) supplies an authorized channel/duration/
 * payment claim. world.publicOffers sees only the observation. Hidden callbacks
 * linked/willing/destination run after payment at the authority side. Destination
 * must resolve a known circle or a source-qualified DM placement for general
 * directions; it must not pretend that Plane Shift always lands at exact doors.
 */
export function planeShiftAdapter({sourceRef,edition,testRefs,casting,world}){
  requireThat(sourceRef?.name==='Plane Shift'&&sourceRef.level===7&&typeof sourceRef.sourceId==='string',
    'Plane Shift requires the verified source descriptor');
  for(const [object,methods] of [[casting,['plan']],[world,['publicOffers','knownDestination','linked','willing','destination','plane']]])
    for(const method of methods)requireThat(typeof object?.[method]==='function',`unsupported transport callback: ${method}`);
  const id='spell:Plane Shift';
  function members(actorId,declaration){
    requireThat(Array.isArray(declaration.passengers)&&declaration.passengers.length<=8&&
      declaration.passengers.every(x=>typeof x==='string'&&x!==actorId)&&
      new Set(declaration.passengers).size===declaration.passengers.length,'invalid Plane Shift passengers');
    return [actorId,...declaration.passengers];
  }
  return {id,sourceRef:sourceRef.sourceId,edition,testRefs,
    propose:observation=>world.publicOffers(observation),
    precheck(observation,declaration){
      members(observation.actorId,declaration);
      requireThat(world.knownDestination(observation,declaration.destination)===true,'destination not known by caster');
      return casting.plan(observation,{...declaration,spell:'Plane Shift',sourceRef});
    },begin:()=>({ok:true}),
    resolve(ctx){
      const ids=members(ctx.actorId,ctx.attempt),rows=new Map(ctx.positions.map(p=>[p.id,p]));
      const from=rows.get(ctx.actorId)?.at;
      requireThat(from&&ids.every(id=>rows.has(id)&&['actor','passenger'].includes(rows.get(id).kind)),
        'transport resolver lacks actual creature identities');
      if(ids.some(id=>rows.get(id).holder!==null||rows.get(id).at!==from))return {ok:false,reason:'travellers not together'};
      const linked=verdict(world.linked(ctx,ids),'linked hands');
      if(!linked.ok)return {ok:false,reason:'cannot link hands'};
      for(const id of ids)if(!verdict(world.willing(ctx,id),'willing traveller').ok)return {ok:false,reason:'unwilling traveller'};
      const landing=verdict(world.destination(ctx,ctx.attempt.destination),'Plane Shift destination');
      if(!landing.ok)return {ok:false,reason:'destination route unavailable'};
      requireThat(typeof landing.zone==='string'&&world.plane(from)!==undefined&&world.plane(landing.zone)!==undefined,
        'destination plane is not modeled');
      if(world.plane(from)===world.plane(landing.zone))return {ok:false,reason:'Plane Shift cannot move within the same plane'};
      const roots=new Set(ids),loads=[];
      for(const row of rows.values()){
        let root=row;const seen=new Set();
        while(root.holder!==null){requireThat(!seen.has(root.id),'custody cycle');seen.add(root.id);root=rows.get(root.holder);requireThat(root,'missing holder');}
        if(roots.has(root.id))loads.push({id:row.id,units:row.kind==='item'?0:1});
      }
      return {ok:true,information:[],effects:[{kind:'transfer',mode:'teleport',from,to:landing.zone,
        ids,capacity:9,loads}]};
    }};
}

// Actual delivered identities, not attempted capacity or repeat arrivals. A
// reception check may reject an unsuitable landing even after transport worked.
export function reception({expected,positions,receives}){
  requireThat(Array.isArray(expected)&&new Set(expected).size===expected.length&&typeof receives==='function',
    'reception requires unique requested identities and the real receiving condition');
  const rows=new Map(positions.map(p=>[p.id,p]));
  const delivered=expected.filter(id=>{requireThat(rows.has(id),'missing evacuee');return receives(rows.get(id))===true;});
  return {delivered,total:expected.length,value:expected.length?delivered.length/expected.length:null,unit:'distinct-delivered-creatures'};
}
