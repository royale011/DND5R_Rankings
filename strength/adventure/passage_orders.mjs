// Only the active character knows their own offer. Nobody in 11c sees a pillar.
import { route, stoppedHere } from './exit_orders.mjs';

export function passage(order, clock, id, here, carrying, offer, lastAttempt) {
  const normal = route(order, clock, id, here.room, here.pillars ?? [], carrying, offer);
  if (carrying || here.room !== '13') return normal;
  if (stoppedHere(here)) return 'exit';
  if (!offer || normal !== 'work') return normal;
  // Separate diagnostic. Walk on the last *scheduled* attempt even if it fails.
  // No information about whether anyone will get another turn is available.
  if (clock === lastAttempt) return 'work-and-walk';
  return 'work-and-listen';
}
