export function has(p,cls){return p?.named?Number(p.named.class_levels[cls]??0)>0:p?.cls===cls;}
export function level(p,cls){return p?.named?Number(p.named.class_levels[cls]??0):p?.level??0;}
export function hasSub(p,short){return p?.named?Object.values(p.named.subclass).includes(short):p?.short===short;}
export function subLevel(p,short){
  if(!p?.named)return p?.level??0;
  const cls=Object.keys(p.named.subclass).find(c=>p.named.subclass[c]===short);
  return cls?level(p,cls):0;
}
export function any(p,list){return [...list].some(c=>has(p,c));}
export function setTable(a){
  const p=a.p;if(!p.named)return;
  a.tab={};
  for(const [cls,lv] of Object.entries(p.named.class_levels)){
    Object.assign(a.tab,a.w.tables[cls]?.[lv-1]??{});
  }
}
export function init(a){
  if(!a.p.named)return;
  const q=a.p.named,b=q.resources;
  if(!q.economy||!q.owner_dc)throw Error('Named character lacks its paid action economy or spell-owner casting abilities');
  a.namedPact=q.pact.count;a.namedDragon=b.dragonmark_slot?.count??b.dragonmark_slot?.long??0;
  const hd={Fighter:10,Ranger:10,Paladin:10,Wizard:6,Sorcerer:6,Barbarian:12};
  a.namedHitDice=Object.entries(q.class_levels).flatMap(([cls,lv])=>Array(lv).fill(hd[cls]??8)).sort((x,y)=>x-y);
  a.wind=b.second_wind?.long??0;a.surge=b.action_surge?.short??0;a.focus=b.focus?.short??0;
  a.wild=b.wild_shape?.count??0;a.genius=b.flash_of_genius?.long??0;
  a.inspire=b.bardic_inspiration?.count??0;a.healPool=hasSub(a.p,'Celestial')?1+level(a.p,'Warlock'):0;
  a.lay=b.lay_on_hands?.long_points??0;
  a.maneuver=b.superiority?.short??0;a.quicken=b.sorcery_points?.long??0;a.storage=b.spell_storing_item?.long_uses??0;
  a.namedLast=null;
}
export function short(a){if(!a.p.named)return;a.namedPact=a.p.named.pact.count;a.namedDragon=a.p.named.resources.dragonmark_slot?.count??0;}
export function choice(a,n,min,ordinary,opt={}){
  const p=a.p;if(!p.named||a.hp<=0||a.dead||a.rageOn||a.slotTurn&&!opt.offTurn||!a.prepared.has(n)||a.arcanum.has(n))return ordinary;
  const def=a.w.spells[n];
  if(!def||!def.level||def.material&&typeof def.material==='object'&&(def.material.cost>0||def.material.consume)&&!opt.material)return ordinary;
  if(ordinary&&!['slot','wish','wishArcanum','grand'].includes(ordinary[0]))return ordinary;
  const limit=Math.max(min,def.level),pool=p.named.resources.dragonmark_slot;
  if(a.namedDragon>0&&pool?.usable_only_for.includes(n)&&pool.rank>=limit&&(!ordinary||ordinary[0]!=='slot'||pool.rank<=ordinary[1]))
    return ['namedDragon',pool.rank,!!opt.offTurn];
  if(a.namedPact>0&&p.named.pact.rank>=limit&&(!ordinary||ordinary[0]!=='slot'||p.named.pact.rank<=ordinary[1]))
    return ['namedPact',p.named.pact.rank,!!opt.offTurn];
  return ordinary;
}
export function spellDC(p,n){return p.named?.owner_dc?.[n]??p.dc;}
export function conEdge(p){return Number(!!p.named&&(p.named.features.includes('War Caster')||p.named.invocations.includes('Eldritch Mind')));}
export function cantrips(p){
  if(!p.named)return;
  const faces={"Eldritch Blast":[10,'attack','force',120],"Fire Bolt":[10,'attack','fire',120],"Ray of Frost":[8,'attack','cold',60],
    "Starry Wisp":[8,'attack','radiant',60],"Thorn Whip":[6,'attack','piercing',30],"Mind Sliver":[6,'int','psychic',60],
    "Sacred Flame":[8,'dex','radiant',60],"Sorcerous Burst":[8,'attack','fire',120]};
  const scale=1+[5,11,17].filter(v=>p.named.total>=v).length;
  for(const [n,[die,stat,type,range]] of Object.entries(faces)){
    if(!p.known.has(n))continue;
    p.offense=p.offense.filter(([name])=>name!==n);
    const flat=n==='Eldritch Blast'&&p.named.invocations.includes('Agonizing Blast (Eldritch Blast)')?p.stat[5]:0;
    p.offense.push([n,[0,scale,die,0,flat*(n==='Eldritch Blast'?scale:1),stat,type,false,1,range,1,[]]]);
  }
}
export function ordinary(p,near,e){
  const w=p.publication.weapon[Number(near)];
  return p.atts*(w.dice*(w.die+1)/2+w.flat)*Math.max(.05,Math.min(.95,(21+w.hit-e.m.ac)/20));
}
export function expected(p,pick,e){
  if(!pick)return 0;
  const [,r]=pick;if(!r)return ordinary(p,true,e);
  const chance=r[5]==='attack'?Math.max(.05,Math.min(.95,(21+spellDC(p,pick[0])-8-e.m.ac)/20)):
    Math.max(0,Math.min(1,(spellDC(p,pick[0])-1-e.m.save[{str:0,dex:1,con:2,int:3,wis:4,cha:5}[r[5]]])/20));
  return (r[1]*(r[2]+1)/2+r[4])*chance;
}
export function cme(a,near,reach,d,critical=1){
  return a.p.named&&a.con==='Conjure Minor Elementals'&&(near||reach<=15)&&a.namedCMESlot>=4?
    d.sum(critical*(2+(a.namedCMESlot-4)),8):0;
}
export function setupCME(a,e,opt,near,reach){
  if(!a.p.named?.economy?.CME?.native_available||opt.rod||a.con||!near&&reach>15||opt.round!==1||e.hp<45)return false;
  const slots=a.slots;let rank=slots.findLastIndex(x=>x>0)+1;
  if(a.policy===2)rank=4;
  const pay=a.can('Conjure Minor Elementals',rank);if(!pay||pay[0]!=='slot'||pay[1]<4)return false;
  a.pay('Conjure Minor Elementals',pay);a.namedCMESlot=pay[1];return true;
}
export function paid(a,n,q){
  if(!a.p.named)return false;
  a.namedLast=n;
  if(!['namedPact','namedDragon'].includes(q?.[0]))return false;
  if(a.slotTurn&&!q[2]||a[q[0]]<1)return false;
  a[q[0]]--;a.slotTurn=true;a.spent++;
  if(a.w.spells[n]?.conc){a.con=n;a.rageOn=false;}
  return true;
}
