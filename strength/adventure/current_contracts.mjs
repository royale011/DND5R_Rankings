// Entry point for new evaluations. The pre-2026-12-18 contracts are also
// embedded in signed editions of unrelated adventures. Leave them intact.
import {cardContracts as original, cardContract as historical} from './card_contracts.mjs';

const freeze = value => {
  if (value && typeof value === 'object' && !Object.isFrozen(value)) {
    for (const child of Object.values(value)) freeze(child);
    Object.freeze(value);
  }
  return value;
};

const old = historical('1B');
const [approach, smoke, supplies] = old.parts;
if (supplies.id !== 'supplies' || supplies.weight[0] !== 65 || supplies.weight[1] !== 2)
  throw Error('unreviewed Seagrow contract');

function seagrow(donor, midnight) {
  const exchange = ['all', ['receive', 'supplies', '$member'], ['gave', 'supplies', donor]];
  if (midnight) exchange.push(['before', 'supply-window']);
  // Receive and give must belong to the SAME committed event. The award
  // survives later custody changes; merely waking or offering is insufficient.
  const gift = {...supplies, test: ['members', 'any', 'party', 0, ['ever', exchange]]};
  return freeze({...old, condition: midnight ? 'midnight-pressure' : 'actual-gift',
    goalRef: 'docs/work-notes/2026-12-18-seagrow.md',
    chapterRef: '5etools-src/data/adventure/adventure-dosi.json: Ending This Chapter',
    counterconditions: 'Report later custody, return to Tarak and the project deadline separately.',
    parts: [approach, smoke, gift]});
}

const current = seagrow('myconid',false);
const printed = seagrow('Sinensa',false);
const pressure = seagrow('Sinensa',true);
export const cardContracts = freeze({...original, '1B': current});

export function cardContract(id,level) {
  return id === '1B' ? current : historical(id,level);
}

export function seagrowContract({native=false,midnight=false}={}) {
  if(typeof native !== 'boolean' || typeof midnight !== 'boolean')throw Error('invalid 1B condition');
  if(native)return midnight ? pressure : printed;
  return midnight ? old : current;
}
