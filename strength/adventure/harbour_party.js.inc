const use = h.situation.rendezvous;
const corner = use === 'wall' ? M - 1 : 106;
let watchAt = null,
  observed = null,
  assessed = false;
function incoming(point, id) {
  if (!joined || !able(R) || loc(R) < 106 || loc(R) >= M || loc(S) >= M || loc(S) < 80) return;
  if (!visible(loc(R), loc(S)) || !lane(point, track[loc(R)], loc(R))) return;
  if (observed === clock()) return;
  observed = clock();
  bark.push({ op: 'incoming', at: clock(), from: loc(R), target: loc(S), attacker: id });
}
function stay() {
  if (loc(R) < 106 || loc(R) >= M || !seen || known !== null || !visible(loc(R), loc(S))) return false;
  const cue = message.cue();
  const data = {
    moving: true,
    past: loc(S) >= M,
    freshRequest: !!(cue && cue.at === clock() && message.understood(R)),
    exposed: loc(S) >= 80 && loc(S) < M,
    observedAttack: observed === clock(),
    able: able(R),
    lastWatch: watchAt,
    now: clock(),
  };
  if (use === 'wall' || use === 'bend') return false;
  if (observe(data) !== 'observe') return false;
  watchAt = clock();
  bark.push({ op: 'look', at: clock(), from: loc(R), target: loc(S), data });
  return true;
}
function evaluate() {
  if (assessed || watchAt === null || known === null || !visible(loc(R), known) || known !== loc(S)) return;
  assessed = true;
  const path = [];
  let carry = 0;
  for (let k = loc(R); k > known; k--) {
    const step = k === loc(R) ? { feet: 0, carry: 0 } : rule.cost(track[k + 1], track[k], carry);
    carry = step.carry;
    const clear = visible(loc(R), k);
    path.push({
      step: step.feet,
      observed: clear,
      visible: clear && visible(k, known),
      gap: rule.distance(track[k], track[known]),
    });
    if (!clear) break;
  }
  const caster = pilot.identity === 'Bard';
  const data = {
    path,
    pace: actor.p.speed,
    hasWord: caster && actor.prepared.has(word) && !healed,
    first: actor.slots[0] ?? 0,
    canDash: true,
    canAct: true,
    canSpeak: true,
    freeHand: h.freeHand(R),
    burden: h.load(R) < 15 * h.strength(R),
    consent: message.order().consent,
    fourth: actor.slots[3] ?? 0,
    door: caster && cfg.jump && actor.prepared.has(door),
    canLand: rule.distance(track[known + 1], track[cove]) <= 500,
  };
  const choice = reach(data);
  bark.push({ op: 'assessment', at: clock(), from: loc(R), target: known, data, choice });
  if (use !== 'pursue' && choice.mode === 'withdraw') withdrawn = true;
}
