// Goal selectors for a *new* audit. Archive replays still import their own editions.
// Native snapshots are regenerated and compared with review_scope.py --compare.
import {cardContract as archived} from './card_contracts.mjs';
import {cardContract as current, seagrowContract} from './current_contracts.mjs';
import {cardContract as breach} from './breach_contract.mjs';
import {fireRescue} from './fire_rescue.mjs';

function freeze(o) {
  if (o && typeof o === 'object' && !Object.isFrozen(o)) {
    Object.values(o).forEach(freeze);
    Object.freeze(o);
  }
  return o;
}
const native = freeze({
  '1A': {
    id: "1A",
    sourceRef: "docs/work-notes/tier-adventure-days/cards.md:L9",
    reviewRef: "docs/work-notes/2026-12-09-adventure-task-review.md: 1A",
    chapterRef: "5etools-src/data/adventure/adventure-pabtso.json: Barthen and Sildar",
    counterconditions: "The recipient takes possession of this intact wagon at the village.",
    parts: [
      {"id":"cargo","weight":[75,1],"test":["ever",["all",["receive","supply-wagon","barthen"],["at","barthen","village"],["at","provisions","village"],["heldBefore","provisions","supply-wagon"],["state","supply-wagon","cargo","intact"]]]},
      {"id":"guide","weight":[25,1],"test":["ever",["all",["arrive","guide","village"],["living","guide"]]]},
    ],
  },
  '2D': {
    id: "2D",
    sourceRef: "strength/adventure/respite-card.md",
    reviewRef: "docs/work-notes/2026-12-09-adventure-task-review.md: 2D",
    chapterRef: "5etools-src/data/adventure/adventure-drde-bts.json: Rescue the Villagers",
    counterconditions: "Actual living arrivals; no authored collapse. Both gems acquired is not installation.",
    parts: [
      {"id":"rescues","weight":[65,1],"test":["mean",["all",["ever",["all",["arrive","pinned","fire-safe"],["state","pinned","vitality","alive"]]],["at","pinned","fire-safe"],["state","pinned","vitality","alive"]],["all",["ever",["all",["arrive","unconscious","fire-safe"],["state","unconscious","vitality","alive"]]],["at","unconscious","fire-safe"],["state","unconscious","vitality","alive"]],["all",["ever",["all",["arrive","kitchen","fire-safe"],["state","kitchen","vitality","alive"]]],["at","kitchen","fire-safe"],["state","kitchen","vitality","alive"]]]},
      {"id":"vane","weight":[35,1],"test":["all",["all",["state","B6-gem","cove-return","on-time"],["at","B6-gem","vane"],["state","B6-gem","mount","installed"]],["all",["state","B13-gem","cove-return","on-time"],["at","B13-gem","vane"],["state","B13-gem","mount","installed"]]]},
    ],
  },
});

const paths = freeze({
  '1A': 'wagon_edition.py',
  '1B': 'fungi_goals.mjs',
  '1E': 'recovery_report.py',
  '2D': 'fire_receipt.py',
  '3D': 'breach_contract.mjs',
  '4D': 'passage_score.py',
});

// A pressure control must be explicitly requested and is not a route to a better result.
export function reviewGoal(id, level, variant = 'main') {
  if (!['main', 'archive'].includes(variant)) throw Error('unknown goal version');
  const previous = archived(id, level);
  const live = id === '1B' ? seagrowContract({native:true}) :
    id === '3D' ? breach(id, level) :
    id === '2D' ? fireRescue(native[id]) :
    Object.hasOwn(native,id) ? native[id] : current(id,level);
  const namesAndWeights = c => JSON.stringify(c.parts.map(p => [p.id,p.weight]));
  if (namesAndWeights(live)!==namesAndWeights(previous)) throw Error('unreviewed weights');
  // Neither reading a theft log alone nor defending the Rod without
  // a witnessed resolution certifies the new 18th-level mission.
  if (variant === 'main' && id === '4E' && level === 18) {
    const [pursuit, secret] = live.parts;
    const intercepted = ['ever', ['all',
      ['state','Kas','sanctum','defeated'],
      ['state','artifact','sanctum','secured-by-party'],
      ['state','party','ritual-location','confirmed-from-Kas']]];
    const followed = ['ever', ['all',
      ['state','Kas','sanctum','escaped-without-rod'],
      ['state','artifact','sanctum','secured-by-party'],
      ['state','party','Kas-trail','verified-outlook-to-ridge']]];
    return freeze({id,variant,source:'sanctuary_branch.py',independent:true,
      parts:[{...pursuit,test:['any',pursuit.test,intercepted,followed]},secret],monitor:null});
  }
  const source = variant === 'archive' ? 'card_contracts.mjs' : paths[id] ?? 'current_contracts.mjs';
  // These independent replay methods certify actual group location or a
  // compatible simultaneous retreat. A generic monitor alone cannot do so.
  const independent = variant === 'main' && ['1E','4D'].includes(id);
  return freeze({id,variant,source,independent,parts:(variant==='archive'?previous:live).parts,
    monitor:independent ? null : variant==='archive'?previous:live});
}

export function domains(variant='main') {
  const list=[];
  for(let t=1;t<=4;t++)for(const q of 'ABCDE'){
    const k=t+q;
    for(const level of k==='4E'?[17,18,19,20]:[null]){
      const goal=reviewGoal(k,level,variant);
      list.push({id:k,level,source:goal.source,independent:goal.independent,
        parts:goal.parts.map(({id,weight,test})=>[id, weight,
          test[0]==='mean'?test.length-1:test[0]==='members'&&test[1]==='mean'?test[3]:1])});
    }
  }
  return list;
}
