/* One physical companion per source grant. Its hit points carry between encounters. */
import {wolfTurn} from './source_actions_delta2.mjs';
import {start as houndStart,injured as houndInjured} from './parity_hound.mjs';
import {splitCompanionHarm,startPetEncounter} from './tamer_commands.mjs';
export function encounterPets(day,opt,dice){
  const pets=[];
  for(const i of opt.ids){
    const a=day.party[i],pub=a.p.publication;if(!pub)continue;
    if(pub.parity?.hound){const dog=houndStart(day,i,opt.reach);if(dog)pets.push(dog);continue;}
    const wolf=pub.rules.some(r=>r.name==="Companion's Bond"&&r.actor==="independentInitiativeCompanion");
    if(!wolf&&!pub.chassis.pet)continue;
    if(wolf){
      const pb=a.p.pb,extra=Math.max(0,a.p.level-3);
      const maxHP=11+extra*6;const mod=2+Math.min(3,[4,8,12,16,19].filter(l=>a.p.level>=l).length);
      const pet=a.special.beastCompanion??={hp:maxHP,maxHP,ac:12+pb+(mod-2),biteMod:mod,react:true};
      pet.owner=i;pet.kind='wolf';pet.speed=40;pet.gap=opt.reach;pet.init=dice.die(20)+mod;
      pet.canSeeOwner=true;pet.ownerTookAttack=false;pet.distanceTo=()=>pet.gap;pet.packAllyAt=()=>!!pet.ally;
      pets.push(pet);
    }else{
      const m=pub.chassis.pet;
      startPetEncounter(a,opt.reach);
      const pet={owner:i,kind:'tamer',get hp(){return a.special.petHP;},set hp(h){a.special.petHP=h;},
        get present(){return a.special.summoned;},ac:m.ac,gap:opt.reach,reaction:true};
      pets.push(pet);
    }
  }
  day.pets=pets;return pets;
}
export function companionTurn(day,pet,foes,helpers,phase){
  if(!pet||pet.hp<=0)return 0;
  if(phase==='own'){pet.react=true;pet.gap=Math.max(5,pet.gap-pet.speed);}
  const a=day.party[pet.owner];
  pet.ally=(day.battleIds||[]).some(i=>day.party[i].hp>0&&(day.combatReach<=5||i===pet.owner&&a.special.ownerNear));
  return wolfTurn(day,pet.owner,pet,foes,helpers,phase);
}
export function intercept(day,enemy,ids,dice){
  if(!day.pets?.length||enemy.m.type==='object')return false;
  const possible=day.pets.filter(p=>p.hp>0&&(p.kind==='wolf'||(p.kind==='retained'?p.active:p.present))&&p.gap<=10&&ids.includes(p.owner)&&!(enemy.spriteCharm===day.party[p.owner]&&enemy.spriteCharm.special.petTurn<enemy.spriteUntil));
  if(!possible.length)return false;
  const roll=dice.die(ids.length+possible.length)-ids.length-1;if(roll<0)return false;
  const pet=possible[roll],m=enemy.m;
  if(!m.dice?.length||!m.hit)return false;
  for(let j=0;j<(m.swings||1)&&pet.hp>0;j++){
    let n=dice.die(20);if(pet.dodge||enemy.stingPoison||enemy.pixiePoison&&enemy.pixiePoison.special.petTurn<enemy.pixieUntil)n=Math.min(n,dice.die(20));
    if(n===1||n!==20&&m.hit+n<pet.ac)continue;
    const owner=day.party[pet.owner];
    const rolled=m.dice.reduce((sum,[q,h,f])=>sum+dice.sum(q*(n===20?2:1),h)+f,0);
    const beforeTemp=pet.kind==='hound'?Math.min(pet.temp,rolled):0;
    if(beforeTemp)pet.temp-=beforeTemp;
    const dealt=pet.kind==='hound'?rolled-beforeTemp:splitCompanionHarm(owner,pet,rolled,enemy.sight!==false&&owner.hp>0&&!owner.away);
    const oldHP=pet.hp;pet.hp=Math.max(0,pet.hp-dealt);
    if(pet.kind==='hound'){
      if(!pet.hp&&dealt-oldHP>=pet.maxHP)pet.dead=true;
      houndInjured(day,pet,enemy,rolled,day.parityHandlers);
    }
    if(!pet.hp&&owner.p.publication.chassis.ancient&&n!==20&&dice.die(20)+2+owner.p.pb>=5+dealt)pet.hp=1;
    if(!pet.hp&&pet.kind==='tamer'&&!owner.p.publication.chassis.ancient&&dealt-oldHP>=owner.p.publication.chassis.pet.hp)owner.special.petDead=true;
    if(!pet.hp&&pet.kind==='retained')pet.dead=dealt-oldHP>=pet.maxHP;
  }
  if(pet.kind==='tamer'&&pet.hp<=0&&day.party[pet.owner].p.publication.chassis.ancient)day.party[pet.owner].special.summoned=false;
  return true;
}
