// Fail a reuse attempt before it can change a saved location, a disclosed
// target, or a sibling branch reached after restoring an earlier clock.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import vm from "node:vm";
const part = (name) =>
  readFileSync(
    new URL("../tools/adventure_structures/" + name + ".inc", import.meta.url),
    "utf8",
  );
const box = vm.createContext({
  process: { env: { TRIAL_CASE: '{"mode":"sparse"}' } },
});
vm.runInContext(
  part("ledger") +
    `
const item=(id,holder=null,zone="a")=>({id,holder,zone});
const raw={encoded:1};
if(proven.has(Object.freeze(raw)))throw Error("foreign frozen object");
const base=new SlotLedger(new Map(["a","b","c","d"].map(x=>[x,item(x)])));
const edits=new SlotLedger(base);
edits.set("c",item("c",null,"west")).set("b",item("b",null,"east"));
const changed=Array.from(edits.changed(base),([id])=>id).join(",");
let reject=false;
try{edits.set("alien",item("alien"))}catch{reject=true}
const taking=new SlotLedger(edits);
taking.set("d",item("d","c"));taking.set("c",item("c","b"));
const giving=new SlotLedger(taking);
giving.set("d",item("d"));giving.set("c",item("c"));
const result=[changed,base.get("c").zone,reject,taking.held,giving.held,
              [...taking.changed(edits)].length,[...giving.changed(taking)].length];
`,
  box,
);
assert.deepEqual(Array.from(vm.runInContext("result", box)), [
  "b,c",
  "a",
  true,
  2,
  0,
  4,
  4,
]);

const w = vm.createContext({});
vm.runInContext(
  `
const ledger={},facts=new Map(),masks=new Map(),stores=new Map([[ledger,facts]]),
 memoryMasks=new Map([[ledger,masks]]);
let clock=0;
const now=()=>clock;
function known(a,t){return (facts.get(a)??[]).filter(v=>v.at<=t&&
   (v.validUntil===undefined||v.validUntil>t)&&!masks.get(a)?.includes(v.id))}
const decisionFact=x=>x.id;
` +
    part("knowledge") +
    `
 return Object.freeze(facts);
}
const a=Object.freeze([{at:1,id:"one",validUntil:3},{at:2,id:"two"}]);
const b=Object.freeze([{at:1,id:"other",validUntil:3}]);
facts.set('owner',a);
`,
  w,
);
const read = (expr) => vm.runInContext(expr, w);
assert.equal(read("projectDecision('owner').length"), 0);
assert.equal(read("clock=1;projectDecision('owner').join()"), "one");
assert.equal(read("projectDecision('guest').length"), 0);
assert(read("projectDecision('owner')===projectDecision('owner')"));
assert.equal(read("clock=2; projectDecision('owner').join()"), "one,two");
assert.equal(read("clock=3; projectDecision('owner').join()"), "two");
assert.equal(read("clock=1; projectDecision('owner').join()"), "one");
assert.equal(
  read("masks.set('owner',['one']);projectDecision('owner').length"),
  0,
);
assert.equal(
  read("facts.set('owner',b);projectDecision('owner').join()"),
  "other",
);
assert.equal(
  read(
    "masks.delete('owner');facts.set('owner',a);projectDecision('owner').join()",
  ),
  "one",
);
