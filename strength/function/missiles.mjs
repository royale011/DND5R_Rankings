const feature=(a)=>a?.p?.publication?.fundedMissileMage&&a.p.level>=3;
export function darts(a,rank){return rank+2+1+Number(a.p.level>=6)+Number(a.p.level>=10)+Number(a.p.level>=14);}
export function value(a,pay,old){
  if(!feature(a)||!pay)return old;
  const n=darts(a,pay[1]),boost=a.p.level>=14&&!a.used.has('vectorGiga')?Math.max(1,a.p.stat[3]):0;
  return n*(3.5+boost);
}
export function control(a,need){
  if(!feature(a)||a.p.level<6)return null;
  for(let rank=1;rank<=9;rank++){
    const q=a.can('Magic Missile',rank);
    if(q&&darts(a,q[1])>need)return q;
  }
  return null;
}
function spend(a,name,low){
  if(!a.used.has(name)){a.used.add(name);return true;}
  if(a.policy===2)return false;
  const i=a.slots.findIndex((x,j)=>x>0&&j+1>=low);
  if(i<0)return false;
  a.slots[i]--;a.spent++;return true; // slot spent to restore a feature, not to cast a second spell
}
export function direct(a,q,r){return darts(a,q[1])*(r.die(4)+1+(a.p.level>=14&&spend(a,'vectorGiga',6)?Math.max(1,a.p.stat[3]):0));}
export function resolve(day,i,foes,pay,save,hurt,opts={}){
  const a=day.party[i],e=foes.find(v=>v.hp>0);if(!e||!feature(a))return false;
  const rank=pay[1];let n=darts(a,rank);
  const urgent=e.m.cr>=a.p.level/2||e.hp>55;
  const giga=a.p.level>=14&&urgent&&spend(a,'vectorGiga',6);
  const packet=day.rd[i].die(4)+1+(giga?Math.max(1,a.p.stat[3]):0);
  if(a.p.level>=10&&a.policy===2&&a.hp<=.72*a.p.hp&&!orbit(a,day)&&spend(a,'vectorMissileShield',3)){
    a.special.vectorOrbit={n,packet,until:(day.sccTime??0)+60,targetTurn:null};
    return true;
  }
  const condition=e.m.condition??[];let cost=0,status='';
  if(a.p.level>=6&&a.policy!==1&&e.m.type!=='object'&&!(e.m.immune??[]).includes('force')&&e.hp>packet*n){
    if(n>5&&!condition.includes('stunned')){cost=5;status='stunned';}
    else if(n>3&&!condition.includes('blinded')&&e.sight!==false){cost=3;status='blinded';}
    else if(n>1&&!condition.includes('prone')&&day.battleIds?.some(j=>j!==i&&day.party[j].p.cls==='Guard')){cost=1;status='prone';}
    if(status){
      n-=cost;let passed=save(day,e,a.p.dc,status==='prone'?0:2,true,i,'Magic Missile');
      if(!passed&&e.lr&&status==='stunned'){e.lr--;opts.legendary?.(day,e);passed=true;}
      if(!passed){
        if(status==='stunned')e.vectorMissileStun={caster:a,until:(a.special.ownerTurns??0)+1};
        if(status==='blinded'){e.blind=true;e.blindOwner=a;e.blindUntil=(a.special.ownerTurns??0)+1;}
        if(status==='prone'){e.prone=true;e.vectorMissileProne=true;}
      }
    }
  }
  hurt(e,n*packet,'force','self',{owner:i});
  if(n>0)day.assigned(i,'combat');
  return true;
}
export function orbit(a,d){
  const x=a?.special?.vectorOrbit;
  if(!x||!x.n||(d?.sccTime??0)>=x.until)return null;
  return x;
}
export function orbitAc(a,d){return Math.min(5,orbit(a,d)?.n??0);}
export function stunned(e){return !!e?.vectorMissileStun&&(e.vectorMissileStun.caster.special.ownerTurns??0)<e.vectorMissileStun.until;}
export function stand(e){if(e.vectorMissileProne&&!stunned(e)&&!e.grappledBy&&!e.barrier){e.prone=false;e.vectorMissileProne=false;}}
export function prepareShield(a,d){
  if(!feature(a)||a.p.level<10||!d.window)return false;
  const q=a.can('Magic Missile');
  if(!q||!spend(a,'vectorMissileShield',3))return false;
  a.pay('Magic Missile',q);a.special.vectorOrbit={n:darts(a,q[1]),packet:d.r.die(4)+1,until:(d.sccTime??0)+60,targetTurn:null};
  return true;
}
export function fieldMiss(d){
  const x=d.sccSelfShield&&orbit(d.party[0],d);if(x&&(d.sccFieldDistance??60)<=120)x.n--;
}
export function miss(a,enemy,d,hurt){
  const x=orbit(a,d);if(!x||!enemy||enemy.hp<=0||(d.combatReach??30)>120)return;
  x.n--;hurt(enemy,x.packet,'force','self',{owner:d.party.indexOf(a)});
}
export function enter(a,e,d,hurt){
  const x=orbit(a,d);if(!x||!e||e.hp<=0||a.blinded||a.special?.blinded||e.invisible||e.m?.type==='object'||(d.combatReach??30)>10)return;
  const turn=(d.at??0)+'/'+(d.sccTurn??-1);x.targetTurns??=new WeakMap();if(x.targetTurns.get(e)===turn)return;
  x.targetTurns.set(e,turn);const used=Math.min(x.n,Math.ceil(e.hp/x.packet));
  x.n-=used;hurt(e,used*x.packet,'force','self',{owner:d.party.indexOf(a)});
}
