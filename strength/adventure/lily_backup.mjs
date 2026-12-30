// Observed injuries, actual ally resources and a secured, unopposed site.
// The original ceiling remains an explicit diagnostic and never enters consent.
import assert from 'node:assert/strict';
export const styles = ['capacity', 'care', 'watch', 'ready', 'continue', 'stop', 'oneRisk', 'last'];
export function responder(who, worker) {
  const candidates = [];
  for (const healer of who.actors) {
    if (healer === worker || healer.hp <= 0) continue;
    for (const action of ['lay', 'light', 'spark', 'focus']) {
      const modifier = healer.card.stat[4];
      if (healer.stock[action] > 0 && (['lay', 'light'].includes(action) || modifier >= 0)) {
        candidates.push({ healer, action, rank: 0 });
      }
    }
    for (const spell of ['Cure Wounds', 'Healing Word']) {
      const option = who.options(healer, spell, 1)[0];
      if (option && 2 * option[0] + healer.card.access[spell] > 0) {
        candidates.push({ healer, spell, rank: option[1] === 'freeWord' ? 0 : option[0] });
      }
    }
  }
  return (
    candidates.sort((a, b) => a.rank - b.rank || Number(a.healer.id) - Number(b.healer.id))[0] ??
    null
  );
}
export function willing(who, a) {
  const style = who.plan;
  assert.ok(styles.includes(style));
  if (style === 'capacity') return a.hp > 24;
  // A high reserve case has a separate factual check in the adapter. It
  // can depend on injury history, never on a future die or hidden DC.
  if (a.hp * 4 > 3 * a.card.hp) return true;
  if (style === 'care' || !who.beforeNext || who.limit - who.now < 12 || !responder(who, a))
    return false;
  if (style === 'continue') return true;
  if (style === 'oneRisk') return !who.rescueSpent;
  if (style === 'stop' && who.rescueSpent) return false;
  if (style === 'last') return !who.rescueSpent && a.hp > (who.observed ?? 0);
  return a.hp * 2 > a.card.hp && (style === 'ready' || a.hp > (who.observed ?? 0));
}
export function hit(who, worker, damage) {
  assert.ok(
    worker.hp > 0 &&
      worker.card.hp >= 32 &&
      Number.isSafeInteger(damage) &&
      damage > 0 &&
      damage <= 24,
  );
  const previous = worker.hp;
  who.observed = Math.max(who.observed ?? 0, damage);
  worker.hp = Math.max(0, worker.hp - damage);
  worker.rev++;
  who.used.injury += damage;
  if (worker.hp) return;
  assert.ok(who.beforeNext && damage - previous < worker.card.hp);
  if (who.strengthEffect?.owner === worker.id) who.strengthEffect = null;
  who.rescueSpent = true;
  const help = responder(who, worker);
  assert.ok(help && help.healer.hp > 0 && help.healer !== worker);
  const start = who.now;
  const paid = help.spell
    ? who.single(help.healer, worker, help.spell)
    : who.power(help.healer, worker, help.action);
  assert.ok(paid && worker.hp > 0 && who.now === start + 6);
  who.note(
    'recovered-immediately',
    worker.id,
    help.healer.id,
    help.spell ?? help.action,
    previous,
    damage,
  );
}
