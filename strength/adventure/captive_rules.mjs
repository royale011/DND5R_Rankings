// PaBTSO ch. 1. One prisoner is the search bound. Never convert ranged
// attacks, saving throws or automatic damage into melee finishing blows.
import assert from 'node:assert/strict';

export function settings(p) {
  assert.ok(['melee','blunt'].includes(p.rule) && ['living','fighting'].includes(p.flight));
  assert.ok(['stay','approach','adapt'].includes(p.choice) && [120,180,300,3600].includes(p.wake));
  assert.ok(['hostile','neutral','silent','alone','no-spell'].includes(p.talk));
  assert.ok(['clear','traps','unguided'].includes(p.path));
  return p;
}

export function mercy(rule,weapon,before,amount) {
  if(before<=0 || amount<before)return false;
  if(weapon==='Pommel'||weapon==='Unarmed Strike')return true;
  return rule==='melee' && (weapon==='Rapier'||weapon==='Ref Dagger');
}

export function tactic(p,{witness,secured,role,blade,near,bloodied,safe,strength}){
  if(!witness||secured||!safe||!blade||p.choice==='stay')return null;
  if(!['rogue','ref'].includes(role))return null;
  if(p.rule==='melee')return near?null:'approach';
  if(p.choice!=='adapt'||!bloodied)return null;
  return strength>=1?'Unarmed Strike':'Pommel';
}

export function ask({request,mod,helper,at,expires,spell,neutral,roll}){
  const aided=helper!=null && at<expires;
  const bonus=spell!=null && at<spell.until;
  const edge=Number(aided)-Number(!neutral);
  const first=roll(20,request,'first'), second=edge?roll(20,request,'second'):null;
  const natural=edge===0?first:edge>0?Math.max(first,second):Math.min(first,second);
  const d4=bonus?roll(4,request,'guidance'):0;
  const total=natural+mod+d4;
  return {request,at,mod,helper:aided?helper:null,bonus,edge,first,second,d4,total,dc:15,passed:total>=15};
}
