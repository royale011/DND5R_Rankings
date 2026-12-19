// Rescue shares the Mountain Door native turn and the same four Actors. The
// map below stores a grip, not health, an Actor copy, or a second clock.
export function bindReturn(c) {
  const {ids,pc,lane,day,gear,returnFixture,binding,ref,need,able,health,
    point,pcPoint,pcHeight,pcOverlaps,portal,zone,distance,door,rows,reached,departed,
    record,spendMain,medicine,cast,heal,guardAction,missing,now}=c;
  const loadProfiles={expedition:[145,150,140,125],light:[95,100,95,90],heavy:[235,240,235,230]};
  need(Object.hasOwn(loadProfiles,returnFixture),'unknown Mountain Door body/load fixture');
  const mass=loadProfiles[returnFixture];
  const grips=new Map(); // carrier index -> patient index (no nested loads)
  const carrier=j=>[...grips].find(([,patient])=>patient===j)?.[0];
  const hasLoad=i=>grips.has(i);
  const passengers=i=>hasLoad(i)?[grips.get(i)]:[];
  const followers=id=>passengers(ids.indexOf(id)).map(i=>ids[i]);
  const total=(i,j)=>mass[j]+gear.weight(ids[j])+gear.weight(ids[i]);
  const strength=i=>binding.qualified[binding.picks[i]].strength;
  function mode(i,j) {
    if(i===j||hasLoad(i)||hasLoad(j)||carrier(i)!==undefined||carrier(j)!==undefined||gear.free(ids[i])<2)return null;
    const lb=total(i,j);
    return lb<=15*strength(i)?'carry':lb<=30*strength(i)?'drag':null;
  }
  const speed=i=>!able(day.party[i])||carrier(i)!==undefined?0:Math.min(day.party[i].p.speed,
    hasLoad(i)&&total(i,grips.get(i))>15*strength(i)?5:Infinity);
  const moveRate=i=>day.party[i].prone?2:1;
  const sameSide=(i,j)=>(pc[i]<90)===(pc[j]<90);
  const touch=(i,j)=>distance(pcPoint(i),pcPoint(j))<=5+1e-8&&(door.open||sameSide(i,j))&&
    portal(pcPoint(i),pcPoint(j),pcHeight(i),pcHeight(j)).visibility!=='none';
  function observeOwn(i){return {passenger:ids[grips.get(i)]??null,carriedBy:ids[carrier(i)]??null};}
  function observeAlly(i,j){
    if(able(day.party[j])||day.party[j].dead)return {};
    const projected=point(pc[j],lane[i]);
    const approach=distance(projected,pcPoint(j))<=5+1e-8 && !pcOverlaps(j,projected,pcHeight(i)) &&
      (door.open||sameSide(i,j))?pc[j]:null;
    const reachable=touch(i,j);
    // Visible collapse can prompt approach; a nearby physical examination can
    // tell whether breathing has stabilized. No distant death-save counters.
    return {stable:reachable?!!day.party[j].stable:null,carriedBy:ids[carrier(j)]??null,loadMode:mode(i,j),approach,
      sameZone:zone(pc[i])===zone(pc[j]),reachable};
  }
  function drop(i,forced=false) {
    if(!hasLoad(i))return false;
    const j=grips.get(i),from=pcPoint(i);
    // Set down to an adjacent clear lane. A forced drop happens at the actual
    // shared point (not back on the patient's original lane or outside).
    const available=[lane[j],...[-7.5,-2.5,2.5,7.5]].find(y=>{
      const p=point(pc[i],y),d=distance(p,from);
      return Math.abs(d-5)<=1e-8&&!ids.some((_,k)=>k!==i&&k!==j&&pcOverlaps(k,p,pcHeight(j)))&&
        !rows.some(r=>r.e.hp>0&&r.zone===zone(pc[i])&&distance(p,r.point)<5);
    });
    if(available===undefined&&!forced)return false;
    lane[j]=forced?lane[i]:available;
    grips.delete(i);
    day.party[j].prone=true;
    record({action:'set-down',actorId:ids[i],id:ids[j],forced,from,point:pcPoint(j),sourceRef:ref('Carrying Capacity')});
    return true;
  }
  function checkLoads(){
    for(const [i,j] of grips)if(!able(day.party[i])||able(day.party[j])||day.party[j].dead)drop(i,true);
  }
  function support(i,choice) {
    if(choice.main==='release'){drop(i);return true;}
    if(!['lift','stabilize','Cure Wounds'].includes(choice.main))return false;
    const j=ids.indexOf(choice.patient),a=day.party[i],patient=day.party[j];
    if(j<0||!touch(i,j)||patient.dead||able(patient))return true;
    if(choice.main==='lift') {
      const transport=mode(i,j);
      if(!transport||zone(pc[i])!==zone(pc[j]))return true;
      spendMain(i,'lift companion',ref('Carrying Capacity'));
      const from=pcPoint(j);grips.set(i,j);sync(i);
      record({action:'lift',actorId:ids[i],id:ids[j],main:1,mode:transport,from,point:pcPoint(j),
        totalLb:total(i,j),carryLimit:strength(i)*15,dragLimit:strength(i)*30,speed:speed(i),sourceRef:ref('Carrying Capacity')});
    } else if(choice.main==='Cure Wounds') {
      if(patient.hp!==0)return true;
      const rank=cast(i,'Cure Wounds');if(rank===null)return true;
      spendMain(i,'Cure Wounds',ref('Cure Wounds'));
      heal(j,day.rd[i].sum(2*rank,8)+a.p.prime,'Cure Wounds');
    } else if(patient.hp===0&&!patient.stable) {
      spendMain(i,'stabilize companion',ref('Help'));
      const before=health(patient),face=day.rd[i].die(20),modifier=medicine(i);
      if(face+modifier>=10){patient.stable=true;patient.failures=0;patient.successes=0;}
      record({action:'first-aid',actorId:ids[i],id:ids[j],main:1,face,modifier,dc:10,before,after:health(patient),sourceRef:ref('Help')});
    }
    return true;
  }
  function sync(i){for(const j of passengers(i))pc[j]=pc[i];}
  function returned(i,from,to){
    for(const j of [i,...passengers(i)]) {
      const id=ids[j];
      if(to>20)departed.delete(id);
      if(from>20&&to<=20&&reached.size===ids.length&&!day.party[j].dead){
        departed.set(id,now());
        record({action:'withdrew',id,via:i===j?'self':ids[i],sourceRef:ref('movement')});
      }
    }
  }
  // The printed Orc has a reason to clear the aperture: close and bar the
  // door. Use the Attack action's Shove, not a pick-up, damage roll, or move
  // by the patient. Bind only a straight, unobstructed push along this door's
  // central passage; no diagonal placements or dragging corpses are assumed.
  function doorwayShove(r,i) {
    const a=day.party[i],from=pcPoint(i),reach=distance(r.point,from);
    if(!door.open||a.dead||a.hp!==0||!a.prone||hasLoad(i)||carrier(i)!==undefined||
       reach>5+1e-8||from[0]>=r.point[0]||from[1]!==0||r.point[1]!==0||r.point[2]!==0)return null;
    const path=Array.from({length:10},(_,step)=>point(from[0]-(step+1)/2,0));
    if(path.some(p=>ids.some((_,j)=>j!==i&&pcOverlaps(j,p,pcHeight(i)))||
      rows.some(o=>o.e.hp>0&&['ramp','fort','secret-route'].includes(o.zone)&&c.npcOverlaps(o,p,pcHeight(i)))))return null;
    return ()=>{
      // Unconscious automatically fails Strength/Dexterity saves. Both
      // combatants are Medium; a shove does not require a free hand.
      lane[i]=0;
      for(const p of path)c.relocate(i,pc[i],p[0]);
      return {target:ids[i],from,point:pcPoint(i),path,feet:5,reach,mode:'forced-movement',
        save:'Strength',automaticFailure:true,conditionRef:ref('Unconscious'),attackRef:ref('Attack'),
        purpose:'clear aperture to close and bar',doorRef:ref('door')};
    };
  }
  // Declared local geometry: the area-5 firing line has no intervening door
  // once the actual reserves reach the mouth. No shooting through solid stone.
  const exposedReserve=r=>r.zone==='cave5'&&['reserve14','reserve11'].includes(r.role);
  function reserveAttack(r){
    const targets=ids.map((_,i)=>({i,d:distance(r.point,pcPoint(i))}))
      .filter(({i,d})=>pc[i]>20&&!day.party[i].dead&&d<=120&&portal(r.point,pcPoint(i),6,pcHeight(i)).visibility!=='none')
      .sort((a,b)=>Number(able(day.party[b.i]))-Number(able(day.party[a.i]))||a.d-b.d||a.i-b.i);
    if(!targets.length)return;
    if(!exposedReserve(r)){missing('Great Ulfe counterattack and wolves outside the local firing-line binding');return;}
    if(r.e.m.name==='Orog'&&r.e.hp<=r.e.m.hp/4){missing('Wounded Yarrack potion of healing or retreat needs an area-5 binding');return;}
    const {i}=targets[0];
    guardAction(r,i,'reinforcement attack',r.e.m.name);
  }
  return {carrier,hasLoad,passengers,followers,speed,moveRate,observeOwn,observeAlly,drop,checkLoads,support,sync,returned,doorwayShove,exposedReserve,reserveAttack};
}
