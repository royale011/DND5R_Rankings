/* Non-damage spell interactions shared by the adventure and field scenes. */
export function barbs(day,die,owner,roll,visible){
  if(day.policy===2)return roll;
  for(const i of visible){
    const a=day.party[i];
    if(!a.react||a.hp<=0||!a.prepared.has('Silvery Barbs'))continue;
    const q=a.can('Silvery Barbs',0,{offTurn:i!==owner});
    if(!q)continue;
    a.pay('Silvery Barbs',q);a.react=false;
    // The source of the original successful roll is an enemy. The caster
    // is a different creature and can receive the next-test advantage.
    a.special.barbsAdv=(a.special.ownerTurns||0)+10;
    return Math.min(roll,die.die(20));
  }
  return roll;
}
export function spendBarbsAdv(a){
  if(!a.special.barbsAdv||a.special.barbsAdv<=(a.special.ownerTurns||0))return false;
  a.special.barbsAdv=0;return true;
}
