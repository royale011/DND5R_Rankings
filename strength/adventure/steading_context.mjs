// Private, source-installed hooks: no new Actor or resource authority.
const bindings=new WeakMap();
export function bindSteadingActor(actor,context){if(bindings.has(actor)||!context)throw Error('duplicate Steading Actor');bindings.set(actor,context);}
export const steadingConcentration=(actor,amount,dice)=>bindings.get(actor)?.concentration(amount,dice);
export const steadingHpFloor=(actor,next,dead)=>bindings.get(actor)?.hpFloor(next,dead);
export const steadingShortConcentration=actor=>bindings.get(actor)?.shortConcentration();
