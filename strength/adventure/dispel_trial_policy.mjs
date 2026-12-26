// The target, task key, dice, future state and an opponent's sheet are
// intentionally unavailable. A disclosed rank is an explicit control only.
export function chooseDispelRank({available,spendHigh,reportedRank}){
  if(!available.length)return null;
  if(spendHigh)return Math.max(...available);
  if(reportedRank!==null){
    const enough=available.filter(n=>n>=reportedRank);
    if(enough.length)return Math.min(...enough);
  }
  return Math.min(...available);
}
