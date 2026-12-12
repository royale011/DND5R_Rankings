// Authority side only. native.mjs is emitted beside this file in the edition, not in the source tree.
import {createHash} from 'node:crypto';
import {Actor} from './native.mjs';

export function check(x, message) { if (!x) throw new Error(message); }
function canonical(x) {
  if (x instanceof Set) return [...x].sort().map(canonical);
  if (Array.isArray(x)) return x.map(canonical);
  if (x && typeof x === 'object') return Object.fromEntries(Object.keys(x).sort().filter(k => x[k] !== undefined).map(k => [k, canonical(x[k])]));
  return x;
}
export const digest = x => createHash('sha256').update(JSON.stringify(canonical(x))).digest('hex');
const names = x => [...x].sort();
const sameSet = (a,b) => digest(names(a)) === digest(names(b));

// inventory.read() -> {revision,held,freeHand,canSpeak}; held is actual custody.
// inventory.allows(spell, componentDescriptor, grant) checks this particular route.
// No inventory method can authorize preparation or create a spell slot.
export function nativeBridge({actor:a, dice, access, descriptor, inventory, gaps}) {
  check(a instanceof Actor && ['Cleric','Rogue'].includes(a.p.cls) && a.p.level === 5 && !a.p.short && !a.p.publication, 'unreviewed Actor chassis');
  const id = a.p.adventureActorId;
  function snapshot() {
    const inv = inventory.read();
    const {revision:inventoryRevision,...visibleInventory}=inv;
    // Allowlist, not object spread: no profile, world, scenario, plan cache or effect DB.
    const state = canonical({hp:a.hp, dead:a.dead, incapacitated:a.hp <= 0, temp:a.temp, hd:a.hd,
      slots:a.slots, maxSlots:a.p.slots, prepared:names(a.prepared), arcanum:names(a.arcanum), used:names(a.used), con:a.con,
      channel:a.channel, spent:a.spent, slotTurn:!!a.slotTurn, rageOn:a.rageOn, bonus:a.bonus, reaction:a.react,
      surge:a.surge, dawn:a.dawn, exhaust:a.exhaust, mod:a.p.mod, stat:a.p.stat,
      advantage:a.p.adv,checkFloor:a.p.floor,inventory:visibleInventory});
    return {version:digest([id,access()?.revision ?? 0,state,inventoryRevision]),state};
  }
  function enumerate({claim}, s) {
    if (s.version !== snapshot().version || !claim || a.hp <= 0 || a.dead) return [];
    const {spell,route} = claim;
    const g = access()?.grants.find(x => x.resource === spell && x.route === 'prepared' &&
      (x.acquisition === 'acquired' || (x.acquisition === 'class-list' && access().classListPrepared.includes(spell))));
    if (!g || !a.prepared.has(spell) || a.arcanum.has(spell)) return [];
    if (!['slot','ritual'].includes(route)) { gaps.add(`unsupported payment:${route}`); return []; }
    const d = descriptor(spell,{route}), def = a.w.spells[spell];
    if (!d?.rules || !def || d.rules.level !== def.level || !inventory.allows(spell,d.components,g)) return [];
    const result = [];
    function offer(min) {
      // No material override, no synthetic off-turn permission. Actor.can also sees native feature/item precedence.
      const pay = a.can(spell,min,{ritual:route === 'ritual'});
      if (!pay) return;
      if (pay[0] !== route) { if (!['slot','ritual'].includes(pay[0])) gaps.add(`unsupported native route:${spell}:${pay[0]}`); return; }
      const rank = pay[1];
      if (route === 'slot' && (rank !== min || !(a.slots[rank-1] > 0))) return;
      result.push({path:`${route}:${rank}`,cost:{spell,route,rank}});
    }
    if (route === 'ritual') { if (d.rules.ritual && def.ritual) offer(def.level); }
    else for (let r=Math.max(1,def.level); r<=a.slots.length; r++) if (a.slots[r-1]>0) offer(r);
    return result;
  }
  function commit(req,ticket) {
    const s = snapshot();
    if (s.version !== ticket.expectedVersion) return false;
    const q = enumerate(req,s).find(q => q.path === ticket.path && digest(q.cost) === digest(ticket.cost));
    if (!q) return false;
    const {spell,route,rank} = q.cost, before = a.slots.slice(); // assertion evidence, never a payment ledger
    check(before.every(x => Number.isInteger(x) && x>=0),'invalid native balance');
    if (!a.pay(spell,[route,rank])) return false;
    check(a.slots.every((v,i) => v>=0 && v === before[i]-Number(route==='slot' && i===rank-1)), 'native payment invariant');
    return true;
  }
  function bound() {
    const b = a.w.adventurePrepared[id];
    return sameSet(a.prepared,b.prepared) && sameSet(a.arcanum,b.arcanum);
  }
  function finishRest({kind,actorId,expectedVersion,actionId}) {
    if (!['short','long'].includes(kind) || actorId!==id || expectedVersion!==snapshot().version || a.dead || a.hp<=0 || !bound()) return {ok:false};
    a.rest(kind==='long',dice);
    // This bridge is called only after a real elapsed rest. A spell-slot payment
    // earlier in the preceding turn cannot block the new turn after that period.
    a.slotTurn=false;
    check(bound(),'native rest changed preparation');
    return {ok:true,recovery:{method:`Actor.rest(${kind==='long'},dice)`,actionId,prepared:names(a.prepared)}};
  }
  function bindCommitted(state) {
    check(state === access() && state.actorId === id && bound(),'not the current committed planner state');
    a.w.adventurePrepared[id]={prepared:[...state.prepared],arcanum:[...state.arcanum]};
    a.prepared = new Set(state.prepared); a.arcanum = new Set(state.arcanum);
  }
  return {snapshot,enumerate,commit,finishRest,bindCommitted};
}
