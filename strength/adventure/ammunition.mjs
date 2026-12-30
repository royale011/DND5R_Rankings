// Source-qualified ordinary arrow payment. Private scene authority only.
// The scene still proves the actual weapon, hands, turn/action and target.
import {readFileSync} from 'node:fs';
import {check} from './live_actor.mjs';
import {bindQuantityInventory} from './casting_inventory.mjs';
const rules=JSON.parse(readFileSync(new URL('./ammunition-rules.json',import.meta.url)));

export function bindArrowAmmunition({inventory,actor,session,catalog}){
  check(typeof catalog?.verifySource==='function','arrow payment needs the actual source catalogue');
  for(const row of Object.values(rules.rules))catalog.verifySource(row.ref);
  const payment=bindQuantityInventory({inventory,actor,session,definition:{unit:'Arrow|XPHB',
    uids:['Arrow|XPHB','Arrows (20)|XPHB'],sourceRefs:[rules.rules.ammunition.ref.sourceId,rules.rules.arrow.ref.sourceId,rules.rules.pack.ref.sourceId]}});
  return Object.freeze({view:()=>payment.view(),quote:request=>payment.quote(request),commit:ticket=>payment.commit(ticket),
    receipts:()=>payment.receipts(),
    recovery:Object.freeze({status:'unbound',sourceRef:rules.rules.ammunition.ref.sourceId,
      rule:'After a fight, spend 1 minute to recover half the ammunition used in that fight, rounded down; the rest is lost.',
      scope:'No recovery is performed here. Retain actual expenditure receipts and battle association; unavailable ready stock is not proof of permanent destruction.'})});
}
