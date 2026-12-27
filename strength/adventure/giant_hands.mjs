import {createHash} from 'node:crypto';
import {EPS,reachDistance} from './steading_geometry.mjs';

export function arsenal(version, id, seed, giant) {
  if (version === 'XMM') return giant ? Infinity : 3;
  if (version === 'reach') return giant ? 0 : 1;
  if (version !== 'MM') throw Error('unsupported march');
  const bytes = createHash('sha256').update(JSON.stringify(['ammo', seed, id])).digest();
  return 2 + (bytes[0] % 4) + (bytes[1] % 4);
}

export function plan(r, target, version, opportunity = false) {
  const giant = r.kind === 'Hill Giant', current = version === 'XMM';
  if (!giant && r.kind !== 'Ogre') throw Error('not an enrolled giant or ogre');
  const dist = reachDistance(r, target);
  const close = dist <= (giant ? 10 : 5) + EPS;
  const count = giant && !opportunity && (current || close) ? 2 : 1;
  if (close) {
    if (!r.items.some(t=>t.name==='Greatclub' && t.held)) return null;
    return {name: giant && current ? 'Tree Club' : 'Greatclub', dist, dice: giant ? 3 : 2,
      die: 8, ranged: false, long: false, count};
  }
  if (opportunity || dist > (giant ? 240 : 120) + EPS || !(r.reserve > 0)) return null;
  const name = !giant ? 'Javelin' : current ? 'Trash Lob' : 'Rock';
  return {name, dist, dice: giant && !current ? 3 : 2, die: giant ? 10 : 6, ranged: true,
    long: dist > (giant ? 60 : 30) + EPS, count};
}

export function condition(action, target, log, round) {
  if (action === 'Tree Club' && ['T','S','M','L'].includes(target.size)) {
    target.actor.prone = true;
    log({action:'knocked-prone',id:target.id,round});
  }
  if (action === 'Trash Lob') {
    target.poisonThrough = target.turn + 1;
    log({action:'poisoned',id:target.id,round,through:target.poisonThrough});
  }
}

export function poisoned(r) {
  return r.poisonThrough !== undefined && r.turn <= r.poisonThrough;
}

export function finish(r, log) {
  if (r.turn === r.poisonThrough) {
    delete r.poisonThrough;
    log({action:'poison-cleared',id:r.id,turn:r.turn});
  }
}
