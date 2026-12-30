// Only the referee has the coordinates. Listeners have a reason to investigate.
import assert from 'node:assert/strict';
import { track, cove } from './dens_board.mjs';
import { stream } from './contest_rounds.mjs';
import { decide } from './tabletop_choice.mjs';
export function sounds(h, mail) {
  const { clock, member, seed, rule } = h;
  const cfg = h.situation.signal;
  const d = stream(seed);
  const observations = [],
    events = [],
    orders = [];
  let warning = null,
    fallen = false;
  function publicEvent(kind, at) {
    observations.push({ kind, at, public: true });
  }
  function sound(kind, at, path, dice, factor) {
    const feet = rule.walk(path).feet,
      range = (dice[0] + dice[1]) * factor;
    const audible = feet <= range;
    events.push({ kind, at, source: path[0], dice, feet, range, audible });
    if (audible && cfg.style !== 'silent' && (cfg.style !== 'alarmOnly' || kind === 'alarm'))
      observations.push({ kind, at, public: false });
  }
  function begin(alarm) {
    assert.ok(!warning);
    warning = alarm;
    const c = alarm.call;
    const size = c.ds[0] + c.ds[1];
    assert.deepEqual(c.path.at(-1), track[66]);
    sound('alarm', alarm.at, c.path.concat(track.slice(67)), c.ds, c.radius / size);
    publicEvent('battle', alarm.at);
  }
  function attack(at, i) {
    assert.ok(warning && i >= 51 && i < cove);
    // One sound at the first impact of an exchange, including a miss.
    if (events.some((e) => e.kind === 'combat' && e.at === at)) return;
    const name = 'tabletop/clash/' + events.length;
    sound('combat', at, track.slice(i), [d(name, 6), d(name, 6)], cfg.volume);
  }
  function down() {
    if (!fallen) {
      publicEvent('fall', clock());
      fallen = true;
    }
  }
  function choose() {
    const cue = mail.cue();
    if (cue && mail.understood(cfg.responder) && !observations.some((e) => e.kind === 'request'))
      observations.push({ kind: 'request', at: cue.at, public: false });
    const a = member(cfg.responder).actor;
    const inventory = {
      slots: [...a.slots],
      door: a.prepared.has('Dimension Door'),
      veil: a.prepared.has('Invisibility'),
      word: a.prepared.has('Healing Word'),
      consent: mail.order().consent,
      spareTime: h.nightAt - clock() >= 300,
    };
    return decide(cfg.style, clock(), mail.order().limit, observations, inventory);
  }
  function record() {
    const decision = choose();
    orders.push({
      at: clock(),
      knowledge: observations.length,
      slots: [...member(cfg.responder).actor.slots],
      ...decision,
    });
    return decision;
  }
  return {
    begin,
    attack,
    down,
    choose,
    record,
    read: () => structuredClone({ events, observations, orders }),
  };
}
