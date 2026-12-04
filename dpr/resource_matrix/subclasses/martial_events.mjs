/* Optional rules used by subclass candidates. The unmodified chassis consumes
   no additional random numbers. Dice use the base simulator's pool notation. */
export function saveProbability(event, statBonus, targetIndex, marked=false) {
  if(event.teamAutoFailMask & (1<<targetIndex))return 1;
  if(targetIndex===0 && event.firstSaveFailProbability!==undefined)return event.firstSaveFailProbability;
  const base = penalty => Math.min(1, Math.max(0, (event.dc - statBonus + penalty - 1) / 20));
  const die = targetIndex === 0 ? (event.savePenaltyDie || 0) : 0;
  let probability = 0;
  for (let i=1; i<=Math.max(1,die); i++) {
    let p = base(die ? i : 0);
    if(die && event.savePenaltyChance!==undefined)p=event.savePenaltyChance*p+(1-event.savePenaltyChance)*base(0);
    const restrained=Boolean((event.teamDexDisadvMask|event.teamSaveDisadvMask) & (1<<targetIndex));
    if ((marked || event.saveDisadv || restrained) && !(restrained && event.saveAdv)) p = 1-(1-p)**2;
    if (targetIndex === 0 && event.saveReroll) p += (1-p)*p;
    probability += p / Math.max(1,die);
  }
  return probability;
}

export function chanceRoll(value, rand) {
  return value === undefined || value >= 1 || (value > 0 && rand() < value);
}

export function extraAttackDie(value, rand) {
  if (!value) return 0;
  const [count,sides] = Array.isArray(value) ? value : [1,value];
  let total = 0;
  for(let i=0;i<count;i++) total += 1 + Math.floor(rand()*sides);
  return total;
}

export function prepareRiders(event, pool) {
  const specs = !event.onceBonus ? [] : Array.isArray(event.onceBonus) ? event.onceBonus : [event.onceBonus];
  return specs.map(item => {
    const spec = typeof item === "number" ? {flat:item} : item;
    return {...spec, value:pool(spec.dice), critical:pool(spec.dice,spec.crit===false?1:2)};
  });
}

export function attackRiders(e, ctx) {
  let extra = 0;
  for(const rider of e.bonuses) {
    if(Boolean(rider.afterAttack)!==Boolean(ctx.afterAttack))continue;
    if(rider.requiresAdvantage && !ctx.advantage)continue;
    const key = rider.key || "first-bonus";
    if (!rider.eachHit && ctx.used.has(key)) continue;
    let available=rider.charges??Infinity;
    if(rider.pairCharges){
      // With an odd pool, an already committed two-combat allocation gives
      // the spare die to one of the two combats, including when every roll misses.
      const budget=key+"@pair";
      ctx.charges[budget]??=Math.floor(rider.pairCharges/2)+(ctx.random()<.5?1:0);
      available=ctx.charges[budget];
    }
    if ((ctx.charges[key]||0) >= available) continue;
    if (rider.sneak && !ctx.sneak || rider.wounded && !ctx.wounded) continue;
    if (rider.chance!==undefined && !chanceRoll(rider.chance, ctx.random)) continue;
    ctx.used.add(key);
    ctx.charges[key]=(ctx.charges[key]||0)+1;
    if (rider.dc && !(rider.teamAutoFailMask & (1<<(ctx.target??0))) && ctx.random()>=saveProbability(rider,ctx.saves[rider.stat],ctx.target??0)) continue;
    const dealt=(ctx.crit ? rider.critical : rider.value).roll() + (rider.flat||0);
    extra+=dealt;
    if(rider.blindingDC && !ctx.blinded && ctx.sight &&
       ctx.random()<saveProbability({...rider,dc:rider.blindingDC,stat:"cha"},ctx.saves.cha,ctx.target)){
      ctx.blinded=true;
    }
    if(rider.deployedActor)ctx.unitRider=(ctx.unitRider||0)+dealt;
  }
  return extra;
}
