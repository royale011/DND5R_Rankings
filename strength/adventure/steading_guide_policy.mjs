import {cardContract} from './card_contracts.mjs';
import {evaluateObjectives} from './objectives.mjs';

// Bind the reviewed outcome expression to the existing camp liaison, not to
// the sender or a fabricated generic receiver. No changes to the weights.
const source = cardContract('3A');
const bind = x => Array.isArray(x) ? x.map(bind) : x==='locator-recipient' ? 'camp-guide-01' : x;
const bound = {...source, parts: source.parts.map(p=>({...p,test:bind(p.test)}))};

export function assessSteadingGuide(t) {
  const {state} = t.result();
  const missing=state.material.flatMap(g=>[
    ...(state.forces.every(f=>f.halted||f.passed.length)?[]:[{...g,part:'stopped'}]),
    ...(state.mapReceipt?[]:[{...g,part:'locator'}]),
  ]);
  return evaluateObjectives(t.session,bound,{missing});
}
