import {all} from './actions.mjs';
import {battle,enemy,object,offense,control,deployBodies} from './combat.mjs';
const open=[0,1],rear=[2,3];
const fraction=(...x)=>x.reduce((sum,z)=>sum+Number(z),0)/x.length;
export function out(H,C,a=H,b=C,j=Number(a)*Number(b)){return [Number(H),Number(C),Number(a),Number(b),Number(j)];}
const reach=(a)=>a.hp>0;
export function teams(d){
  // Fixed guard holds the dangerous point and the guide covers the work face.
  // Policies also test reversing the reviewed seat and the fourth member.
  return d.policy===2||d.policy===3?[[1,3],[0,2]]:[[0,1],[2,3]];
}
export function fight(d,names,r,ids=all,opt={}){
  return battle(d,names,{rounds:r,ids,reach:30,healer:true,...opt});
}
export function hold(d,ids,names,r,opt={}){
  const z=fight(d,names,r,ids,{choke:true,pursuit:true,...opt});
  return z.won||z.blocked||z.safeRounds>=Math.max(1,r-1)&&d.choices(ids).length>0;
}
export function document(d,ids,dc){
  return d.scout(ids,dc,{visible:true,job:'evidence'})||d.talk(ids,dc+2,0,'evidence');
}
export function procure(d,ids,dc){
  d.tick();
  const spell=d.magic(ids,['Fabricate','Creation'],{budget:9,job:'supplies'});
  return !!spell||d.check(ids,'Tools',dc,{job:'supplies'})||d.check(ids,'Survival',dc+2,{time:false});
}
function deploy(d){
  for(const a of d.party)if(a.gems.length&&d.w.window[d.id]>0&&d.policy!==2)
    deployBodies(a,d.policy===1?a.gems.length:Math.ceil(a.gems.length/2));
}
function directOr(d,ok,roster,r,ids,options={}){return ok||fight(d,roster,r,ids,options).won;}
export function identify(d,ids,dc){d.tick();return d.check(ids,'Arcana',dc,{job:'evidence'})||d.scout(ids,dc+2,{visible:true,job:'evidence'});}
function routeExists(d,ids,dc){
  d.tick();return !!d.magic(ids,['Commune with Nature','Arcane Eye','Clairvoyance'],{ritual:true,material:true,job:'evidence'})||
    d.check(ids,'Survival',dc,{job:'evidence'});
}
function doCarts(d){
  const {lv}=d,[front,scout]=teams(d);
  const sentry=lv>=3?'Hobgoblin':'Goblin';
  const first=hold(d,front,[sentry],2);
  const second=first||hold(d,scout,[sentry],2);
  if(!first&&!second&&d.policy===2)d.rest();
  const trail=d.scout(all,12,{track:true,fallback:true})||d.talk(scout,12);
  const quiet=d.stealth(scout,12,true,'scout');
  const high=quiet||d.move(scout,60,1,'scout');
  const rescue=trail&&(high&&d.lock(scout,12,false,'rescue')||
    fight(d,['Goblin',...(d.alarm>1?['Goblin']:[])],high?3:2,front).won&&d.choices(scout).length>0);
  return out(fraction(first,second),rescue,Number(first||second),rescue);
}
function fungi(d){
  const [watch,workers]=teams(d);
  const npc=d.talk(workers,12)||!!d.cast(workers,'Detect Thoughts',{budget:4});
  let found=npc||routeExists(d,all,12);
  if(!found&&d.policy>=2){d.overnight();found=routeExists(d,all,10);}
  const monster=d.lv<=2?'Fume Drake':'Fire Snake';
  const protectedSite=found&&hold(d,watch,[monster],3);
  let count=0;for(let r=0;r<2;r++){d.tick();if(d.choices(workers).length&&(protectedSite||d.check(workers,'Athletics',12,{time:false})))count++;}
  const cleared=found&&count===2;
  const food=!d.long&&(npc||cleared)&&d.choices(workers).length>0;
  return out(protectedSite,fraction(cleared,food),protectedSite,cleared);
}
function museum(d){
  let plan=d.scout(all,12,{visible:true})||d.talk(all,13);
  if(!plan&&d.policy===3)d.rest('safe');
  let entry=d.stealth(all,plan?11:14)||d.talk(all,15,Number(plan));
  let egg=false;
  if(entry)egg=d.lock(all,15,true,'egg');
  if(!egg){d.alarm++;egg=fight(d,['Guard'],2,all).won&&d.choices(all).length>0;}
  const escape=d.stealth(all,d.alarm?15:11)||d.move(all,60,1,'escape');
  const free=escape&&(!d.alarm||d.check(all,'Deception',13));
  return out(0,.75*Number(egg&&escape)+.25*Number(free),egg&&escape,free);
}
function raid(d){
  const [front,back]=teams(d);const warning=d.send(back,12,'message');
  let diversion=d.check(front,'Deception',13,{time:false});
  const clear=diversion||hold(d,front,['Cultist','Kobold',d.lv>=3||d.condition==='rush'?'Ambush Drake':'Kobold'],4);
  const first=clear&&d.move(back,90,1,'rescue');
  const rearExit=d.lock(back,12,false)||d.check(back,'Athletics',14,{time:false});
  const second=rearExit&&(clear||hold(d,front,['Kobold','Cultist'],2));
  return out(fraction(first,second),warning,first||second,warning);
}
function mountain(d){
  deploy(d);
  const path=d.scout(all,13,{visible:true})&&d.stealth(all,12);
  const entry=path||fight(d,['Orc',...(d.lv>=3?['Orc']:[])],4,all).won;
  if(entry)d.rest();
  const allies=d.talk(all,14);
  if(!allies&&!d.choices(all).length)return out(Number(entry)/2,0,entry,0);
  if(!path&&!allies)fight(d,['Orc'],2);
  if(!d.alarm)d.rest();
  const withdrawal=entry&&(allies||hold(d,all,['Orc',...(d.alarm?['Orc']:[])],3))&&d.choices(all).length>=2;
  return out(fraction(entry,withdrawal),0,entry,withdrawal);
}
function giants(d){
  const [front,back]=teams(d);const lead=d.scout(back,15,{track:true,job:'evidence'});
  const first=hold(d,front,['Fire Giant'],5,{plants:true,reach:55});
  const relic=first||d.move(front,120,1)&&hold(d,front,['Fire Giant'],2,{plants:true});
  const runs=[d.move(back,75,1,'rescue'),d.check(back,'Survival',14,{time:false,job:'rescue'})];
  return out(.5*Number(relic)+.5*fraction(...runs),lead,relic,fraction(...runs));
}
function machines(d){
  const [front,back]=teams(d), map=d.scout(all,14,{visible:true});
  const sneak=d.stealth(back,map?12:15);
  const key=sneak&&d.lock(back,15,true)||fight(d,['Clockwork Defender'],3,front).won;
  let lanes=0;
  if(hold(d,front,['Animated Armor'],2))lanes++;
  if(map)d.rest();
  if(hold(d,front,['Clockwork Defender'],2))lanes++;
  d.tick();const console=key&&(d.check(back,'Tools',15,{job:'machinery'})||identify(d,back,17));
  if(console)lanes=3;else if(hold(d,front,['Animated Armor',...(d.alarm>1?['Clockwork Observer']:[])],2))lanes++;
  return out(lanes/3,console,Math.min(2,lanes)/2,console);
}
function lostCity(d){
  const one=document(d,all,14),two=d.talk(all,14)||document(d,all,16);
  d.overnight();
  const witness=Number(one)+Number(two);
  // Physical token survives the fog; without one the witness must remember the sight.
  const who=d.best(all,'Insight',16);const memory=witness>0||who>=0&&barbsTest(d.party[who],d.rd[who],16,d.party[who].p.save[4]);
  const extra=witness<2&&document(d,all,16);
  const evidence=Math.min(2,witness+Number(extra));
  const pact=evidence>0&&memory&&d.talk(all,16,evidence===2?1:0);
  return out(0,.25*evidence+.5*Number(pact),evidence/2,pact);
}
function storm(d){
  const [vault,dragon]=teams(d);let done=[false,false,false];
  const fireActs=d.condition==='rush'?2:d.condition==='open'?4:3;
  // The non-operating pair keeps the street clear. Each available actor reaches
  // an interior station according to initiative and movement, then pays one action.
  for(let r=0;r<fireActs;r++){
    d.tick();
    for(const i of vault){
      const a=d.party[i];if(!a.hp||done.every(Boolean)||!r&&a.p.speed<=30&&!barbsTest(a,d.rd[i],12,a.p.stat[1]))continue;
      const attempt=()=>{
        const j=done[0]? (done[1]?2:1): (a.p.mod.Athletics>=4&&!done[2]?2:0);
        if(j===0)done[0]=true;else done[j]=d.check([i],'Athletics',j===1?12:15,{time:false,job:'fire'});
      };
      attempt();if(a.surge&&!done.every(Boolean)&&d.policy!==2){a.surge--;a.surgesUsed++;attempt();}
    }
  }
  if(d.condition!=='rush')d.rest('safe');
  let g1=d.lock(vault,20,false,'key');
  if(!g1){for(const i of vault){const a=d.party[i];if(!a.surge)continue;a.surge--;a.surgesUsed++;if(d.lock([i],20,false)){g1=true;break;}}}
  const scouting=d.scout(dragon,15,{visible:true});
  let g2=d.stealth(dragon,scouting?15:19)&&d.check(dragon,'Tools',15,{time:false,job:'hoard'});
  if(!g2){const z=fight(d,['Adult Black Dragon','Darkmantle','Darkmantle','Darkmantle'],4,all,{urgent:true});g2=z.won||z.blocked&&d.move(dragon,85,1);}
  const saved=fraction(...done);return out(saved,g1&&g2,saved,g1&&g2);
}
function doomvault(d){
  deploy(d);const [front,back]=teams(d);
  const covert=d.stealth(back,15);const key=covert||fight(d,d.lv<8?['Wight']:['Thayan Warrior','Thayan Apprentice'],3,front).won;
  const first=key&&d.lock(back,15,false)||hold(d,front,['Dread Warrior'],3);
  if(first)d.rest();
  const otherKey=d.scout(back,16,{visible:true})&&d.stealth(back,15);
  if(!otherKey&&d.policy===3)d.rest();
  const second=(otherKey||first)&&
    (d.lock(back,17,true)||fight(d,['Dread Warrior',...(d.alarm>=2?['Thayan Warrior']:[])],3,all).won);
  const route=d.alarm<3&&(first||second)&&d.send(back,15);
  return out(fraction(first,second),route,first,second);
}
function giantSteading(d){
  deploy(d);const [front,back]=teams(d);
  const mapped=d.scout(back,16,{visible:true,job:'evidence'});const quiet=mapped&&d.stealth(back,15);
  const a=hold(d,front,['Hill Giant'],4,{plants:true,reach:40});
  if(quiet||a)d.rest();
  const b=hold(d,all,['Hill Giant',...(d.alarm>=2?['Hill Giant']:[])],quiet?4:3,{plants:true});
  const orders=document(d,back,quiet?14:18)||b&&d.choices(front).length>0;
  return out(fraction(a,b),orders,fraction(a,b),orders);
}
function plague(d){
  const [watch,field]=teams(d);
  const food=!!d.cast(field,'Purify Food and Drink',{ritual:true,job:'supplies'})||procure(d,field,17);
  const source=d.scout(all,18,{visible:true,fallback:true});if(source)d.rest();
  const cut=source&&hold(d,watch,['Behir'],4,{choke:true})||fight(d,['Behir'],3,all).won;
  const escort=cut||d.move(field,100,2,'rescue');
  const lich=fight(d,['Lichen Lich'],5,all,{urgent:true}).won;
  // The written promises or destruction of the notes can win Thunderwing's
  // consent. A spell cannot skip the return condition just by curing an individual.
  const bargain=lich&&(source&&d.choices(all).length>0||d.talk(all,15));
  return out(fraction(cut,escort),Number(food)/3+2*Number(bargain)/3,fraction(cut,escort),bargain);
}
function allies(d){
  const [first,second]=teams(d);const clue=document(d,all,16);
  const wizards=d.talk(first,17,Number(clue));
  const route=wizards||identify(d,first,19); // the ritual survives a refusal
  if(!clue&&d.policy===3)d.overnight();else d.rest();
  const harbour=d.stealth(second,15)||d.talk(second,15);
  const ships=harbour&&d.talk(second,18,Number(clue));
  return out(0,.5*Number(route)+.5*Number(ships)*(d.long?.5:1),route,ships);
}
function breach(d){
  const [watch,operators]=teams(d);
  const discovered=routeExists(d,all,17)||identify(d,all,18);
  d.rest();d.tick();
  let open=discovered&&d.check(operators,'Arcana',17,{job:'portal'})||!!d.magic(operators,['Plane Shift','Gate'],{material:discovered,job:'portal'});
  const guarded=open&&hold(d,watch,[d.lv<=13?'Gibbering Mouther':'Whistler'],3,{choke:true});
  if(!guarded&&!open)open=identify(d,all,19);
  const returned=open&&(guarded||d.move(all,100,2,'rescue'));
  const sealed=returned&&(discovered||identify(d,operators,18));
  return out(fraction(guarded,returned),fraction(discovered,sealed),guarded,returned);
}
function ritual(d){
  const [strike,rescue]=teams(d);
  const intel=document(d,rescue,17)&&d.send(rescue,16);
  const prisoner=d.lock(rescue,15,false)||fight(d,['Thayan Warrior'],2,rescue).won;
  if(!intel)fight(d,['Thayan Warrior'],2,strike);d.rest();
  // The first four allied fronts already occupy four of ten ritualists.
  // Six remain able to contribute. Only lasting removal prevents a restart.
  const mages=Array.from({length:6},()=>enemy(d,'Mage'));let progress=0,blank=0,resets=0;
  for(let turn=0;turn<14&&progress<10;turn++){
    d.tick();const alive=mages.filter(x=>x.hp>0);if(alive.length<5)break;
    for(const i of d.choices(all)){
      const targets=alive.filter(e=>e.hp>0);if(!targets.length)break;
      const start=(i+turn)%targets.length;
      const local=[targets[start]];
      if(targets.length===6&&start<2)local.push(targets[1-start]);
      if(d.policy===0&&i===0&&turn===0&&control(d,i,local,{choke:false}))continue;
      offense(d,i,local,false,{round:turn+1,urgent:true});
    }
    const acting=mages.filter(e=>e.hp>0&&(!e.stopped||e.spell&&d.w.spells[e.spell]?.conc&&d.party[e.owner].con!==e.spell)).length;
    if(acting>=5){progress++;blank=0;}else if(++blank===2){progress=0;resets++;blank=0;}
    for(const e of mages)if(e.stopped)e.stopped--;
    if(!intel&&turn<3){const a=d.party[strike[0]];if(a.hp>0)a.hit(d.r.sum(2,6)+2,d.r);}
  }
  const halted=mages.filter(x=>x.hp>0).length<5&&progress<10;
  return out(Number(prisoner)/3+2*Number(halted)/3,intel,prisoner,halted);
}

export const earlyScenes=[doCarts,fungi,museum,raid,mountain,giants,machines,lostCity,storm,doomvault,giantSteading,plague,allies,breach,ritual];
import {barbsTest} from './barbs.mjs';
