// Only the facts the four travelers can exchange at the junction.
import assert from 'node:assert/strict';
export const profiles=['cautious','regular','urgent'];
export const dangers=['unknown','injury','immediate'];
export function readiness(v){
  assert.ok(v.members.length===4);
  const capable=v.members.filter(p=>p.able&&p.hp>0);
  const wounded=capable.filter(p=>p.hp*2<=p.max);
  const healing=capable.filter(p=>p.word!=null);
  const backup=capable.some(p=>p.kit>0);
  return {fit:capable.length===4,bloodied:wounded.length,emergency:healing.length>0,
    backup,critical:capable.filter(p=>p.hp<=1).length};
}

// Fixed cooperative party. No likelihood assigned to these policy choices.
export function decide(view,danger,profile){
  assert.ok(profiles.includes(profile)&&dangers.includes(danger));
  const {fit,bloodied,emergency,backup,critical}=readiness(view);
  if(!fit)return 'recover';
  const steady=bloodied===0&&emergency;
  const ready=profile==='cautious'?steady&&backup&&view.members.every(p=>p.hp*4>=3*p.max):
      profile==='urgent'?(!critical&&bloodied<=1&&(emergency||backup)):steady;
  const hurry=danger==='immediate'||(profile==='urgent'&&danger==='injury');
  if(view.phase==='road'){
    if(ready&&hurry)return 'direct';
    // A short rest cannot replenish the party's missing emergency spell
    // here. The provider is the enrolled cleric, not a generic caster.
    if(!hurry&&!emergency&&profile!=='urgent')return 'deliver';
    return 'short';
  }
  assert.equal(view.phase,'rested');
  return ready?'pursue':'regroup';
}

export function policies(pre,post){
  assert.equal(pre.phase,'road');
  assert.equal(post.phase,'rested');
  const rows=[];
  for(const profile of profiles)for(const danger of dangers){
    const choose=(a,b)=>{
      const start=decide(a,danger,profile);
      return {start,route:start==='short'?decide(b,danger,profile):start};
    };
    const choice=choose(pre,post);
    const hide=v=>({...v,location:null});
    assert.deepEqual(choice,choose(hide(pre),hide(post)));
    rows.push({profile,danger,...choice});
  }
  return rows;
}
