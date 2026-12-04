/* Only the explicitly paid alternatives carry these feature markers. */
export const paidChoice=p=>p.officialPaidFeat??p.paidFeat;
export function resetTactical(a){
  a.special.tacticalCheck=false;a.special.bufferingStrike=false;
}
export function bufferingStrike(a,rolledWeaponDice){
  if(paidChoice(a.p)!=='Tactical Combatant'||a.special.bufferingStrike||rolledWeaponDice<=a.temp)return;
  if(a.barrierPool>0&&a.barrierPool===a.temp&&rolledWeaponDice<2*a.temp)return;
  a.special.bufferingStrike=true;a.temp=rolledWeaponDice;a.barrierPool=0;
}
export function honed(a,dc,total,dice){
  if(paidChoice(a.p)!=='Tactical Combatant'||total>=dc)return total;
  let n=total,spentWind=false;
  if(!a.special.tacticalCheck&&dc-n<=6){
    a.special.tacticalCheck=true;n+=dice.die(6);
  }
  if(n<dc&&a.wind){
    n+=dice.die(10);spentWind=true;
    if(n<dc&&!a.special.tacticalCheck&&dc-n<=6){a.special.tacticalCheck=true;n+=dice.die(6);}
  }
  if(spentWind&&n>=dc)a.wind--;
  return n;
}
export function plainAbility(a,dc,modifier,dice){
  const total=dice.die(20)+modifier;
  return (paidChoice(a.p)==='Tactical Combatant'?honed(a,dc,total,dice):total)>=dc;
}
export function feyGuidance(day,ids,skill,before){
  if(!before)return 0;
  for(const i of ids){
    const a=day.party[i];
    if(paidChoice(a.p)!=='Fey Pact'||a.hp<=0||a.rageOn)continue;
    if(a.con==='Fey Guidance'&&(a.special.guideUntil??0)<day.at)a.con='';
    if(a.con==='Fey Guidance'&&a.special.guideSkill===skill)return day.rd[i].die(4);
    if(a.con&&a.con!=='Fey Guidance')continue;
    if(['Persuasion','Deception','Intimidation'].includes(skill)&&
       !(day.w.window[day.id]===3||day.window===3))continue;
    const pay=a.can('Guidance');if(!pay)continue;a.pay('Guidance',pay);
    a.con='Fey Guidance';a.special.guideSkill=skill;a.special.guideUntil=day.at+10;
    return day.rd[i].die(4);
  }
  return 0;
}
export function honeyed(a,skill,dc,total,mod,floor,edge,boost,dice){
  if(paidChoice(a.p)!=='Fey Pact'||a.used.has('honeyed')||total>=dc||!['Persuasion','Deception'].includes(skill))return total;
  let next=dice.die(20);
  if(edge>0)next=Math.max(next,dice.die(20));else if(edge<0)next=Math.min(next,dice.die(20));
  next=Math.max(next,floor)+mod+boost-2*a.exhaust;
  if(next>=dc)a.used.add('honeyed');return next;
}
