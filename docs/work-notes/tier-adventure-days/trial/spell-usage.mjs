/* Optional observation of payment, including actions before/after a long rest.
   A WeakMap follows the original adventurer and never modifies the dice stream. */
const observed=new WeakMap();
const simultaneous=new WeakMap();
export function countPayment(actor,spell){
  if(spell==='Holy Nova'&&globalThis.trackHolyNova){
    observed.set(actor,(observed.get(actor)||0)+1);
    if(actor.con==='Spirit Guardians'&&actor.special.guardiansTurn===(actor.special.ownerTurns??-1))
      simultaneous.set(actor,(simultaneous.get(actor)||0)+1);
  }
}
export function usesOf(actor){return observed.get(actor)||0;}
export function jointUses(actor){return simultaneous.get(actor)||0;}
