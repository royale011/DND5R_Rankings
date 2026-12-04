/* A leap needs a hit and matching faces on the orb's own d8s. Roll the hit
   and those faces jointly. A natural critical doubles this damage pool. */
export function castOrb(e, {ac, count, boon, random, dmg, shiningTarget=-1, teamWindow}) {
  const roll = sides => 1 + Math.floor(random() * sides);
  let fueled = false;
  const victims = Math.min(count, e.targets, 1 + e.maxLeaps);
  for (let target = 0; target < victims; target++) {
    let d20 = roll(20);
    const flash=Boolean((e.teamNextAdvMask & (1<<target)) && !teamWindow?.guidingSpent);
    if(flash)teamWindow.guidingSpent=true;
    const supplied = !e.noAdv && Boolean(flash || e.teamAttackAdvMask & (1<<target) || shiningTarget===target);
    const farProne=Boolean(e.teamProneDisadvMask & (1<<target));
    if (farProne) {
      if(!supplied&&!e.edge)d20=Math.min(d20,roll(20));
    } else if (supplied) {
      // The next bounce is a fresh attack against its own actual target.
      if (!e.disadv&&!e.longThrowDisadv) {
        d20=Math.max(d20,roll(20));
        if(e.elf)d20=Math.max(d20,roll(20));
      }
    } else if (e.edge) d20 = Math.max(d20, roll(20));
    const armor = Math.floor(ac) + Number(random() < ac % 1);
    const naturalCritical = d20 >= (e.crit || 20);
    if (!naturalCritical && (d20 === 1 || d20 + e.bonus < armor)) {
      if (!boon) break;
      boon = false;
    }
    const crit=naturalCritical || Boolean(e.teamAutoCritMask & (1<<target));
    let faces = 0, duplicate = false, total = e.flat || 0;
    for (let i = 0; i < e.orbDice * (crit ? 2 : 1); i++) {
      const face = roll(8);
      const bit = 1 << face;
      duplicate ||= (faces & bit) !== 0;
      faces |= bit;
      total += face;
    }
    if (!fueled && e.oneRollRider) {
      for (const [n, s] of e.oneRollRider)
        for (let i = 0; i < n * (crit && e.oneRollRiderCrit !== false ? 2 : 1); i++) total += roll(s);
      fueled = true;
    }
    dmg[target] += total;
    if (!duplicate) break;
  }
  return boon;
}
