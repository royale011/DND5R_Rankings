// The day names are for the referee. A decision receives only local evidence.
// Each column classifies a specific opportunity, never every action in a mission.
import assert from 'node:assert/strict';
import {cardContracts,cardContract} from './card_contracts.mjs';
import {decide} from './retry_rules.mjs';

const catalogue = {
  '1A': [['guide','stabilize-guide','live']],
  '1B': [['smoke','clear-vent','progress'],['supplies','delivery','window']],
  '1C': [['handoff','investigate','unknown'],['handoff','unlatch','clear'],['escape','climb-vent','live']],
  '1D': [['villagers','rear-diversion','spent'],['villagers','front-diversion','spent']],
  '1E': [['entrance','force-door','live'],['retreat','reopen','window']],
  '2A': [['relic','recover','live'],['evacuations','admit','window']],
  '2B': [['control','speak-name','changed'],['lanes','cross','window']],
  '2C': [['witnesses','recall','unknown'],['correction','submit','changed']],
  '2D': [['vane','hide','clear'],['vane','unlock','live'],['rescues','rescue','live']],
  '2E': [['nodes','disrupt','live'],['follow-up','authorize','changed']],
  '3A': [['locator','search','unknown'],['stopped','intercept','window']],
  '3B': [['supply','deliver','progress'],['regional-source','treat-infection','changed']],
  '3C': [['route','ritual','changed'],['ships','intercept','window']],
  '3D': [['opener','dance','progress'],['seal','fold','window']],
  '3E': [['stop','ritual','progress'],['prisoners','escort','live']],
  '4A': [['dragon','unbind','live'],['quest-item','pass','window']],
  '4B': [['trade','urge','cooldown'],['hostage','urge','cooldown'],['hostage','unlock','live']],
  '4C': [['main','transport','progress'],['guards','evacuate','live']],
  '4D': [['workshop','dispel-pillar','live'],['retreat','withdraw','live']],
  '4E.17': [['fragment','search-office','unknown']],
  '4E.18': [['pursuit','give-chase','window'],['secret','observe','unknown']],
  '4E.19': [['location','ask-Vaeve','unknown'],['Miska','dispel-glyph','live']],
  '4E.20': [['banishment','ring-chime','window']],
};

export const bindings = Object.freeze(Object.entries(catalogue).flatMap(([key,activities])=>{
  const [id,level]=key.split('.');
  const card=cardContract(id,Number(level));
  return activities.map(([part,action,kind])=>{
    assert.ok(card.parts.some(x=>x.id===part));
    return Object.freeze({key,part,action,kind});
  });
}));
assert.deepEqual(new Set(bindings.map(x=>x.key.split('.')[0])),new Set(Object.keys(cardContracts)));
export function bind(key,part,action) {
  const row=bindings.find(b=>b.key===key && b.part===part && b.action===action);
  assert.ok(row,'unreviewed retry');
  // The same controller is used for either party. No party or class switch.
  return function next(last, current) {
    const {kind}=row;
    const count=current.count;
    const input={...current,action};
    if(count && last?.signal==='failure') {
      if(kind==='spent')return 'lost';
      if(kind==='unknown')return 'unknown';
      if(kind==='progress'||kind==='changed')return 'reassess';
      if(kind==='cooldown' && current.reopenAt==null)return 'reassess';
    }
    if(kind==='window' && current.by==null)return 'reassess';
    if(kind==='live' && current.pressure==='clear')return 'reassess';
    return decide(last,input);
  };
}
