// These counters are diagnostics only. Neither controller can read them.
// A different threshold anywhere invalidates both paired continuations.
let checking;
export function checkBoth(){checking={changed:false,checks:0,distances:0};}
export function stopBoth(){const summary=checking;checking=null;return summary;}
export function sameUse(primary,other,limit) {
  if (!checking)return primary;
  checking.checks++;
  if(primary!==other){
    checking.distances++;
    if (limit===null || (primary<=limit)!==(other<=limit))checking.changed=true;
  }
  return primary;
}
