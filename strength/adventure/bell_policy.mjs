// Decisions use sight, the enemy's own hand, and observed blows. A
// plausible rescuer is an estimate, not access to another character sheet.
import assert from 'node:assert/strict';

export const strategies = {
  wait:     {target:'bell',  action:'none'},
  guard:    {target:'bell',  action:'watch'},
  take:     {target:'bell',  action:'normal'},
  ready:    {target:'bell',  action:'normal', ready:true},
  release:  {target:'bell',  action:'release'},
  switch:   {target:'access',action:'normal'},
  cautious: {target:'access',action:'normal', ready:true},
  secure:   {target:'access',action:'release'},
  relay:    {target:'relay', action:'normal'}
};

export function approach(gap,travel,pinned) {
  const feet=Math.max(0,gap-5);
  return {feet,reachable:feet<=travel && !(feet>0&&pinned)};
}

export function consider({strategy,knowsBell,knowsRod,observed,choices,blade,travel,spent,melee}) {
  assert.ok(Object.hasOwn(strategies,strategy));
  const cfg=strategies[strategy];
  const bell=knowsBell&&choices.find(x=>x.chime);
  const rod=choices.find(x=>x.rod&&(knowsRod||observed.has(x.id)));
  const pinned=choices.some(x=>x.feet<=5);
  const window=melee?(pinned?5:travel+5):120;
  const options=bell?choices.filter(x=>x.id!==bell.id&&Math.abs(x.at-bell.at)<=35):[];
  const access=!!bell&&approach(bell.feet,travel,pinned).reachable;
  const free=blade==='empty'||blade==='dagger'&&cfg.action==='release';
  const canTake=access&&!spent&&free&&cfg.action!=='none'&&cfg.action!=='watch';
  const shift=!!(bell&&rod&&rod.id!==bell.id&&rod.feet<=window&&options.length&&
    (cfg.target==='relay'||cfg.target==='access'&&!canTake));
  return {bell:bell?.id??null,rod:rod?.id??null,backup:options.map(x=>x.id).sort(),access,canTake,shift};
}

// One manipulation is available alongside movement/action; handling
// a second object on the same turn consumes the action. Releasing the
// dagger for free is explicitly a different ruling.
export function handling({strategy,hand,spent,before,reachable}){
  const cfg=strategies[strategy];
  assert.ok(cfg&&['empty','dagger'].includes(hand));
  if(cfg.action==='none'||!reachable)return 'leave';
  if(cfg.action==='watch'||spent)return 'cover';
  if(hand==='empty')return 'pick';
  if(cfg.action==='release')return 'release-pick';
  return before?'utilize':'stow';
}
