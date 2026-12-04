// Eberron: Forge of the Artificer, pp. 18–19. A defender acts on its owner's turn.
export function level(p){
  if(p?.named)return p.named.subclass.Artificer==='Battle Smith' ? p.named.class_levels.Artificer : 0;
  return p?.cls==='Artificer'&&p.short==='Battle Smith'?p.level:0;
}
export function paidWeapon(a,near,w,rod=false){
  if(rod)return true;
  if(w?.unarmed)return false;
  if(a.p.named){
    if(w?.name==='Hand Crossbow'&&a.p.gear.has('enhanced'))return true;
    return !!w?.magic||!!(a.magicPrimary&&w?.primary);
  }
  return !!w?.magic||!!(a.magicPrimary&&(w?.primary??near))||!!a.p.magicWeapons;
}
export function prepare(p){
  if(!p.named||!level(p))return;
  for(const w of p.publication.weapon){
    w.primary=w.name==='Hand Crossbow';
    if(w.primary&&p.gear.has('enhanced'))w.magic=true;
  }
}
function body(a){
  if(!level(a.p)||a.dead)return null;
  const max=5+5*level(a.p);
  return a.special.steelBody??={kind:'steel',present:true,hp:max,maxHP:max,ac:12+a.p.stat[3],reaction:true,repair:3};
}
export function position(a,distance,board,i){
  const pet=body(a);if(!pet)return null;
  pet.owner=i;pet.x=board?.pos[i]??0;pet.enemyX=board?.x??distance;pet.board=board??null;
  pet.gap=Math.abs(pet.enemyX-pet.x);pet.spent=false;pet.dodge=false;pet.turn={};pet.present=pet.hp>0;
  return pet;
}
export function approach(a,target){
  const p=body(a);if(!p)return;
  p.turn={};p.spent=false;p.dodge=false;p.reaction=p.hp>0;if(p.hp<=0)return;
  if(p.board&&!p.board.inRoom[p.owner])return;
  const x=p.board?.x??p.enemyX;const shift=Math.min(40,Math.max(0,Math.abs(x-p.x)-5));
  p.x+=Math.sign(x-p.x)*shift;p.gap=Math.abs(x-p.x);
}
export function encounter(day,opt,foes,pets){
  if(!opt.ids.some(i=>level(day.party[i].p)))return;
  const board=foes.find(f=>f.board)?.board;
  for(const i of opt.ids){const a=day.party[i],p=position(a,opt.reach,board,i);if(p?.present){p.air=!!opt.air;pets.push(p);}}
  day.pets=pets;day.steelUntil=opt.until??0;day.steelPositions={};day.steelBattle=true;day.steelUrgent=!!opt.urgent;
}
export function single(day,i,foes,near){
  const a=day.party[i];if(day.steelBattle||!level(a.p)||!foes.length)return false;
  const p=body(a),e=foes[0];if(!p)return false;
  if(p.manualTarget!==e){position(a,day.combatReach??(near?5:60),e.board,i);p.manualTarget=e;}
  const stamp=String(day.at)+'/'+String(a.special.ownerTurns);
  if(p.manualTurn!==stamp){approach(a,e);p.manualTurn=stamp;}
  return true;
}
function adjacent(p){return p.present&&!p.air&&p.hp>0&&(!p.board||p.board.inRoom[p.owner])&&Math.abs((p.board?.x??p.enemyX)-p.x)<=5;}
function useJolt(a,p){
  if(level(a.p)<9||a.hp<=0||a.dead||p.joltTurn===p.turn||Number(a.special.jolt??0)>=Math.max(1,a.p.stat[3]))return false;
  a.special.jolt=(a.special.jolt??0)+1;p.joltTurn=p.turn;return true;
}
function eligiblePatient(day,i,e,near){
  if(e.sight===false)return null;
  const users=day.battleIds??[i];
  const close=users.filter(j=>{
    const p=day.party[j];if(p.dead||p.away||p.hp>=p.p.hp)return false;
    if(e.board)return e.board.inRoom[i]&&e.board.inRoom[j]&&Math.abs(e.board.pos[j]-e.board.x)<=30;
    if((day.combatReach??30)<=30)return true;
    return j===i?near:day.steelPositions?.[j]===true;
  });
  return close.map(j=>day.party[j]).sort((a,b)=>Number(b.hp===0)-Number(a.hp===0)||(a.hp/a.p.hp-b.hp/b.p.hp))[0];
}
export function jolt(day,i,e,h,near,damage,heal,desired=null){
  const a=day.party[i],p=body(a);if(!p||!h)return;
  const patient=desired??eligiblePatient(day,i,e,near);
  const n=level(a.p)>=15?4:2;
  const restore=patient&&(desired||patient.hp===0||a.policy!==1&&patient.hp<patient.p.hp*.6&&patient.p.hp-patient.hp>=3.5*n);
  if(!restore&&e.hp<=0)return;
  if(!useJolt(a,p))return;
  if(restore)heal(patient,day.rd[i].sum(n,6));
  else damage(e,day.rd[i].sum(h*n,6),'force');
}
export function canCommand(a){const p=body(a);return !!p&&!p.spent&&adjacent(p);}
export function command(day,i,e,near,kind,attack,damage,heal,desired=null){
  const a=day.party[i],p=body(a);
  if(!e||e.hp<=0||!p||!canCommand(a)||kind==='bonus'&&!a.bonus)return false;
  if(kind==='bonus')a.bonus=false;
  p.spent=true;p.dodge=false;
  // The construct rolls its own d20. The owner's unrelated advantage sources and personal next-test benefits do not apply.
  const h=attack(day.rd[i],a.p.stat[3]+a.p.pb,e.m.ac,Number(!!(e.prone||e.blind||e.unconscious)),20,undefined,e);
  if(h){damage(e,day.rd[i].sum(h,8)+2+a.p.stat[3],'force');jolt(day,i,e,h,near,damage,heal,desired);}
  return true;
}
export function finish(day,i,foes,near,attack,damage,heal,incap=false){
  const a=day.party[i],p=body(a);if(!p||p.hp<=0)return;
  const e=foes.find(f=>f.hp>(day.steelUntil??0)&&!f.barrier&&!f.shifted);
  command(day,i,e,near,incap?'autonomous':'bonus',attack,damage,heal);
  if(!p.spent)p.dodge=true;
}
export function deflect(day,e,damage){
  if(e.sight===false||e.hp<=0||e.m.type==='object')return false;
  for(const p of day.pets??[]){
    if(p.kind!=='steel'||!p.reaction||!adjacent(p))continue;
    const a=day.party[p.owner];if(a.dead)continue;
    p.reaction=false;
    if(level(a.p)>=15){damage(e,day.rd[p.owner].die(4)+a.p.stat[3],'force');if(e.hp<=0)e.steelDefeated=true;}
    return true;
  }
  return false;
}

export function smite(a,e,near,w){
  if(!near||a.con||!a.bonus||a.slotTurn||e.hp<=0||e.m.type==='object'||w?.name?.includes('Crossbow'))return null;
  const ban=a.prepared.has('Banishing Smite')&&a.can('Banishing Smite');
  if(ban&&e.hp>=25&&e.hp<=90&&a.policy!==2)return ['Banishing Smite',ban];
  const shine=a.prepared.has('Shining Smite')&&a.can('Shining Smite');
  return shine&&e.hp>=12&&(a.policy!==2||e.hp>=45)?['Shining Smite',shine]:null;
}
export function applySmite(day,i,e,near,w,h,damage,save,legendary){
  const a=day.party[i],offer=smite(a,e,near,w);if(!offer)return;
  const [name,payment]=offer;a.pay(name,payment);a.bonus=false;
  if(name==='Shining Smite'){
    damage(e,day.rd[i].sum(h*payment[1],6),'radiant');
    if(e.hp>0)e.steelShine={caster:a,until:(a.special.ownerTurns??0)+10};
  }else{
    damage(e,day.rd[i].sum(h*5,10),'force');
    if(e.hp>0&&e.hp<=50&&!save(day,e,8+a.p.stat[3]+a.p.pb,5,true,i,name)){
      if(e.lr){e.lr--;legendary(day,e);}
      else{e.stopped=10;e.owner=i;e.spell=name;e.barrier=true;}
    }
  }
}
export function glow(e){
  const mark=e?.steelShine;
  return !!mark&&mark.caster.con==='Shining Smite'&&(mark.caster.special.ownerTurns??0)<mark.until;
}
export function restore(a,r,long){
  const p=body(a);if(!p||long)return;
  if(p.hp>0){
    // Only an already-wounded construct can spend its own daily repairs during this safe rest.
    while(p.repair>0&&p.hp<p.maxHP){p.repair--;p.hp=Math.min(p.maxHP,p.hp+r.sum(2,8)+a.p.stat[3]);}
  }
}

export function reviveAtBreak(day){
  for(const a of day.party){
    const p=a.special.steelBody;
    if(!p||p.hp>0||a.dead||a.away||a.hp<=0||p.diedAt==null||day.hours-p.diedAt>1||p.board&&!p.board.inRoom[p.owner])continue;
    const slot=a.slots.findIndex(v=>v>0);if(slot<0)continue;
    // The upcoming hour contains a minute and the first action, at the body, spends a real slot.
    a.slots[slot]--;a.spent++;p.hp=p.maxHP;p.present=true;delete p.diedAt;
  }
}

export function fieldStart(d,q,distance,active){
  const a=d.party[0];if(!level(a.p)||!active)return;
  const offset=/spike|ray|bolt|beam|bow|javelin/i.test(q.attack)?30:5;
  const p=position(a,distance+offset,null,0);d.pets=[p];d.steelOffset=offset;
  d.steelField={hp:q.hp,m:{...q,type:'creature'},sight:true};
}
export function fieldAid(d,patient,extra){
  const a=d.party[0],p=d.pets?.find(p=>p.kind==='steel'),e=d.steelField;
  if(!p||!e||e.hp<=0||!patient||patient.dead||patient.hp>=patient.p.hp||level(a.p)<9||
      d.steelOffset+extra>30||Number(a.special.jolt??0)>=Math.max(1,a.p.stat[3]))return;
  const die=(r,b,ac)=>{const f=r.die(20);return f===20?2:f!==1&&f+b>=ac?1:0;};
  const dmg=(t,v)=>{t.hp=Math.max(0,t.hp-v);};
  const heal=(t,v)=>{t.hp=Math.min(t.p.hp,t.hp+v);};
  command(d,0,e,false,'bonus',die,dmg,heal,patient);
}
